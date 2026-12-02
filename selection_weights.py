"""Selection coverage editing; image pixels and alpha are never changed."""
import numpy as np
from PIL import Image


def selection_percentages(mask):
    values = np.asarray(mask.convert('L'))
    percent = np.rint(values.astype(np.float32) * 100 / 255).astype(np.int16)
    return np.where(values > 0, np.maximum(1, percent), 0)


def remap_selection_band(mask, low, high, amount, absolute=False):
    if mask is None:
        raise ValueError('Crea prima una selezione.')
    if not 0 <= low <= high <= 100:
        raise ValueError('Intervallo di selezione non valido.')
    if not np.isfinite(amount):
        raise ValueError('Inserisci una percentuale valida.')
    values = np.asarray(mask.convert('L'))
    percent = selection_percentages(mask)
    chosen = (percent >= low) & (percent <= high)
    if not chosen.any():
        return mask, 0
    result = values.copy()
    if absolute:
        result[chosen] = round(np.clip(amount, 0, 100) * 255 / 100)
    else:
        result[chosen] = np.clip(np.rint(values[chosen].astype(float) + amount * 255 / 100), 0, 255).astype(np.uint8)
    count = int(np.count_nonzero(result != values))
    return (Image.fromarray(result) if count else mask), count


def remove_selection_band(mask, low, high):
    """Remove every currently selected pixel whose coverage is in a percent band."""
    if mask is None:
        raise ValueError('Crea prima una selezione.')
    if not 0 <= low <= high <= 100:
        raise ValueError('Intervallo di selezione non valido.')
    values = np.asarray(mask.convert('L'))
    percent = selection_percentages(mask)
    chosen = (values > 0) & (percent >= low) & (percent <= high)
    count = int(np.count_nonzero(chosen))
    if not count:
        return mask, 0
    result = values.copy()
    result[chosen] = 0
    if not np.any(result):
        return None, count
    return Image.fromarray(result), count


def morph_selection_band(mask, low, high, expand):
    """Grow or shrink one coverage band by one Euclidean pixel."""
    import cv2

    if mask is None:
        raise ValueError('Crea prima una selezione.')
    if not 0 <= low <= high <= 100:
        raise ValueError('Intervallo di selezione non valido.')
    values = np.asarray(mask.convert('L'))
    percent = selection_percentages(mask)
    chosen = (values > 0) & (percent >= low) & (percent <= high)
    if not chosen.any():
        return mask, 0

    ys, xs = np.nonzero(chosen)
    x0, x1 = max(0, int(xs.min()) - 1), min(mask.width, int(xs.max()) + 2)
    y0, y1 = max(0, int(ys.min()) - 1), min(mask.height, int(ys.max()) + 2)
    source = values[y0:y1, x0:x1]
    band = np.where(chosen[y0:y1, x0:x1], source, 0).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
    operation = cv2.dilate if expand else cv2.erode
    moved = operation(band, kernel, borderType=cv2.BORDER_CONSTANT, borderValue=0)
    result = values.copy()
    if expand:
        # Fill only transparent neighbors, preserving every other coverage band.
        changed = (source == 0) & (moved > 0)
        result[y0:y1, x0:x1][changed] = moved[changed]
    else:
        # Remove only the outer ring of this band; keep other bands untouched.
        changed = chosen[y0:y1, x0:x1] & (moved == 0)
        result[y0:y1, x0:x1][changed] = 0
    count = int(np.count_nonzero(changed))
    if not count:
        return mask, 0
    if not np.any(result):
        return None, count
    return Image.fromarray(result), count
