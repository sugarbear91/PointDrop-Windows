"""Private subprocess. Runs SAM 2.1 and optional ViTMatte using local safetensors models."""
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


def edge_trimap(mask, radius):
    """Erode and dilate a binary mask to produce known FG/BG and unknown edges."""
    from PIL import Image, ImageFilter
    mask = mask.convert("L").point(lambda x: 255 if x >= 128 else 0)
    if not mask.getbbox():
        raise ValueError("Choose a nonempty selection first.")
    # Keep a definite foreground seed for small or thin selections when possible.
    kernel = 2 * radius + 1
    foreground = mask.filter(ImageFilter.MinFilter(kernel))
    while not foreground.getbbox() and radius > 1:
        radius = max(1, radius // 2)
        foreground = mask.filter(ImageFilter.MinFilter(2 * radius + 1))
    if not foreground.getbbox():
        raise ValueError("This selection is too thin for edge refinement. Try the original mask.")
    expanded = mask.filter(ImageFilter.MaxFilter(kernel))
    trimap = Image.new("L", mask.size, 0)
    trimap.paste(128, mask=expanded)
    trimap.paste(255, mask=foreground)
    return trimap


def refine_edges(image, mask, width, infer):
    """Limit model workload, preserve the original canvas and known mask regions."""
    from PIL import Image
    if mask.size != image.size or mask.mode != "L" or width not in (4, 12, 24):
        raise ValueError("Invalid edge refinement selection.")
    bbox = mask.getbbox()
    if not bbox:
        raise ValueError("Choose a nonempty selection first.")
    # Include context and the widest boundary band even after downsampling.
    span = max(bbox[2] - bbox[0], bbox[3] - bbox[1])
    pad = max(32, round(span * 0.06))
    box = (max(0, bbox[0]-pad), max(0, bbox[1]-pad),
           min(image.width, bbox[2]+pad), min(image.height, bbox[3]+pad))
    original = mask.crop(box)
    scale = min(1.0, 1024 / max(original.size))
    size = tuple(max(1, round(d * scale)) for d in original.size)
    rgb = image.crop(box).resize(size, Image.Resampling.LANCZOS)
    small = original.resize(size, Image.Resampling.NEAREST)
    # Width is normalized to the working image; use at least one pixel.
    radius = max(1, round(width * max(size) / 1024))
    trimap = edge_trimap(small, radius)
    alpha = infer(rgb, trimap)
    if alpha.mode != "L" or alpha.size != size:
        raise ValueError("Matting model returned an invalid alpha image.")
    # Only the unknown edge band can change. Restore exact native core/background.
    unknown = trimap.point(lambda x: 255 if x == 128 else 0)
    alpha = alpha.resize(original.size, Image.Resampling.BILINEAR)
    unknown = unknown.resize(original.size, Image.Resampling.NEAREST)
    result = mask.copy()
    result.paste(alpha, box[:2], unknown)
    return result


def serve(model_dir, work):
    # Keep third-party diagnostics off the JSON protocol.
    out = sys.stdout
    sys.stdout = sys.stderr
    try:
        import socket
        # No process-initiated network connection is needed for inference.
        def offline(*args, **kwargs):
            raise OSError("Smart Select inference is offline")

        socket.socket.connect = offline
        socket.socket.connect_ex = offline
        socket.create_connection = offline
        socket.getaddrinfo = offline
        import torch
        import numpy as np
        from PIL import Image
        from transformers import Sam2Model, Sam2Processor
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
        matting_model = matting_processor = None
        last_count = 0

        def infer_alpha(rgb, trimap):
            nonlocal matting_model, matting_processor
            if matting_model is None:
                from transformers import VitMatteForImageMatting, VitMatteImageProcessor
                path = model_dir.parent / "matting"
                if not all((path / name).is_file() for name in (
                        "model.safetensors", "config.json", "preprocessor_config.json")):
                    raise ValueError("The offline edge-refinement model is not installed.")
                processor_candidate = VitMatteImageProcessor.from_pretrained(
                    str(path), local_files_only=True, trust_remote_code=False)
                model_candidate = VitMatteForImageMatting.from_pretrained(
                    str(path), local_files_only=True, use_safetensors=True,
                    trust_remote_code=False).eval()
                matting_processor, matting_model = processor_candidate, model_candidate
            inputs = matting_processor(images=rgb, trimaps=trimap, return_tensors="pt")
            with torch.inference_mode():
                alpha = matting_model(**inputs).alphas[0, 0, :rgb.height, :rgb.width]
                if not torch.isfinite(alpha).all():
                    raise ValueError("Matting model returned nonfinite alpha.")
                pixels = (alpha.clamp(0, 1) * 255).round().to(torch.uint8).cpu().numpy()
            return Image.fromarray(pixels)

        for line in sys.stdin:
            try:
                request = json.loads(line)
                if "refine" in request:
                    index, width = request["refine"], request.get("width")
                    if type(index) is not int or not 0 <= index < last_count or type(width) is not int:
                        raise ValueError("Choose a valid mask to refine.")
                    with Image.open(work / f"mask-{index}.png") as raw:
                        result = refine_edges(image, raw, width, infer_alpha)
                    result.save(work / "refined.png")
                    emit(out, refined=True)
                    continue
                last_count = 0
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
                last_count = count
                emit(out, count=count)
            except Exception as exc:
                emit(out, error=str(exc)[:400])
    except Exception as exc:
        emit(out, error=str(exc)[:400])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(serve(Path(sys.argv[1]), Path(sys.argv[2])))
