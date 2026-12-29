"""Private subprocess. Runs SAM 2.1 using only a local safetensors model."""
import json
import os
import sys
from pathlib import Path

# Set before importing the ML stack. These flags prevent remote lookup or telemetry.
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                  HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1")


def emit(out, **message):
    out.write(json.dumps(message) + "\n")
    out.flush()


def serve(model_dir, work):
    # Keep third-party diagnostics off the JSON protocol.
    out = sys.stdout
    sys.stdout = sys.stderr
    try:
        import socket
        import torch
        import numpy as np
        from PIL import Image
        from transformers import Sam2Model, Sam2Processor

        # No process-initiated network connection is needed for inference.
        def offline(*args, **kwargs):
            raise OSError("Smart Select inference is offline")

        socket.socket.connect = offline
        socket.socket.connect_ex = offline
        socket.create_connection = offline
        socket.getaddrinfo = offline
        torch.set_num_threads(min(8, os.cpu_count() or 1))
        model = Sam2Model.from_pretrained(
            str(model_dir), local_files_only=True, use_safetensors=True,
            trust_remote_code=False, attn_implementation="eager"
        ).eval()
        processor = Sam2Processor.from_pretrained(
            str(model_dir), local_files_only=True, trust_remote_code=False
        )
        with Image.open(work / "image.png") as original:
            image = original.convert("RGB")
        emit(out, ready=True)
        embeddings = None
        original_sizes = None
        for line in sys.stdin:
            try:
                request = json.loads(line)
                points = request["points"]
                if not 1 <= len(points) <= 64 or not any(p[2] == 1 for p in points):
                    raise ValueError("Choose at least one foreground point (maximum 64).")
                if any(len(p) != 3 or not all(type(v) is int for v in p)
                       or not 0 <= p[0] < image.width or not 0 <= p[1] < image.height
                       or p[2] not in (0, 1) for p in points):
                    raise ValueError("Invalid point coordinates.")
                args = dict(input_points=[[[p[:2] for p in points]]],
                            input_labels=[[[p[2] for p in points]]], return_tensors="pt")
                if embeddings is None:
                    args["images"] = image
                else:
                    args["original_sizes"] = original_sizes
                inputs = processor(**args)
                original_sizes = inputs.pop("original_sizes")
                if embeddings is not None:
                    inputs["image_embeddings"] = embeddings
                with torch.inference_mode():
                    outputs = model(**inputs, multimask_output=True)
                    embeddings = outputs.image_embeddings
                    masks = processor.post_process_masks(outputs.pred_masks.cpu(), original_sizes)[0][0]
                    scores = outputs.iou_scores.detach().cpu().reshape(-1).tolist()
                order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
                count = 0
                for index in order[:3]:
                    mask = masks[index].numpy().astype(np.uint8) * 255
                    if mask.shape != (image.height, image.width):
                        raise ValueError("Invalid model mask dimensions.")
                    Image.fromarray(mask).save(work / f"mask-{count}.png")
                    count += 1
                emit(out, count=count)
            except Exception as exc:
                emit(out, error=str(exc)[:400])
    except Exception as exc:
        emit(out, error=str(exc)[:400])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(serve(Path(sys.argv[1]), Path(sys.argv[2])))
