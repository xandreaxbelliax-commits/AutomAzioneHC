"""Non-destructive, coarse displacement-field Liquify tools."""
import math

import numpy as np
from PIL import Image


class LiquifyField:
    """A sparse, replayable displacement field with tiled OpenCV rendering.

    Stroke history stores only sampled user paths and brush settings. The field
    is rebuilt on undo, avoiding a full-sized displacement snapshot per stroke.
    """

    def __init__(self, size, max_grid_nodes=4_200_000):
        self.width, self.height = map(int, size)
        if self.width < 1 or self.height < 1:
            raise ValueError('Le dimensioni del livello devono essere positive.')
        max_grid_nodes = max(4, int(max_grid_nodes))
        step = 2
        while (math.ceil((self.width - 1) / step) + 1) * (math.ceil((self.height - 1) / step) + 1) > max_grid_nodes:
            step += 1
        self.step = step
        self.grid_width = math.ceil((self.width - 1) / step) + 1
        self.grid_height = math.ceil((self.height - 1) / step) + 1
        self.field = np.zeros((self.grid_height, self.grid_width, 2), dtype=np.float32)
        self._identity = True
        self.strokes = []
        self.redo_strokes = []

    @classmethod
    def from_strokes(cls, size, strokes, max_grid_nodes=4_200_000):
        """Rebuild a field at the requested quality from replayable stroke tuples."""
        model = cls(size, max_grid_nodes=max_grid_nodes)
        for stroke in strokes:
            points, radius, strength = stroke[:3]
            mode = stroke[3] if len(stroke) > 3 else 'push'
            rate = stroke[4] if len(stroke) > 4 else 80
            model.add_stroke(points, radius, strength, mode=mode, rate=rate)
        return model

    @property
    def is_identity(self):
        return self._identity

    def add_stroke(self, points, radius, strength=0.65, mode='push', rate=80):
        points = tuple((float(x), float(y)) for x, y in points)
        radius = max(1.0, float(radius))
        strength = max(0.0, min(2.0, float(strength)))
        rate = max(1.0, min(100.0, float(rate)))
        mode = str(mode).strip().lower()
        if mode in ('spingi', 'forwardwarp'):
            mode = 'push'
        elif mode in ('ricostruisci', 'reconstruct'):
            mode = 'reconstruct'
        elif mode in ('leviga', 'smooth'):
            mode = 'smooth'
        elif mode in ('ruota oraria', 'twirl_cw', 'twirlcw'):
            mode = 'twirl_cw'
        elif mode in ('ruota antioraria', 'twirl_ccw', 'twirlccw'):
            mode = 'twirl_ccw'
        elif mode in ('sgonfia', 'pucker'):
            mode = 'pucker'
        elif mode in ('gonfia', 'bloat'):
            mode = 'bloat'
        if mode not in ('push', 'reconstruct', 'smooth', 'twirl_cw', 'twirl_ccw', 'pucker', 'bloat'):
            raise ValueError('Modalità Liquify non supportata.')
        if not points or (mode == 'push' and len(points) < 2) or strength == 0:
            return False
        stroke = (points, radius, strength, mode, rate)
        self.strokes.append(stroke)
        self.redo_strokes.clear()
        self._apply_stroke(stroke)
        return True

    def undo(self):
        if not self.strokes:
            return False
        self.redo_strokes.append(self.strokes.pop())
        self._rebuild()
        return True

    def redo(self):
        if not self.redo_strokes:
            return False
        stroke = self.redo_strokes.pop()
        self.strokes.append(stroke)
        self._apply_stroke(stroke)
        return True

    def reset(self):
        self.strokes.clear()
        self.redo_strokes.clear()
        self.field.fill(0)
        self._identity = True

    def _rebuild(self):
        self.field.fill(0)
        self._identity = True
        for stroke in self.strokes:
            self._apply_stroke(stroke)

    def _apply_stroke(self, stroke):
        points, radius, strength = stroke[:3]
        mode = stroke[3] if len(stroke) > 3 else 'push'
        rate = stroke[4] if len(stroke) > 4 else 80
        if mode == 'push' and any(math.dist(start, end) >= 1e-6 for start, end in zip(points, points[1:])):
            self._identity = False
        elif mode in ('twirl_cw', 'twirl_ccw', 'pucker', 'bloat'):
            self._identity = False
        spacing = max(1.0, radius * 0.2)
        if mode != 'push' and len(points) == 1:
            self._apply_dab(points[0][0], points[0][1], 0.0, 0.0, radius, strength, mode, rate)
            return
        for start, end in zip(points, points[1:]):
            dx, dy = end[0] - start[0], end[1] - start[1]
            length = math.hypot(dx, dy)
            if length < 1e-6:
                if mode != 'push':
                    self._apply_dab(end[0], end[1], 0.0, 0.0, radius, strength, mode, rate)
                continue
            steps = max(1, math.ceil(length / spacing))
            step_dx, step_dy = dx / steps, dy / steps
            for index in range(1, steps + 1):
                center_x = start[0] + dx * index / steps
                center_y = start[1] + dy * index / steps
                self._apply_dab(center_x, center_y, step_dx, step_dy, radius, strength, mode, rate)

    def _apply_dab(self, center_x, center_y, dx, dy, radius, strength, mode='push', rate=80):
        step = self.step
        gx0 = max(0, int(math.floor((center_x - radius) / step)))
        gy0 = max(0, int(math.floor((center_y - radius) / step)))
        gx1 = min(self.grid_width, int(math.ceil((center_x + radius) / step)) + 1)
        gy1 = min(self.grid_height, int(math.ceil((center_y + radius) / step)) + 1)
        if gx1 <= gx0 or gy1 <= gy0:
            return
        xs = np.arange(gx0, gx1, dtype=np.float32) * step
        ys = np.arange(gy0, gy1, dtype=np.float32) * step
        yy, xx = np.meshgrid(ys, xs, indexing='ij')
        distance = np.hypot(xx - center_x, yy - center_y)
        weight = np.square(np.clip(1.0 - distance / radius, 0.0, 1.0)) * strength
        target = self.field[gy0:gy1, gx0:gx1]
        if mode == 'reconstruct':
            amount = np.clip(weight * (0.1 + 0.4 * rate / 100.0), 0.0, 1.0)[:, :, None]
            np.multiply(target, 1.0 - amount, out=target)
            return
        if mode == 'smooth':
            sy0, sy1 = max(0, gy0 - 1), min(self.grid_height, gy1 + 1)
            sx0, sx1 = max(0, gx0 - 1), min(self.grid_width, gx1 + 1)
            snapshot = self.field[sy0:sy1, sx0:sx1].copy()
            import cv2
            nine_cell_mean = cv2.boxFilter(snapshot, -1, (3, 3), normalize=True,
                                           borderType=cv2.BORDER_REPLICATE)
            neighbor_mean = (nine_cell_mean * 9.0 - snapshot) * 0.125
            y0, x0 = gy0 - sy0, gx0 - sx0
            average = neighbor_mean[y0:y0 + gy1 - gy0, x0:x0 + gx1 - gx0]
            amount = np.clip(weight * (0.1 + 0.4 * rate / 100.0), 0.0, 1.0)[:, :, None]
            target += (average - target) * amount
            return
        if mode in ('twirl_cw', 'twirl_ccw', 'pucker', 'bloat'):
            self._apply_geometric_dab(center_x, center_y, radius, weight, target,
                                      gx0, gy0, gx1, gy1, mode, rate)
            return
        target[:, :, 0] -= dx * weight
        target[:, :, 1] -= dy * weight

    def _apply_geometric_dab(self, center_x, center_y, radius, weight, target,
                             gx0, gy0, gx1, gy1, mode, rate):
        """Compose a local warp with the existing inverse map, from an immutable local snapshot."""
        pad = max(2, math.ceil(radius * 0.2 / self.step) + 2)
        sx0, sy0 = max(0, gx0 - pad), max(0, gy0 - pad)
        sx1, sy1 = min(self.grid_width, gx1 + pad), min(self.grid_height, gy1 + pad)
        snapshot = self.field[sy0:sy1, sx0:sx1].copy()
        xs = np.arange(gx0, gx1, dtype=np.float32) * self.step
        ys = np.arange(gy0, gy1, dtype=np.float32) * self.step
        yy, xx = np.meshgrid(ys, xs, indexing='ij')
        rx, ry = xx - center_x, yy - center_y
        if mode in ('twirl_cw', 'twirl_ccw'):
            angle = weight * (0.12 * rate / 100.0) * (1.0 if mode == 'twirl_cw' else -1.0)
            sin_angle, cos_angle = np.sin(-angle), np.cos(angle)
            qx = center_x + rx * cos_angle - ry * sin_angle
            qy = center_y + rx * sin_angle + ry * cos_angle
        else:
            factor = 1.0 + weight * (0.06 * rate / 100.0) if mode == 'pucker' else 1.0 - weight * (0.06 * rate / 100.0)
            qx, qy = center_x + rx * factor, center_y + ry * factor
        old = self._sample_field_patch(snapshot, qx / self.step - sx0, qy / self.step - sy0,
                                       sx0, sy0)
        target[:, :, 0] = qx - xx + old[:, :, 0]
        target[:, :, 1] = qy - yy + old[:, :, 1]

    def _sample_field_patch(self, patch, gx, gy, origin_x, origin_y):
        """Bilinearly sample a copied grid patch; coordinates outside the field map to zero."""
        import cv2

        global_x, global_y = gx + origin_x, gy + origin_y
        valid = ((global_x > -1.0) & (global_y > -1.0)
                 & (global_x < self.grid_width) & (global_y < self.grid_height))
        map_x = np.ascontiguousarray(gx, dtype=np.float32)
        map_y = np.ascontiguousarray(gy, dtype=np.float32)
        sampled = cv2.remap(patch, map_x, map_y, cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_REPLICATE)
        np.copyto(sampled, 0.0, where=np.logical_not(valid)[:, :, None])
        return sampled

    def render(self, image, interpolation='final', tile_rows=96):
        """Warp RGBA pixels; use ``preview`` interpolation while dragging."""
        import cv2

        rgba_image = image.convert('RGBA')
        image_width, image_height = rgba_image.size
        if self.is_identity:
            return rgba_image.copy()

        # The proxy dimensions can differ from the field's document dimensions.
        scale_x = image_width / self.width
        scale_y = image_height / self.height
        source = np.asarray(rgba_image, dtype=np.uint8).copy()
        alpha = source[:, :, 3].astype(np.uint16)
        source[:, :, :3] = ((source[:, :, :3].astype(np.uint16) * alpha[:, :, None] + 127) // 255).astype(np.uint8)
        result = np.empty_like(source)
        interpolation_flag = cv2.INTER_LINEAR if interpolation == 'preview' else cv2.INTER_CUBIC
        tile_rows = max(16, int(tile_rows))
        for top in range(0, image_height, tile_rows):
            bottom = min(image_height, top + tile_rows)
            yy, xx = np.mgrid[top:bottom, 0:image_width]
            grid_x = (xx.astype(np.float32) / scale_x) / self.step
            grid_y = (yy.astype(np.float32) / scale_y) / self.step
            displacement = cv2.remap(self.field, grid_x, grid_y, cv2.INTER_LINEAR,
                                     borderMode=cv2.BORDER_REPLICATE)
            map_x = xx.astype(np.float32) + displacement[:, :, 0] * scale_x
            map_y = yy.astype(np.float32) + displacement[:, :, 1] * scale_y
            warped = cv2.remap(source, map_x, map_y, interpolation_flag,
                               borderMode=cv2.BORDER_REPLICATE)
            out_alpha = warped[:, :, 3].astype(np.uint16)
            premultiplied = warped[:, :, :3].astype(np.uint16)
            safe_alpha = np.maximum(out_alpha, 1)[:, :, None]
            warped[:, :, :3] = np.where(
                out_alpha[:, :, None] > 0,
                np.minimum(255, (premultiplied * 255 + safe_alpha // 2) // safe_alpha),
                0,
            ).astype(np.uint8)
            warped[out_alpha == 0, :3] = 0
            result[top:bottom] = warped
        return Image.fromarray(result, 'RGBA')

    def render_preview(self, image, max_side=768):
        image = image.convert('RGBA')
        ratio = min(1.0, max(1, int(max_side)) / max(image.size))
        size = (max(1, round(image.width * ratio)), max(1, round(image.height * ratio)))
        if size != image.size:
            image = image.resize(size, Image.Resampling.BILINEAR)
        return self.render(image, interpolation='preview')


def blend_liquify_selection(original, warped, selection=None):
    """Apply a warped result only where the grayscale selection has coverage."""
    original = original.convert('RGBA')
    warped = warped.convert('RGBA')
    if selection is None:
        return warped
    if selection.size != original.size:
        raise ValueError('La selezione deve avere le stesse dimensioni del livello.')
    return Image.composite(warped, original, selection.convert('L'))
