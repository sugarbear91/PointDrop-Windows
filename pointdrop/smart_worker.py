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


SAM_SHA256 = "2012733a0de5d03efd1bba550a2847c4551be9ef2e0d497c83074df66189f780"
MATTE_SHA256 = "bda9289db1bb6762d978b42d1c62ae3f34daf7497171a347a1d09657efd788cb"


def verify_weights(path, expected):
    import hashlib
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"Local model integrity check failed: {path.name}. Replace with the official pack.")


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


def native_refine(image, mask, width, infer, progress=None):
    """Native pixels in overlapping tiles; only the uncertain edge band changes."""
    import numpy as np
    from PIL import Image
    if mask.size != image.size or mask.mode != "L" or width not in (4, 12, 24):
        raise ValueError("Invalid edge refinement selection.")
    bbox = mask.getbbox()
    if not bbox:
        raise ValueError("Choose a nonempty selection first.")
    # Bound accumulation and model memory independently of input dimensions.
    if image.width * image.height > 20_000_000:
        raise ValueError("Image exceeds the 20 megapixel editing limit.")
    span = max(bbox[2]-bbox[0], bbox[3]-bbox[1])
    radius = min(48, max(1, round(width * span / 1024)))
    pad = 128
    box = (max(0,bbox[0]-pad), max(0,bbox[1]-pad),
           min(image.width,bbox[2]+pad), min(image.height,bbox[3]+pad))
    original = mask.crop(box)
    # Accumulate in a rolling tile-row stripe. Once all horizontally overlapping
    # tiles in a row have contributed, rows before the next tile start are final.
    # This preserves the same blend while avoiding two image-sized float arrays.
    w, h = original.size
    tile, stride, context = 640, 512, 128
    total = np.zeros((min(tile,h),w), dtype=np.float32)
    weights = np.zeros_like(total)
    result = np.array(original)
    predicted = False

    def axis_starts(length):
        return list(range(0, max(1, length-(tile-stride)), stride))

    def ramp(length, start, end, whole):
        r = np.ones(length, dtype=np.float32)
        overlap = min(tile-stride, length)
        if start > 0:
            r[:overlap] *= np.linspace(1/(overlap+1), 1, overlap, dtype=np.float32)
        if end < whole:
            r[-overlap:] *= np.linspace(1, 1/(overlap+1), overlap, dtype=np.float32)
        return r

    def morphology(binary, dilate):
        # Separable rolling sums for square binary dilation/erosion. Padding
        # replicates actual image boundaries, not arbitrary out-of-image pixels.
        a = np.asarray(binary, dtype=np.uint8) >= 128
        k = radius * 2 + 1
        for axis in (1, 0):
            pads = [(0,0),(0,0)]
            pads[axis] = (radius,radius)
            v = np.pad(a, pads, mode="edge")
            initial = [(0,0),(0,0)]
            initial[axis] = (1,0)
            summed = np.pad(v, initial).cumsum(axis=axis, dtype=np.int32)
            upper, lower = [slice(None)]*2, [slice(None)]*2
            upper[axis], lower[axis] = slice(k,None), slice(None,-k)
            count = summed[tuple(upper)] - summed[tuple(lower)]
            a = count > 0 if dilate else count == k
        return a

    xs, ys = axis_starts(w), axis_starts(h)
    tile_count = len(xs) * len(ys)
    done = 0
    for row_index, y in enumerate(ys):
        y1 = min(y+tile,h)
        for x in xs:
            if progress:
                progress(done, tile_count)
            done += 1
            x1,y1 = min(x+tile,w),min(y+tile,h)
            ex,ey = max(0,x-context),max(0,y-context)
            ex1,ey1 = min(w,x1+context),min(h,y1+context)
            local = original.crop((ex,ey,ex1,ey1))
            if local.getextrema()[0] == local.getextrema()[1]:
                continue
            fg = morphology(local, False)
            expanded = morphology(local, True)
            tri = np.where(fg, 255, np.where(expanded,128,0)).astype(np.uint8)
            sy,sx = slice(y-ey,y1-ey),slice(x-ex,x1-ex)
            unknown = tri[sy,sx] == 128
            if not unknown.any() or not fg.any():
                continue
            rgb = image.crop((box[0]+ex,box[1]+ey,box[0]+ex1,box[1]+ey1)).convert("RGB")
            alpha = infer(rgb, Image.fromarray(tri))
            if alpha.mode != "L" or alpha.size != rgb.size:
                raise ValueError("Matting model returned an invalid tile.")
            weight = ramp(y1-y,y,y1,h)[:,None] * ramp(x1-x,x,x1,w)[None,:] * unknown
            total[:y1-y,x:x1] += np.asarray(alpha,dtype=np.float32)[sy,sx] * weight
            weights[:y1-y,x:x1] += weight

        next_y = ys[row_index+1] if row_index+1 < len(ys) else h
        flush = next_y-y
        # The next tile row cannot modify these rows. Normalize only where a
        # prediction exists and keep the original mask elsewhere.
        block_total, block_weight = total[:flush], weights[:flush]
        valid = block_weight > 0
        if valid.any():
            predicted = True
            np.divide(block_total,block_weight,out=block_total,where=valid)
            result[y:next_y][valid] = np.rint(block_total[valid]).clip(0,255).astype(np.uint8)
        carry = max(0,y1-next_y)
        if carry:
            # Explicit copy avoids overlap aliasing while retaining the feathered
            # 128-row boundary that the next row will also contribute to.
            total[:carry] = total[flush:flush+carry].copy()
            weights[:carry] = weights[flush:flush+carry].copy()
        total[carry:] = 0
        weights[carry:] = 0
    if progress:
        progress(tile_count, tile_count)
    if not predicted:
        raise ValueError("No suitable native edge region. Try Fast or a narrower edge width.")
    out = mask.copy()
    out.paste(Image.fromarray(result),box[:2])
    return out


def remove_halos(source, mask):
    """Estimate nearby original background and unmix partially covered pixels.
    Leave source alpha, fully opaque foreground, and existing transparent RGB alone.
    """
    import numpy as np
    from PIL import Image, ImageFilter
    if source.size != mask.size or mask.mode != "L":
        raise ValueError("Invalid color correction mask.")
    source = source.convert("RGBA")
    corrected = source.copy()
    # Local neighborhood estimates use only confident, originally opaque background.
    # Work in small overlapping windows to bound RAM and avoid per-tile discontinuities.
    block, halo = 512, 24
    for y in range(0,source.height,block):
        for x in range(0,source.width,block):
            x1,y1 = min(x+block,source.width),min(y+block,source.height)
            core = mask.crop((x,y,x1,y1))
            if not any(core.histogram()[1:255]):
                continue
            ex,ey = max(0,x-halo),max(0,y-halo)
            ex1,ey1 = min(source.width,x1+halo),min(source.height,y1+halo)
            region = source.crop((ex,ey,ex1,ey1))
            rgba = np.asarray(region)
            a = np.asarray(mask.crop((ex,ey,ex1,ey1)))
            known = (a == 0) & (rgba[:,:,3] == 255)
            def blur(v):
                return np.asarray(Image.fromarray(v.astype(np.uint8)).filter(ImageFilter.BoxBlur(halo)),
                                  dtype=np.float32)
            confidence = blur(known*255) / 255.0
            sl = (slice(y-ey,y1-ey),slice(x-ex,x1-ex))
            c = rgba[sl].copy()
            alpha = a[sl].astype(np.float32)/255
            conf = confidence[sl]
            valid = (alpha > 0.02) & (alpha < 0.998) & (c[:,:,3] == 255) & (conf >= 0.05)
            # Stabilize very low coverage or weak background estimates. No hard color overwrite.
            mix = np.clip(alpha/0.18,0,1)*np.clip(conf/0.2,0,1)
            for channel in range(3):
                bg = blur(rgba[:,:,channel]*known)[sl] / np.maximum(conf,0.001)
                original = c[:,:,channel].astype(np.float32)
                estimate = (original-(1-alpha)*bg)/np.maximum(alpha,0.06)
                value = np.rint(original + mix*(np.clip(estimate,0,255)-original)).clip(0,255)
                c[:,:,channel] = np.where(valid,value,original).astype(np.uint8)
            corrected.paste(Image.fromarray(c),(x,y))
    return corrected


class DeviceRunner:
    """Choose acceleration once and permanently fall back after recoverable GPU failures."""
    def __init__(self, mode, cuda_available):
        if mode not in ("auto", "cpu"):
            raise ValueError("Invalid inference device.")
        self.device = "cpu"
        self.fallback = False
        if mode == "auto":
            try:
                if cuda_available():
                    self.device = "cuda"
            except (RuntimeError, OSError):
                self.fallback = True

    def run(self, operation, reset):
        try:
            return operation()
        except (RuntimeError, OSError):
            if self.device != "cuda":
                raise
            self.device = "cpu"
            self.fallback = True
        # The exception scope has ended, so its traceback no longer retains GPU tensors.
        reset()
        return operation()

    def info(self):
        return {"device": self.device, "fallback": self.fallback}


def serve(model_dir, work):
    # Keep third-party diagnostics off the JSON protocol.
    out = sys.stdout
    sys.stdout = sys.stderr
    try:
        import socket
        def offline(*args, **kwargs):
            raise OSError("Smart Select inference is offline")

        socket.socket.connect = offline
        socket.socket.connect_ex = offline
        socket.create_connection = offline
        socket.getaddrinfo = offline
        import gc
        import time
        last_progress = (None, 0.0)

        def report(stage, done=None, total=None):
            nonlocal last_progress
            now = time.monotonic()
            if (stage == last_progress[0] and now-last_progress[1] < 0.25
                    and not (total is not None and done == total)):
                return
            last_progress=(stage,now)
            emit(out, progress={"stage":stage,"done":done,"total":total})

        report("startup")
        import torch
        import numpy as np
        from PIL import Image
        from transformers import Sam2Model, Sam2Processor
        torch.set_num_threads(min(8, os.cpu_count() or 1))
        runner = DeviceRunner(os.environ.get("POINTDROP_AI_DEVICE", "auto"), torch.cuda.is_available)
        model = processor = None
        embeddings = original_sizes = None
        matting_model = matting_processor = None
        last_count = 0

        def reset_models():
            nonlocal model, processor, embeddings, original_sizes, matting_model, matting_processor
            # Reload all models on CPU; old embeddings must not cross devices.
            model = processor = embeddings = original_sizes = matting_model = matting_processor = None
            report("fallback")
            gc.collect()
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass

        def initialize():
            nonlocal model, processor
            if model is not None:
                return
            if runner.device == "cuda":
                # Fail early for incompatible drivers and device architectures.
                torch.empty(1, device="cuda").fill_(1)
                torch.cuda.synchronize()
            processor_candidate = Sam2Processor.from_pretrained(
                str(model_dir), local_files_only=True, trust_remote_code=False)
            model_candidate = Sam2Model.from_pretrained(
                str(model_dir), local_files_only=True, use_safetensors=True,
                trust_remote_code=False, attn_implementation="eager"
            ).eval().to(runner.device)
            model, processor = model_candidate, processor_candidate

        verify_weights(model_dir / "model.safetensors", SAM_SHA256)
        runner.run(initialize, reset_models)
        with Image.open(work / "image.png") as original:
            source = original.convert("RGBA")
            image = source.convert("RGB")
        emit(out, ready=True, **runner.info())

        def move_inputs(inputs):
            return {key: value.to(runner.device) if torch.is_tensor(value) else value
                    for key, value in inputs.items()}

        def infer_alpha(rgb, trimap):
            nonlocal matting_model, matting_processor
            if matting_model is None:
                from transformers import VitMatteForImageMatting, VitMatteImageProcessor
                path = model_dir.parent / "matting"
                if not all((path / name).is_file() for name in (
                        "model.safetensors", "config.json", "preprocessor_config.json")):
                    raise ValueError("The offline edge-refinement model is not installed.")
                verify_weights(path / "model.safetensors", MATTE_SHA256)
                processor_candidate = VitMatteImageProcessor.from_pretrained(
                    str(path), local_files_only=True, trust_remote_code=False)
                model_candidate = VitMatteForImageMatting.from_pretrained(
                    str(path), local_files_only=True, use_safetensors=True,
                    trust_remote_code=False).eval().to(runner.device)
                matting_processor, matting_model = processor_candidate, model_candidate
            inputs = move_inputs(matting_processor(images=rgb, trimaps=trimap, return_tensors="pt"))
            with torch.inference_mode():
                alpha = matting_model(**inputs).alphas[0, 0, :rgb.height, :rgb.width]
                if not torch.isfinite(alpha).all():
                    raise RuntimeError("Matting model returned nonfinite alpha.")
                pixels = (alpha.clamp(0, 1) * 255).round().to(torch.uint8).cpu().numpy()
            return Image.fromarray(pixels)

        def select(points):
            nonlocal embeddings, original_sizes
            initialize()
            args = dict(input_points=[[[p[:2] for p in points]]],
                        input_labels=[[[p[2] for p in points]]], return_tensors="pt")
            if embeddings is None:
                args["images"] = image
            else:
                args["original_sizes"] = original_sizes
            inputs = processor(**args)
            original_sizes = inputs.pop("original_sizes")
            inputs = move_inputs(inputs)
            if embeddings is not None:
                inputs["image_embeddings"] = embeddings
            with torch.inference_mode():
                outputs = model(**inputs, multimask_output=True)
                embeddings = outputs.image_embeddings
                masks = processor.post_process_masks(outputs.pred_masks.cpu(), original_sizes)[0][0]
                scores = outputs.iou_scores.detach().cpu().reshape(-1).tolist()
            order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
            result = []
            for index in order[:3]:
                mask = masks[index].numpy().astype(np.uint8) * 255
                if mask.shape != (image.height, image.width):
                    raise ValueError("Invalid model mask dimensions.")
                result.append(Image.fromarray(mask))
            return result

        for line in sys.stdin:
            try:
                request = json.loads(line)
                if "refine" in request:
                    index, width = request["refine"], request.get("width")
                    if type(index) is not int or not 0 <= index < last_count or type(width) is not int:
                        raise ValueError("Choose a valid mask to refine.")
                    quality = request.get("quality","fast")
                    if quality not in ("fast","native"):
                        raise ValueError("Invalid refinement quality.")
                    report("refine")
                    with Image.open(work / f"mask-{index}.png") as raw:
                        def refine_request():
                            if quality == "native":
                                return native_refine(image, raw, width, infer_alpha,
                                                     lambda done,total: report("tiles",done,total))
                            return refine_edges(image, raw, width, infer_alpha)
                        result = runner.run(refine_request, reset_models)
                    result.save(work / "refined.png")
                    corrected = False
                    report("colors")
                    try:
                        remove_halos(source, result).save(work / "corrected.png")
                        corrected = True
                    except Exception:
                        pass
                    emit(out, refined=True, corrected=corrected, **runner.info())
                    continue
                last_count = 0
                points = request["points"]
                if not 1 <= len(points) <= 64 or not any(p[2] == 1 for p in points):
                    raise ValueError("Choose at least one foreground point (maximum 64).")
                if any(len(p) != 3 or not all(type(v) is int for v in p)
                       or not 0 <= p[0] < image.width or not 0 <= p[1] < image.height
                       or p[2] not in (0, 1) for p in points):
                    raise ValueError("Invalid point coordinates.")
                report("select")
                masks = runner.run(lambda: select(points), reset_models)
                for index, mask in enumerate(masks):
                    mask.save(work / f"mask-{index}.png")
                last_count = len(masks)
                emit(out, count=last_count, **runner.info())
            except Exception as exc:
                emit(out, error=str(exc)[:400], **runner.info())
    except Exception as exc:
        emit(out, error=str(exc)[:400])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(serve(Path(sys.argv[1]), Path(sys.argv[2])))
