"""Full-resolution editing with a separate native-size preview."""

import tkinter as tk
from PIL import Image, ImageTk, ImageOps
from . import core
from .viewport import Viewport, image_point, brush_radius

CUTOUT_MODES = ("Cut out to keep", "Cut out to remove")


def checker(w, h):
    tile = Image.new("RGB", (24, 24), "#777f89")
    tile.paste("#939ba3", (0, 0, 12, 12))
    tile.paste("#939ba3", (12, 12, 24, 24))
    while tile.width < w:
        tile = ImageOps.expand(tile, (0, 0, tile.width, 0))
        tile.paste(tile.crop((0, 0, tile.width // 2, 24)), (tile.width // 2, 0))
    tile = tile.crop((0, 0, w, 24))
    while tile.height < h:
        tile = ImageOps.expand(tile, (0, 0, 0, tile.height))
        tile.paste(tile.crop((0, 0, w, tile.height // 2)), (0, tile.height // 2))
    return tile.crop((0, 0, w, h))


class Editor:
    def __init__(self, canvas, preview, cache, status):
        self.c = canvas
        self.preview = preview
        self.status = status
        self.image = None
        self.key = None
        self.history = core.EditHistory(cache)
        self.name = tk.StringVar()
        self.mode = tk.StringVar(value="Click point")
        self.size = tk.IntVar(value=48)
        self.detail = tk.BooleanVar(value=True)
        self.radius = tk.IntVar(value=26)
        self.info = tk.StringVar()
        self.spot = (0, 0)
        self.view = Viewport()
        self.points = []
        self.name.trace_add("write", self.change_detail)
        self.stroke = self.start = self.pan = None
        self.dirty = False
        self.pending = None
        self.background = None
        self.preview_dirty = True
        self.hover = None
        for seq, callback in [
            ("<Configure>", self.schedule),
            ("<Button-1>", self.press),
            ("<B1-Motion>", self.drag),
            ("<ButtonRelease-1>", self.release),
            ("<Motion>", self.motion),
            ("<Leave>", self.leave),
            ("<Button-3>", self.undo),
            ("<Control-MouseWheel>", self.zoom),
            ("<Button-2>", self.pan_start),
            ("<B2-Motion>", self.pan_drag),
        ]:
            canvas.bind(seq, callback)
        self.previous = self.size.get()
        self.size.trace_add("write", self.change_size)
        self.mode.trace_add("write", self.change_mode)
        self.detail.trace_add("write", self.change_detail)

    def change_detail(self, *args):
        if self.image:
            self.dirty = True
        self.preview_dirty = True
        self.schedule()

    def change_mode(self, *args):
        self.stroke = self.start = None
        self.c.delete("ring")
        self.hover = None
        if self.mode.get() not in CUTOUT_MODES:
            self.points.clear()
        if self.mode.get() in CUTOUT_MODES:
            self.status.set("Click outline points, then Apply. Right-click undoes a point.")
        self.schedule()

    def change_size(self, *args):
        self.spot = core.map_hotspot(self.spot, self.previous, self.size.get())
        self.previous = self.size.get()
        self.change_detail()

    def load(self, image, name, key=None, meta=None):
        image = core.clean_rgba(image)
        image.thumbnail((1600, 1600), core.LANCZOS)
        self.history.clear()
        self.points.clear()
        self.image = image
        self.preview_dirty = True
        self.key = key
        self.name.set(name)
        self.mode.set("Click point")
        if meta:
            self.size.set(meta["size"])
            self.detail.set(meta.get("detail", True))
            self.spot = tuple(meta["hotspot"])
        else:
            self.spot = core.suggest_hotspot(self.render())
        self.dirty = not key
        self.fit()

    def require(self):
        if not self.image:
            raise ValueError("Drop an image or choose Open first.")

    def render(self):
        self.require()
        return core.canvas_image(self.image, self.size.get(), self.detail.get())

    def fit(self):
        self.view.fit()
        self.hover = None
        self.schedule()

    def schedule(self, *args):
        if self.pending is None:
            self.pending = self.c.after_idle(self.draw)

    def geometry(self):
        return self.view.geometry(
            self.c.winfo_width(), self.c.winfo_height(), *self.image.size
        )

    def draw(self):
        self.pending = None
        c = self.c
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        if W < 20 or H < 20:
            return
        if not self.image:
            c.create_rectangle(
                12, 12, W - 12, H - 12, outline="#7290ac", width=2, dash=(6, 6)
            )
            c.create_text(
                W / 2,
                H / 2 - 18,
                text="Drop an image here",
                fill="white",
                font=("Segoe UI", 18, "bold"),
            )
            c.create_text(
                W / 2,
                H / 2 + 20,
                text="Open a file or paste with Ctrl + V",
                fill="#b9c9dd",
                font=("Segoe UI", 11),
            )
            return
        x, y, w, h, iw, ih = self.geometry()
        left, top, right, bottom = (
            max(0, round(x)),
            max(0, round(y)),
            min(W, round(x + w)),
            min(H, round(y + h)),
        )
        if right <= left or bottom <= top:
            return
        dims = (right - left, bottom - top)
        box = (
            max(0, (left - x) * iw / w),
            max(0, (top - y) * ih / h),
            min(iw, (right - x) * iw / w),
            min(ih, (bottom - y) * ih / h),
        )
        layer = self.image.resize(dims, Image.Resampling.BILINEAR, box=box)
        if self.background is None or self.background.size != dims:
            self.background = checker(*dims)
        bg = self.background.copy()
        bg.paste(layer, (0, 0), layer)
        self.photo = ImageTk.PhotoImage(bg)
        c.create_image(left, top, anchor="nw", image=self.photo)
        n = self.size.get()
        d = max(w, h)
        hx = x + (w - d) / 2 + (self.spot[0] + 0.5) * d / n
        hy = y + (h - d) / 2 + (self.spot[1] + 0.5) * d / n
        for col, width in [("#151a21", 4), ("#ffcc52", 2)]:
            c.create_line(hx - 10, hy, hx + 10, hy, fill=col, width=width)
            c.create_line(hx, hy - 10, hx, hy + 10, fill=col, width=width)
        self.draw_outline()
        if self.mode.get() == "Erase" and hasattr(self, "mouse"):
            self.ring(self.mouse)
        # Resizing and moving the outline do not change the exported cursor.
        if self.preview_dirty:
            thumb = self.render()
            thumb.thumbnail((100, 100))
            self.small = ImageTk.PhotoImage(thumb)
            self.preview.configure(image=self.small)
            self.preview_dirty = False
        self.info.set(
            f"{n} × {n} px   •   Click {self.spot[0]}, {self.spot[1]}   •   {self.view.zoom:.1f}×"
        )

    def outline_coords(self):
        x, y, w, h, iw, ih = self.geometry()
        return [(x + (a + 0.5) * w / iw, y + (b + 0.5) * h / ih)
                for a, b in self.points]

    def draw_outline(self):
        self.c.delete("outline")
        self.c.delete("outline-guide")
        if not self.image or not self.points or self.mode.get() not in CUTOUT_MODES:
            return
        coords = self.outline_coords()
        color = "#49ffde" if self.mode.get() == CUTOUT_MODES[0] else "#ff9e64"
        if len(coords) > 1:
            self.c.create_line(*coords, fill=color, width=2, tags="outline")
        for a, b in coords:
            self.c.create_oval(a-3, b-3, a+3, b+3, fill="white",
                               outline=color, tags="outline")
        self.draw_guide(coords)

    def draw_guide(self, coords=None):
        self.c.delete("outline-guide")
        if not self.image or not self.points or self.mode.get() not in CUTOUT_MODES:
            return
        coords = coords or self.outline_coords()
        color = "#49ffde" if self.mode.get() == CUTOUT_MODES[0] else "#ff9e64"
        path = [coords[-1]]
        if self.hover is not None:
            x, y, w, h, iw, ih = self.geometry()
            a, b = self.hover
            path.append((x+(a+0.5)*w/iw,y+(b+0.5)*h/ih))
        if len(coords) >= 2 or self.hover is not None:
            path.append(coords[0])
        if len(path) >= 2:
            self.c.create_line(*path, fill=color, width=2, dash=(4,4),
                               tags="outline-guide")

    def motion(self, e):
        if self.image and self.mode.get() in CUTOUT_MODES:
            self.hover = image_point(self.geometry(), e.x, e.y)
            self.draw_guide()
        else:
            self.ring(e)

    def leave(self, _):
        self.hover = None
        self.c.delete("ring")
        self.draw_guide()

    def clear_outline(self):
        self.points.clear()
        self.hover = None
        self.draw_outline()

    def ring(self, e):
        self.mouse = e
        self.c.delete("ring")
        if self.image and self.mode.get() == "Erase":
            g = self.geometry()
            r = (brush_radius(g, self.radius.get()) + 0.5) * g[2] / g[4]
            for color, width in [("black", 3), ("white", 1)]:
                self.c.create_oval(
                    e.x - r,
                    e.y - r,
                    e.x + r,
                    e.y + r,
                    outline=color,
                    width=width,
                    tags="ring",
                )

    def zoom(self, e):
        if self.image:
            self.hover = None
            self.view.zoom_at(
                1.25 if e.delta > 0 else 0.8,
                e.x,
                e.y,
                self.c.winfo_width(),
                self.c.winfo_height(),
                *self.image.size,
            )
            self.schedule()

    def pan_start(self, e):
        self.pan = e.x, e.y
        self.hover = None

    def pan_drag(self, e):
        if self.pan:
            self.view.pan_x += e.x - self.pan[0]
            self.view.pan_y += e.y - self.pan[1]
            self.pan_start(e)
            self.schedule()

    def remember(self):
        self.history.push(self.image, self.spot, self.size.get())
        self.dirty = True

    def press(self, e):
        if not self.image:
            return
        g = self.geometry()
        p = image_point(g, e.x, e.y)
        if p is None:
            return
        mode = self.mode.get()
        if mode in CUTOUT_MODES:
            if not self.points or self.points[-1] != p:
                self.points.append(p)
            self.hover = p
            self.draw_outline()
            return
        elif mode == "Crop":
            self.start = (e.x, e.y)
        elif mode == "Erase":
            self.remember()
            self.stroke = p
            self.drag(e)
        else:
            x, y, w, h = g[:4]
            d = max(w, h)
            n = self.size.get()
            self.remember()
            self.spot = tuple(
                min(n - 1, max(0, int(v * n / d)))
                for v in (e.x - x + (d - w) / 2, e.y - y + (d - h) / 2)
            )
        self.schedule()

    def drag(self, e):
        if self.stroke is not None:
            self.mouse = e
            g = self.geometry()
            p = image_point(g, e.x, e.y, True)
            core.erase_stroke(
                self.image, p, brush_radius(g, self.radius.get()), self.stroke
            )
            self.stroke = p
            self.preview_dirty = True
            self.schedule()
        elif self.start:
            self.c.delete("crop")
            self.c.create_rectangle(
                *self.start, e.x, e.y, outline="#46ffe0", width=2, tags="crop"
            )

    def release(self, e):
        self.stroke = None
        if self.start:
            g = self.geometry()
            a, b = image_point(g, *self.start, True)
            x, y = image_point(g, e.x, e.y, True)
            self.start = None
            self.c.delete("crop")
            if a != x and b != y:
                self.replace(
                    self.image.crop(
                        (min(a, x), min(b, y), max(a, x) + 1, max(b, y) + 1)
                    )
                )

    def replace(self, result):
        self.remember()
        self.image = result
        self.preview_dirty = True
        self.points.clear()
        self.hover = None
        self.spot = core.suggest_hotspot(self.render())
        self.fit()

    def finish(self):
        self.require()
        if self.mode.get() not in CUTOUT_MODES:
            raise ValueError("Choose Cut out to keep or Cut out to remove.")
        keep = self.mode.get() == CUTOUT_MODES[0]
        result = core.polygon_cutout(self.image, self.points, keep=keep)
        if keep:
            self.replace(result)
        else:
            self.remember()
            self.image = result
            self.preview_dirty = True
            self.clear_outline()
            self.schedule()
        self.status.set("Cutout applied. Right-click or Undo to restore.")

    def undo(self, *_):
        self.stroke = self.start = None
        if self.points:
            self.points.pop()
            self.draw_outline()
            return
        elif len(self.history):
            image, spot, size = self.history.pop()
            self.image = image
            self.preview_dirty = True
            self.size.set(size)
            self.spot = spot
            self.dirty = True
        else:
            self.status.set("No earlier edits.")
        self.schedule()

    def auto(self):
        self.require()
        self.remember()
        self.spot = core.suggest_hotspot(self.render())
        self.schedule()

    def rotate(self):
        self.require()
        self.replace(self.image.transpose(Image.Transpose.ROTATE_270))

    def trim(self):
        self.require()
        self.replace(core.trim_transparency(self.image))
