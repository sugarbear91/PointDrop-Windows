"""Small, GUI-independent coordinate model for the precision editor."""

from dataclasses import dataclass


@dataclass
class Viewport:
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0

    def fit(self):
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0.0

    def geometry(self, width, height, iw, ih):
        scale = min(max(1, width - 24) / iw, max(1, height - 24) / ih) * self.zoom
        ww, hh = max(1, iw * scale), max(1, ih * scale)
        # Keep part of the picture reachable even at extreme zoom.
        limit_x = max(0, (ww - width) / 2 + width * 0.35) if self.zoom > 1 else 0
        limit_y = max(0, (hh - height) / 2 + height * 0.35) if self.zoom > 1 else 0
        self.pan_x = max(-limit_x, min(limit_x, self.pan_x))
        self.pan_y = max(-limit_y, min(limit_y, self.pan_y))
        return (
            (width - ww) / 2 + self.pan_x,
            (height - hh) / 2 + self.pan_y,
            ww,
            hh,
            iw,
            ih,
        )

    def zoom_at(self, factor, x, y, width, height, iw, ih):
        old = self.geometry(width, height, iw, ih)
        u = (x - old[0]) / old[2]
        v = (y - old[1]) / old[3]
        self.zoom = max(1.0, min(12.0, self.zoom * factor))
        if self.zoom == 1.0:
            self.fit()
            return self.geometry(width, height, iw, ih)
        scale = min(max(1, width - 24) / iw, max(1, height - 24) / ih) * self.zoom
        ww, hh = iw * scale, ih * scale
        self.pan_x = x - u * ww - (width - ww) / 2
        self.pan_y = y - v * hh - (height - hh) / 2
        return self.geometry(width, height, iw, ih)


def image_point(geometry, x, y, clamp=False):
    if geometry is None:
        return None
    gx, gy, w, h, iw, ih = geometry
    if not clamp and not (gx <= x < gx + w and gy <= y < gy + h):
        return None
    return (
        max(0, min(iw - 1, int((x - gx) * iw / w))),
        max(0, min(ih - 1, int((y - gy) * ih / h))),
    )


def brush_radius(geometry, display_diameter):
    if geometry is None:
        return 1
    _, _, w, _, iw, _ = geometry
    return max(1, round(display_diameter / 2 * iw / max(1, w)))
