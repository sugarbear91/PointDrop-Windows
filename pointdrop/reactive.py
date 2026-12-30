"""Offline reactive cursor sequences and lifecycle of the small native helper."""

import json, uuid
from dataclasses import dataclass
from pathlib import Path
from PIL import Image
from .core import ROLES, atomic_json, canvas_image, load_image, MAX_IMAGE_PIXELS
from .windows import ROLES as WINDOWS_ROLES

MAX_FRAMES = 128
MAX_ROLES = len(WINDOWS_ROLES)
MAX_UNDO = 12
MAX_GIF_SOURCE_FRAMES = 1024
MAX_GIF_PIXELS = 120_000_000
MAX_GIF_BYTES = 50_000_000
MAX_SIZE = 96
DEFAULT_DELAY = 100


def clamp_delay(value):
    return max(25, min(2000, int(value or DEFAULT_DELAY)))


@dataclass
class GifImport:
    frames: list
    complete: bool

    def choose(self, capacity, policy):
        if capacity < 1:
            raise ValueError("The frame queue is full. Remove some frames first.")
        if policy == "first":
            return self.frames[:capacity]
        if policy != "fit" or not self.complete:
            raise ValueError("The entire GIF must be readable to fit its full sequence.")
        if len(self.frames) <= capacity:
            return self.frames
        # Divide the sequence into contiguous groups. Keep each group's first
        # image and combine delays, preserving duration unless a delay exceeds 2s.
        result = []
        count = len(self.frames)
        for i in range(capacity):
            start, end = i*count//capacity, (i+1)*count//capacity
            image, name, _ = self.frames[start]
            duration = sum(frame[2] for frame in self.frames[start:end])
            result.append((image, name, clamp_delay(duration)))
        return result


def read_gif(source):
    """Bound decode work and retain only cursor-sized RGBA frames."""
    if Path(source).stat().st_size > MAX_GIF_BYTES:
        raise ValueError("GIF exceeds the 50 MB import limit.")
    frames = []
    pixels = 0
    complete = True
    with Image.open(source, formats=["GIF"]) as im:
        for i in range(MAX_GIF_SOURCE_FRAMES + 1):
            try:
                im.seek(i)
            except EOFError:
                break
            area = im.width * im.height
            if area > MAX_IMAGE_PIXELS:
                raise ValueError("GIF exceeds image size limit.")
            if i == MAX_GIF_SOURCE_FRAMES or pixels + area > MAX_GIF_PIXELS:
                complete = False
                break
            pixels += area
            frames.append((canvas_image(im, MAX_SIZE), f"{Path(source).stem} {i+1}",
                           clamp_delay(im.info.get("duration", DEFAULT_DELAY))))
    if not frames:
        raise ValueError("No readable GIF frames.")
    return GifImport(frames, complete)


class ReactiveProject:
    def __init__(self, path):
        self.path = Path(path) / "reactive"
        self.path.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.assets = self.path / "frames"
        self.assets.mkdir(exist_ok=True)
        self.manifest = self.path / "project.json"
        self._undo = []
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
            or any(not isinstance(r, str) or r not in WINDOWS_ROLES for r in roles)
            or len(set(roles)) != len(roles)
            or (idle is not None and not isinstance(idle, str))
        ):
            raise ValueError(
                "The saved reactive settings are invalid; they have not been reset."
            )
        seen = set()
        for frame in self.data["frames"]:
            if not isinstance(frame, dict):
                raise ValueError("Invalid reactive frame metadata.")
            ident = frame.get("id")
            delay = frame.get("delay")
            if (
                not isinstance(ident, str)
                or len(ident) != 32
                or ident in seen
                or any(c not in "0123456789abcdef" for c in ident)
                or not isinstance(frame.get("name"), str)
                or type(delay) != int
                or not 25 <= delay <= 2000
            ):
                raise ValueError(
                    "The saved reactive frame is invalid; it has not been reset."
                )
            seen.add(ident)

    def save(self):
        atomic_json(self.manifest, self.data)

    def selected_roles(self):
        return tuple(self.data.get("roles", ["Normal"]))

    def set_roles(self, roles):
        roles = list(dict.fromkeys(roles))
        if any(r not in WINDOWS_ROLES for r in roles):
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
        if len(roles) > MAX_ROLES or any(r not in WINDOWS_ROLES for r in roles):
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
                        "delay": clamp_delay(delay),
                    }
                )
            self._replace_frames(old + new)
        except Exception:
            self.data["frames"] = old
            for path in paths:
                path.unlink(missing_ok=True)
            raise
        return new

    def add_images(self, images):
        return self._append_frames(images)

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

    def add_gif(self, source, policy=None):
        decoded = read_gif(source)
        remaining = MAX_FRAMES - len(self.data["frames"])
        if not decoded.complete or len(decoded.frames) > remaining:
            if policy is None:
                raise ValueError("GIF exceeds the available frame slots; choose Fit or Keep first.")
            frames = decoded.choose(remaining, policy)
        else:
            frames = decoded.frames
        self._append_frames(frames)
        return len(frames)

    def _prune(self, candidates):
        # Only remove files explicitly referenced by an expired history entry,
        # never current or still-undoable frames.
        kept = {f["id"] for f in self.data["frames"]}
        for snapshot in self._undo:
            kept.update(f["id"] for f in snapshot)
        for ident in {f["id"] for f in candidates} - kept:
            try:
                (self.assets / (ident + ".png")).unlink(missing_ok=True)
            except OSError:
                pass

    def _replace_frames(self, frames):
        old = self.data["frames"]
        if frames == old:
            return
        if len(frames) > MAX_FRAMES:
            raise ValueError(f"Up to {MAX_FRAMES} reactive frames are supported.")
        self.data["frames"] = frames
        try:
            self.save()
        except Exception:
            self.data["frames"] = old
            raise
        self._undo.append(old)
        if len(self._undo) > MAX_UNDO:
            self._prune(self._undo.pop(0))

    def can_undo(self):
        return bool(self._undo)

    def undo_frames(self):
        if not self._undo:
            return False
        old = self.data["frames"]
        self.data["frames"] = self._undo[-1]
        try:
            self.save()
        except Exception:
            self.data["frames"] = old
            raise
        self._undo.pop()
        self._prune(old)
        return True

    def discard_history(self, previous=()):
        """A project replacement or app close releases history-only assets."""
        candidates = list(previous)
        for snapshot in self._undo:
            candidates.extend(snapshot)
        self._undo.clear()
        self._prune(candidates)

    def remove_many(self, indices):
        selected = set(indices)
        frames = self.data["frames"]
        if any(not 0 <= i < len(frames) for i in selected):
            raise ValueError("Invalid frame selection.")
        self._replace_frames([f for i,f in enumerate(frames) if i not in selected])

    def remove(self, index):
        self.remove_many([index])

    def move_many(self, indices, delta):
        if delta not in (-1, 1):
            raise ValueError("Choose earlier or later.")
        frames = self.data["frames"].copy()
        selected = set(indices)
        if any(not 0 <= i < len(frames) for i in selected):
            raise ValueError("Invalid frame selection.")
        ordered = sorted(selected, reverse=delta > 0)
        for i in ordered:
            j = i + delta
            if 0 <= j < len(frames) and j not in selected:
                frames[i], frames[j] = frames[j], frames[i]
                selected.remove(i)
                selected.add(j)
        self._replace_frames(frames)
        return sorted(selected)

    def move(self, index, delta):
        return self.move_many([index], delta)[0]

    def reorder(self, indices, before):
        frames = self.data["frames"]
        selected = set(indices)
        if not 0 <= before <= len(frames) or any(not 0 <= i < len(frames) for i in selected):
            raise ValueError("Invalid frame position.")
        moving = [f for i,f in enumerate(frames) if i in selected]
        remaining = [f for i,f in enumerate(frames) if i not in selected]
        start = before - sum(i < before for i in selected)
        self._replace_frames(remaining[:start] + moving + remaining[start:])
        return list(range(start, start + len(moving)))

    def set_delays(self, indices, value):
        if type(value) != int or not 25 <= value <= 2000:
            raise ValueError("Frame duration must be 25–2000 ms.")
        selected = set(indices)
        frames = self.data["frames"]
        if any(not 0 <= i < len(frames) for i in selected):
            raise ValueError("Invalid frame selection.")
        self._replace_frames([dict(f,delay=value) if i in selected else f
                              for i,f in enumerate(frames)])

    def effective_delay(self, frame):
        return clamp_delay(round(frame["delay"] * 100 / self.data["speed"]))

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
            delay = self.effective_delay(frame)
            frames.append((im, hotspot, delay))
        if not frames:
            raise ValueError("Add at least one active frame.")
        return (idle, hotspot, 0), frames
