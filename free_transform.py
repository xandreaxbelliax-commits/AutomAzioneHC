"""Non-destructive transform preparation and commit-ready layer results."""
from dataclasses import replace
import math
from PIL import Image, ImageChops
from editor import MAX_PIXELS

TRANSFORM_PREVIEW_MAX_SIDE = 384
DISTORTION_PREVIEW_SOURCE_MAX_PIXELS = 4_000_000


def _rotated_size(width, height, angle):
    """Return Pillow's expanded rotation bounds without rotating a full image."""
    normalized = (-float(angle)) % 360
    if normalized == 0 or normalized == 180:
        return width, height
    if normalized in (90, 270):
        return height, width
    radians = -math.radians(normalized)
    cosine = round(math.cos(radians), 15)
    sine = round(math.sin(radians), 15)
    center_x,center_y=width/2,height/2
    offset_x=cosine*(-center_x)+sine*(-center_y)+center_x
    offset_y=-sine*(-center_x)+cosine*(-center_y)+center_y
    corners=[(cosine*x+sine*y+offset_x,-sine*x+cosine*y+offset_y)
             for x,y in ((0,0),(width,0),(width,height),(0,height))]
    xs=[point[0] for point in corners];ys=[point[1] for point in corners]
    return math.ceil(max(xs))-math.floor(min(xs)), math.ceil(max(ys))-math.floor(min(ys))


def _resize_preview_rgba(image, size):
    """Resize a temporary transform preview without color bleed from transparent pixels."""
    import cv2
    import numpy as np

    source=np.asarray(image.convert('RGBA'),dtype=np.uint8)
    source_alpha=source[:,:,3]
    source_partial=(source_alpha>0)&(source_alpha<255)
    if np.count_nonzero(source_partial)>source_alpha.size//4:
        return image.resize(size,Image.Resampling.BILINEAR)
    premultiplied=source.copy()
    alpha=source_alpha.astype(np.uint16)
    for channel in range(3):
        color=source[:,:,channel].astype(np.uint16)
        premultiplied[:,:,channel]=((color*alpha+127)//255).astype(np.uint8)
    resized=cv2.resize(premultiplied,size,interpolation=cv2.INTER_LINEAR)
    alpha=resized[:,:,3].astype(np.uint16)
    partial=(alpha>0)&(alpha<255)
    if np.count_nonzero(partial)>alpha.size//4:
        return image.resize(size,Image.Resampling.BILINEAR)
    y,x=np.nonzero(partial)
    edge_alpha=alpha[y,x].astype(np.uint32)
    for channel in range(3):
        color=resized[y,x,channel].astype(np.uint32)
        restored=np.minimum(255,(color*255+edge_alpha//2)//edge_alpha).astype(np.uint8)
        resized[y,x,channel]=restored
    return Image.fromarray(resized)


def _distortion_preview_source(source):
    """Cache premultiplied source pixels so each perspective preview warps only its small output."""
    import numpy as np

    image=source['patch']
    cached=source.get('_distortion_preview_cache')
    if cached is not None and cached['image'] is image:
        return cached['rgba']
    preview=image
    pixels=image.width*image.height
    if pixels>DISTORTION_PREVIEW_SOURCE_MAX_PIXELS:
        scale=math.sqrt(DISTORTION_PREVIEW_SOURCE_MAX_PIXELS/pixels)
        size=(max(1,round(image.width*scale)),max(1,round(image.height*scale)))
        preview=_resize_preview_rgba(image,size)
    rgba=np.asarray(preview.convert('RGBA'),dtype=np.uint8).copy()
    alpha=rgba[:,:,3].astype(np.uint16)
    colors=rgba[:,:,:3].astype(np.uint16)
    rgba[:,:,:3]=((colors*alpha[:,:,None]+127)//255).astype(np.uint8)
    source['_distortion_preview_cache']={'image':image,'rgba':rgba}
    return rgba

def distorted_layer(source,quad,canvas_size,preview_scale=None):
    import cv2
    import numpy as np
    points=np.asarray(quad,dtype=np.float32)
    if not np.isfinite(points).all() or not cv2.isContourConvex(points):raise ValueError('Mantieni i quattro angoli in un quadrilatero convesso.')
    left,top=np.floor(points.min(axis=0)).astype(int);right,bottom=np.ceil(points.max(axis=0)).astype(int)
    w,h=int(right-left),int(bottom-top)
    if min(w,h)<1 or w*h>MAX_PIXELS:raise ValueError('Distorsione: dimensioni non valide o oltre 320 megapixel.')
    image=source['patch'];iw,ih=image.size
    preview=preview_scale is not None
    if preview:
        scale=float(preview_scale)
        if not math.isfinite(scale) or scale<=0:raise ValueError('Scala anteprima non valida.')
        scale=min(1.0,scale)
        preview_output=(max(1,round(w*scale)),max(1,round(h*scale)))
        preview_pixels=_distortion_preview_source(source)
        ih,iw=preview_pixels.shape[:2]
        preview_points=(points-np.float32([left,top]))*np.float32(
            [preview_output[0]/w,preview_output[1]/h])
        destination_size=preview_output
    else:
        preview_points=points-np.float32([left,top])
        destination_size=(w,h)
    transform=cv2.getPerspectiveTransform(np.float32([[0,0],[iw,0],[iw,ih],[0,ih]]),preview_points)
    if preview:
        out=cv2.warpPerspective(preview_pixels,transform,destination_size,flags=cv2.INTER_LINEAR)
        alpha=out[:,:,3].astype(np.uint32)
        visible=alpha>0
        for channel in range(3):
            color=out[:,:,channel].astype(np.uint32)
            restored=np.minimum(255,(color[visible]*255+alpha[visible]//2)//alpha[visible])
            out[visible,channel]=restored.astype(np.uint8)
        patch=Image.fromarray(out);selected=None
        bounds=(int(left),int(top),int(right),int(bottom))
        original=source['layer']
        return replace(original,pixels=patch,x=int(left),y=int(top)),None,bounds
    data=np.asarray(image,dtype=np.float32)/255;data[:,:,:3]*=data[:,:,3:4]
    out=cv2.warpPerspective(data,transform,destination_size,flags=cv2.INTER_LINEAR)
    out[:,:,:3]=np.divide(out[:,:,:3],out[:,:,3:4],out=np.zeros_like(out[:,:,:3]),where=out[:,:,3:4]>1e-6)
    patch=Image.fromarray(np.rint(np.clip(out,0,1)*255).astype('uint8'));selected=None
    bounds=(int(left),int(top),int(right),int(bottom))
    original=source['layer']
    if source['mask'] is not None:
        mask=Image.fromarray(cv2.warpPerspective(np.asarray(source['mask']),transform,(w,h)))
        selected=Image.new('L',canvas_size);selected.paste(mask,(int(left),int(top)))
    if source['base'] is None:return replace(original,pixels=patch,x=int(left),y=int(top)),selected,bounds
    x,y=min(original.x,left),min(original.y,top);r,b=max(original.x+original.pixels.width,right),max(original.y+original.pixels.height,bottom)
    if (r-x)*(b-y)>MAX_PIXELS:raise ValueError('Il livello risultante supera 320 megapixel.')
    pixels=Image.new('RGBA',(int(r-x),int(b-y)));pixels.alpha_composite(source['base'],(int(original.x-x),int(original.y-y)));pixels.alpha_composite(patch,(int(left-x),int(top-y)))
    return replace(original,pixels=pixels,x=int(x),y=int(y)),selected,bounds


def prepare_transform(layer, selection=None):
    if selection is not None:
        bounds = selection.getbbox()
        if bounds is None:
            raise ValueError('La selezione è vuota. Deseleziona per trasformare il livello intero.')
        box = (max(bounds[0], layer.x), max(bounds[1], layer.y),
               min(bounds[2], layer.x + layer.pixels.width), min(bounds[3], layer.y + layer.pixels.height))
    else:
        bounds = layer.pixels.getchannel('A').getbbox()
        if bounds is None:
            raise ValueError('Il livello è vuoto.')
        box = (bounds[0] + layer.x, bounds[1] + layer.y, bounds[2] + layer.x, bounds[3] + layer.y)
    if box[2] <= box[0] or box[3] <= box[1]:
        raise ValueError('La selezione non comprende pixel di questo livello.')
    local = (box[0] - layer.x, box[1] - layer.y, box[2] - layer.x, box[3] - layer.y)
    patch = layer.pixels.crop(local)
    mask = selection.crop(box) if selection is not None else None
    base = None
    if mask is not None:
        alpha = patch.getchannel('A')
        cut = ImageChops.multiply(alpha, mask)
        if not cut.getbbox():
            raise ValueError('La selezione non comprende pixel visibili di questo livello.')
        patch.putalpha(cut)
        base = layer.pixels.copy()
        residual = layer.pixels.getchannel('A').copy()
        residual.paste(ImageChops.subtract(alpha, cut), local[:2])
        base.putalpha(residual)
    return dict(layer=replace(layer), box=box, patch=patch, mask=mask, base=base)


def transformed_layer(source, center, scale, angle, canvas_size, resample=Image.Resampling.BICUBIC,
                      preview_max_side=None, preview_scale=None):
    cx, cy = map(float, center)
    sx, sy = map(float, scale)
    angle = float(angle)
    if not all(math.isfinite(v) for v in (cx, cy, sx, sy, angle)) or min(sx, sy) <= 0:
        raise ValueError('Dimensioni positive e valori numerici validi richiesti.')
    box = source['box']
    original = source['layer']
    if (abs(cx - (box[0] + box[2]) / 2) < 1e-8 and abs(cy - (box[1] + box[3]) / 2) < 1e-8
            and abs(sx - 1) < 1e-8 and abs(sy - 1) < 1e-8 and abs(angle % 360) < 1e-8):
        return replace(original), None, box
    width = max(1, round(source['patch'].width * sx))
    height = max(1, round(source['patch'].height * sy))
    rw, rh = _rotated_size(width, height, angle)
    if max(width * height, rw * rh) > MAX_PIXELS:
        raise ValueError('Trasformazione oltre 320 megapixel. Riduci le dimensioni.')
    preview_limit = max(1, int(preview_max_side)) if preview_max_side is not None else None
    if preview_scale is not None:
        scales=tuple(map(float,preview_scale)) if isinstance(preview_scale,(tuple,list)) else (float(preview_scale),)
        raster_scale=min(scales)
        if not math.isfinite(raster_scale) or raster_scale<=0:
            raise ValueError('Scala anteprima non valida.')
        raster_scale=min(1.0,raster_scale)
        small_size=(max(1,round(source['patch'].width*raster_scale)),
                    max(1,round(source['patch'].height*raster_scale)))
        if small_size==source['patch'].size:
            small=source['patch']
        else:
            reduction=max(1,math.ceil(max(source['patch'].width/small_size[0],
                                          source['patch'].height/small_size[1])))
            small=source['patch'].reduce(reduction).resize(small_size,Image.Resampling.BILINEAR)
        draft_size=(max(1,round(width*raster_scale)),max(1,round(height*raster_scale)))
        patch=small.resize(draft_size,Image.Resampling.BILINEAR)
        if angle % 360:
            patch=patch.rotate(-angle,Image.Resampling.BILINEAR,expand=True)
        patch=_resize_preview_rgba(patch,(max(1,round(rw*raster_scale)),
                                          max(1,round(rh*raster_scale))))
        x,y=round(cx-rw/2),round(cy-rh/2)
        bounds=(x,y,x+rw,y+rh)
        # During a drag the viewport compositor places this small raster using
        # the exact document bounds. Selection transforms add their residual
        # layer separately, so no document-sized composite is created here.
        return replace(original,pixels=patch,x=x,y=y),None,bounds
    proxy = (preview_limit is not None and max(width, height) > preview_limit
             and (abs(sx - 1) > 1e-8 or abs(sy - 1) > 1e-8 or abs(angle % 360) > 1e-8))
    if proxy:
        ratio = min(1.0, preview_limit / max(width, height))
        proxy_size = (max(1, round(width * ratio)), max(1, round(height * ratio)))
        downsample = max(1, math.ceil(max(source['patch'].width / proxy_size[0],
                                          source['patch'].height / proxy_size[1])))
        patch = source['patch'].reduce(downsample).resize(proxy_size, Image.Resampling.BILINEAR)
        if angle % 360:
            patch = patch.rotate(-angle, Image.Resampling.BILINEAR, expand=True)
        patch = _resize_preview_rgba(patch,(rw,rh))
    else:
        patch = source['patch'].resize((width, height), resample)
        if angle % 360:
            patch = patch.rotate(-angle, resample, expand=True)
    x, y = round(cx - patch.width / 2), round(cy - patch.height / 2)
    bounds = (x, y, x + patch.width, y + patch.height)
    selected = None
    if source['mask'] is not None and not proxy:
        mask = source['mask'].resize((width, height), resample)
        if angle % 360:
            mask = mask.rotate(-angle, resample, expand=True)
        selected = Image.new('L', canvas_size)
        selected.paste(mask, (x, y))
    if source['base'] is None:
        return replace(original, pixels=patch, x=x, y=y), selected, bounds
    left, top = min(original.x, x), min(original.y, y)
    right = max(original.x + original.pixels.width, bounds[2])
    bottom = max(original.y + original.pixels.height, bounds[3])
    if (right - left) * (bottom - top) > MAX_PIXELS:
        raise ValueError('Il livello risultante supera 320 megapixel. Riduci lo spostamento.')
    pixels = Image.new('RGBA', (right - left, bottom - top))
    pixels.alpha_composite(source['base'], (original.x - left, original.y - top))
    pixels.alpha_composite(patch, (x - left, y - top))
    return replace(original, pixels=pixels, x=left, y=top), selected, bounds
