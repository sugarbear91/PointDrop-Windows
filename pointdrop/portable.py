"""Portable reactive package exchange; no platform-specific settings or executable code."""

import copy
import json
import uuid
import zipfile
from pathlib import Path
from .core import ROLES, package_entries, package_manifest, package_png, png_bytes
from .reactive import MAX_FRAMES, MAX_ROLES, MAX_SIZE

PACKAGE_SUFFIXES = (".pdrop", ".pdropset", ".pdropanime")
ANIMATION_FORMAT = "pointdrop-animation-1"


def with_suffix(path, suffix):
    path = Path(path)
    if path.suffix.lower() == suffix:
        return path
    if path.suffix.lower() in PACKAGE_SUFFIXES:
        return path.with_suffix(suffix)
    return path.with_name(path.name + suffix)


def export_animation(project, lib, path):
    project.render(lib)
    project.aliases()
    key = project.data["idle"]
    meta = lib.data["items"][key]
    frames = project.data["frames"]
    manifest = {
        "format": ANIMATION_FORMAT,
        "trigger": "left-hold",
        "idle": {
            "name": meta["name"],
            "hotspot": meta["hotspot"],
            "detail": meta.get("detail", True),
        },
        "roles": list(project.selected_roles()),
        "speed": project.data["speed"],
        "frames": [{"name": f["name"], "delay": f["delay"]} for f in frames],
    }
    path = Path(path)
    temp = path.with_name("." + path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", json.dumps(manifest))
            z.writestr("idle.png", png_bytes(lib.image(key)))
            master = lib.master(key)
            if max(master.size) <= 1600:
                z.writestr("master.png", png_bytes(master))
            for i in range(len(frames)):
                z.writestr(f"frames/{i}.png", png_bytes(project.frame_image(i)))
            package_entries(z, MAX_FRAMES + 3, 20_000_000)
        if temp.stat().st_size > 20_000_000:
            raise ValueError("Animation package exceeds size limit.")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def read_animation(path):
    """Fully validate all package content before changing the local library."""
    if Path(path).stat().st_size > 20_000_000:
        raise ValueError("Animation package exceeds size limit.")
    with zipfile.ZipFile(path) as z:
        names = package_entries(z, MAX_FRAMES + 3, 20_000_000)
        m = package_manifest(z)
        if m.get("format") != ANIMATION_FORMAT or m.get("trigger") != "left-hold":
            raise ValueError("Unsupported Point Drop animation format or trigger.")
        frames = m.get("frames")
        if not isinstance(frames, list) or not 1 <= len(frames) <= MAX_FRAMES:
            raise ValueError("Invalid animation frame count.")
        roles = m.get("roles")
        if (
            not isinstance(roles, list)
            or not 1 <= len(roles) <= MAX_ROLES
            or any(not isinstance(r, str) or r not in ROLES for r in roles)
            or len(set(roles)) != len(roles)
        ):
            raise ValueError("Invalid animation roles.")
        speed = m.get("speed")
        if type(speed) != int or not 25 <= speed <= 200:
            raise ValueError("Invalid animation speed.")
        idle = package_png(z, "idle.png", MAX_SIZE)
        meta = m.get("idle", {})
        if not isinstance(meta, dict):
            raise ValueError("Invalid released cursor metadata.")
        hotspot = meta.get("hotspot")
        if (
            idle.width != idle.height
            or not isinstance(hotspot, list)
            or len(hotspot) != 2
            or not all(type(v) == int and 0 <= v < idle.width for v in hotspot)
            or not isinstance(meta.get("name"), str)
        ):
            raise ValueError("Invalid released cursor.")
        master = (
            package_png(z, "master.png", 1600) if "master.png" in names else idle.copy()
        )
        expected = (
            {"manifest.json", "idle.png"}
            | ({"master.png"} if "master.png" in names else set())
            | {f"frames/{i}.png" for i in range(len(frames))}
        )
        if set(names) != expected:
            raise ValueError("Unexpected animation package entries.")
        loaded = []
        for i, frame in enumerate(frames):
            if (
                not isinstance(frame, dict)
                or not isinstance(frame.get("name"), str)
                or type(frame.get("delay")) != int
                or not 25 <= frame["delay"] <= 2000
            ):
                raise ValueError("Invalid frame metadata.")
            image = package_png(z, f"frames/{i}.png", MAX_SIZE, (MAX_SIZE, MAX_SIZE))
            if not image.getchannel("A").getbbox():
                raise ValueError("Fully transparent held frame.")
            loaded.append((frame, image))
        return m, idle, master, loaded


def import_animation(project, lib, path):
    m, idle, master, frames = read_animation(path)
    meta = m["idle"]
    old = copy.deepcopy(project.data)
    old_lib = copy.deepcopy(lib.data)
    new_files = []
    try:
        # Reuse an identical saved released cursor, otherwise create a new item.
        key = next(
            (
                k
                for k, v in lib.data["items"].items()
                if v.get("hotspot") == meta["hotspot"]
                and v.get("detail", True) == bool(meta.get("detail", True))
                and v.get("size") == idle.width
                and lib.image(k).tobytes() == idle.tobytes()
                and lib.master(k).size == master.size
                and lib.master(k).tobytes() == master.tobytes()
            ),
            None,
        )
        if key is None:
            key = lib.add(
                meta["name"],
                idle,
                tuple(meta["hotspot"]),
                master,
                meta.get("detail", True),
            )
        new_frames = []
        for frame, image in frames:
            ident = uuid.uuid4().hex
            target = project.assets / (ident + ".png")
            new_files.append(target)
            image.save(target)
            new_frames.append(
                {"id": ident, "name": frame["name"][:100], "delay": frame["delay"]}
            )
        project.data = {
            "idle": key,
            "frames": new_frames,
            "roles": m["roles"],
            "speed": m["speed"],
        }
        project.save()
    except Exception:
        project.data = old
        for target in new_files:
            target.unlink(missing_ok=True)
        for k in set(lib.data["items"]) - set(old_lib["items"]):
            (lib.images / (k + ".png")).unlink(missing_ok=True)
            (lib.masters / (k + ".png")).unlink(missing_ok=True)
        changed = lib.data != old_lib
        lib.data = old_lib
        if changed:
            lib.save()
        raise
    for frame in old["frames"]:
        try:
            (project.assets / (frame["id"] + ".png")).unlink(missing_ok=True)
        except OSError:
            pass  # harmless orphan; the new manifest is committed
    return len(new_frames)
