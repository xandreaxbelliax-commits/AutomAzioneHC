"""Non-destructive, project-persisted layer styles rendered with Pillow/NumPy."""
from __future__ import annotations

import math
import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageFilter


EFFECT_DEFAULTS = {
    'drop_shadow': {'color': '#000000', 'opacity': 65, 'size': 8, 'distance': 5,
                    'angle': 45, 'spread': 0},
    'inner_shadow': {'color': '#000000', 'opacity': 55, 'size': 6, 'distance': 3,
                     'angle': 45, 'spread': 0},
    'outer_glow': {'color': '#ffffff', 'opacity': 75, 'size': 8, 'spread': 0},
    'inner_glow': {'color': '#ffffff', 'opacity': 60, 'size': 6, 'spread': 0},
    'bevel': {'opacity': 65, 'size': 3, 'angle': 45, 'depth': 60,
              'highlight_color': '#ffffff', 'shadow_color': '#000000'},
    'satin': {'color': '#000000', 'opacity': 35, 'size': 12, 'distance': 4, 'angle': 45},
    'color_overlay': {'color': '#ff0000', 'opacity': 100},
    'gradient_overlay': {'color': '#ff0000', 'end_color': '#0000ff', 'opacity': 100, 'angle': 0},
    'pattern_overlay': {'color': '#202020', 'end_color': '#e0e0e0', 'opacity': 45,
                        'scale': 30, 'angle': 45, 'pattern': 'stripes'},
    'stroke': {'color': '#ffffff', 'opacity': 100, 'size': 3, 'position': 'outside'},
}
EFFECT_KEYS = tuple(EFFECT_DEFAULTS)
PATTERN_KEYS = ('stripes', 'dots', 'checker')
STROKE_POSITIONS = ('inside', 'center', 'outside')
_HEX_COLOR = re.compile(r'^#[0-9a-fA-F]{6}$')


def _bounded_int(value, low, high, default):
    try:
        value = int(round(float(value)))
    except (TypeError, ValueError, OverflowError):
        value = default
    return max(low, min(high, value))


def _color(value, default):
    value = str(value or '')
    return value.upper() if _HEX_COLOR.fullmatch(value) else default


def normalize_layer_effects(effects):
    """Keep only known, enabled effects and clamp parameters to safe ranges."""
    if not isinstance(effects, dict):
        return {}
    result = {}
    color_keys = ('color', 'end_color', 'highlight_color', 'shadow_color')
    for key in EFFECT_KEYS:
        raw = effects.get(key)
        if not isinstance(raw, dict) or not bool(raw.get('enabled', True)):
            continue
        config = dict(EFFECT_DEFAULTS[key])
        config.update(raw)
        for field in color_keys:
            if field in config:
                config[field] = _color(config[field], EFFECT_DEFAULTS[key].get(field, '#000000'))
        for field in ('opacity', 'depth', 'spread'):
            if field in config:
                config[field] = _bounded_int(config[field], 0, 100, EFFECT_DEFAULTS[key].get(field, 0))
        for field in ('size', 'scale'):
            if field in config:
                config[field] = _bounded_int(config[field], 1 if field == 'scale' else 0,
                                             100, EFFECT_DEFAULTS[key].get(field, 1))
        for field in ('distance',):
            if field in config:
                config[field] = _bounded_int(config[field], -100, 100,
                                             EFFECT_DEFAULTS[key].get(field, 0))
        if 'angle' in config:
            config['angle'] = _bounded_int(config['angle'], -3600, 3600,
                                           EFFECT_DEFAULTS[key].get('angle', 0)) % 360
        if key == 'stroke':
            position = str(config.get('position', 'outside')).lower()
            config['position'] = position if position in STROKE_POSITIONS else 'outside'
        if key == 'pattern':
            pattern = str(config.get('pattern', 'stripes')).lower()
            config['pattern'] = pattern if pattern in PATTERN_KEYS else 'stripes'
        config['enabled'] = True
        result[key] = config
    return result


def layer_style_extent(effects):
    """Return the pixel margin needed to render every enabled outside effect."""
    effects = normalize_layer_effects(effects)
    extent = 0
    for key, config in effects.items():
        size = int(config.get('size', 0))
        spread = math.ceil(size * int(config.get('spread', 0)) / 100)
        if key in ('drop_shadow', 'outer_glow'):
            extent = max(extent, math.ceil(size * 3 + spread + abs(int(config.get('distance', 0))) + 1))
        elif key == 'stroke':
            extent = max(extent, size if config.get('position') != 'inside' else 0)
    return min(512, max(0, extent))


def _mask_array(mask):
    return np.asarray(mask, dtype=np.float32) / 255.0


def _mask_image(values):
    return Image.fromarray(np.clip(np.rint(values * 255), 0, 255).astype(np.uint8), mode='L')


def _filter(mask, radius, expand=False):
    radius = max(0, min(127, int(radius)))
    if radius <= 0:
        return mask.copy()
    kernel = radius * 2 + 1
    if radius >= 4:
        try:
            import cv2
        except ImportError:
            pass
        else:
            values = np.asarray(mask, dtype=np.uint8)
            operation = cv2.dilate if expand else cv2.erode
            border = 0 if expand else 255
            filtered = operation(values, _morphology_kernel(radius),
                                 borderType=cv2.BORDER_CONSTANT, borderValue=border)
            return Image.fromarray(filtered, mode='L')
    return mask.filter(ImageFilter.MaxFilter(kernel) if expand else ImageFilter.MinFilter(kernel))


@lru_cache(maxsize=32)
def _morphology_kernel(radius):
    import cv2
    size = int(radius) * 2 + 1
    return cv2.getStructuringElement(cv2.MORPH_RECT, (size, size))


def _blur(mask, radius):
    radius = max(0.0, min(128.0, float(radius)))
    return mask.filter(ImageFilter.GaussianBlur(radius)) if radius > .01 else mask.copy()


def _offset(mask, dx, dy):
    dx, dy = int(round(dx)), int(round(dy))
    if not dx and not dy:
        return mask.copy()
    return mask.transform(mask.size, Image.Transform.AFFINE,
                          (1, 0, -dx, 0, 1, -dy), Image.Resampling.BICUBIC)


def _rgba_mask(size, color, mask):
    result = Image.new('RGBA', size, color)
    result.putalpha(mask)
    return result


def _tint(image, mask, color, opacity):
    """Blend a solid color inside a mask while retaining the image alpha."""
    amount = _mask_array(mask) * max(0, min(100, int(opacity))) / 100.0
    if not np.any(amount):
        return
    pixels = np.asarray(image, dtype=np.uint8).copy()
    rgb = np.asarray(tuple(bytes.fromhex(color[1:])), dtype=np.float32)
    pixels[:, :, :3] = np.rint(pixels[:, :, :3] * (1.0 - amount[:, :, None]) +
                                 rgb[None, None, :] * amount[:, :, None]).astype(np.uint8)
    image.paste(Image.fromarray(pixels, 'RGBA'))


def _gradient_colors(width, height, start, end, angle, scale=1):
    radians = math.radians(int(angle))
    xx, yy = np.meshgrid(np.arange(width, dtype=np.float32), np.arange(height, dtype=np.float32))
    projection = xx * math.cos(radians) + yy * math.sin(radians)
    low, high = float(projection.min()), float(projection.max())
    amount = (projection - low) / max(1.0, high - low)
    start_rgb = np.asarray(tuple(bytes.fromhex(start[1:])), dtype=np.float32)
    end_rgb = np.asarray(tuple(bytes.fromhex(end[1:])), dtype=np.float32)
    rgb = np.rint(start_rgb[None, None, :] * (1 - amount[:, :, None]) +
                  end_rgb[None, None, :] * amount[:, :, None]).astype(np.uint8)
    return rgb


def _tint_rgb(image, mask, rgb, opacity):
    amount = _mask_array(mask) * max(0, min(100, int(opacity))) / 100.0
    if not np.any(amount):
        return
    pixels = np.asarray(image, dtype=np.uint8).copy()
    pixels[:, :, :3] = np.rint(pixels[:, :, :3] * (1.0 - amount[:, :, None]) +
                                 rgb * amount[:, :, None]).astype(np.uint8)
    image.paste(Image.fromarray(pixels, 'RGBA'))


def _direction(angle, distance):
    radians = math.radians(int(angle))
    return math.cos(radians) * distance, math.sin(radians) * distance


def _effect_mask(base_alpha, size, config, *, outside=False):
    spread = math.ceil(int(size) * int(config.get('spread', 0)) / 100)
    expanded = _filter(base_alpha, spread, expand=True)
    blurred = _blur(expanded, size)
    if outside:
        return _mask_image(np.maximum(_mask_array(blurred) - _mask_array(base_alpha), 0))
    return blurred


def _pattern_rgb(width, height, config):
    scale = max(2, int(config.get('scale', 30)))
    angle = math.radians(int(config.get('angle', 0)))
    xx, yy = np.meshgrid(np.arange(width, dtype=np.float32), np.arange(height, dtype=np.float32))
    u = (xx * math.cos(angle) + yy * math.sin(angle)) / scale
    v = (-xx * math.sin(angle) + yy * math.cos(angle)) / scale
    pattern = config.get('pattern', 'stripes')
    if pattern == 'dots':
        dx = np.abs((u - np.floor(u)) - .5)
        dy = np.abs((v - np.floor(v)) - .5)
        amount = ((dx * dx + dy * dy) < .055).astype(np.float32)
    elif pattern == 'checker':
        amount = ((np.floor(u) + np.floor(v)) % 2).astype(np.float32)
    else:
        amount = (.5 + .5 * np.sin(u * math.tau)).astype(np.float32)
    start = np.asarray(tuple(bytes.fromhex(config['color'][1:])), dtype=np.float32)
    end = np.asarray(tuple(bytes.fromhex(config.get('end_color', '#ffffff')[1:])), dtype=np.float32)
    return np.rint(start[None, None, :] * (1 - amount[:, :, None]) +
                   end[None, None, :] * amount[:, :, None]).astype(np.uint8)


def render_layer_styles(pixels, effects):
    """Render common Photoshop-like layer effects without changing source pixels.

    Returns the styled image and its uniform origin margin in document pixels.
    """
    active = normalize_layer_effects(effects)
    if not active:
        return pixels, 0
    pixels = pixels.convert('RGBA')
    padding = layer_style_extent(active)
    width, height = pixels.size
    size = (width + padding * 2, height + padding * 2)
    alpha = Image.new('L', size, 0)
    alpha.paste(pixels.getchannel('A'), (padding, padding))
    output = Image.new('RGBA', size, (0, 0, 0, 0))

    for key in ('drop_shadow', 'outer_glow'):
        config = active.get(key)
        if not config:
            continue
        mask = _effect_mask(alpha, config['size'], config, outside=(key == 'outer_glow'))
        if key == 'drop_shadow':
            dx, dy = _direction(config['angle'], config['distance'])
            mask = _offset(mask, dx, dy)
        mask = mask.point(lambda value: round(value * config['opacity'] / 100))
        output.alpha_composite(_rgba_mask(size, config['color'], mask))

    source = Image.new('RGBA', size, (0, 0, 0, 0))
    source.alpha_composite(pixels, (padding, padding))
    output.alpha_composite(source)

    for key in ('inner_shadow', 'inner_glow'):
        config = active.get(key)
        if not config:
            continue
        if key == 'inner_shadow':
            blurred = _blur(_filter(alpha, math.ceil(config['size'] * config['spread'] / 100), True),
                            config['size'])
            dx, dy = _direction(config['angle'], config['distance'])
            shade = _mask_array(alpha) * (1.0 - _mask_array(_offset(blurred, dx, dy)))
        else:
            eroded = _filter(alpha, max(1, config['size']), expand=False)
            edge = np.maximum(_mask_array(alpha) - _mask_array(eroded), 0)
            shade = edge * _mask_array(alpha)
            shade = _mask_array(_blur(_mask_image(shade), config['size'] / 3)) * _mask_array(alpha)
        _tint(output, _mask_image(shade), config['color'], config['opacity'])

    satin = active.get('satin')
    if satin:
        yy, xx = np.mgrid[0:height, 0:width]
        angle = math.radians(satin['angle'])
        dx, dy = _direction(angle, satin['distance'])
        wave = .5 + .5 * np.sin(((xx + dx) * math.cos(angle) + (yy + dy) * math.sin(angle)) *
                                math.tau / max(2, satin['size']))
        mask = np.zeros((size[1], size[0]), dtype=np.float32)
        mask[padding:padding + height, padding:padding + width] = wave * _mask_array(pixels.getchannel('A'))
        _tint(output, _mask_image(mask), satin['color'], satin['opacity'])

    bevel = active.get('bevel')
    if bevel:
        bevel_size = int(bevel['size'])
        alpha_values = _mask_array(alpha)
        ramp = np.zeros_like(alpha_values)
        cv2 = None
        try:
            import cv2
        except ImportError:
            values = _mask_array(_blur(alpha, bevel_size / 2))
            gy, gx = np.gradient(values)
        else:
            foreground = (alpha_values >= 0.5).astype(np.uint8)
            padded = cv2.copyMakeBorder(foreground, 1, 1, 1, 1,
                                        cv2.BORDER_CONSTANT, value=0)
            distance = cv2.distanceTransform(padded, cv2.DIST_L2,
                                             cv2.DIST_MASK_PRECISE)[1:-1, 1:-1]
            ramp = np.clip(distance / max(1, bevel_size), 0, 1)
            values = 1.0 - (1.0 - ramp) ** 2
            values *= foreground
            smooth = cv2.copyMakeBorder(values, 4, 4, 4, 4,
                                        cv2.BORDER_CONSTANT, value=0)
            smooth = cv2.GaussianBlur(smooth, (0, 0), sigmaX=2.5)
            gx = cv2.Sobel(smooth, cv2.CV_32F, 1, 0, ksize=3, scale=1 / 8)
            gy = cv2.Sobel(smooth, cv2.CV_32F, 0, 1, ksize=3, scale=1 / 8)
            gy, gx = gy[4:-4, 4:-4], gx[4:-4, 4:-4]
        angle = math.radians(bevel['angle'])
        gradient_size = np.hypot(gx, gy)
        directional = -(gx * math.cos(angle) + gy * math.sin(angle))
        directional /= np.maximum(gradient_size, 1e-6)
        edge_scale = max(2.0, bevel_size * 2.0)
        edge = np.clip(gradient_size * edge_scale, 0, 1) * alpha_values
        if bevel_size:
            edge *= 1.0 - ramp
        strength = bevel['depth'] / 100.0
        highlight = np.clip(directional * strength, 0, 1) * edge
        shadow = np.clip(-directional * strength, 0, 1) * edge
        if cv2 is not None:
            highlight = cv2.GaussianBlur(highlight, (0, 0), sigmaX=1.8) * alpha_values
            shadow = cv2.GaussianBlur(shadow, (0, 0), sigmaX=1.8) * alpha_values
        _tint(output, _mask_image(highlight), bevel['highlight_color'], bevel['opacity'])
        _tint(output, _mask_image(shadow), bevel['shadow_color'], bevel['opacity'])

    color_overlay = active.get('color_overlay')
    if color_overlay:
        _tint(output, alpha, color_overlay['color'], color_overlay['opacity'])

    gradient = active.get('gradient_overlay')
    if gradient:
        _tint_rgb(output, alpha, _gradient_colors(*size, gradient['color'], gradient['end_color'],
                                                  gradient['angle']), gradient['opacity'])

    pattern = active.get('pattern_overlay')
    if pattern:
        _tint_rgb(output, alpha, _pattern_rgb(*size, pattern), pattern['opacity'])

    stroke = active.get('stroke')
    if stroke and stroke['size']:
        alpha_values = _mask_array(alpha)
        expanded = _filter(alpha, stroke['size'], expand=True)
        eroded = _filter(alpha, stroke['size'], expand=False)
        expanded_values = _mask_array(expanded)
        eroded_values = _mask_array(eroded)
        if stroke['position'] == 'inside':
            stroke_mask = _mask_image(np.maximum(alpha_values - eroded_values, 0))
            _tint(output, stroke_mask, stroke['color'], stroke['opacity'])
        elif stroke['position'] == 'center':
            stroke_mask = _mask_image(np.maximum(expanded_values - eroded_values, 0))
            outside = _mask_image(np.maximum(expanded_values - alpha_values, 0))
            output.alpha_composite(_rgba_mask(size, stroke['color'], outside.point(
                lambda value: round(value * stroke['opacity'] / 100))))
            _tint(output, stroke_mask, stroke['color'], stroke['opacity'])
        else:
            stroke_mask = _mask_image(np.maximum(expanded_values - alpha_values, 0))
            output.alpha_composite(_rgba_mask(size, stroke['color'], stroke_mask.point(
                lambda value: round(value * stroke['opacity'] / 100))))

    return output, padding
