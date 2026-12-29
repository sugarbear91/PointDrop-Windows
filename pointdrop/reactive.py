"""Offline reactive cursor sequences and lifecycle of the small native helper."""

import json, uuid
from pathlib import Path
from PIL import Image
from .core import ROLES, atomic_json, canvas_image, load_image, MAX_IMAGE_PIXELS

MAX_FRAMES = 32
MAX_ROLES = 4
MAX_SIZE = 96
DEFAULT_DELAY = 100


class ReactiveProject:
    def __init__(self, path):
        self.path = Path(path) / "reactive"
        self.path.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.assets = self.path / "frames"
        self.assets.mkdir(exist_ok=True)
        self.manifest = self.path / "project.json"
        try:
            self.data = (
                json.loads(self.manifest.read_text())
                if self.manifest.exists()
                else {"idle": None, "frames": [], "speed": 100}
            )
        except (ValueError, UnicodeError) as exc:
            raise ValueError(
                "The saved reactive configuration could not be read; it has not been reset."
            ) from exc
        if (
            not isinstance(self.data, dict)
            or not isinstance(self.data.get("frames"), list)
            or len(self.data["frames"]) > MAX_FRAMES
        ):
            raise ValueError(
                "The saved reactive configuration is invalid; it has not been reset."
            )
        self.data.setdefault("roles", ["Normal"])
        speed = self.data.get("speed")
        roles = self.data["roles"]
        idle = self.data.get("idle")
        if (
            type(speed) != int
            or not 25 <= speed <= 200
            or not isinstance(roles, list)
            or len(roles) > MAX_ROLES
            or any(not isinstance(r, str) or r not in ROLES for r in roles)
            or (idle is not None and not isinstance(idle, str))
        ):
            raise ValueError(
                "The saved reactive settings are invalid; they have not been reset."
            )
        for frame in self.data["frames"]:
            if not isinstance(frame, dict):
                raise ValueError("Invalid reactive frame metadata.")
            ident = frame.get("id")
            delay = frame.get("delay")
            if (
                not isinstance(ident, str)
                or len(ident) != 32
                or any(c not in "0123456789abcdef" for c in ident)
                or not isinstance(frame.get("name"), str)
                or type(delay) != int
                or not 25 <= delay <= 2000
            ):
                raise ValueError(
                    "The saved reactive frame is invalid; it has not been reset."
                )

    def save(self):
        atomic_json(self.manifest, self.data)

    def selected_roles(self):
        return tuple(self.data.get("roles", ["Normal"]))

    def set_roles(self, roles):
        roles = list(dict.fromkeys(roles))
        if any(r not in ROLES for r in roles):
            raise ValueError("Unknown cursor role.")
        if len(roles) > MAX_ROLES:
            raise ValueError(f"Select up to {MAX_ROLES} reactive roles.")
        old = self.data["roles"]
        self.data["roles"] = roles
        try:
            self.save()
        except Exception:
            self.data["roles"] = old
            raise

    def aliases(self):
        roles = self.selected_roles()
        if not roles:
            raise ValueError("Select at least one reactive role.")
        if len(roles) > MAX_ROLES or any(r not in ROLES for r in roles):
            raise ValueError("Invalid reactive role selection.")
        return tuple(dict.fromkeys(a for r in roles for a in ROLES[r]))

    def assign_idle(self, lib):
        self.aliases()
        key = self.data.get("idle")
        if key not in lib.data["items"]:
            raise ValueError("Choose a saved released cursor.")
        old = lib.data["roles"].copy()
        try:
            for role in self.selected_roles():
                lib.data["roles"][role] = key
            lib.save()
        except Exception:
            lib.data["roles"] = old
            raise
        return set(self.selected_roles())

    def _set_value(self, key, value):
        if self.data.get(key) == value:
            return
        old = self.data.get(key)
        self.data[key] = value
        try:
            self.save()
        except Exception:
            self.data[key] = old
            raise

    def set_idle(self, key):
        self._set_value("idle", key)

    def set_speed(self, speed):
        self._set_value("speed", max(25, min(200, int(speed))))

    def _append_frames(self, images):
        """Write all frames, then commit one manifest; roll back on failure."""
        if len(images) + len(self.data["frames"]) > MAX_FRAMES:
            raise ValueError(f"Up to {MAX_FRAMES} reactive frames are supported.")
        old = self.data["frames"]
        new = []
        paths = []
        try:
            for image, name, delay in images:
                ident = uuid.uuid4().hex
                path = self.assets / (ident + ".png")
                paths.append(path)
                canvas_image(image, MAX_SIZE).save(path)
                new.append(
                    {
                        "id": ident,
                        "name": str(name)[:100],
                        "delay": max(25, min(2000, int(delay or DEFAULT_DELAY))),
                    }
                )
            self.data["frames"] = old + new
            self.save()
        except Exception:
            self.data["frames"] = old
            for path in paths:
                path.unlink(missing_ok=True)
            raise
        return new

    def add_image(self, image, name, delay=DEFAULT_DELAY):
        return self._append_frames([(image, name, delay)])[0]

    def set_pressed(self, image, name):
        """Replace the held sequence with one image, preserving old data on save failure."""
        ident = uuid.uuid4().hex
        path = self.assets / (ident + ".png")
        frame = {"id": ident, "name": str(name)[:100], "delay": DEFAULT_DELAY}
        try:
            canvas_image(image, MAX_SIZE).save(path)
            self._replace_frames([frame])
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return frame

    def add_gif(self, source):
        """Decode at most the allowed frames, without scanning a huge GIF."""
        remaining = MAX_FRAMES - len(self.data["frames"])
        frames = []
        with Image.open(source) as im:
            for i in range(remaining + 1):
                try:
                    im.seek(i)
                except EOFError:
                    break
                if i == remaining:
                    raise ValueError(
                        f"GIF would exceed the {MAX_FRAMES}-frame limit. Remove frames or use a shorter GIF."
                    )
                if im.width * im.height > MAX_IMAGE_PIXELS:
                    raise ValueError("GIF exceeds image size limit.")
                frames.append(
                    (
                        canvas_image(im, MAX_SIZE),
                        f"{Path(source).stem} {i + 1}",
                        im.info.get("duration", DEFAULT_DELAY),
                    )
                )
        self._append_frames(frames)
        return len(frames)

    def _replace_frames(self, frames):
        old = self.data["frames"]
        self.data["frames"] = frames
        try:
            self.save()
        except Exception:
            self.data["frames"] = old
            raise
        kept = {f["id"] for f in frames}
        for frame in old:
            if frame["id"] not in kept:
                try:
                    (self.assets / (frame["id"] + ".png")).unlink(missing_ok=True)
                except OSError:
                    pass

    def remove(self, index):
        frames = self.data["frames"].copy()
        frames.pop(index)
        self._replace_frames(frames)

    def move(self, index, delta):
        n = index + delta
        if not 0 <= n < len(self.data["frames"]):
            return index
        frames = self.data["frames"].copy()
        frames[index], frames[n] = frames[n], frames[index]
        self._replace_frames(frames)
        return n

    def clear(self):
        self._replace_frames([])

    def frame_image(self, index):
        key = self.data["frames"][index]["id"]
        if len(key) != 32 or any(c not in "0123456789abcdef" for c in key):
            raise ValueError("Invalid frame identifier.")
        return load_image(self.assets / (key + ".png"))

    def render(self, lib):
        key = self.data.get("idle")
        if key not in lib.data["items"]:
            raise ValueError("Choose a saved idle cursor.")
        idle = lib.image(key)
        size = idle.width
        if size > MAX_SIZE:
            raise ValueError(
                f"Reactive cursors are limited to {MAX_SIZE} px to keep memory low. Choose a smaller idle cursor."
            )
        hotspot = tuple(lib.data["items"][key]["hotspot"])
        frames = []
        for i, frame in enumerate(self.data["frames"]):
            im = canvas_image(self.frame_image(i), size)
            if not im.getchannel("A").getbbox():
                raise ValueError(f"Frame {i + 1} is fully transparent.")
            delay = max(25, min(2000, round(frame["delay"] * 100 / self.data["speed"])))
            frames.append((im, hotspot, delay))
        if not frames:
            raise ValueError("Add at least one active frame.")
        return (idle, hotspot, 0), frames
