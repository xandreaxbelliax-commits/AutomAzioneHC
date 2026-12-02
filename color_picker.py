"""Small raster helpers for the integrated hue and saturation/value picker."""
import colorsys

import numpy as np
from PIL import Image


def hsv_color_plane(hue, size):
    width, height = max(1, int(size[0])), max(1, int(size[1]))
    saturation = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :, None]
    value = np.linspace(1.0, 0.0, height, dtype=np.float32)[:, None, None]
    pure = np.asarray(colorsys.hsv_to_rgb(float(hue) % 1.0, 1.0, 1.0), dtype=np.float32)
    rgb = ((1.0 - saturation) + saturation * pure[None, None, :]) * value
    pixels = np.rint(np.clip(rgb, 0.0, 1.0) * 255).astype(np.uint8)
    return Image.fromarray(np.broadcast_to(pixels, (height, width, 3)).copy(), "RGB")


def hue_strip(size):
    width, height = max(1, int(size[0])), max(1, int(size[1]))
    hues = np.linspace(0.0, 1.0, height, dtype=np.float32)
    colors = np.asarray([colorsys.hsv_to_rgb(float(hue), 1.0, 1.0) for hue in hues], dtype=np.float32)
    pixels = np.rint(colors[:, None, :] * 255).astype(np.uint8)
    return Image.fromarray(np.broadcast_to(pixels, (height, width, 3)).copy(), "RGB")
