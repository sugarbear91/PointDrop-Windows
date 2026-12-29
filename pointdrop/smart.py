"""Smart Select's local process protocol and non-destructive mask operations."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageChops

MAX_POINTS = 64
EDGE_WIDTHS = (4, 12, 24)


def matting_available(model):
    if model is None:
        return False
    root = Path(model).parent / "matting"
    return all((root / name).is_file() for name in (
        "model.safetensors", "config.json", "preprocessor_config.json"))
MODEL_REVISION = "b7320756a13354e7530a63935656d35b2f91a290"


def apply_mask(image, mask):
    """Multiply existing alpha by the mask; keep source RGB and dimensions."""
    if image.size != mask.size or mask.mode != "L":
        raise ValueError("Smart Select returned an invalid mask.")
    result = image.convert("RGBA")
    result.putalpha(ImageChops.multiply(result.getchannel("A"), mask))
    if not result.getchannel("A").getbbox():
        raise ValueError("This selection has no visible pixels. Choose another object.")
    return result


def pack_paths(profile):
    # A user-installed GPU pack may override the bundled CPU edition.
    # Never search PATH or fetch missing files from the internet.
    roots = [Path(profile).parent / "SmartSelect"]
    if getattr(sys, "frozen", False):
        roots.append(Path(sys.executable).parent / "SmartSelect")
    for root in roots:
        python = root / "runtime" / "python.exe"
        if not python.is_file():
            python = root / "runtime" / "Scripts" / "python.exe"
        model = root / "model"
        if (python.is_file() and all((model / name).is_file() for name in (
                "model.safetensors", "config.json", "preprocessor_config.json"))):
            return python, model
    raise ValueError("Smart Select AI pack is missing. See the bundled Smart Select guide. "
                     "You can keep editing manually without internet.")


class LocalSession:
    """One local worker per image; embeddings persist across clicks."""
    def __init__(self, image, python, model):
        self.temp = tempfile.TemporaryDirectory(prefix="pointdrop-smart-")
        self.directory = Path(self.temp.name)
        self.process = None
        self.backend = "Detecting…"
        self.on_progress = lambda event: None
        try:
            image.save(self.directory / "image.png")
            env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                       HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1",
                       PYTHONNOUSERSITE="1", PYTHONUTF8="1")
            # A frozen PyInstaller app may inject its own libraries into the DLL
            # search path. Clear that path for the independently installed worker.
            frozen = os.name == "nt" and getattr(sys, "frozen", False)
            if frozen:
                import ctypes
                ctypes.windll.kernel32.SetDllDirectoryW(None)
            try:
                self.process = subprocess.Popen(
                    [str(python), "-I", "-B", "-u", str(Path(__file__).with_name("smart_worker.py")),
                     str(model), str(self.directory)],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    text=True, encoding="utf-8", cwd=self.directory, env=env,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            finally:
                if frozen:
                    ctypes.windll.kernel32.SetDllDirectoryW(str(sys._MEIPASS))
        except BaseException:
            self.close()
            raise

    def _response(self):
        while True:
            line = self.process.stdout.readline(8192)
            if not line:
                raise RuntimeError("The AI worker stopped. Check the installed pack or available RAM.")
            data = json.loads(line)
            if data.get("device") == "cuda":
                self.backend = "NVIDIA GPU (CUDA)"
            elif data.get("device") == "cpu":
                self.backend = "CPU (GPU fallback)" if data.get("fallback") else "CPU"
            if "error" in data:
                raise RuntimeError(data["error"])
            if "progress" in data:
                event = data["progress"]
                if isinstance(event, dict) and event.get("stage") in (
                        "startup", "select", "refine", "tiles", "colors", "fallback"):
                    done, total = event.get("done"), event.get("total")
                    if (done is None and total is None) or (
                            type(done) is int and type(total) is int and 0 <= done <= total <= 100000
                            and total > 0):
                        self.on_progress(event)
                continue
            return data

    def ready(self):
        if self._response().get("ready") is not True:
            raise RuntimeError("Smart Select could not initialize.")

    def predict(self, points):
        self.process.stdin.write(json.dumps({"points": points}) + "\n")
        self.process.stdin.flush()
        count = self._response().get("count")
        if type(count) is not int or not 1 <= count <= 3:
            raise ValueError("Invalid model response.")
        masks = []
        for i in range(count):
            with Image.open(self.directory / f"mask-{i}.png") as im:
                masks.append(im.convert("L"))
        return masks

    def refine(self, index, width, quality="fast"):
        self.process.stdin.write(json.dumps({"refine": index, "width": width, "quality": quality}) + "\n")
        self.process.stdin.flush()
        reply = self._response()
        if reply.get("refined") is not True:
            raise ValueError("Invalid edge refinement response.")
        with Image.open(self.directory / "refined.png") as im:
            if im.mode != "L":
                raise ValueError("Invalid edge refinement mask.")
            mask = im.copy()
        corrected = None
        if reply.get("corrected") is True:
            with Image.open(self.directory / "corrected.png") as im:
                if im.mode == "RGBA" and im.size == mask.size:
                    corrected = im.copy()
        return mask, corrected

    def stop(self):
        process = self.process
        if process is not None and process.poll() is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass

    def close(self):
        if self.process is not None:
            self.stop()
            self.process.wait(timeout=10)
            self.process.stdin.close()
            self.process.stdout.close()
            self.process = None
        self.temp.cleanup()
