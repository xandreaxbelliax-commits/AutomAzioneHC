"""Flattened image exports used by AutomAzioneHC's Export command.

The editable project remains .aahc. These interchange formats intentionally
export the visible composite, not the document's editable layer stack.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image


EXPORT_FORMATS = {
    'PNG trasparente': ('.png', 'PNG'),
    'PNG su bianco': ('.png', 'PNG'),
    'JPEG su bianco': ('.jpg', 'JPEG'),
    'TIFF': ('.tif', 'TIFF'),
    'WebP': ('.webp', 'WEBP'),
    'GIF': ('.gif', 'GIF'),
    'BMP': ('.bmp', 'BMP'),
    'PDF': ('.pdf', 'PDF'),
}

GIF_TOTAL_PIXEL_LIMIT = 80_000_000


def export_warning(mode: str, *, layers: int = 1, visible_layers: int | None = None,
                   video_frames: int = 1, translate=None) -> str:
    """Return a warning only when the chosen export discards document data."""
    translate = translate or (lambda value: value)
    warnings = []
    if layers > 1 or (visible_layers is not None and visible_layers < layers):
        warnings.append(translate('I livelli verranno appiattiti: per conservarli usa il progetto .aahc.'))
    if video_frames > 1 and mode != 'GIF':
        warnings.append(translate('Verrà esportato solo il frame attivo, non l’intera sequenza video.'))
    if mode in ('PNG su bianco', 'JPEG su bianco', 'BMP', 'PDF'):
        warnings.append(translate('La trasparenza verrà sostituita con il bianco.'))
    elif mode == 'GIF':
        warnings.append(translate('GIF supporta un massimo di 256 colori e solo trasparenza netta.'))
    if mode == 'JPEG su bianco':
        warnings.append(translate('JPEG usa compressione con perdita e può ridurre la qualità dell’immagine.'))
    if mode == 'PDF':
        warnings.append(translate('Il PDF rasterizza l’immagine e usa compressione JPEG con perdita, anche con qualità alta.'))
    return '\n'.join(warnings)


def _gif_palette_image(rgb: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Build a GIF frame while reserving palette index 0 for transparency."""
    quantized = rgb.convert('RGB').quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    colors = list(quantized.getpalette() or ())[:765]
    colors = [0, 0, 0] + colors
    colors.extend([0] * (768 - len(colors)))
    palette = Image.new('P', (1, 1))
    palette.putpalette(colors[:768])
    return quantized, palette


def _gif_frame(image: Image.Image, palette: Image.Image | None = None):
    rgba = image.convert('RGBA')
    if palette is None:
        quantized, palette = _gif_palette_image(rgba)
        indices = np.asarray(quantized, dtype=np.uint8).copy() + 1
    else:
        quantized = rgba.convert('RGB').quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG)
        indices = np.asarray(quantized, dtype=np.uint8).copy()
        # Index zero is reserved for transparent pixels. Keep opaque darkest
        # pixels visible by moving that rare tie to the first actual palette slot.
        indices[indices == 0] = 1
    alpha = np.asarray(rgba.getchannel('A'), dtype=np.uint8)
    indices[alpha < 128] = 0
    frame = Image.fromarray(indices, mode='P')
    frame.putpalette(palette.getpalette())
    return frame, palette


def save_gif_animation(images: Iterable[Image.Image], path, duration_ms: int = 100):
    """Write same-size RGBA frames as an optimized-memory, transparent GIF."""
    iterator = iter(images)
    first = next(iterator, None)
    if first is None:
        raise ValueError('Non ci sono frame da esportare.')
    first = first.convert('RGBA')
    size = first.size
    total_pixels = size[0] * size[1]
    if total_pixels > GIF_TOTAL_PIXEL_LIMIT:
        raise ValueError('La sequenza GIF supera il limite di memoria sicuro. Riduci la tela o esporta meno frame.')
    first_frame, palette = _gif_frame(first)
    frames = [first_frame]
    for image in iterator:
        rgba = image.convert('RGBA')
        if rgba.size != size:
            raise ValueError('Tutti i frame GIF devono avere le stesse dimensioni.')
        total_pixels += size[0] * size[1]
        if total_pixels > GIF_TOTAL_PIXEL_LIMIT:
            raise ValueError('La sequenza GIF supera il limite di memoria sicuro. Riduci la tela o esporta meno frame.')
        frame, _ = _gif_frame(rgba, palette)
        frames.append(frame)
        rgba.close()
    _atomic_save(path, lambda temporary: frames[0].save(
        temporary, format='GIF', save_all=True, append_images=frames[1:],
        duration=max(10, int(duration_ms)), loop=0, disposal=2,
        transparency=0, optimize=False))
    return len(frames)


def _atomic_save(path, save):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + '.tmp')
    try:
        save(temporary)
        os.replace(temporary, destination)
    except Exception:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def save_export(image: Image.Image, path, mode: str):
    """Export the visible composite in one of the supported flattened formats."""
    if mode not in EXPORT_FORMATS:
        raise ValueError(f'Formato di esportazione non supportato: {mode}')
    extension, _ = EXPORT_FORMATS[mode]
    destination = Path(path)
    allowed_extensions = ('.jpg', '.jpeg') if mode == 'JPEG su bianco' else (
        ('.tif', '.tiff') if mode == 'TIFF' else (extension,))
    if destination.suffix.lower() not in allowed_extensions:
        raise ValueError(f'Il formato {mode} richiede l’estensione {extension}.')
    rgba = image.convert('RGBA')
    if mode == 'GIF':
        save_gif_animation((rgba,), destination, duration_ms=100)
        return destination

    def save(temporary):
        if mode == 'PNG trasparente':
            rgba.save(temporary, format='PNG', optimize=False)
        elif mode == 'PNG su bianco':
            Image.alpha_composite(Image.new('RGBA', rgba.size, 'white'), rgba).convert('RGB').save(temporary, format='PNG')
        elif mode == 'JPEG su bianco':
            Image.alpha_composite(Image.new('RGBA', rgba.size, 'white'), rgba).convert('RGB').save(
                temporary, format='JPEG', quality=98, subsampling=0)
        elif mode == 'TIFF':
            rgba.save(temporary, format='TIFF', compression='tiff_adobe_deflate')
        elif mode == 'WebP':
            if not Image.registered_extensions().get('.webp'):
                raise RuntimeError('Questo ambiente Pillow non include il supporto WebP.')
            rgba.save(temporary, format='WEBP', lossless=True, method=6)
        elif mode == 'BMP':
            Image.alpha_composite(Image.new('RGBA', rgba.size, 'white'), rgba).convert('RGB').save(temporary, format='BMP')
        elif mode == 'PDF':
            rgb = Image.alpha_composite(Image.new('RGBA', rgba.size, 'white'), rgba).convert('RGB')
            rgb.save(temporary, format='PDF', resolution=72.0, quality=100, subsampling=0)

    _atomic_save(destination, save)
    return destination
