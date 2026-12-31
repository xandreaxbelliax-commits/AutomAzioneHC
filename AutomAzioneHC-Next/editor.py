"""RGBA document editing: real pixel deletion, internal clipboard and layers."""
from dataclasses import dataclass, field, replace
import copy
import math
import re
import threading
from pathlib import Path
from io import BytesIO
import json
import zipfile
import uuid
import weakref
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from image_limits import MAX_PIXELS
Image.MAX_IMAGE_PIXELS=MAX_PIXELS
COMPOSITE_CACHE_MAX_BYTES=64*1024*1024
_ALPHA_BBOX_UNKNOWN=object()
_polygon_rasterizer=None
_polygon_rasterizer_state='idle'
_polygon_rasterizer_lock=threading.Lock()
LAYER_BLEND_MODES=('normal','multiply','screen','overlay','darken','lighten','difference','add')

def _compile_polygon_rasterizer():
    global _polygon_rasterizer,_polygon_rasterizer_state
    try:
        from lasso_raster import rasterize_polygon,warm_polygon_rasterizer
        warm_polygon_rasterizer()
        _polygon_rasterizer=rasterize_polygon
        _polygon_rasterizer_state='ready'
    except Exception:
        _polygon_rasterizer_state='failed'

def start_polygon_rasterizer_warmup():
    """Start optional JIT compilation away from the Tk event thread."""
    global _polygon_rasterizer_state
    with _polygon_rasterizer_lock:
        if _polygon_rasterizer_state!='idle':return
        _polygon_rasterizer_state='warming'
    try:
        threading.Thread(target=_compile_polygon_rasterizer,name='lasso-raster-warmup',daemon=True).start()
    except RuntimeError:
        _polygon_rasterizer_state='failed'

LAYER_TRANSFORMS = {
    'flip_horizontal':Image.Transpose.FLIP_LEFT_RIGHT,
    'flip_vertical':Image.Transpose.FLIP_TOP_BOTTOM,
    'rotate_cw':Image.Transpose.ROTATE_270,
    'rotate_ccw':Image.Transpose.ROTATE_90,
}

def _wand_distance(pixels,x,y,metric,seed=None):
    import cv2
    rgb=pixels[:,:,:3]
    if seed is None:seed=tuple(map(int,rgb[y,x]))
    sample=np.array([[seed]],dtype=np.uint8)
    if isinstance(metric,str):metric=('r','g','b') if metric=='rgb' else (metric,)
    distance=np.zeros(rgb.shape[:2],dtype=np.uint8)
    for channel,key in enumerate(('r','g','b')):
        if key in metric:
            np.maximum(distance,cv2.absdiff(rgb[:,:,channel],seed[channel]),out=distance)
    if 'hue' in metric:
        hsv=cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV)
        hue,saturation=map(int,cv2.cvtColor(sample,cv2.COLOR_RGB2HSV)[0,0,:2])
        if saturation==0:
            hue_distance=hsv[:,:,1]
        else:
            delta=np.abs(hsv[:,:,0].astype(np.int16)-hue)
            hue_distance=np.rint(np.minimum(delta,180-delta)*(255/90)).astype(np.uint8)
            hue_distance[hsv[:,:,1]==0]=255
        np.maximum(distance,hue_distance,out=distance)
    lighter='lighter' in metric;darker='darker' in metric
    if 'gray' in metric or lighter or darker:
        gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
        reference=int(cv2.cvtColor(sample,cv2.COLOR_RGB2GRAY)[0,0])
        if 'gray' in metric or not any(k in metric for k in ('r','g','b','hue')):
            np.maximum(distance,cv2.absdiff(gray,reference),out=distance)
        if lighter!=darker:
            return distance,gray<reference if lighter else gray>reference
    return distance,None

def _weighted_wand(pixels,x,y,tolerance,strength,metric,contiguous,criteria,references=()):
    import cv2
    distance,excluded=_wand_distance(pixels,x,y,criteria)
    support=(distance<=tolerance).astype(np.uint8)
    if excluded is not None:support[excluded]=0
    support[pixels[:,:,3]==0]=0
    if contiguous:
        cv2.floodFill(support,None,(x,y),2,flags=4)
        support=support==2
    values=support.astype(np.uint8)*255
    if strength is not None:
        weights=np.zeros(256,dtype=np.uint8)
        weights[0]=255
        if strength>0:
            weights[:]=np.rint(np.maximum(0,255-np.arange(256)*100/strength))
        best=np.zeros_like(values)
        for color in references or (None,):
            if color is not None or metric!=criteria:
                distance,excluded=_wand_distance(pixels,x,y,metric,color)
            score=weights[distance]
            if excluded is not None:score[excluded]=0
            np.maximum(best,score,out=best)
        np.minimum(values,best,out=values)
    left,top,w,h=cv2.boundingRect(values)
    if not w:return Image.new('L',(0,0)),None
    return Image.fromarray(values[top:top+h,left:left+w].copy()),(left,top,left+w,top+h)

def _magic_component_mask(pixels,x,y,lower,upper,return_bounds=False,cropped=False):
    """Build an exact contiguous wand mask, scanning locally when the region is small."""
    import cv2
    height,width=pixels.shape[:2]
    def pack(component,rect,origin=(0,0)):
        x,y,w,h=rect;bounds=(origin[0]+x,origin[1]+y,origin[0]+x+w,origin[1]+y+h) if w and h else None
        if bounds is None:
            mask=Image.new('L',(0,0) if cropped else (width,height))
        elif cropped:
            mask=Image.fromarray(component[y:y+h,x:x+w].copy())
        else:
            if origin==(0,0) and component.shape==(height,width):output=component.copy()
            else:
                output=np.zeros((height,width),dtype=np.uint8)
                output[origin[1]:origin[1]+component.shape[0],origin[0]:origin[0]+component.shape[1]]=component
            mask=Image.fromarray(output)
        return (mask,bounds) if return_bounds else mask
    def full_mask():
        matches=cv2.inRange(pixels,lower,upper)
        flood=np.zeros((height+2,width+2),dtype='uint8')
        _,_,_,rect=cv2.floodFill(matches,flood,(x,y),0,flags=4|cv2.FLOODFILL_MASK_ONLY|(255<<8))
        return pack(flood[1:-1,1:-1],rect)
    threshold=max(65536,min(262144,(height*width)//33))
    half_x=half_y=64
    sample_checked=False
    while True:
        x0=max(0,x-half_x);x1=min(width,x+half_x+1)
        y0=max(0,y-half_y);y1=min(height,y+half_y+1)
        matches=cv2.inRange(pixels[y0:y1,x0:x1],lower,upper)
        roi_height,roi_width=matches.shape
        flood=np.zeros((roi_height+2,roi_width+2),dtype='uint8')
        count,_,_,rect=cv2.floodFill(matches,flood,(x-x0,y-y0),0,flags=4|cv2.FLOODFILL_MASK_ONLY|(255<<8))
        component=flood[1:-1,1:-1]
        reaches_top=y0>0 and component[0,:].any();reaches_bottom=y1<height and component[-1,:].any()
        reaches_left=x0>0 and component[:,0].any();reaches_right=x1<width and component[:,-1].any()
        reaches_crop_edge=reaches_top or reaches_bottom or reaches_left or reaches_right
        if not reaches_crop_edge:
            return pack(component,rect,(x0,y0))
        if not sample_checked:
            sample_checked=True
            step_y=max(1,(height+63)//64);step_x=max(1,(width+63)//64)
            sample=pixels[::step_y,::step_x]
            sample_area=sample.shape[0]*sample.shape[1]
            if cv2.countNonZero(cv2.inRange(sample,lower,upper))>=sample_area*.04:return full_mask()
        if count>=threshold:return full_mask()
        if reaches_left or reaches_right:half_x*=2
        if reaches_top or reaches_bottom:half_y*=2

def cache_layer_alpha_info(layer):
    """Cache alpha bounds and opacity while frame layers are loaded off the UI thread."""
    return _layer_alpha_info(layer)

def layer_has_alpha_in_box(layer,box):
    """Check actual non-transparent pixels in a layer-local region, using cached alpha bounds first."""
    bounds,_=cache_layer_alpha_info(layer)
    if bounds is None:return False
    x0,y0,x1,y1=map(int,box)
    x0=max(x0,bounds[0],0);y0=max(y0,bounds[1],0)
    x1=min(x1,bounds[2],layer.pixels.width);y1=min(y1,bounds[3],layer.pixels.height)
    if x1<=x0 or y1<=y0:return False
    return layer.pixels.crop((x0,y0,x1,y1)).getchannel('A').getbbox() is not None

def _layer_alpha_info(layer):
    pixels=layer.pixels;cached=getattr(layer,'_alpha_info_cache',None)
    if cached is not None and cached[0]() is not pixels:
        cached=None
    if cached is not None and cached[1] is not _ALPHA_BBOX_UNKNOWN:
        return cached[1],cached[2]
    alpha=pixels.getchannel('A')
    bounds=alpha.getbbox()
    opaque=cached[2] if cached is not None else alpha.getextrema()==(255,255)
    layer._alpha_info_cache=(weakref.ref(pixels),bounds,opaque)
    return bounds,opaque

def _layer_is_fully_opaque(layer):
    pixels=layer.pixels;cached=getattr(layer,'_alpha_info_cache',None)
    if cached is not None and cached[0]() is pixels:return cached[2]
    opaque=pixels.getchannel('A').getextrema()==(255,255)
    layer._alpha_info_cache=(weakref.ref(pixels),_ALPHA_BBOX_UNKNOWN,opaque)
    return opaque

def _layer_alpha_bbox(layer):
    pixels=layer.pixels;cached=getattr(layer,'_alpha_info_cache',None)
    if cached is not None and cached[0]() is pixels and cached[1] is not _ALPHA_BBOX_UNKNOWN:return cached[1]
    alpha=pixels.getchannel('A');bounds=alpha.getbbox()
    opaque=cached[2] if cached is not None and cached[0]() is pixels else alpha.getextrema()==(255,255)
    layer._alpha_info_cache=(weakref.ref(pixels),bounds,opaque)
    return bounds

def _cached_layer_alpha_bbox(layer):
    cached=getattr(layer,'_alpha_info_cache',None)
    return cached[1] if cached is not None and cached[0]() is layer.pixels else _ALPHA_BBOX_UNKNOWN

def transform_selection(mask,box,position,operation,size):
    if mask is None:return None
    result=Image.new('L',size,0)
    result.paste(mask.crop(box).transpose(LAYER_TRANSFORMS[operation]),position)
    return result

@dataclass
class Layer:
    name: str
    pixels: Image.Image
    x: int = 0
    y: int = 0
    visible: bool = True
    identity: str = ''
    opacity: int = 100
    blend_mode: str = 'normal'
    lock_pixels: bool = False
    lock_alpha: bool = False
    lock_position: bool = False
    group_id: str = ''
    group_name: str = ''
    group_visible: bool = True
    clipped_to_below: bool = False
    effects: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.identity: self.identity = uuid.uuid4().hex
        if self.blend_mode not in LAYER_BLEND_MODES:self.blend_mode='normal'
        from layer_styles import normalize_layer_effects
        self.effects = normalize_layer_effects(self.effects)


def brush_stroke_needs_coverage_state(edge, hardness, spacing, flow, opacity):
    """Every stroke needs coverage accumulation because even hard edges are antialiased.

    Re-compositing partially covered edge pixels for every mouse event makes a
    stroke darker/less transparent at its edges, even at 100% opacity and
    hardness. Accumulating coverage across the stroke keeps it independent of
    mouse-event density for both brushes and erasers.
    """
    return True


def brush_coverage(distance, radius, hardness):
    radius=max(0.5,float(radius))
    inner_radius=radius*max(0.0,min(100.0,float(hardness)))/100
    edge_start=max(0.0,inner_radius-0.5)
    edge_end=radius+0.5
    return np.clip((edge_end-distance*radius)/(edge_end-edge_start),0.0,1.0)


def calligraphic_tip_coverage(major_offset, minor_offset, radius, hardness, minor_ratio=0.35):
    """Antialias a rotated elliptical nib using its local pixel-space radius.

    ``major_offset`` and ``minor_offset`` are coordinates in the nib's own
    rotated axes. The local radial extent matters: using the major radius for
    every direction makes the narrow edge's antialias band less than one
    pixel wide and produces the conspicuous stair-step artifacts on strokes.
    """
    radius=max(0.5,float(radius));minor_ratio=max(0.05,float(minor_ratio))
    major=np.asarray(major_offset,dtype=np.float32)
    minor=np.asarray(minor_offset,dtype=np.float32)
    radial=np.hypot(major/radius,minor/(radius*minor_ratio))
    physical_radius=np.hypot(major,minor)
    local_radius=np.divide(physical_radius,radial,out=np.full_like(radial,radius),where=radial>1e-8)
    inner_radius=local_radius*max(0.0,min(100.0,float(hardness)))/100
    edge_start=np.maximum(0.0,inner_radius-0.5)
    edge_end=local_radius+0.5
    return np.clip((edge_end-radial*local_radius)/(edge_end-edge_start),0.0,1.0)


def stabilize_brush_point(previous, current, tolerance):
    """Low-pass filter brush coordinates; 0 is raw input and 100 is strongest."""
    current=(float(current[0]),float(current[1]))
    if previous is None:return current
    tolerance=max(0.0,min(100.0,float(tolerance)))
    if tolerance<=0:return current
    response=1.0-0.75*(tolerance/100.0)
    return (float(previous[0])+(current[0]-float(previous[0]))*response,
            float(previous[1])+(current[1]-float(previous[1]))*response)


import brush_library as library
import brush_dynamics as dynamics

def brush_tip_outline(tip, center_x, center_y, radius, angle=0.0, minor_ratio=0.35, segments=48):
    """Return the canvas primitive and outline coordinates for an actual brush dab."""
    cx=float(center_x);cy=float(center_y);radius=max(0.5,float(radius))
    tip=str(tip)
    if tip=='Rotonda':return 'oval',(cx-radius,cy-radius,cx+radius,cy+radius)
    if tip=='Quadrata':
        local=((-radius,-radius),(radius,-radius),(radius,radius),(-radius,radius))
        rotation=float(angle)
    elif tip=='Diamante':
        return 'polygon',(cx,cy-radius,cx+radius,cy,cx,cy+radius,cx-radius,cy)
    elif tip=='Calligrafica':
        # Match the rasterizer's fixed 45-degree elliptical nib orientation.
        rotation=math.pi/4
        minor_radius=radius*max(0.05,float(minor_ratio))
        local=tuple((radius*math.cos(index*math.tau/segments),
                     minor_radius*math.sin(index*math.tau/segments)) for index in range(segments))
    else:return 'oval',(cx-radius,cy-radius,cx+radius,cy+radius)
    cosine=math.cos(rotation);sine=math.sin(rotation);coordinates=[]
    for x,y in local:
        coordinates.extend((cx+x*cosine-y*sine,cy+x*sine+y*cosine))
    return 'polygon',tuple(coordinates)


def _composite_blend(destination, source, mode):
    """Composite one RGBA source over a destination using a Photoshop-like blend mode."""
    if mode in ('normal', '', None):
        destination.alpha_composite(source)
        return
    dst=np.asarray(destination,dtype=np.uint8).reshape(-1,4)
    src=np.asarray(source,dtype=np.uint8).reshape(-1,4)
    output=np.empty_like(dst)
    for start in range(0,len(dst),131072):
        stop=min(len(dst),start+131072)
        base=dst[start:stop].astype(np.float32)/255.0
        top=src[start:stop].astype(np.float32)/255.0
        cb=base[:,:3];cs=top[:,:3]
        if mode=='multiply':blend=cb*cs
        elif mode=='screen':blend=1-(1-cb)*(1-cs)
        elif mode=='overlay':blend=np.where(cb<=.5,2*cb*cs,1-2*(1-cb)*(1-cs))
        elif mode=='darken':blend=np.minimum(cb,cs)
        elif mode=='lighten':blend=np.maximum(cb,cs)
        elif mode=='difference':blend=np.abs(cb-cs)
        elif mode=='add':blend=np.minimum(1,cb+cs)
        else:raise ValueError(f'Modalità fusione non valida: {mode}')
        ab=base[:,3:4];ass=top[:,3:4]
        alpha=ass+ab*(1-ass)
        premultiplied=(1-ass)*ab*cb+(1-ab)*ass*cs+ab*ass*blend
        rgb=np.divide(premultiplied,alpha,out=np.zeros_like(premultiplied),where=alpha>1e-8)
        output[start:stop,:3]=np.rint(np.clip(rgb,0,1)*255).astype(np.uint8)
        output[start:stop,3]=np.rint(np.clip(alpha[:,0],0,1)*255).astype(np.uint8)
    destination.paste(Image.fromarray(output.reshape(destination.height,destination.width,4)))

@dataclass
class Clipboard:
    pixels: Image.Image
    x: int
    y: int

def polygon_bounds(size,points):
    import math
    if len(points)<3:return None
    x0=max(0,math.floor(min(p[0] for p in points))-1);y0=max(0,math.floor(min(p[1] for p in points))-1)
    x1=min(size[0],math.ceil(max(p[0] for p in points))+2);y1=min(size[1],math.ceil(max(p[1] for p in points))+2)
    return (x0,y0,x1,y1) if x1>x0 and y1>y0 else None

def polygon_selection(size,points,antialias=True,return_bounds=False,cropped=False,precomputed_bounds=None):
    global _polygon_rasterizer,_polygon_rasterizer_state
    empty_size=(0,0) if cropped else size
    bounds=polygon_bounds(size,points) if precomputed_bounds is None else precomputed_bounds
    if bounds is None:
        mask=Image.new('L',empty_size,0)
        return (mask,None) if return_bounds else mask
    x0,y0,x1,y1=bounds
    if antialias and _polygon_rasterizer_state=='ready':
        try:
            raster=Image.fromarray(_polygon_rasterizer(points,bounds))
            if cropped:mask=raster
            else:
                mask=Image.new('L',size,0)
                mask.paste(raster,(x0,y0))
            return (mask,bounds) if return_bounds else mask
        except Exception:
            _polygon_rasterizer=None
            _polygon_rasterizer_state='failed'
    if not antialias:
        if cropped:
            # Pillow's polygon scan conversion can differ by a boundary pixel
            # when the drawing surface is clipped tightly to the polygon.
            # Keep a small local guard band, then return only the requested ROI.
            pad=8
            draw_x0=max(0,x0-pad);draw_y0=max(0,y0-pad)
            draw_x1=min(size[0],x1+pad);draw_y1=min(size[1],y1+pad)
            drawing=Image.new('L',(draw_x1-draw_x0,draw_y1-draw_y0),0)
            local_points=[(point[0]-draw_x0,point[1]-draw_y0) for point in points]
            ImageDraw.Draw(drawing).polygon(local_points,fill=255)
            mask=drawing.crop((x0-draw_x0,y0-draw_y0,x1-draw_x0,y1-draw_y0))
        else:
            mask=Image.new('L',size,0);ImageDraw.Draw(mask).polygon(points,fill=255)
        return (mask,bounds) if return_bounds else mask
    mask=Image.new('L',(x1-x0,y1-y0) if cropped else size,0)
    # Same 8x8 pixel-center sampling, using vectorized edge intersections.
    # Accumulate span coverage at native resolution instead of drawing a huge
    # supersampled bitmap and scanning every edge from Python for each row.
    factor=8
    def accumulate(array,rows,columns,values):
        if rows.size>=512:
            indices=rows*array.shape[1]+columns
            weights=np.full(rows.size,values,dtype=np.int32) if np.isscalar(values) else values
            array+=np.bincount(indices,weights=weights,minlength=array.size).reshape(array.shape).astype(np.int32)
        else:
            np.add.at(array,(rows,columns),values)
    vertices=np.asarray(points,dtype=np.float64)
    ends=np.roll(vertices,-1,axis=0)
    edges=np.column_stack((vertices,ends))
    edges=edges[edges[:,1]!=edges[:,3]]
    for top in range(y0,y1,32):
        bottom=min(y1,top+32);height=bottom-top;width=x1-x0
        active=edges[(np.minimum(edges[:,1],edges[:,3])<bottom)&(np.maximum(edges[:,1],edges[:,3])>top)]
        if not len(active):continue
        delta=np.zeros((height,width+1),dtype=np.int32);partial=np.zeros_like(delta)
        # Keep intersection scratch memory bounded even for very long traces.
        batch=max(1,min(height*factor,131072//len(active)))
        ax,ay,bx,by=(active[:,i][None,:] for i in range(4))
        for first in range(0,height*factor,batch):
            rows=np.arange(first,min(height*factor,first+batch))
            ys=top+(rows[:,None]+.5)/factor
            crossing=((ay<=ys)&(ys<by))|((by<=ys)&(ys<ay))
            xs=np.where(crossing,ax+(ys-ay)*(bx-ax)/(by-ay),np.inf)
            xs.sort(axis=1)
            if xs.shape[1]%2:xs=np.pad(xs,((0,0),(0,1)),constant_values=np.inf)
            left,right=xs[:,::2],xs[:,1::2]
            row,col=np.nonzero(np.isfinite(right))
            lo=np.clip(np.ceil((left[row,col]-x0)*factor-.5),0,width*factor).astype(np.int64)
            hi=np.clip(np.ceil((right[row,col]-x0)*factor-.5),0,width*factor).astype(np.int64)
            valid=hi>lo;lo=lo[valid];hi=hi[valid];row=(rows[row[valid]]//factor)
            lp,lm=np.divmod(lo,factor);hp,hm=np.divmod(hi,factor)
            same=lp==hp
            accumulate(partial,row[same],lp[same],hi[same]-lo[same])
            row=row[~same];lp=lp[~same];hp=hp[~same];lm=lm[~same];hm=hm[~same]
            accumulate(partial,row,lp,factor-lm);accumulate(partial,row,hp,hm)
            accumulate(delta,row,lp+1,factor);accumulate(delta,row,hp,-factor)
        coverage=np.cumsum(delta[:,:width],axis=1,dtype=np.int32)
        coverage+=partial[:,:width]
        reduced=np.rint(coverage*(255.0/(factor*factor))).astype('uint8')
        mask.paste(Image.fromarray(reduced),(0,top-y0) if cropped else (x0,top))
    return (mask,bounds) if return_bounds else mask

def color_range_mask(image,samples,tolerance=40,excluded=None,invert=False):
    """Global sampled color selection; transparent pixels are excluded."""
    pixels=np.asarray(image.convert('RGBA'))
    rgb=pixels[:,:,:3].astype(np.int16)
    tolerance=max(0,min(255,float(tolerance)))
    def matches(colors):
        result=np.zeros(pixels.shape[:2],dtype=np.float32)
        for color in colors:
            distance=np.max(np.abs(rgb-np.asarray(color[:3],dtype=np.int16)),axis=2)
            weight=(distance==0).astype(np.float32) if tolerance==0 else np.clip(2-2*distance/tolerance,0,1)
            result=np.maximum(result,weight)
        return result
    selected=matches(samples)
    if excluded: selected=np.minimum(selected,1-matches(excluded))
    if invert: selected=1-selected
    selected[pixels[:,:,3]==0]=0
    return Image.fromarray(np.rint(selected*255).astype(np.uint8))

def color_intensity_mask(image,sample):
    """Return the per-pixel contribution of a sampled RGB color as an 8-bit selection."""
    red,green,blue,alpha=image.convert('RGBA').split()
    channels=(red,green,blue);sample=tuple(max(0,min(255,int(value))) for value in sample[:3])
    coverage=None
    for channel,target in zip(channels,sample):
        if target==0:continue
        lookup=tuple(min(255,round(value*255/target)) for value in range(256))
        component=channel.point(lookup)
        coverage=component if coverage is None else ImageChops.darker(coverage,component)
    if coverage is None:
        darkest=ImageChops.lighter(ImageChops.lighter(red,green),blue)
        coverage=ImageOps.invert(darkest)
    return ImageChops.multiply(coverage,alpha)

def color_intensity_layer_selection(layer,canvas_size,document_point):
    """Build a canvas-sized intensity mask directly from the visible part of one layer."""
    doc_x,doc_y=map(int,document_point)
    left=max(0,layer.x);top=max(0,layer.y)
    right=min(canvas_size[0],layer.x+layer.pixels.width)
    bottom=min(canvas_size[1],layer.y+layer.pixels.height)
    if right<=left or bottom<=top or not (left<=doc_x<right and top<=doc_y<bottom):
        return None,None
    source_box=(left-layer.x,top-layer.y,right-layer.x,bottom-layer.y)
    source=(layer.pixels if source_box==(0,0,*layer.pixels.size)
            else layer.pixels.crop(source_box))
    sample=source.getpixel((doc_x-left,doc_y-top))
    if sample[3]==0:return sample,None
    local_mask=color_intensity_mask(source,sample[:3])
    mask=Image.new('L',canvas_size)
    mask.paste(local_mask,(left,top))
    return sample,mask

def _feather_mask(mask,radius,intensity,sharpness=0):
    intensity=max(1,min(100,int(intensity)))
    result=mask
    if radius>0:
        blurred=mask.filter(ImageFilter.GaussianBlur(radius))
        result=blurred if intensity==100 else Image.blend(mask,blurred,intensity/100)
    sharpness=max(0,min(100,int(sharpness)))
    if not sharpness:return result
    # Narrow the transition around 50% coverage without shifting its midpoint.
    gain=100/max(100-sharpness,0.25)
    return result.point([max(0,min(255,round(127.5+(v-127.5)*gain))) for v in range(256)])

def _feather_mask_patch(mask,bounds,canvas_size,radius,intensity=100,sharpness=0):
    """Feather a wand component while keeping enough zero padding around its edge."""
    radius=float(radius)
    if (radius<=0 and not sharpness) or bounds is None:return mask,bounds
    x0,y0,x1,y1=map(int,bounds)
    if x1<=x0 or y1<=y0:return mask,bounds
    if mask.size==canvas_size:patch=mask.crop((x0,y0,x1,y1))
    else:patch=mask
    margin=max(1,int(math.ceil(radius*3)))
    left=max(0,x0-margin);top=max(0,y0-margin)
    right=min(canvas_size[0],x1+margin);bottom=min(canvas_size[1],y1+margin)
    padded=Image.new('L',(right-left,bottom-top),0)
    padded.paste(patch,(x0-left,y0-top))
    feathered=_feather_mask(padded,radius,intensity,sharpness)
    local_bounds=feathered.getbbox()
    if local_bounds is None:return Image.new('L',(0,0)),None
    bx0,by0,bx1,by1=local_bounds
    return feathered.crop(local_bounds),(left+bx0,top+by0,left+bx1,top+by1)

class Document:
    def __init__(self, image, *, _take_ownership=False):
        if image.width * image.height > MAX_PIXELS:
            raise ValueError('Immagine oltre 320 megapixel.')
        self.size = image.size
        if _take_ownership and image.mode=='RGBA':
            image.load();pixels=image
        else:
            pixels=image.convert('RGBA')
            if not _take_ownership:pixels=pixels.copy()
        self.layers = [Layer('Foto',pixels)]
        self.active = 0
        self.selection = None
        # Keep a complete mask and document offset when the visible marquee
        # moves beyond the canvas. Existing selection tools still use the
        # clipped, canvas-sized ``selection`` image.
        self._selection_overflow = {}
        self.guides = {'horizontal': [], 'vertical': []}
        self.selection_revision = 0
        self.clipboard = None
        self.history = []
        self.revision = 0
        self.composition_revision = 0
        self._composite_cache = None
        self._composite_cache_revision = None

    @classmethod
    def from_owned_image(cls,image):
        """Build a document by taking ownership of a freshly decoded image buffer."""
        return cls(image,_take_ownership=True)

    @property
    def layer(self): return self.layers[self.active]

    def checkpoint(self):
        # Layer pixels are replaced, so snapshots can share their buffers safely.
        self.history.append(([replace(layer) for layer in self.layers],self.active,self.selection,self.size,
                             dict(self._selection_overflow)))
        self.history = self.history[-12:]

    def checkpoint_selection(self):
        """Save only selection state; later layer actions undo before this record."""
        self.history.append((None,self.active,self.selection,self.size,dict(self._selection_overflow)))
        self.history = self.history[-12:]

    def changed(self,composition=True,invalidate_composite=None,preserve_selection_overflow=False):
        if self.layers:
            saved=self._selection_overflow.get(self.layer.identity)
            if saved is not None and (saved[0] is not self.selection or
                                      (not composition and not preserve_selection_overflow)):
                self._selection_overflow.pop(self.layer.identity,None)
        self.revision += 1
        if composition:self.composition_revision += 1
        else:self.selection_revision += 1
        if invalidate_composite is None:invalidate_composite=composition
        if invalidate_composite:
            self._composite_cache=None
            self._composite_cache_revision=None

    def undo(self):
        if not self.history: return False
        snapshot=self.history.pop()
        if snapshot[0] is None:
            _,self.active,self.selection,self.size=snapshot[:4]
            self._selection_overflow=snapshot[4] if len(snapshot)>4 else {}
            self.changed(composition=False,preserve_selection_overflow=True)
            return True
        before=(self.size,tuple((layer.identity,id(layer.pixels),layer.x,layer.y,layer.visible,layer.opacity,
                                 layer.blend_mode,layer.lock_pixels,layer.lock_alpha,layer.lock_position,
                                 layer.group_id,layer.group_name,layer.group_visible,layer.clipped_to_below,
                                 json.dumps(layer.effects,sort_keys=True,separators=(',',':')))
                                for layer in self.layers))
        self.layers,self.active,self.selection,self.size = snapshot[:4]
        self._selection_overflow=snapshot[4] if len(snapshot)>4 else {}
        after=(self.size,tuple((layer.identity,id(layer.pixels),layer.x,layer.y,layer.visible,layer.opacity,
                                layer.blend_mode,layer.lock_pixels,layer.lock_alpha,layer.lock_position,
                                layer.group_id,layer.group_name,layer.group_visible,layer.clipped_to_below,
                                json.dumps(layer.effects,sort_keys=True,separators=(',',':')))
                               for layer in self.layers))
        self.changed(composition=before!=after,preserve_selection_overflow=True)
        return True

    def display_pixels(self,layer,pixels=None):
        pixels=layer.pixels if pixels is None else pixels
        if layer.opacity>=100: return pixels
        result=pixels.copy()
        result.putalpha(pixels.getchannel('A').point(lambda a:round(a*layer.opacity/100)))
        return result

    def _has_advanced_layers(self):
        return any(layer.blend_mode not in ('normal','',None) or layer.clipped_to_below or
                   not layer.group_visible or bool(getattr(layer,'effects',{})) for layer in self.layers)

    def _composite_advanced(self,box=None,layers=None):
        x0,y0,x1,y1=(0,0,*self.size) if box is None else tuple(map(int,box))
        width,height=max(0,x1-x0),max(0,y1-y0)
        canvas=Image.new('RGBA',(width,height),(0,0,0,0))
        clip_base=np.zeros((height,width),dtype=np.uint8)
        has_clip_base=False
        for layer in self.layers if layers is None else layers:
            styled=None;style_padding=0
            if getattr(layer,'effects',None):
                from layer_styles import render_layer_styles
                styled,style_padding=render_layer_styles(layer.pixels,layer.effects)
            source_x=layer.x-style_padding;source_y=layer.y-style_padding
            source_width=styled.width if styled is not None else layer.pixels.width
            source_height=styled.height if styled is not None else layer.pixels.height
            left=max(x0,source_x);top=max(y0,source_y)
            right=min(x1,source_x+source_width);bottom=min(y1,source_y+source_height)
            visible=layer.visible and layer.group_visible and layer.opacity>0 and right>left and bottom>top
            if not visible:
                if not layer.clipped_to_below:
                    clip_base.fill(0);has_clip_base=False
                continue
            local=(left-source_x,top-source_y,right-source_x,bottom-source_y)
            source_pixels=styled if styled is not None else layer.pixels
            source=self.display_pixels(layer,source_pixels.crop(local))
            px0,py0=left-x0,top-y0;px1,py1=right-x0,bottom-y0
            if layer.clipped_to_below:
                if not has_clip_base:continue
                alpha=np.asarray(source.getchannel('A'),dtype=np.uint16)
                alpha=((alpha*clip_base[py0:py1,px0:px1].astype(np.uint16)+127)//255).astype(np.uint8)
                source.putalpha(Image.fromarray(alpha))
            elif not layer.clipped_to_below:
                clip_base.fill(0)
                clip_base[py0:py1,px0:px1]=np.asarray(source.getchannel('A'))
                has_clip_base=True
            target=canvas.crop((px0,py0,px1,py1))
            _composite_blend(target,source,layer.blend_mode)
            canvas.paste(target,(px0,py0))
        return canvas

    def render_layer(self,layer=None,display=False):
        layer = self.layer if layer is None else layer
        canvas = Image.new('RGBA',self.size,(0,0,0,0))
        canvas.alpha_composite(self.display_pixels(layer) if display else layer.pixels,dest=(layer.x,layer.y))
        return canvas

    def has_cached_opaque_base_layer(self):
        width,height=self.size
        for layer in self.layers:
            if (not layer.visible or layer.opacity<100 or layer.x>0 or layer.y>0 or
                    layer.x+layer.pixels.width<width or layer.y+layer.pixels.height<height):continue
            cached=getattr(layer,'_alpha_info_cache',None)
            if cached is not None and cached[0]() is layer.pixels and cached[2]:return True
        return False

    def _opaque_covering_top_layer(self):
        if not self.layers:return None
        top=next((layer for layer in reversed(self.layers)
                  if layer.visible and layer.x<self.size[0] and layer.y<self.size[1] and
                  layer.x+layer.pixels.width>0 and layer.y+layer.pixels.height>0),None)
        if (top is not None and top.opacity>=100 and top.x==0 and top.y==0 and
                top.pixels.size==self.size and _layer_is_fully_opaque(top)):
            return top
        return None

    def composite_for_display(self):
        """Reuse an opaque full-canvas top layer as the display composite.

        The canvas only reads this image. Editing paths replace layer buffers or
        update them before scheduling a redraw, so the alias avoids a full RGBA
        copy while keeping the independent composite() contract for exports.
        """
        if self._has_advanced_layers():return self.composite()
        top=self._opaque_covering_top_layer()
        return top.pixels if top is not None else self.composite()

    def composite(self):
        if self._has_advanced_layers():
            signature=tuple((layer.identity,id(layer.pixels),layer.pixels.size,layer.x,layer.y,
                             layer.opacity,layer.visible,layer.blend_mode,layer.clipped_to_below,
                             layer.group_id,layer.group_visible,
                             json.dumps(getattr(layer,'effects',{}),sort_keys=True,separators=(',',':')))
                            for layer in self.layers)
            cached=self._composite_cache
            if (cached is not None and cached[0]==signature and
                    self._composite_cache_revision==self.composition_revision):
                return cached[3].copy()
            result=self._composite_advanced()
            self._composite_cache=(signature,1,{len(self.layers):result.copy()},result)
            self._composite_cache_revision=self.composition_revision
            return result.copy()
        top=self._opaque_covering_top_layer()
        if top is not None:
            self._composite_cache=None
            self._composite_cache_revision=None
            return top.pixels.copy()
        pixels=self.size[0]*self.size[1]*4
        capacity=COMPOSITE_CACHE_MAX_BYTES//pixels if pixels else 0
        # shortcut: small stacks or canvases over 32 MiB skip prefix caching; revisit if profiling shows those cases dominate.
        if len(self.layers)<8 or capacity<2:
            self._composite_cache=None
            self._composite_cache_revision=None
            canvas=Image.new('RGBA',self.size,(0,0,0,0))
            for layer in self.layers:
                if not layer.visible or not layer.opacity: continue
                if layer.x>=self.size[0] or layer.y>=self.size[1] or layer.x+layer.pixels.width<=0 or layer.y+layer.pixels.height<=0: continue
                bounds=_cached_layer_alpha_bbox(layer)
                if bounds is _ALPHA_BBOX_UNKNOWN or bounds==(0,0,*layer.pixels.size):
                    canvas.alpha_composite(self.display_pixels(layer),dest=(layer.x,layer.y));continue
                if bounds is None:continue
                left=max(0,layer.x+bounds[0]);top=max(0,layer.y+bounds[1])
                right=min(self.size[0],layer.x+bounds[2]);bottom=min(self.size[1],layer.y+bounds[3])
                if right<=left or bottom<=top:continue
                tile=layer.pixels.crop((left-layer.x,top-layer.y,right-layer.x,bottom-layer.y))
                canvas.alpha_composite(self.display_pixels(layer,tile),dest=(left,top))
            return canvas
        signature=tuple((layer.identity,id(layer.pixels),layer.pixels.size,layer.x,layer.y,layer.opacity,layer.visible) for layer in self.layers)
        chunk=max(1,(len(self.layers)+capacity-1)//capacity)
        cached=self._composite_cache
        if cached is not None and cached[0]==signature:
            self._composite_cache_revision=self.composition_revision
            return cached[3].copy()
        checkpoints={}
        start=0
        if cached is not None and cached[1]==chunk and len(cached[0])==len(signature):
            differences=[i for i,(old,new) in enumerate(zip(cached[0],signature)) if old!=new]
            if len(differences)==1:
                index=differences[0];old=cached[0][index];new=signature[index]
                if old[:6]==new[:6] and old[6]!=new[6]:
                    layer=self.layers[index];bounds=_layer_alpha_bbox(layer) if layer.opacity else None
                    box=(0,0,0,0) if bounds is None else (max(0,layer.x+bounds[0]),max(0,layer.y+bounds[1]),min(self.size[0],layer.x+bounds[2]),min(self.size[1],layer.y+bounds[3]))
                    area=max(0,box[2]-box[0])*max(0,box[3]-box[1])
                    if not area:
                        self._composite_cache=(signature,chunk,cached[2],cached[3]);self._composite_cache_revision=self.composition_revision;return cached[3].copy()
                    # shortcut: alpha bounds over half the canvas use prefix recomposition; revisit if profiling shows these layers dominate.
                    if area*2<=self.size[0]*self.size[1]:
                        # Rebuild only the affected patch, starting from the
                        # nearest cached prefix before the changed layer.
                        result=cached[3].copy()
                        boundary=(index//chunk)*chunk
                        checkpoints={point:image for point,image in cached[2].items() if point<=boundary}
                        start=max(checkpoints,default=0)
                        result.paste(self.composite_region(box,start,cached[2].get(start)),box[:2])
                        self._composite_cache=(signature,chunk,checkpoints,result);self._composite_cache_revision=self.composition_revision;return result.copy()
            first=differences[0] if differences else 0
            boundary=(first//chunk)*chunk
            checkpoints={index:image for index,image in cached[2].items() if index<=boundary}
            start=max(checkpoints,default=0)
        canvas=checkpoints[start].copy() if start in checkpoints else Image.new('RGBA',self.size,(0,0,0,0))
        for index in range(start,len(self.layers)):
            layer=self.layers[index]
            if layer.visible and layer.x<self.size[0] and layer.y<self.size[1] and layer.x+layer.pixels.width>0 and layer.y+layer.pixels.height>0:
                bounds=_cached_layer_alpha_bbox(layer)
                if bounds is _ALPHA_BBOX_UNKNOWN or bounds==(0,0,*layer.pixels.size):
                    canvas.alpha_composite(self.display_pixels(layer),dest=(layer.x,layer.y))
                elif bounds is not None:
                    left=max(0,layer.x+bounds[0]);top=max(0,layer.y+bounds[1])
                    right=min(self.size[0],layer.x+bounds[2]);bottom=min(self.size[1],layer.y+bounds[3])
                    if right>left and bottom>top:
                        tile=layer.pixels.crop((left-layer.x,top-layer.y,right-layer.x,bottom-layer.y))
                        canvas.alpha_composite(self.display_pixels(layer,tile),dest=(left,top))
            count=index+1
            if count%chunk==0:checkpoints[count]=canvas.copy()
        result=checkpoints.get(len(self.layers))
        if result is None:result=canvas.copy()
        self._composite_cache=(signature,chunk,checkpoints,result)
        self._composite_cache_revision=self.composition_revision
        return result.copy()

    def snapshot_for_composition(self):
        """Capture layer references for background composition without editing this document."""
        snapshot=copy.copy(self)
        snapshot.layers=list(self.layers)
        snapshot._composite_cache=None
        snapshot._composite_cache_revision=None
        return snapshot

    def composite_with_inserted_layers(self,layers,index):
        """Compose a prospective insertion on a shallow snapshot, leaving history and state intact."""
        layers=list(layers)
        if index<0 or index>len(self.layers):raise IndexError('Posizione di inserimento livelli non valida.')
        snapshot=self.snapshot_for_composition()
        snapshot.layers[index:index]=layers
        return snapshot.composite()

    def composite_with_inserted_layers_region(self,layers,index,base):
        """Prepare a prospective insertion by recomposing only its affected document region."""
        layers=list(layers)
        if index<0 or index>len(self.layers):raise IndexError('Posizione di inserimento livelli non valida.')
        if base.size!=self.size:raise ValueError('Il composito iniziale non corrisponde alle dimensioni del documento.')
        snapshot=self.snapshot_for_composition()
        snapshot.layers[index:index]=layers
        x0,y0,x1,y1=self.size[0],self.size[1],0,0
        for layer in layers:
            if not layer.visible or not layer.opacity:continue
            bounds,_=cache_layer_alpha_info(layer)
            if bounds is None:continue
            left=max(0,layer.x+bounds[0]);top=max(0,layer.y+bounds[1])
            right=min(self.size[0],layer.x+bounds[2]);bottom=min(self.size[1],layer.y+bounds[3])
            if right<=left or bottom<=top:continue
            x0=min(x0,left);y0=min(y0,top);x1=max(x1,right);y1=max(y1,bottom)
        result=base.copy()
        if x1>x0 and y1>y0:
            result.paste(snapshot.composite_region((x0,y0,x1,y1)),(x0,y0))
        return result

    def composite_region(self,box,start=0,base=None):
        x0,y0,x1,y1=box
        if self._has_advanced_layers():return self._composite_advanced(box)
        canvas=Image.new('RGBA',(x1-x0,y1-y0),(0,0,0,0)) if base is None else base.crop(box)
        for index in range(start,len(self.layers)):
            layer=self.layers[index]
            if not layer.visible or not layer.opacity: continue
            bounds=_cached_layer_alpha_bbox(layer)
            if bounds is _ALPHA_BBOX_UNKNOWN:
                if layer.x>=x1 or layer.y>=y1 or layer.x+layer.pixels.width<=x0 or layer.y+layer.pixels.height<=y0:continue
                tile=layer.pixels.crop((x0-layer.x,y0-layer.y,x1-layer.x,y1-layer.y))
                canvas.alpha_composite(self.display_pixels(layer,tile));continue
            if bounds is None:continue
            left=max(x0,layer.x+bounds[0]);top=max(y0,layer.y+bounds[1])
            right=min(x1,layer.x+bounds[2]);bottom=min(y1,layer.y+bounds[3])
            if right<=left or bottom<=top:continue
            tile=layer.pixels.crop((left-layer.x,top-layer.y,right-layer.x,bottom-layer.y))
            canvas.alpha_composite(self.display_pixels(layer,tile),dest=(left-x0,top-y0))
        return canvas

    def composite_region_from_changes(self,box,changed_indices,base_revision):
        """Recompose a damaged region from a valid prefix and advance the cache."""
        if self._has_advanced_layers():return self.composite_region(box)
        cached=self._composite_cache
        indices=tuple(sorted(set(changed_indices or ())))
        if cached is not None and self._composite_cache_revision==self.composition_revision:
            return cached[3].crop(box)
        if (cached is None or not indices or self._composite_cache_revision!=base_revision or
                len(cached[0])!=len(self.layers) or cached[1]<1):
            return self.composite_region(box)
        if any(index<0 or index>=len(self.layers) for index in indices):
            return self.composite_region(box)

        signature=list(cached[0])
        for index in indices:
            layer=self.layers[index]
            signature[index]=(layer.identity,id(layer.pixels),layer.pixels.size,layer.x,layer.y,layer.opacity,layer.visible)

        boundary=(indices[0]//cached[1])*cached[1]
        start=max((index for index in cached[2] if index<=boundary),default=0)
        base=cached[2].get(start)
        if start and base is None:
            return self.composite_region(box)

        region=self.composite_region(box,start,base)
        cached_result=cached[3]
        cached_result.paste(region,box[:2])
        checkpoints={index:image for index,image in cached[2].items() if index<=start}
        self._composite_cache=(tuple(signature),cached[1],checkpoints,cached_result)
        self._composite_cache_revision=self.composition_revision
        return region

    def crop(self,box,checkpoint=True):
        x0,y0,x1,y1=map(int,box)
        if x1<=x0 or y1<=y0: raise ValueError('Il riquadro deve avere larghezza e altezza positive.')
        if (x1-x0)*(y1-y0)>MAX_PIXELS: raise ValueError('La nuova tela supera 320 megapixel.')
        width,height=self.size
        if checkpoint:self.checkpoint()
        for layer in self.layers:
            # Only existing canvas pixels move into the new canvas. Areas
            # added outside its former bounds must remain transparent.
            left=max(x0,0,layer.x);top=max(y0,0,layer.y)
            right=min(x1,width,layer.x+layer.pixels.width);bottom=min(y1,height,layer.y+layer.pixels.height)
            if right<=left or bottom<=top:
                layer.pixels=Image.new('RGBA',(1,1),(0,0,0,0));layer.x=layer.y=0
            else:
                layer.pixels=layer.pixels.crop((left-layer.x,top-layer.y,right-layer.x,bottom-layer.y))
                layer.x=left-x0;layer.y=top-y0
        if self.selection is not None: self.selection=self.selection.crop((x0,y0,x1,y1))
        self._selection_overflow.clear()
        self.size=(x1-x0,y1-y0);self.changed()

    def selection_area(self):
        if self.selection is None: raise ValueError('Seleziona prima unÃ¢â‚¬â„¢area con lÃ¢â‚¬â„¢IA o il laccio.')
        area = self.selection
        if area.getbbox() is None: raise ValueError('La selezione ÃƒÂ¨ vuota.')
        return area

    def delete(self):
        return self.delete_layers([self.active],{self.active:self.selection_area()})

    def delete_layers(self,indices,masks):
        """Erase selected pixels on several layers as one undoable edit."""
        indices=sorted(set(int(index) for index in indices))
        if any(index<0 or index>=len(self.layers) for index in indices):
            raise ValueError('Selezione livelli non valida.')
        updates=[];count=0;has_selection=False;bounds_cache={}
        for index in indices:
            area=masks.get(index)
            if area is None:continue
            if area.size!=self.size or area.mode!='L':raise ValueError('La selezione non corrisponde alla tela.')
            key=id(area)
            if key not in bounds_cache: bounds_cache[key]=area.getbbox()
            bounds=bounds_cache[key]
            if bounds is None:continue
            has_selection=True;layer=self.layers[index]
            if layer.lock_pixels or layer.lock_alpha:
                raise ValueError(f'Il livello «{layer.name}» è bloccato e non può essere cancellato.')
            left=max(bounds[0],layer.x);top=max(bounds[1],layer.y)
            right=min(bounds[2],layer.x+layer.pixels.width);bottom=min(bounds[3],layer.y+layer.pixels.height)
            if right<=left or bottom<=top:continue
            local=area.crop((left,top,right,bottom))
            box=(left-layer.x,top-layer.y,right-layer.x,bottom-layer.y)
            data=np.array(layer.pixels.crop(box))
            coverage=np.asarray(local,dtype=np.uint8)
            from vulkan_accel import apply_alpha_mask
            accelerated=apply_alpha_mask(data,coverage,erase=True,rounding='nearest')
            if accelerated is None:
                alpha=data[:,:,3].astype(np.uint16)
                coverage16=coverage.astype(np.uint16)
                remaining=((alpha*(255-coverage16)+127)//255).astype(np.uint8)
                selected=(remaining!=data[:,:,3]) | ((coverage16==255) & np.any(data!=0,axis=2))
                changed=int(selected.sum())
                if changed:
                    data[:,:,3]=remaining;data[data[:,:,3]==0]=0
            else:
                data,changed=accelerated
            if not changed:continue
            count+=changed
            pixels=layer.pixels.copy();pixels.paste(Image.fromarray(data),box[:2])
            updates.append((index,pixels))
        if not has_selection:raise ValueError('Crea prima una selezione di pixel con il laccio o la selezione IA.')
        if not updates:return 0
        self.checkpoint()
        for index,pixels in updates:self.layers[index].pixels=pixels
        self.changed()
        return count

    def apply_mask(self,mask,corrected_rgb=None):
        layer = self.layer
        if layer.lock_pixels or layer.lock_alpha:
            raise ValueError(f'Il livello «{layer.name}» è bloccato e non può applicare una maschera.')
        box = (layer.x,layer.y,layer.x+layer.pixels.width,layer.y+layer.pixels.height)
        self.checkpoint()
        image = layer.pixels.copy()
        image.putalpha(ImageChops.multiply(image.getchannel('A'),mask.crop(box)))
        data = np.array(image)
        if corrected_rgb is not None:
            corrected = np.asarray(corrected_rgb.convert('RGB').crop(box))
            data[:,:,:3] = corrected
        data[data[:,:,3]==0] = 0
        self.checkpoint()
        layer.pixels = Image.fromarray(data)
        self.changed()

    def copy(self):
        area=self.selection_area();bounds=area.getbbox();layer=self.layer
        left=max(bounds[0],layer.x);top=max(bounds[1],layer.y)
        right=min(bounds[2],layer.x+layer.pixels.width);bottom=min(bounds[3],layer.y+layer.pixels.height)
        if right<=left or bottom<=top:raise ValueError('Nel livello attivo non ci sono pixel visibili in questa selezione.')
        local=(left-layer.x,top-layer.y,right-layer.x,bottom-layer.y)
        pixels=layer.pixels.crop(local)
        pixels.putalpha(ImageChops.multiply(pixels.getchannel('A'),area.crop((left,top,right,bottom))))
        bbox=pixels.getchannel('A').getbbox()
        if bbox is None:raise ValueError('Nel livello attivo non ci sono pixel visibili in questa selezione.')
        data=np.array(pixels.crop(bbox));data[data[:,:,3]==0]=0
        self.clipboard=Clipboard(Image.fromarray(data),left+bbox[0],top+bbox[1])
        return self.clipboard

    def cut(self):
        self.copy()
        return self.delete()

    def take_colors(self,source_index,max_distance=10):
        """Copy nearest visible source RGB into selected visible target pixels."""
        from scipy.ndimage import distance_transform_edt
        source_index=int(source_index);max_distance=int(max_distance)
        if not 0<=source_index<len(self.layers): raise ValueError('Livello sorgente non valido.')
        if source_index==self.active: raise ValueError('Scegli un livello diverso da quello attivo.')
        if max_distance<0: raise ValueError('La distanza deve essere almeno zero.')
        selected=np.asarray(self.selection_area())>0
        donor=np.asarray(self.render_layer(self.layers[source_index]))
        valid=donor[:,:,3]>0
        if not valid.any(): raise ValueError('Il livello sorgente non contiene pixel visibili sulla tela.')
        distance,indices=distance_transform_edt(~valid,return_indices=True)
        layer=self.layer
        if layer.lock_pixels:raise ValueError(f'Il livello «{layer.name}» è bloccato.')
        # Limit edits to the canvas overlap, respecting both layer offsets.
        x0,y0=max(0,layer.x),max(0,layer.y)
        x1,y1=min(self.size[0],layer.x+layer.pixels.width),min(self.size[1],layer.y+layer.pixels.height)
        if x1<=x0 or y1<=y0: return 0
        data=np.array(layer.pixels)
        local=data[y0-layer.y:y1-layer.y,x0-layer.x:x1-layer.x]
        use=selected[y0:y1,x0:x1] & (distance[y0:y1,x0:x1]<=max_distance) & (local[:,:,3]>0)
        sampled=donor[indices[0,y0:y1,x0:x1],indices[1,y0:y1,x0:x1],:3]
        use &= np.any(local[:,:,:3]!=sampled,axis=2)
        count=int(use.sum())
        if count:
            self.checkpoint()
            local[:,:,:3][use]=sampled[use]
            layer.pixels=Image.fromarray(data);self.changed()
        return count

    def visible_selection(self):
        self.checkpoint_selection()
        self.selection=self.render_layer().getchannel('A')
        self.changed(composition=False)

    def magic_selection(self,point,tolerance=32,contiguous=True,mode='replace',checkpoint=True,feather=0,
                        falloff=None,metric='rgb',criteria=('r','g','b'),feather_intensity=100,
                        reference_limit=0,sample_reference=True,feather_sharpness=0):
        import cv2
        from engine import combine_selection
        x,y=map(int,point)
        if not (0<=x<self.size[0] and 0<=y<self.size[1]):return
        layer=self.layer;key=(id(layer.pixels),layer.x,layer.y,self.size,self.composition_revision)
        if getattr(self,'_wand_source',None) is None or self._wand_source[0]!=key:
            layer_pixels=np.asarray(layer.pixels if layer.x==0 and layer.y==0 and layer.pixels.size==self.size else self.render_layer())
            self._wand_source=(key,layer.pixels,layer_pixels,None);self._wand_match=None
        _,_,layer_pixels,visible_pixels=self._wand_source
        pixels=layer_pixels;source_kind='layer'
        if layer_pixels[y,x,3]==0:
            if visible_pixels is None:
                visible_pixels=np.asarray(self.composite_for_display())
                self._wand_source=(key,layer.pixels,layer_pixels,visible_pixels)
            if visible_pixels[y,x,3]>0:
                pixels=visible_pixels;source_kind='composite'
        seed=tuple(int(v) for v in pixels[y,x,:3]);opaque=pixels[y,x,3]>0;tolerance=max(0,min(255,int(tolerance)))
        references=()
        if reference_limit and falloff is not None:
            if mode!='replace':
                references=getattr(self.selection,'_wand_colors',())[:reference_limit]
            if opaque and sample_reference and mode!='subtract' and len(references)<reference_limit:
                references+= (seed,)
        match_key=(source_kind,seed if opaque else None,tolerance,bool(contiguous),falloff,metric,criteria,references)
        cached=getattr(self,'_wand_match',None)
        cached_bounds=cached[2] if cached is not None else None
        cached_hit=(cached is not None and cached[0]==match_key and cached_bounds is not None and
                    cached_bounds[0]<=x<cached_bounds[2] and cached_bounds[1]<=y<cached_bounds[3] and
                    cached[1].getpixel((x-cached_bounds[0],y-cached_bounds[1]))>0)
        if cached_hit:
            mask,mask_bounds=cached[1],cached[2]
        elif opaque and (falloff is not None or criteria!=('r','g','b')):
            strength=None if falloff is None else max(0,min(100,float(falloff)))
            mask,mask_bounds=_weighted_wand(pixels,x,y,tolerance,strength,metric,contiguous,criteria,references)
            self._wand_match=(match_key,mask,mask_bounds)
            self._wand_feather_cache=None
        else:
            if not opaque:lo,hi=(0,0,0,0),(255,255,255,0)
            else:lo,hi=tuple(max(0,v-tolerance) for v in seed)+(1,),tuple(min(255,v+tolerance) for v in seed)+(255,)
            if contiguous:mask,mask_bounds=_magic_component_mask(pixels,x,y,lo,hi,return_bounds=True,cropped=True)
            else:
                full_mask=Image.fromarray(cv2.inRange(pixels,lo,hi));mask_bounds=full_mask.getbbox()
                full_bounds=(0,0,*self.size)
                if mask_bounds is None:mask=Image.new('L',(0,0))
                elif mask_bounds==full_bounds:mask=full_mask
                else:mask=full_mask.crop(mask_bounds)
                self._wand_match=(match_key,mask,mask_bounds)
                self._wand_feather_cache=None
        radius=max(0.0,float(feather))
        if (radius>0 or feather_sharpness) and mask_bounds is not None:
            feather_key=(radius,feather_intensity,feather_sharpness)
            feather_cache=getattr(self,'_wand_feather_cache',None)
            if feather_cache is not None and feather_cache[0] is mask and feather_cache[1]==feather_key:
                mask,mask_bounds=feather_cache[2],feather_cache[3]
            else:
                source_mask=mask
                mask,mask_bounds=_feather_mask_patch(mask,mask_bounds,self.size,radius,feather_intensity,feather_sharpness)
                self._wand_feather_cache=(source_mask,feather_key,mask,mask_bounds)
        applied=getattr(self,'_wand_applied',None)
        refs_changed=getattr(self.selection,'_wand_colors',())!=references
        if not refs_changed and applied is not None and applied[0] is mask and applied[1]==mode and applied[2] is self.selection:return False
        patch_in_place=False
        # Later samples in one drag already have an undo checkpoint; patch small regions in place
        # and bump selection_revision so the cached outline and preview are rebuilt.
        if self.selection is None and mode in ('replace','add'):
            if mask_bounds==(0,0,*self.size):result=mask.copy()
            else:
                result=Image.new('L',self.size,0)
                if mask_bounds is not None:result.paste(mask,mask_bounds[:2])
        elif self.selection is not None and mode in ('add','subtract') and mask_bounds is not None:
            bounds=mask_bounds
            previous=self.selection.crop(bounds);region=mask
            patch=(ImageChops.lighter(previous,region) if mode=='add'
                   else ImageChops.darker(previous,ImageChops.invert(region)))
            if not refs_changed and ImageChops.difference(patch,previous).getbbox() is None:
                self._wand_applied=(mask,mode,self.selection);return False
            if checkpoint:
                result=self.selection.copy();result.paste(patch,bounds[:2])
            else:
                self.selection.paste(patch,bounds[:2]);result=self.selection;patch_in_place=True
        elif self.selection is not None and mode in ('add','subtract') and mask_bounds is None:
            self._wand_applied=(mask,mode,self.selection);return False
        elif mode=='subtract' and self.selection is None:return False
        else:
            full_mask=Image.new('L',self.size,0)
            if mask_bounds is not None:full_mask.paste(mask,mask_bounds[:2])
            result=combine_selection(self.selection,full_mask,mode,bounds=mask_bounds)
            if result is None:return False
            if self.selection is not None:
                if mode in ('add','subtract'):
                    bounds=mask_bounds
                    unchanged=(bounds is None or
                               ImageChops.difference(result.crop(bounds),self.selection.crop(bounds)).getbbox() is None)
                else:unchanged=ImageChops.difference(result,self.selection).getbbox() is None
                if unchanged and not refs_changed:
                    self._wand_applied=(mask,mode,self.selection);return False
        if checkpoint:self.checkpoint_selection()
        if not patch_in_place:self.selection=result
        if self.selection is not None:self.selection._wand_colors=references
        self.changed(composition=False);self._wand_applied=(mask,mode,self.selection)
        key=(id(layer.pixels),layer.x,layer.y,self.size,self.composition_revision)
        self._wand_source=(key,layer.pixels,layer_pixels,visible_pixels)
        return True

    def selection_extent(self):
        """Return the un-clipped selection mask and its document-space offset."""
        if self.selection is None:return None,(0,0)
        saved=self._selection_overflow.get(self.layer.identity)
        if saved is not None and saved[0] is self.selection:
            return saved[1],saved[2]
        return self.selection,(0,0)

    def translate_selection(self,dx,dy,source=None,checkpoint=True,source_offset=None):
        """Move the marquee without discarding mask pixels beyond canvas edges."""
        if self.selection is None:raise ValueError('Crea prima una selezione.')
        dx,dy=int(dx),int(dy)
        if source is None:
            source,base_offset=self.selection_extent()
        else:
            base_offset=(0,0) if source_offset is None else source_offset
        offset=(int(base_offset[0])+dx,int(base_offset[1])+dy)
        if offset==(0,0):translated=source
        else:
            translated=source.transform(source.size,Image.Transform.AFFINE,
                (1,0,-offset[0],0,1,-offset[1]),resample=Image.Resampling.NEAREST,fillcolor=0)
        current_source,current_offset=self.selection_extent()
        same_mask=ImageChops.difference(translated,self.selection).getbbox() is None
        if same_mask and current_source is source and current_offset==offset:return False
        if checkpoint:self.checkpoint_selection()
        self.selection=translated
        self.changed(composition=False,preserve_selection_overflow=True)
        if offset==(0,0):self._selection_overflow.pop(self.layer.identity,None)
        else:self._selection_overflow[self.layer.identity]=(translated,source,offset)
        return True

    def move_selected_pixels(self,dx,dy,source_mask,source_offset,base_pixels,base_origin,checkpoint=True):
        """Cut selected coverage from a layer and move it, retaining off-canvas pixels."""
        layer=self.layer;dx,dy=int(dx),int(dy)
        if layer.lock_pixels or layer.lock_alpha or layer.lock_position:
            raise ValueError(f'Il livello «{layer.name}» è bloccato per lo spostamento dei pixel.')
        base_x,base_y=map(int,base_origin)
        if dx==0 and dy==0:
            if layer.pixels is base_pixels and (layer.x,layer.y)==(base_x,base_y):return False
            layer.pixels=base_pixels;layer.x,layer.y=base_x,base_y;self.changed();return True
        if source_mask is None:raise ValueError('Crea prima una selezione.')
        selection_box=source_mask.getbbox()
        if selection_box is None:return False
        offset_x,offset_y=map(int,source_offset)
        left=max(base_x,selection_box[0]+offset_x)
        top=max(base_y,selection_box[1]+offset_y)
        right=min(base_x+base_pixels.width,selection_box[2]+offset_x)
        bottom=min(base_y+base_pixels.height,selection_box[3]+offset_y)
        if right<=left or bottom<=top:return False
        mask_box=(left-offset_x,top-offset_y,right-offset_x,bottom-offset_y)
        coverage=np.asarray(source_mask.crop(mask_box),dtype=np.uint16)
        if not coverage.any():return False
        pixels=np.asarray(base_pixels,dtype=np.uint8).copy()
        px0,py0=left-base_x,top-base_y;px1,py1=right-base_x,bottom-base_y
        original=pixels[py0:py1,px0:px1].copy()
        alpha=original[:,:,3].astype(np.uint16)
        selected_alpha=((alpha*coverage+127)//255).astype(np.uint8)
        remaining_alpha=((alpha*(255-coverage)+127)//255).astype(np.uint8)
        if not selected_alpha.any():return False
        pixels[py0:py1,px0:px1,3]=remaining_alpha
        moving=original.copy();moving[:,:,3]=selected_alpha
        yy,xx=np.nonzero(selected_alpha)
        local_x0,local_x1=int(xx.min()),int(xx.max())+1
        local_y0,local_y1=int(yy.min()),int(yy.max())+1
        patch=Image.fromarray(moving[local_y0:local_y1,local_x0:local_x1])
        patch_x=left+local_x0+dx;patch_y=top+local_y0+dy
        target_box=(patch_x,patch_y,patch_x+patch.width,patch_y+patch.height)
        old_box=(base_x,base_y,base_x+base_pixels.width,base_y+base_pixels.height)
        union=(min(old_box[0],target_box[0]),min(old_box[1],target_box[1]),
               max(old_box[2],target_box[2]),max(old_box[3],target_box[3]))
        width,height=union[2]-union[0],union[3]-union[1]
        if width<=0 or height<=0 or width*height>MAX_PIXELS:
            raise ValueError(f'Lo spostamento supera il limite di {MAX_PIXELS:,} pixel per livello.')
        result=Image.new('RGBA',(width,height))
        result.alpha_composite(Image.fromarray(pixels),dest=(base_x-union[0],base_y-union[1]))
        result.alpha_composite(patch,dest=(patch_x-union[0],patch_y-union[1]))
        if checkpoint:self.checkpoint()
        layer.pixels=result;layer.x,layer.y=union[:2];self.changed()
        return True

    def feather_selection(self,radius,checkpoint=True,intensity=100,sharpness=0):
        if self.selection is None: raise ValueError('Crea prima una selezione.')
        radius=float(radius)
        if radius<0: raise ValueError('La sfumatura non puÃƒÂ² essere negativa.')
        if radius==0 and not sharpness:return
        result=_feather_mask(self.selection,radius,intensity,sharpness)
        if hasattr(self.selection,'_wand_colors'):result._wand_colors=self.selection._wand_colors
        if checkpoint:self.checkpoint_selection()
        self.selection=result;self.changed(composition=False)

    def resize_selection(self,pixels,flatten=False):
        """Euclidean morphology with fractional coverage between pixel distances."""
        import math
        from scipy.ndimage import distance_transform_edt
        if self.selection is None: raise ValueError('Seleziona prima unÃ¢â‚¬â„¢area.')
        pixels=float(pixels)
        if not math.isfinite(pixels): raise ValueError('Inserisci una distanza valida.')
        if pixels==0: return
        if not flatten:
            from selection_morphology import resize_weighted_selection
            mask=resize_weighted_selection(self.selection,pixels)
            if ImageChops.difference(mask,self.selection).getbbox() is None:return
            self.checkpoint_selection();self.selection=mask;self.changed(composition=False);return
        source=np.asarray(self.selection)
        selected=source>=128
        # Very faint selections must still be editable.
        if not selected.any(): selected=source>0
        if not selected.any(): return
        magnitude=abs(pixels)
        lower=math.floor(magnitude);fraction=magnitude-lower
        if pixels>0:
            distance=distance_transform_edt(~selected)
            def at(amount): return source if amount==0 else (distance<=amount).astype(np.uint8)*255
        else:
            distance=distance_transform_edt(np.pad(selected,1))[1:-1,1:-1]
            def at(amount): return source if amount==0 else (distance>amount).astype(np.uint8)*255
        if fraction:
            mask=np.rint(at(lower).astype(np.float32)*(1-fraction)+at(lower+1).astype(np.float32)*fraction).astype(np.uint8)
        else: mask=at(lower)
        self.checkpoint_selection();self.selection=Image.fromarray(mask);self.changed(composition=False)

    def paste(self,new_layer=True):
        if self.clipboard is None: raise ValueError('Prima copia o taglia una selezione.')
        self.checkpoint()
        clip = self.clipboard
        if new_layer:
            self.active += 1
            self.layers.insert(self.active,Layer('Selezione incollata',clip.pixels.copy(),clip.x,clip.y))
        else:
            layer = self.layer
            x,y = min(layer.x,clip.x),min(layer.y,clip.y)
            right = max(layer.x+layer.pixels.width,clip.x+clip.pixels.width)
            bottom = max(layer.y+layer.pixels.height,clip.y+clip.pixels.height)
            if (right-x)*(bottom-y)>MAX_PIXELS:
                self.history.pop()
                raise ValueError('Il livello risultante supera 320 megapixel. Incolla in un nuovo livello.')
            pixels = Image.new('RGBA',(right-x,bottom-y),(0,0,0,0))
            pixels.alpha_composite(layer.pixels,dest=(layer.x-x,layer.y-y))
            pixels.alpha_composite(clip.pixels,dest=(clip.x-x,clip.y-y))
            layer.pixels,layer.x,layer.y = pixels,x,y
        self.selection = None
        self.changed()

    def new_layer(self):
        self.checkpoint()
        self.active += 1
        self.layers.insert(self.active,Layer('Livello vuoto',Image.new('RGBA',self.size,(0,0,0,0))))
        self.changed()

    def add_layers(self,layers):
        layers=list(layers)
        if not layers:return []
        if any(not isinstance(layer,Layer) for layer in layers):
            raise TypeError('I livelli importati devono essere oggetti Layer.')
        self.checkpoint()
        index=self.active+1
        self.layers[index:index]=layers
        self.active=index+len(layers)-1
        self.selection=None
        self.changed()
        return [layer.identity for layer in layers]

    def duplicate_layers(self,indices):
        selected=set(int(index) for index in indices)
        if not selected:return []
        if any(index<0 or index>=len(self.layers) for index in selected):
            raise ValueError('Selezione livelli non valida.')
        self.checkpoint()
        layers=[];copies=[];active=None
        used_names={layer.name.casefold() for layer in self.layers}
        for index,layer in enumerate(self.layers):
            layers.append(layer)
            if index in selected:
                duplicate_name=self._next_duplicate_name(layer.name,used_names)
                used_names.add(duplicate_name.casefold())
                duplicate=replace(layer,name=duplicate_name,pixels=layer.pixels.copy(),identity=uuid.uuid4().hex)
                layers.append(duplicate);copies.append(duplicate.identity)
                if index==self.active:active=len(layers)-1
        self.layers=layers
        self.active=active if active is not None else next(i for i,layer in enumerate(layers) if layer.identity==copies[-1])
        self.selection=None;self.changed()
        return copies

    @staticmethod
    def _next_duplicate_name(name,used_names):
        match=re.fullmatch(r'(.*?) copia(?: (\d+))?',str(name).strip(),flags=re.IGNORECASE)
        base=(match.group(1).rstrip() if match else str(name).strip()) or 'Livello'
        stem=f'{base} copia'
        existing=[]
        pattern=re.compile(rf'^{re.escape(stem)}(?: (\d+))?$',flags=re.IGNORECASE)
        for used in used_names:
            found=pattern.fullmatch(str(used).strip())
            if found:existing.append(int(found.group(1) or 1))
        if not existing:return stem
        return f'{stem} {max(existing)+1}'

    def transform_layers(self,indices,operation):
        if operation not in LAYER_TRANSFORMS:raise ValueError('Trasformazione non valida.')
        indices=sorted(set(int(index) for index in indices))
        if not indices:return {}
        if any(index<0 or index>=len(self.layers) for index in indices):
            raise ValueError('Selezione livelli non valida.')
        layers=[self.layers[index] for index in indices]
        locked=next((layer for layer in layers if layer.lock_pixels or layer.lock_alpha or layer.lock_position),None)
        if locked is not None:
            reason='posizione' if locked.lock_position else 'pixel o trasparenza'
            raise ValueError(f'Il livello «{locked.name}» è bloccato per {reason} e non può essere trasformato.')
        left=min(layer.x for layer in layers);top=min(layer.y for layer in layers)
        right=max(layer.x+layer.pixels.width for layer in layers)
        bottom=max(layer.y+layer.pixels.height for layer in layers)
        width,height=right-left,bottom-top
        new_left=left+round((width-height)/2);new_top=top+round((height-width)/2)
        updates=[];changes={}
        for layer in layers:
            x,y=layer.x,layer.y;w,h=layer.pixels.size
            if operation=='flip_horizontal':nx,ny=left+right-x-w,y
            elif operation=='flip_vertical':nx,ny=x,top+bottom-y-h
            elif operation=='rotate_cw':nx,ny=new_left+height-(y-top)-h,new_top+x-left
            else:nx,ny=new_left+y-top,new_top+width-(x-left)-w
            pixels=layer.pixels.transpose(LAYER_TRANSFORMS[operation])
            changes[layer.identity]=((x,y,x+w,y+h),(nx,ny))
            updates.append((layer,pixels,nx,ny))
        selected=self.selection
        if self.layer.identity in changes:
            box,position=changes[self.layer.identity]
            selected=transform_selection(selected,box,position,operation,self.size)
        self.checkpoint()
        for layer,pixels,x,y in updates:layer.pixels,layer.x,layer.y=pixels,x,y
        self.selection=selected;self.changed()
        return changes

    def remove_selected_layers(self,indices):
        selected=set(int(index) for index in indices)
        if not selected or not all(0<=index<len(self.layers) for index in selected): return
        self.checkpoint()
        position=sum(index not in selected for index in range(self.active))
        self.layers=[layer for index,layer in enumerate(self.layers) if index not in selected]
        if not self.layers: self.layers=[Layer('Livello vuoto',Image.new('RGBA',self.size,(0,0,0,0)))]
        self.active=min(position,len(self.layers)-1);self.changed()

    def remove_layer(self):
        self.checkpoint()
        self.layers.pop(self.active)
        if not self.layers: self.layers.append(Layer('Livello vuoto',Image.new('RGBA',self.size,(0,0,0,0))))
        self.active = min(self.active,len(self.layers)-1)
        self.changed()

    def toggle_visible(self):
        self.checkpoint();self.layer.visible=not self.layer.visible;self.changed(invalidate_composite=False)

    def group_layers(self,indices,name='Gruppo'):
        indices=sorted(set(int(index) for index in indices))
        if len(indices)<2:raise ValueError('Seleziona almeno due livelli da raggruppare.')
        if any(index<0 or index>=len(self.layers) for index in indices):raise ValueError('Selezione livelli non valida.')
        name=str(name).strip() or 'Gruppo'
        self.checkpoint();group_id=uuid.uuid4().hex
        for index in indices:
            layer=self.layers[index]
            layer.group_id=group_id;layer.group_name=name;layer.group_visible=True
        self.changed(composition=False)
        return group_id

    def group_indices(self,group_id):
        if not group_id:return []
        return [index for index,layer in enumerate(self.layers) if layer.group_id==group_id]

    def ungroup_layers(self,indices):
        group_ids={self.layers[int(index)].group_id for index in indices
                   if 0<=int(index)<len(self.layers) and self.layers[int(index)].group_id}
        if not group_ids:return False
        self.checkpoint()
        for layer in self.layers:
            if layer.group_id in group_ids:
                layer.group_id='';layer.group_name='';layer.group_visible=True
        self.changed(composition=False)
        return True

    def set_group_visible(self,group_id,visible):
        indices=self.group_indices(group_id)
        if not indices:return False
        visible=bool(visible)
        if all(self.layers[index].group_visible==visible for index in indices):return False
        self.checkpoint()
        for index in indices:self.layers[index].group_visible=visible
        self.changed()
        return True

    def reorder(self,up=True):
        target=self.active+(1 if up else -1)
        if not 0 <= target < len(self.layers): return
        self.checkpoint()
        self.layers[self.active],self.layers[target]=self.layers[target],self.layers[self.active]
        self.active=target;self.changed()

    def move(self,dx,dy):
        if self.layer.lock_position:raise ValueError(f'Il livello «{self.layer.name}» ha la posizione bloccata.')
        self.layer.x += int(dx);self.layer.y += int(dy);self.changed()

    def merge_down(self):
        if self.active==0: raise ValueError('Non esiste un livello sottostante.')
        top,bottom=self.layer,self.layers[self.active-1]
        if not top.visible or not bottom.visible:
            raise ValueError('Rendi visibili entrambi i livelli prima di unirli.')
        self.checkpoint()
        pixels=(self._composite_advanced(layers=[bottom,top]) if self._has_advanced_layers()
                else self.render_layer(bottom,display=True))
        if not self._has_advanced_layers():pixels.alpha_composite(self.render_layer(top,display=True))
        merged=Layer(bottom.name,pixels)
        self.layers[self.active-1:self.active+1]=[merged];self.active-=1;self.changed()

    def merge_up(self):
        if self.active>=len(self.layers)-1: raise ValueError('Non esiste un livello sopra.')
        bottom,top=self.layer,self.layers[self.active+1]
        if not bottom.visible or not top.visible:
            raise ValueError('Rendi visibili entrambi i livelli prima di unirli.')
        self.checkpoint()
        pixels=(self._composite_advanced(layers=[bottom,top]) if self._has_advanced_layers()
                else self.render_layer(bottom,display=True))
        if not self._has_advanced_layers():pixels.alpha_composite(self.render_layer(top,display=True))
        merged=Layer(bottom.name,pixels)
        self.layers[self.active:self.active+2]=[merged];self.changed()

    def merge_selected(self,indices):
        indices=sorted(set(int(index) for index in indices))
        if len(indices)<2: raise ValueError('Seleziona almeno due livelli con Ctrl.')
        if not all(0<=index<len(self.layers) for index in indices): raise ValueError('Selezione livelli non valida.')
        if any(not self.layers[index].visible for index in indices): raise ValueError('Rendi visibili tutti i livelli selezionati prima di unirli.')
        selected_layers=[self.layers[index] for index in indices]
        if any(layer.clipped_to_below for layer in selected_layers):
            for index in indices:
                if self.layers[index].clipped_to_below and index>0 and index-1 not in indices:
                    raise ValueError('Seleziona anche il livello base prima di unire un livello ritagliato.')
        if any(layer.blend_mode not in ('normal','',None) or layer.clipped_to_below or
               not layer.group_visible for layer in selected_layers):
            pixels=self._composite_advanced(layers=selected_layers)
        else:
            pixels=Image.new('RGBA',self.size,(0,0,0,0))
            for layer in selected_layers:pixels.alpha_composite(self.render_layer(layer,display=True))
        self.checkpoint();highest=indices[-1];selected=set(indices)
        position=sum(index not in selected for index in range(highest))
        remaining=[layer for index,layer in enumerate(self.layers) if index not in selected]
        remaining.insert(position,Layer('Livelli selezionati uniti',pixels))
        self.layers=remaining;self.active=position;self.changed()

    def merge_visible(self):
        indices=[i for i,layer in enumerate(self.layers) if layer.visible]
        if len(indices)<2: raise ValueError('Servono almeno due livelli visibili.')
        # Hidden layers between visible layers would change ordering if later shown.
        if any(not self.layers[i].visible for i in range(indices[0],indices[-1]+1)):
            raise ValueError('I livelli visibili devono essere consecutivi. Riordina prima i livelli nascosti.')
        pixels=self.composite();self.checkpoint()
        self.layers[indices[0]:indices[-1]+1]=[Layer('Livelli uniti',pixels)]
        self.active=indices[0];self.changed()

    def adjusted_pixels(self,brightness=0,contrast=0,vibrance=0,red=0,green=0,blue=0,balance=None,preserve_luminosity=True,tonal_adjustments=None,preview_max=None):
        if self.layer.lock_pixels:raise ValueError(f'Il livello «{self.layer.name}» è bloccato.')
        source=self.layer.pixels
        if preview_max and max(source.size)>preview_max:
            factor=preview_max/max(source.size);source=source.resize(tuple(max(1,round(v*factor)) for v in source.size),Image.Resampling.BILINEAR)
        data=np.array(source)
        rgb=data[:,:,:3].astype(np.float32)/255
        rgb=np.clip(rgb+float(brightness)/100,0,1)
        factor=2**(float(contrast)/50)
        rgb=np.clip((rgb-.5)*factor+.5,0,1)
        saturation=rgb.max(axis=2)-rgb.min(axis=2)
        gray=(rgb[:,:,0]*.2126+rgb[:,:,1]*.7152+rgb[:,:,2]*.0722)[:,:,None]
        amount=float(vibrance)/100
        gain=1+amount*(1-saturation[:,:,None]) if amount>=0 else 1+amount
        rgb=np.clip(gray+(rgb-gray)*gain,0,1)
        rgb=np.clip(rgb+np.array([red,green,blue],dtype=np.float32)/100,0,1)
        if balance:
            luminance=rgb[:,:,0]*.2126+rgb[:,:,1]*.7152+rgb[:,:,2]*.0722
            shadows=np.clip((.5-luminance)/.5,0,1)
            highlights=np.clip((luminance-.5)/.5,0,1)
            midtones=1-shadows-highlights
            shifted=rgb.copy()
            for name,weight in [('Ombre',shadows),('Mezzitoni',midtones),('Luci',highlights)]:
                shifted+=weight[:,:,None]*np.asarray(balance.get(name,[0,0,0]),dtype=np.float32)/100
            if preserve_luminosity:
                # Restore weighted luminance, then compress chroma to fit the gamut.
                new_y=shifted[:,:,0]*.2126+shifted[:,:,1]*.7152+shifted[:,:,2]*.0722
                chroma=shifted-new_y[:,:,None]
                y=luminance[:,:,None]
                bounds=np.where(chroma>0,(1-y)/np.maximum(chroma,1e-8),np.where(chroma<0,y/np.maximum(-chroma,1e-8),1))
                strength=np.minimum(1,bounds.min(axis=2))[:,:,None]
                shifted=y+chroma*strength
            rgb=np.clip(shifted,0,1)
        if tonal_adjustments:
            y=rgb[:,:,0]*.2126+rgb[:,:,1]*.7152+rgb[:,:,2]*.0722
            weights={'Ombre':np.clip((.5-y)/.5,0,1),'Luci':np.clip((y-.5)/.5,0,1)}
            weights['Mezzitoni']=1-weights['Ombre']-weights['Luci']
            original_rgb=rgb.copy();change=np.zeros_like(rgb)
            for name,weight in weights.items():
                b,c,v=tonal_adjustments.get(name,[0,0,0])
                adjusted=np.clip(original_rgb+float(b)/100,0,1)
                adjusted=np.clip((adjusted-.5)*2**(float(c)/50)+.5,0,1)
                saturation=adjusted.max(axis=2)-adjusted.min(axis=2)
                gray=(adjusted[:,:,0]*.2126+adjusted[:,:,1]*.7152+adjusted[:,:,2]*.0722)[:,:,None]
                amount=float(v)/100
                gain=1+amount*(1-saturation[:,:,None]) if amount>=0 else 1+amount
                adjusted=np.clip(gray+(adjusted-gray)*gain,0,1)
                change+=(adjusted-original_rgb)*weight[:,:,None]
            rgb=np.clip(original_rgb+change,0,1)
        result=np.rint(rgb*255).astype(np.uint8)
        if self.selection is not None:
            box=(self.layer.x,self.layer.y,self.layer.x+self.layer.pixels.width,self.layer.y+self.layer.pixels.height)
            mask=self.selection.crop(box)
            if mask.size!=source.size: mask=mask.resize(source.size,Image.Resampling.BILINEAR)
            weight=np.asarray(mask,dtype=np.float32)[:,:,None]/255
            result=np.rint(result*weight+data[:,:,:3]*(1-weight)).astype(np.uint8)
        data[:,:,:3]=result;data[data[:,:,3]==0]=0
        result_image=Image.fromarray(data)
        return result_image.resize(self.layer.pixels.size,Image.Resampling.NEAREST) if result_image.size!=self.layer.pixels.size else result_image

    def apply_adjustments(self,**parameters):
        result=self.adjusted_pixels(**parameters)
        self.checkpoint();self.layer.pixels=result;self.changed()

    def fill(self,color='#000000',opacity=100,point=None,tolerance=32,contiguous=True,gradient=None,end=None):
        from PIL import ImageColor
        from scipy.ndimage import label
        layer=self.layer
        if layer.lock_pixels:raise ValueError(f'Il livello «{layer.name}» è bloccato.')
        mask=Image.new('L',self.size,255)
        if point is not None:
            pixels=np.asarray(self.render_layer());x,y=map(int,point)
            if not (0<=x<self.size[0] and 0<=y<self.size[1]): return 0
            seed=pixels[y,x]
            if seed[3]==0: matches=pixels[:,:,3]==0
            else:
                difference=np.max(np.abs(pixels[:,:,:3].astype(np.int16)-seed[:3].astype(np.int16)),axis=2)
                matches=(difference<=max(0,min(255,int(tolerance)))) & (pixels[:,:,3]>0)
            if contiguous:
                components,_=label(matches);matches=components==components[y,x]
            mask=Image.fromarray(matches.astype(np.uint8)*255)
        if self.selection is not None: mask=ImageChops.multiply(mask,self.selection)
        box=(layer.x,layer.y,layer.x+layer.pixels.width,layer.y+layer.pixels.height)
        coverage=mask.crop(box).point(lambda a:round(a*max(0,min(100,float(opacity)))/100))
        if coverage.getbbox() is None: return 0
        if gradient:
            from fill_gradient import render
            def local(p):return None if p is None else (p[0]-layer.x,p[1]-layer.y)
            overlay=render(layer.pixels.size,coverage.getbbox(),gradient,local(point),local(end))
            coverage=ImageChops.multiply(coverage,overlay.getchannel('A'))
        if layer.lock_alpha:
            original=np.asarray(layer.pixels,dtype=np.uint8)
            amount=np.asarray(coverage,dtype=np.float32)/255
            amount*=original[:,:,3]>0
            rgb=np.asarray(overlay.convert('RGB') if gradient else ImageColor.getrgb(color),dtype=np.float32)
            data=original.copy();data[:,:,:3]=np.rint(original[:,:,:3]*(1-amount[:,:,None])+rgb*amount[:,:,None]).astype(np.uint8)
            result=Image.fromarray(data)
        else:
            if not gradient:overlay=Image.new('RGBA',layer.pixels.size,ImageColor.getrgb(color)+(255,))
            overlay.putalpha(coverage)
            result=Image.alpha_composite(layer.pixels,overlay)
        count=int(np.any(np.asarray(result)!=np.asarray(layer.pixels),axis=2).sum())
        if count:
            self.checkpoint();layer.pixels=result;self.changed()
        return count

    def paint(self,point,radius,erase=True,previous=None,opacity=100,hardness=100,color='#000000',inplace=False,stroke_state=None,tip='Rotonda',spacing=0,flow=100,palette=(),weights=(),tip_gradient=None,feather=0,options=None):
        from PIL import ImageColor
        layer=self.layer;radius=max(0.5,float(radius));self.last_dirty_box=None
        if layer.lock_pixels:raise ValueError(f'Il livello «{layer.name}» è bloccato.')
        if erase and layer.lock_alpha:
            raise ValueError(f'La trasparenza del livello «{layer.name}» è bloccata.')
        px,py=point[0]-layer.x,point[1]-layer.y
        start=(previous[0]-layer.x,previous[1]-layer.y) if previous is not None else (px,py)
        pad=radius
        if tip=='Quadrata' and previous is not None:
            segment_length=math.hypot(px-start[0],py-start[1])
            if segment_length>1e-9:
                # The square nib rotates with the stroke direction; its axis-aligned
                # bounds grow to sqrt(2) radii on a 45-degree stroke.
                pad=radius*(abs(px-start[0])+abs(py-start[1]))/segment_length
        blur_pad=math.ceil(radius*feather/125) if feather else 0
        dynamic=options and dynamics.active(options)
        reach=radius
        if dynamic:
            reach=radius*math.sqrt(2)
            pad=reach*(1+options['scatter']/50)
            if not spacing:spacing=12
        pad+=blur_pad
        x0=max(0,int(math.floor(min(start[0],px)-pad-1)))
        y0=max(0,int(math.floor(min(start[1],py)-pad-1)))
        x1=min(layer.pixels.width,int(math.ceil(max(start[0],px)+pad+2)))
        y1=min(layer.pixels.height,int(math.ceil(max(start[1],py)+pad+2)))
        if x1<=x0 or y1<=y0: return
        spacing=max(0,min(200,float(spacing)));flow=max(0,min(100,float(flow)))/100
        # A low-flow brush must not accumulate once per operating-system mouse
        # event: event frequency varies with hardware and would make the same
        # path visibly darker. Use the same minimum dab spacing as the brush
        # preview whenever the user leaves spacing at its continuous setting.
        if erase:tip_gradient=None
        image_tip=library.image_sampled(tip)
        multicolor=bool(palette or tip_gradient or image_tip) and not erase
        if multicolor:
            colors=[tip_gradient] if tip_gradient else (palette if not image_tip else [])
            weights=() if tip_gradient else weights
            if weights:distribution=np.cumsum(weights)
            if not spacing:spacing=34 if image_tip else 25
        if feather and not spacing:spacing=10
        textured=library.sampled(tip)
        if textured:spacing=max(spacing,3)
        if spacing==0 and flow<1:spacing=12.0
        if stroke_state is None and (spacing>0 or flow<1):
            stroke_state={'base':layer.pixels.copy(),'coverage':{},'tile_size':32,
                          'spacing_residual':0.0,'dab_count':0,'dab_work':0}
        spaced_centers=None;flow_baked=False
        if spacing>0:
            if stroke_state is None:
                stroke_state={'base':layer.pixels.copy(),'coverage':{},'tile_size':32,'spacing_residual':0.0,'dab_count':0}
            spacing_step=max(1.0,radius*2*spacing/100)
            if previous is None:
                spaced_centers=[(px,py)];stroke_state['spacing_residual']=0.0
            else:
                segment_length=math.hypot(px-start[0],py-start[1])
                if segment_length<=1e-9:
                    # A stationary pointer is still another dab, so low-flow
                    # airbrush strokes continue to build opacity while held.
                    spaced_centers=[(px,py)]
                else:
                    residual=float(stroke_state.get('spacing_residual',0.0))
                    first=spacing_step-residual if residual>1e-6 else spacing_step
                    count=max(0,int(math.floor((segment_length-first)/spacing_step))+1)
                    estimated_work=count*(2*radius+3)**2
                    if not dynamic and not textured and not multicolor and (stroke_state.get('spacing_degraded') or count>256 or estimated_work>8_000_000
                            or stroke_state.get('dab_work',0)+estimated_work>16_000_000):
                        # PhotoCraft's paint issue #11136 documents how tiny spacing
                        # can explode into thousands of expensive dabs. Use the old
                        # bounded capsule rasterizer for pathological input segments.
                        spaced_centers=None;stroke_state['spacing_residual']=0.0
                        stroke_state['spacing_degraded']=True
                    else:
                        spaced_centers=[]
                        if count:
                            for index in range(count):
                                distance=first+index*spacing_step
                                ratio=distance/max(segment_length,1e-12)
                                spaced_centers.append((start[0]+(px-start[0])*ratio,start[1]+(py-start[1])*ratio))
                        stroke_state['spacing_residual']=(residual+segment_length)%spacing_step
                        stroke_state['dab_work']=stroke_state.get('dab_work',0)+estimated_work
            if spaced_centers is not None and not spaced_centers:return
        if spaced_centers is None:
            yy,xx=np.mgrid[y0:y1,x0:x1]
        else:
            coverage=np.zeros((y1-y0,x1-x0),dtype=np.float32)
            if multicolor:
                from fill_gradient import render
                n=min(512,max(2,round(radius*2)))
                premul=np.zeros(coverage.shape+(3,),dtype=np.float32)
                if 'palette_rng' not in stroke_state:stroke_state['palette_rng']=np.random.default_rng()
                rng=stroke_state['palette_rng']
                cache=stroke_state.setdefault('inks',{})
            if dynamic:
                if 'dynamics_rng' not in stroke_state:stroke_state['dynamics_rng']=np.random.default_rng()
                effects_rng=stroke_state['dynamics_rng']
                direction=math.atan2(py-start[1],px-start[0])
                count=options['count']
                if count>1:
                    low=max(1,count-round((count-1)*options['count_jitter']/100))
                    counts=effects_rng.integers(low,count+1,size=len(spaced_centers))
                    spaced_centers=[point for point,k in zip(spaced_centers,counts) for _ in range(k)]
            base_radius=radius
            for index,(cx,cy) in enumerate(spaced_centers,stroke_state.get('dab_count',0)):
                if multicolor:
                    if image_tip:
                        source=tip
                    else:
                        shade=distribution.searchsorted(rng.integers(100),side='right') if weights else rng.integers(len(colors))
                        source=colors[shade]
                        if shade not in cache:
                            cache[shade]=(np.asarray(render((n,n),(0,0,n,n),source)) if isinstance(source,dict)
                                          else np.asarray(ImageColor.getrgb(source),dtype=np.float32))
                if dynamic:
                    cx,cy,radius,angle,factor=dynamics.transform(options,effects_rng,index,direction,base_radius,cx,cy)
                dab_x0=max(x0,int(math.floor(cx-reach-1-blur_pad)));dab_y0=max(y0,int(math.floor(cy-reach-1-blur_pad)))
                dab_x1=min(x1,int(math.ceil(cx+reach+2+blur_pad)));dab_y1=min(y1,int(math.ceil(cy+reach+2+blur_pad)))
                if dab_x1<=dab_x0 or dab_y1<=dab_y0:continue
                if image_tip:
                    yy,xx=np.ogrid[dab_y0:dab_y1,dab_x0:dab_x1]
                else:
                    yy,xx=np.mgrid[dab_y0:dab_y1,dab_x0:dab_x1]
                if dynamic:
                    orig_x,orig_y=xx,yy
                    cos,sin=math.cos(angle),math.sin(angle)
                    xx,yy=(cx+((orig_x-cx)*cos+(orig_y-cy)*sin)*(1-2*options['flip_x']),
                           cy+((orig_y-cy)*cos-(orig_x-cx)*sin)*(1-2*options['flip_y'])*100/options['roundness'])
                rgba_dab=library.imprint_rgba(tip,xx-cx,yy-cy,radius) if image_tip else None
                if image_tip:
                    dab=rgba_dab[:,:,3].astype(np.float32)/255
                elif textured:
                    dab=library.imprint(tip,xx-cx,yy-cy,radius,hardness,index)
                elif tip=='Quadrata':distance=np.maximum(np.abs(xx-cx),np.abs(yy-cy))/radius
                elif tip=='Diamante':distance=(np.abs(xx-cx)+np.abs(yy-cy))/radius
                elif tip=='Calligrafica':
                    diagonal=math.sqrt(.5)
                    major=(xx-cx+yy-cy)*diagonal/radius
                    minor=(-xx+cx+yy-cy)*diagonal
                    major=major*radius
                    dab=calligraphic_tip_coverage(major,minor,radius,hardness)
                else:
                    distance=np.hypot(xx-cx,yy-cy)/radius
                    dab=brush_coverage(distance,radius,hardness)
                if tip=='Quadrata' or tip=='Diamante':dab=brush_coverage(distance,radius,hardness)
                if dynamic:
                    dab=dynamics.texture(dab*factor,orig_x,orig_y,options,effects_rng)
                    if multicolor and not image_tip:
                        xx=cx+(xx-cx)*base_radius/radius
                        yy=cy+(yy-cy)*base_radius/radius
                if feather:
                    from scipy.ndimage import gaussian_filter
                    sigma=max(.2,radius*feather/500)
                    dab=gaussian_filter(dab.astype(np.float32),sigma,mode='constant')
                if multicolor:
                    region=np.s_[dab_y0-y0:dab_y1-y0,dab_x0-x0:dab_x1-x0]
                    if image_tip:
                        # Keep the sampled RGB view as uint8; NumPy promotes it
                        # during the premultiplied blend, avoiding a full-size
                        # float32 copy for every realistic image dab.
                        rgb=rgba_dab[:,:,:3]
                    else:
                        rgb=cache[shade]
                    if isinstance(source,dict):
                        rgba=rgb[np.clip(np.floor((yy-cy)*min(1,256/base_radius)+n/2).astype(int),0,n-1),
                                 np.clip(np.floor((xx-cx)*min(1,256/base_radius)+n/2).astype(int),0,n-1)]
                        dab=dab*(rgba[:,:,3]/255.)
                        rgb=rgba[:,:,:3]
                    alpha=(dab*flow).astype(np.float32)
                    premul[region]*=(1-alpha[:,:,None])
                    premul[region]+=rgb*alpha[:,:,None]
                    coverage[region]+=alpha*(1-coverage[region])
                    continue
                if flow<1:
                    coverage_slice=coverage[dab_y0-y0:dab_y1-y0,dab_x0-x0:dab_x1-x0]
                    np.subtract(1.0,coverage_slice,out=coverage_slice)
                    np.multiply(coverage_slice,1.0-dab*flow,out=coverage_slice)
                    np.subtract(1.0,coverage_slice,out=coverage_slice)
                    flow_baked=True
                else:
                    coverage_slice=coverage[dab_y0-y0:dab_y1-y0,dab_x0-x0:dab_x1-x0]
                    np.maximum(coverage_slice,dab,out=coverage_slice)
            stroke_state['dab_count']=stroke_state.get('dab_count',0)+len(spaced_centers)
            yy=xx=None
        dx,dy=px-start[0],py-start[1];length=dx*dx+dy*dy
        if spaced_centers is None and tip=='Quadrata':
            if length:
                segment_length=np.sqrt(length)
                along=((xx-start[0])*dx+(yy-start[1])*dy)/segment_length
                across=np.abs((xx-start[0])*dy-(yy-start[1])*dx)/segment_length
                beyond=np.maximum(np.maximum(-along,0),np.maximum(along-segment_length,0))
                distance=np.maximum(across,beyond)/radius
            else:distance=np.maximum(np.abs(xx-px),np.abs(yy-py))/radius
        elif spaced_centers is None and tip=='Diamante':
            t=np.clip(((xx-start[0])*dx+(yy-start[1])*dy)/length,0,1) if length else 0
            distance=(np.abs(xx-(start[0]+t*dx))+np.abs(yy-(start[1]+t*dy)))/radius
        elif spaced_centers is None and tip=='Calligrafica':
            diagonal=math.sqrt(.5)
            segment_major=(dx+dy)*diagonal
            segment_minor=(-dx+dy)*diagonal
            from_start_x=xx-start[0];from_start_y=yy-start[1]
            major_from_start=(from_start_x+from_start_y)*diagonal
            minor_from_start=(-from_start_x+from_start_y)*diagonal
            aspect=0.35
            metric_dx=segment_major/radius;metric_dy=segment_minor/(radius*aspect)
            metric_x=major_from_start/radius;metric_y=minor_from_start/(radius*aspect)
            metric_length=metric_dx*metric_dx+metric_dy*metric_dy
            t=np.clip((metric_x*metric_dx+metric_y*metric_dy)/metric_length,0,1) if metric_length else 0
            major=major_from_start-t*segment_major
            minor=minor_from_start-t*segment_minor
            coverage=calligraphic_tip_coverage(major,minor,radius,hardness)
        elif spaced_centers is None:
            t=np.clip(((xx-start[0])*dx+(yy-start[1])*dy)/length,0,1) if length else 0
            distance=np.sqrt((xx-(start[0]+t*dx))**2+(yy-(start[1]+t*dy))**2)/radius
        if spaced_centers is None and tip!='Calligrafica':
            coverage=brush_coverage(distance,radius,hardness)
        if self.selection is not None and not multicolor:
            box=(x0+layer.x,y0+layer.y,x1+layer.x,y1+layer.y)
            coverage*=np.asarray(self.selection.crop(box),dtype=np.float32)/255
        tile_box=(x0,y0,x1,y1)
        if stroke_state is not None:
            tile_size=stroke_state['tile_size'];coverage_tiles=stroke_state['coverage']
            pixels=layer.pixels if inplace else layer.pixels.copy()
            paint_opacity=max(0,min(100,float(opacity)))/100
            changed_box=None
            for ty in range(y0//tile_size,(y1-1)//tile_size+1):
                for tx in range(x0//tile_size,(x1-1)//tile_size+1):
                    left=tx*tile_size;top=ty*tile_size
                    right=min(layer.pixels.width,left+tile_size);bottom=min(layer.pixels.height,top+tile_size)
                    ix0=max(x0,left);iy0=max(y0,top);ix1=min(x1,right);iy1=min(y1,bottom)
                    key=(tx,ty)
                    accumulated=coverage_tiles.get(key)
                    if accumulated is None:
                        accumulated=np.zeros((bottom-top,right-left),dtype=np.uint8);coverage_tiles[key]=accumulated
                    tile_slice=(slice(iy0-top,iy1-top),slice(ix0-left,ix1-left))
                    region=np.s_[iy0-y0:iy1-y0,ix0-x0:ix1-x0]
                    if multicolor:
                        alpha=coverage[region]
                        if not np.any(alpha):continue
                        tiles=stroke_state.setdefault('color_tiles',{})
                        if key not in tiles:
                            tiles[key]=np.zeros(accumulated.shape+(4,),dtype=np.float32)
                        tile=tiles[key]
                        dest=tile[tile_slice]
                        dest*=1-alpha[:,:,None]
                        dest[:,:,:3]+=premul[region]
                        dest[:,:,3]+=alpha
                        ink=np.clip(np.rint(tile[:,:,:3]/np.maximum(tile[:,:,3:],1e-8)),0,255).astype(np.uint8)
                        mask=tile[:,:,3]*paint_opacity
                        if self.selection is not None:
                            bounds=(left+layer.x,top+layer.y,right+layer.x,bottom+layer.y)
                            mask*=np.asarray(self.selection.crop(bounds),dtype=np.float32)/255
                    else:
                        incoming=np.rint(coverage[region]*255).astype(np.uint8)
                        if flow_baked:
                            # ``coverage`` already contains the union of individual
                            # dabs at the selected flow; this combines it with earlier
                            # events in the same stroke.
                            pass
                        elif flow<1:
                            incoming=np.rint(incoming.astype(np.float32)*flow).astype(np.uint8)
                        target=accumulated[tile_slice]
                        if not np.any(incoming):continue
                        if flow_baked or (flow<1 and np.any(incoming)):
                            target[:]=255-((255-target.astype(np.uint16))*(255-incoming.astype(np.uint16))+127)//255
                        else:
                            if not multicolor and not np.any(incoming>target):continue
                            np.maximum(target,incoming,out=target)
                        mask=accumulated.astype(np.float32)/255*paint_opacity
                    base_tiles=stroke_state.setdefault('base_tiles',{})
                    if key not in base_tiles:
                        base_tiles[key]=np.asarray(
                            stroke_state['base'].crop((left,top,right,bottom)),dtype=np.uint8).copy()
                    data=base_tiles[key].copy()
                    if not multicolor and not erase:
                        ink=(library.confetti_rgb(left,top,right-left,bottom-top,radius*2)
                             if tip=='Confetti' else ImageColor.getrgb(color))
                    if not erase and 'style_tiles' in stroke_state:
                        raw=np.empty_like(data)
                        raw[:,:,:3]=ink
                        raw[:,:,3]=np.rint(mask*255).astype(np.uint8)
                        stroke_state['style_tiles'][left,top]=Image.fromarray(raw)
                    if erase:
                        data[:,:,3]=np.rint(data[:,:,3]*(1-mask)).astype(np.uint8)
                    elif layer.lock_alpha:
                        amount=mask*(data[:,:,3]>0)
                        old_alpha=data[:,:,3].copy();rgb=np.asarray(ink,dtype=np.float32)
                        data[:,:,:3]=np.rint(data[:,:,:3]*(1-amount[:,:,None])+rgb*amount[:,:,None]).astype(np.uint8)
                        data[:,:,3]=old_alpha
                    else:
                        rgba=np.zeros(data.shape,dtype=np.uint8);rgba[:,:,:3]=ink
                        rgba[:,:,3]=np.rint(mask*255).astype(np.uint8)
                        data[:]=np.asarray(Image.alpha_composite(Image.fromarray(data),Image.fromarray(rgba)))
                    data[data[:,:,3]==0]=0
                    pixels.paste(Image.fromarray(data),(left,top))
                    dirty=(max(0,left+layer.x),max(0,top+layer.y),min(self.size[0],right+layer.x),min(self.size[1],bottom+layer.y))
                    changed_box=dirty if changed_box is None else (min(changed_box[0],dirty[0]),min(changed_box[1],dirty[1]),max(changed_box[2],dirty[2]),max(changed_box[3],dirty[3]))
            if changed_box is None:return
            if inplace:layer._alpha_info_cache=None
            layer.pixels=pixels;self.changed();self.last_dirty_box=changed_box
            return
        data=np.array(layer.pixels.crop(tile_box));local=data
        coverage=coverage*(max(0,min(100,float(opacity)))/100)
        if erase:
            local[:,:,3]=np.rint(local[:,:,3]*(1-coverage)).astype(np.uint8)
        elif layer.lock_alpha:
            amount=coverage*(local[:,:,3]>0);old_alpha=local[:,:,3].copy()
            rgb=np.asarray(ImageColor.getrgb(color),dtype=np.float32)
            local[:,:,:3]=np.rint(local[:,:,:3]*(1-amount[:,:,None])+rgb*amount[:,:,None]).astype(np.uint8)
            local[:,:,3]=old_alpha
        else:
            rgba=np.zeros(local.shape,dtype=np.uint8);rgba[:,:,:3]=ImageColor.getrgb(color)
            rgba[:,:,3]=np.rint(coverage*255).astype(np.uint8)
            local[:]=np.asarray(Image.alpha_composite(Image.fromarray(local),Image.fromarray(rgba)))
        local[local[:,:,3]==0]=0
        pixels=layer.pixels if inplace else layer.pixels.copy();pixels.paste(Image.fromarray(data),(x0,y0))
        if inplace:layer._alpha_info_cache=None
        layer.pixels=pixels;self.changed()
        self.last_dirty_box=(max(0,x0+layer.x),max(0,y0+layer.y),min(self.size[0],x1+layer.x),min(self.size[1],y1+layer.y))

    def save(self,path,settings=None):
        meta={'version':1,'size':self.size,'active':self.active,'settings':settings or {},'layers':[],
              'guides':getattr(self,'guides',{'horizontal':[],'vertical':[]})}
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as archive:
            for index,layer in enumerate(self.layers):
                filename=f'layers/{index}.png'
                buffer=BytesIO();layer.pixels.save(buffer,format='PNG')
                archive.writestr(filename,buffer.getvalue())
                meta['layers'].append({'file':filename,'name':layer.name,'x':layer.x,'y':layer.y,
                                       'visible':layer.visible,'identity':layer.identity,'opacity':layer.opacity,
                                       'blend_mode':layer.blend_mode,'lock_pixels':layer.lock_pixels,
                                       'lock_alpha':layer.lock_alpha,'lock_position':layer.lock_position,
                                       'group_id':layer.group_id,'group_name':layer.group_name,
                                       'group_visible':layer.group_visible,
                                       'clipped_to_below':layer.clipped_to_below,
                                       'effects':layer.effects})
            if self.selection is not None:
                buffer=BytesIO();self.selection.save(buffer,format='PNG')
                archive.writestr('selection.png',buffer.getvalue());meta['selection']='selection.png'
            meta['layer_selections']={}
            for identity,mask in getattr(self,'selection_maps',{}).items():
                filename=f'layer_selections/{len(meta["layer_selections"])}.png';buffer=BytesIO();mask.save(buffer,format='PNG');archive.writestr(filename,buffer.getvalue());meta['layer_selections'][identity]=filename
            from project_preview import make_project_preview
            preview=BytesIO();make_project_preview(self).save(preview,format='PNG')
            archive.writestr('thumbnail.png',preview.getvalue());meta['thumbnail']='thumbnail.png'
            archive.writestr('project.json',json.dumps(meta,ensure_ascii=False,indent=2))

    @classmethod
    def load(cls,path):
        with zipfile.ZipFile(path) as archive:
            meta=json.loads(archive.read('project.json'))
            if meta.get('version')!=1: raise ValueError('Versione del progetto non supportata.')
            w,h=map(int,meta['size'])
            if min(w,h)<1 or w*h>MAX_PIXELS: raise ValueError('Dimensioni del progetto non valide.')
            items=meta['layers']
            if not 1<=len(items)<=512: raise ValueError('Numero di livelli non valido.')
            from project_memory import check_project_memory
            check_project_memory(archive,meta,MAX_PIXELS)
            document=cls(Image.new('RGBA',(1,1)))
            document.size=(w,h);document.layers=[]
            for item in items:
                with archive.open(item['file']) as stream:
                    with Image.open(stream) as image:pixels=image.convert('RGBA')
                blend_mode=str(item.get('blend_mode','normal'))
                if blend_mode not in LAYER_BLEND_MODES:blend_mode='normal'
                document.layers.append(Layer(
                    str(item['name']),pixels,int(item['x']),int(item['y']),bool(item['visible']),
                    str(item['identity']),max(0,min(100,int(item.get('opacity',100)))),blend_mode,
                    bool(item.get('lock_pixels',False)),bool(item.get('lock_alpha',False)),
                    bool(item.get('lock_position',False)),str(item.get('group_id','')),
                    str(item.get('group_name','')),bool(item.get('group_visible',True)),
                    bool(item.get('clipped_to_below',False)),
                    effects=item.get('effects',{})))
            document.active=max(0,min(int(meta['active']),len(document.layers)-1))
            guides=meta.get('guides',{})
            if not isinstance(guides,dict):guides={}
            import math
            document.guides={}
            for axis,size_index in (('horizontal',1),('vertical',0)):
                raw=guides.get(axis,[])
                if not isinstance(raw,(list,tuple)):raw=[]
                values=[]
                for value in raw:
                    if isinstance(value,(int,float)) and math.isfinite(value):
                        values.append(max(0.0,min(float(document.size[size_index]),float(value))))
                document.guides[axis]=values
            if meta.get('selection'):
                with archive.open(meta['selection']) as stream:
                    with Image.open(stream) as selected:
                        if selected.size!=(w,h): raise ValueError('Selezione del progetto non valida.')
                        document.selection=selected.convert('L')
            document.selection_maps={}
            for identity,filename in meta.get('layer_selections',{}).items():
                with archive.open(filename) as stream:
                    with Image.open(stream) as mask:
                        if mask.size!=document.size: raise ValueError('Dimensioni selezione livello non valide.')
                        document.selection_maps[identity]=mask.convert('L')
        return document,meta.get('settings',{})
