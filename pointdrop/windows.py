"""Generate Windows cursors and control the login-session helper without registry writes."""

import os
import struct
import ctypes
from ctypes import wintypes
import subprocess
import tempfile
from pathlib import Path
from queue import Queue, Empty
from threading import Thread

ROLES = {
    "Normal": 32512,
    "Link": 32649,
    "Text": 32513,
    "Busy": 32514,
    "Working": 32650,
    "Move": 32646,
    "Precision": 32515,
    "Unavailable": 32648,
    "Horizontal resize": 32644,
    "Vertical resize": 32645,
    "Diagonal NE/SW": 32643,
    "Diagonal NW/SE": 32642,
    "Help": 32651,
}
HELPER = Path(__file__).resolve().with_name("PointDropEngine.exe")
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def cursor_bytes(image, hotspot):
    size = image.width
    if (
        image.height != size
        or not 1 <= size <= 256
        or len(hotspot) != 2
        or not all(type(v) == int and 0 <= v < size for v in hotspot)
    ):
        raise ValueError("Invalid cursor dimensions or click point.")
    image = image.convert("RGBA")
    if not image.getchannel("A").getbbox():
        raise ValueError("An invisible cursor cannot be applied or exported.")
    # Bottom-up BGRA followed by a DWORD-aligned monochrome AND mask.
    stride = ((size + 31) // 32) * 4
    mask = bytearray(stride * size)
    pixels = image.tobytes("raw", "BGRA", 0, -1)
    for pos, a in enumerate(pixels[3::4]):
        if not a:
            y, x = divmod(pos, size)
            mask[y * stride + x // 8] |= 128 >> (x % 8)
    dib = (
        struct.pack(
            "<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(pixels), 0, 0, 0, 0
        )
        + pixels
        + mask
    )
    return (
        struct.pack(
            "<HHHBBBBHHII",
            0,
            2,
            1,
            size % 256,
            size % 256,
            0,
            0,
            *hotspot,
            len(dib),
            22,
        )
        + dib
    )


def plan(folder, lib, project=None):
    rows = []

    def add(role, opt, image, spot):
        (folder / f"{len(rows)}.cur").write_bytes(cursor_bytes(image, spot))
        rows.append(f"{role} {opt} {image.width} {spot[0]} {spot[1]}")

    animated = set()
    if project:
        animated = set(project.selected_roles())
        if not animated or animated - set(ROLES):
            raise ValueError("Choose Windows roles for the animation.")
        idle, frames = project.render(lib)
    for name, code in ROLES.items():
        key = lib.data["roles"].get(name)
        if name in animated:
            add(code, 1, *idle[:2])
        elif key:
            add(code, 0, lib.image(key), lib.data["items"][key]["hotspot"])
    if project:
        for image, spot, delay in frames:
            add(0, delay, image, spot)
    if not rows:
        raise ValueError("Choose a saved cursor for at least one role.")
    (folder / "plan.txt").write_text("\n".join(rows) + "\n", encoding="ascii")


def status():
    """Read the session-local active marker without spawning or polling a helper."""
    if os.name != "nt":
        return None
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    open_event = kernel.OpenEventW
    open_event.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    open_event.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    for name, mode in (("Reactive", "reactive"), ("Static", "static")):
        handle = open_event(0x00100000, False, r"Local\PointDrop.Cursor" + name + ".v1")
        if not handle:
            if ctypes.get_last_error() != 2:  # ERROR_FILE_NOT_FOUND
                raise ctypes.WinError(ctypes.get_last_error())
            continue
        try:
            result = kernel.WaitForSingleObject(handle, 0)
            if result == 0:
                return mode
            if result != 258:  # WAIT_TIMEOUT
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            kernel.CloseHandle(handle)
    return None


def restore():
    subprocess.run([HELPER, "--restore"], check=True, timeout=12, creationflags=FLAGS)


class Session:
    def __init__(self):
        self.proc = None

    def active(self):
        return status()

    def detach(self):
        """Close the editor's handles without requesting a cursor restore."""
        self.proc = None

    def stop(self):
        # Works even when the owner helper was started by a previous editor.
        restore()
        p = self.proc
        self.proc = None
        if p:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError("The cursor helper has not exited. Try Restore Windows again.") from exc

    def start(self, lib, project=None, check=False):
        with tempfile.TemporaryDirectory(dir=lib.path) as folder:
            plan(Path(folder), lib, project)
            subprocess.run(
                [HELPER, "--check"],
                cwd=folder,
                timeout=7,
                creationflags=FLAGS,
                check=True,
            )
            if check:
                return
            self.stop()
            # The pipe is only a startup acknowledgement, not a liveness
            # signal. The helper is controlled by its session-local stop event.
            p = self.proc = subprocess.Popen(
                [HELPER, "--run"],
                cwd=folder,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=FLAGS,
            )
            ready = Queue()
            Thread(target=lambda: ready.put(p.stdout.readline()), daemon=True).start()
            try:
                if ready.get(timeout=8).strip() != b"READY":
                    raise RuntimeError("Windows rejected the cursor change.")
            except (Empty, RuntimeError) as exc:
                # A partially started helper must not be left behind.
                if p.poll() is None:
                    p.kill()
                    p.wait()
                self.stop()
                raise RuntimeError(
                    "Could not activate this cursor. Try a smaller size."
                ) from exc
            finally:
                p.stdout.close()
