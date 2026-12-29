"""Image processing and portable library storage; no GUI imports."""

import io, json, os, uuid, zipfile, tempfile, re, copy, stat
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageOps, ImageChops, ImageDraw, ImageFilter
from .profile import DATA, ensure_private_profile

ROLES = {
    "Normal": ("left_ptr", "default", "arrow", "top_left_arrow"),
    "Link": (
        "hand2",
        "hand1",
        "pointer",
        "pointing_hand",
        "e29285e634086352946a0e7090d73106",
        "9d800788f1b08800ae810202380a0822",
    ),
    "Text": ("xterm", "text", "ibeam"),
    "Busy": ("watch", "wait", "0426c94ea35c87780ff01dc239897213"),
    "Working": (
        "left_ptr_watch",
        "progress",
        "3ecb610c1bf2410f44200f48c40d3599",
        "08e8e1c95fe2fc01f976f1e063a24ccd",
    ),
    "Move": (
        "fleur",
        "move",
        "all-scroll",
        "all-resize",
        "size_all",
        "4498f0e0c1937ffe01fd06f973665830",
    ),
    "Precision": ("crosshair", "cross"),
    "Unavailable": (
        "not-allowed",
        "forbidden",
        "crossed_circle",
        "no-drop",
        "03b6e0fcb3499374a867c041f52298f0",
    ),
    "Horizontal resize": (
        "sb_h_double_arrow",
        "ew-resize",
        "size_hor",
        "col-resize",
        "028006030e0e7ebffc7f7070c0600140",
        "14fef782d02440884392942c11205230",
    ),
    "Vertical resize": (
        "sb_v_double_arrow",
        "ns-resize",
        "size_ver",
        "row-resize",
        "00008160000006810000408080010102",
        "2870a09082c103050810ffdffffe0204",
    ),
    "Diagonal NE/SW": (
        "nesw-resize",
        "fd_double_arrow",
        "size_bdiag",
        "fcf1c3c7cd4491d801f1e1c78f100000",
    ),
    "Diagonal NW/SE": (
        "nwse-resize",
        "bd_double_arrow",
        "size_fdiag",
        "c7088f0f3e6c8088236ef8e1e3e70000",
    ),
    "Help": ("question_arrow", "help", "d9ce0ab605698f320427677b458ad60b"),
    "Grab": ("grab", "openhand"),
    "Grabbing": ("grabbing", "closedhand"),
    "Copy": ("copy", "dnd-copy", "1081e37283d90000800003c07f3ef6bf"),
}
# Mint 21 / Ubuntu 22.04 ship Pillow 9.0.x, before the Resampling enum.
LANCZOS = getattr(Image, "Resampling", Image).LANCZOS
MAX_IMAGE_PIXELS = 20_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
MAX_MANIFEST_BYTES = 2_000_000
MAX_PACKAGE_BYTES = 100_000_000


def clean_rgba(im):
    # Keep visual pixels, not original camera/location/text metadata.
    out = im.convert("RGBA")
    out.info.clear()
    return out


def package_entries(z, max_entries, max_bytes):
    infos = z.infolist()
    if len(infos) > max_entries or sum(i.file_size for i in infos) > max_bytes:
        raise ValueError("Package exceeds size limit.")
    names = [i.filename for i in infos]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate package entries.")
    if any(
        i.is_dir()
        or i.flag_bits & 1
        or i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
        or stat.S_IFMT(i.external_attr >> 16) not in (0, stat.S_IFREG)
        for i in infos
    ):
        raise ValueError("Unsupported package entry type.")
    return set(names)


def package_manifest(z):
    if z.getinfo("manifest.json").file_size > MAX_MANIFEST_BYTES:
        raise ValueError("Package manifest exceeds size limit.")

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate manifest key.")
            result[key] = value
        return result

    m = json.loads(z.read("manifest.json"), object_pairs_hook=pairs)
    if not isinstance(m, dict):
        raise ValueError("Invalid package manifest.")
    return m


def package_png(z, name, maximum, exact=None):
    with Image.open(io.BytesIO(z.read(name)), formats=["PNG"]) as im:
        if (
            max(im.size) > maximum
            or min(im.size) < 1
            or (exact and im.size != exact)
            or getattr(im, "n_frames", 1) != 1
        ):
            raise ValueError("Invalid package image dimensions or format.")
        return clean_rgba(im)


def png_bytes(im):
    buf = io.BytesIO()
    clean_rgba(im).save(buf, format="PNG")
    return buf.getvalue()


def load_image(source):
    with Image.open(
        source, formats=["PNG", "JPEG", "GIF", "BMP", "WEBP", "ICO", "TIFF"]
    ) as im:
        if im.width * im.height > MAX_IMAGE_PIXELS:
            raise ValueError("Image too large (20 megapixel limit).")
        return clean_rgba(ImageOps.exif_transpose(im))


def canvas_image(im, size, sharpen=False):
    """Render from the master exactly once, preserving aspect ratio and alpha."""
    if im.mode != "RGBA":
        im = im.convert("RGBA")
    scale = size / max(im.size)
    dims = (max(1, round(im.width * scale)), max(1, round(im.height * scale)))
    if dims != im.size:
        im = im.resize(dims, LANCZOS)
    if sharpen and size <= 64:
        # Contrast enhancement should not destroy the antialiased alpha mask.
        alpha = im.getchannel("A")
        rgb = im.convert("RGB").filter(
            ImageFilter.UnsharpMask(radius=0.65, percent=85, threshold=3)
        )
        im = rgb.convert("RGBA")
        im.putalpha(alpha)
    out = Image.new("RGBA", (size, size))
    out.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return out


def map_hotspot(point, from_size, to_size):
    return tuple(
        max(0, min(to_size - 1, int((v + 0.5) * to_size / from_size))) for v in point
    )


def trim_transparency(im):
    bounds = im.getchannel("A").getbbox()
    if not bounds:
        raise ValueError("Nothing remains. Undo the removal.")
    return im.crop(bounds)


def polygon_cutout(im, points, *, keep=True):
    """Apply a hard-edged polygon; preserve RGB and the existing alpha."""
    if len(set(points)) < 3:
        raise ValueError("Click at least three different outline points.")
    out = im.convert("RGBA")
    mask = Image.new("L", out.size, 0 if keep else 255)
    ImageDraw.Draw(mask).polygon(points, fill=255 if keep else 0)
    out.putalpha(ImageChops.multiply(out.getchannel("A"), mask))
    if not out.getchannel("A").getbbox():
        raise ValueError("Nothing remains. Adjust the outline or clear it.")
    # Keep retains the original editor's tight crop. Remove preserves the
    # master dimensions and click point so multiple cutouts do not shift.
    return trim_transparency(out) if keep else out


def suggest_hotspot(im):
    alpha = im.getchannel("A")
    bounds = alpha.getbbox()
    if not bounds:
        return (0, 0)
    x0, y0, x1, y1 = bounds
    for s in range((x1 - x0) + (y1 - y0)):
        for y in range(y0, min(y1, y0 + s + 1)):
            x = x0 + s - (y - y0)
            if x < x1 and alpha.getpixel((x, y)) > 48:
                return x, y
    return x0, y0


def atomic_json(path, obj):
    fd, name = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


class EditHistory:
    """Disk-backed per-image undo history; no fixed eight-edit limit."""

    def __init__(self, cache=None):
        root = Path(cache or DATA / "pointdrop")
        root.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="undo-", dir=root)
        self.path = Path(self.temp.name)
        self.entries = []

    def __len__(self):
        return len(self.entries)

    def push(self, image, hotspot, size):
        path = self.path / (uuid.uuid4().hex + ".png")
        try:
            image.save(path, format="PNG", compress_level=1)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        self.entries.append((path, tuple(hotspot), size))

    def pop(self):
        if not self.entries:
            return None
        path, hotspot, size = self.entries[-1]
        image = load_image(path)
        path.unlink()
        self.entries.pop()
        return image, hotspot, size

    def clear(self):
        for path, _, _ in self.entries:
            path.unlink(missing_ok=True)
        self.entries.clear()

    def close(self):
        self.temp.cleanup()
        self.entries.clear()


def erase_stroke(im, point, radius, previous=None):
    """Erase a round, continuous stroke in master-image coordinates."""
    draw = ImageDraw.Draw(im)
    r = max(1, int(radius))

    def dab(p):
        x, y = p
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(0, 0, 0, 0))

    if previous is not None:
        draw.line([previous, point], fill=(0, 0, 0, 0), width=2 * r + 1)
        dab(previous)
    dab(point)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Library:
    def __init__(self, path=DATA):
        self.path = ensure_private_profile(path)
        self.images = self.path / "images"
        self.images.mkdir(exist_ok=True)
        self.masters = self.path / "masters"
        self.masters.mkdir(exist_ok=True)
        self.db = self.path / "library.json"
        default = {
            "items": {},
            "roles": {},
            "original": None,
            "active": None,
            "enabled": [],
        }
        try:
            self.data = json.loads(self.db.read_text()) if self.db.exists() else default
        except (ValueError, UnicodeError) as exc:
            raise ValueError(
                "The saved cursor library could not be read. Its files have not been reset."
            ) from exc
        if (
            not isinstance(self.data, dict)
            or not isinstance(self.data.get("items"), dict)
            or not isinstance(self.data.get("roles"), dict)
        ):
            raise ValueError(
                "The saved cursor library is invalid. Its files have not been reset."
            )
        # Validate IDs and essential fields before they are used as filenames.
        for key, meta in self.data["items"].items():
            if not re.fullmatch(r"[0-9a-f]{32}", key) or not isinstance(meta, dict):
                raise ValueError(
                    "The saved cursor library contains invalid entries; it has not been reset."
                )
            size = meta.get("size")
            hotspot = meta.get("hotspot")
            if (
                type(size) != int
                or not 1 <= size <= 256
                or not isinstance(meta.get("name"), str)
                or not isinstance(hotspot, list)
                or len(hotspot) != 2
                or not all(type(v) == int and 0 <= v < size for v in hotspot)
            ):
                raise ValueError(
                    "The saved cursor library contains invalid cursor metadata; it has not been reset."
                )
            meta.setdefault("favorite", False)
        if any(
            not isinstance(key, str) or key not in self.data["items"]
            for key in self.data["roles"].values()
        ):
            raise ValueError(
                "The saved cursor library contains invalid role assignments; it has not been reset."
            )

    def save(self):
        atomic_json(self.db, self.data)

    def unique_name(self, name, exclude=None):
        base = (name.strip() or "Untitled")[:100]
        taken = {
            m["name"].casefold() for k, m in self.data["items"].items() if k != exclude
        }
        candidate = base
        num = 2
        while candidate.casefold() in taken:
            suffix = f" ({num})"
            candidate = base[: 100 - len(suffix)] + suffix
            num += 1
        return candidate

    def add(self, name, im, hotspot, master=None, detail=True):
        key = uuid.uuid4().hex
        image_path = self.images / (key + ".png")
        master_path = self.masters / (key + ".png")
        meta = {
            "name": self.unique_name(name),
            "size": im.width,
            "hotspot": list(hotspot),
            "favorite": False,
            "revision": 1,
            "updated": utc_now(),
            "detail": bool(detail),
        }
        try:
            clean_rgba(im).save(image_path)
            if master is not None:
                clean_rgba(master).save(master_path)
            self.data["items"][key] = meta
            self.save()
        except Exception:
            self.data["items"].pop(key, None)
            image_path.unlink(missing_ok=True)
            master_path.unlink(missing_ok=True)
            raise
        return key

    def update(self, key, name, im, hotspot, master, detail=True):
        """Replace an existing cursor in place; keep its identifiers and roles."""
        meta = self.data["items"][key]
        # Stage new PNGs before changing the current files.
        final = (self.images / (key + ".png"), self.masters / (key + ".png"))
        staged = tuple(p.with_suffix(".pending.png") for p in final)
        backups = {p: p.read_bytes() if p.exists() else None for p in final}
        old_meta = meta.copy()
        try:
            clean_rgba(im).save(staged[0])
            clean_rgba(master).save(staged[1])
            for src, dst in zip(staged, final):
                src.replace(dst)
            meta.update(
                name=self.unique_name(name, exclude=key),
                size=im.width,
                hotspot=list(hotspot),
                revision=int(meta.get("revision", 1)) + 1,
                updated=utc_now(),
                detail=bool(detail),
            )
            self.save()
        except Exception:
            for dst, blob in backups.items():
                if blob is None:
                    dst.unlink(missing_ok=True)
                else:
                    dst.write_bytes(blob)
            self.data["items"][key] = old_meta
            raise
        finally:
            for tmp in staged:
                tmp.unlink(missing_ok=True)
        return key

    def image(self, key):
        return load_image(self.images / (key + ".png"))

    def master(self, key):
        path = self.masters / (key + ".png")
        return load_image(path) if path.exists() else self.image(key)

    def delete(self, key):
        # Commit the manifest before discarding the only image copies.
        old_items = self.data["items"].copy()
        old_roles = self.data["roles"]
        self.data["items"].pop(key)
        self.data["roles"] = {r: k for r, k in old_roles.items() if k != key}
        try:
            self.save()
        except Exception:
            self.data["items"] = old_items
            self.data["roles"] = old_roles
            raise
        for path in (self.images / (key + ".png"), self.masters / (key + ".png")):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass  # orphan is safer than a broken library record

    def assign(self, role, key):
        if role not in ROLES:
            raise ValueError("Unknown cursor role")
        if key is not None and key not in self.data["items"]:
            raise ValueError("Unknown cursor")
        if self.data["roles"].get(role) == key:
            return
        old = self.data["roles"].copy()
        if key is None:
            self.data["roles"].pop(role, None)
        else:
            self.data["roles"][role] = key
        try:
            self.save()
        except Exception:
            self.data["roles"] = old
            raise

    def export(self, path, keys=None):
        kind = "set" if keys is None else "cursor" if len(keys) == 1 else "set"
        keys = list(self.data["items"]) if keys is None else list(keys)
        manifest = {
            "format": "pointdrop-1",
            "kind": kind,
            "items": {k: self.data["items"][k] for k in keys},
            "roles": {r: k for r, k in self.data["roles"].items() if k in keys},
        }
        # Do not replace an existing backup unless the new export is complete
        # and fits our own import limits.
        path = Path(path)
        fd, name = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
        os.close(fd)
        temp = Path(name)
        try:
            pixels = 0
            with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("manifest.json", json.dumps(manifest))
                for k in keys:
                    im = self.image(k)
                    pixels += im.width * im.height
                    z.writestr("images/" + k + ".png", png_bytes(im))
                    master_path = self.masters / (k + ".png")
                    if master_path.exists():
                        master = self.master(k)
                        pixels += master.width * master.height
                        if max(master.size) > 1600:
                            raise ValueError("Master exceeds package image dimensions.")
                        z.writestr("masters/" + k + ".png", png_bytes(master))
                    if pixels > 64_000_000:
                        raise ValueError(
                            "Collection exceeds decoded image limit. Export smaller collections or individual cursors."
                        )
                package_entries(z, 1001, MAX_PACKAGE_BYTES)
                if z.getinfo("manifest.json").file_size > MAX_MANIFEST_BYTES:
                    raise ValueError("Package manifest exceeds size limit.")
            if temp.stat().st_size > MAX_PACKAGE_BYTES:
                raise ValueError("Package exceeds size limit.")
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)

    def import_pack(self, path):
        # Validate into a private temporary directory, retaining at most one
        # decoded master in memory at a time. Never extract archive paths.
        if Path(path).stat().st_size > MAX_PACKAGE_BYTES:
            raise ValueError("Package exceeds size limit.")
        with (
            tempfile.TemporaryDirectory(prefix="import-", dir=self.path) as temp,
            zipfile.ZipFile(path) as z,
        ):
            names = package_entries(z, 1001, MAX_PACKAGE_BYTES)
            manifest = package_manifest(z)
            items = manifest.get("items")
            roles = manifest.get("roles", {})
            if (
                manifest.get("format") != "pointdrop-1"
                or manifest.get("kind") not in (None, "cursor", "set")
                or not isinstance(items, dict)
                or not isinstance(roles, dict)
            ):
                raise ValueError("Invalid Point Drop cursor or set package.")
            if len(items) > 1000 or (
                manifest.get("kind") == "cursor" and len(items) != 1
            ):
                raise ValueError("Invalid cursor count.")
            if any(
                not isinstance(key, str) or key not in items for key in roles.values()
            ):
                raise ValueError("Invalid role assignment.")
            staged = []
            expected = {"manifest.json"}
            # Also cap decoded image data across the archive to limit disk and CPU use.
            pixels = 0
            for key, meta in items.items():
                if not re.fullmatch(r"[0-9a-f]{32}", key) or not isinstance(meta, dict):
                    raise ValueError("Invalid image ID or metadata.")
                h = meta.get("hotspot")
                name = meta.get("name")
                if (
                    not isinstance(name, str)
                    or not isinstance(h, list)
                    or len(h) != 2
                    or not all(type(v) == int for v in h)
                ):
                    raise ValueError("Invalid cursor metadata.")
                image_name = "images/" + key + ".png"
                master_name = "masters/" + key + ".png"
                im = package_png(z, image_name, 256)
                expected.add(image_name)
                if im.width != im.height or not all(0 <= v < im.width for v in h):
                    raise ValueError("Invalid cursor data.")
                pixels += im.width * im.height
                im.save(Path(temp) / (key + ".png"))
                if master_name in names:
                    master = package_png(z, master_name, 1600)
                    expected.add(master_name)
                    pixels += master.width * master.height
                    if pixels > 64_000_000:
                        raise ValueError("Package exceeds decoded image limit.")
                    master.save(Path(temp) / (key + ".master.png"))
                    del master
                if pixels > 64_000_000:
                    raise ValueError("Package exceeds decoded image limit.")
                staged.append((key, meta, im.width))
            if names != expected:
                raise ValueError("Unexpected package entries.")
            previous = copy.deepcopy(self.data)
            mapping = {}
            created = []
            try:
                for key, meta, size in staged:
                    new = uuid.uuid4().hex
                    mapping[key] = new
                    for src, dst in (
                        (Path(temp) / (key + ".png"), self.images / (new + ".png")),
                        (
                            Path(temp) / (key + ".master.png"),
                            self.masters / (new + ".png"),
                        ),
                    ):
                        if src.exists():
                            created.append(dst)
                            src.replace(dst)
                    revision = meta.get("revision", 1)
                    self.data["items"][new] = {
                        "name": self.unique_name(meta["name"]),
                        "size": size,
                        "hotspot": meta["hotspot"],
                        "favorite": bool(meta.get("favorite")),
                        "revision": max(1, min(1_000_000, revision))
                        if type(revision) == int
                        else 1,
                        "updated": utc_now(),
                        "detail": bool(meta.get("detail", True)),
                    }
                for role, key in roles.items():
                    if role in ROLES:
                        self.data["roles"].setdefault(role, mapping[key])
                self.save()
            except Exception:
                self.data = previous
                for target in created:
                    target.unlink(missing_ok=True)
                raise
            return len(mapping)
