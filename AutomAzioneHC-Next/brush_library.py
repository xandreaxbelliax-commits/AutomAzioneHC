"""PhotoCraft preset adaptations (MIT, see THIRD_PARTY_NOTICES.md).

Sizes and spacing follow paint/src/presets.rs. Masks are generated locally.
"""
from functools import lru_cache
import hashlib
import re
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
from app_paths import config_dir

# Diameter, spacing, hardness, flow, optional standard tip
GROUPS = {
    'Generali': {
        'Soft Round': (45,25,0,100,'Rotonda'), 'Hard Round': (30,25,100,100,'Rotonda'),
        'Hard Round Fine': (5,25,100,100,'Rotonda'), 'Soft Round Large': (150,15,0,100,'Rotonda'),
        'Airbrush Soft': (80,10,0,10,'Rotonda'), 'Calligraphy Flat': (28,5,100,100,'Calligrafica')},
    'Tecniche secche': {
        'Hard Pencil': (3,10,100,100,'Rotonda'), 'Soft Pencil': (6,8,60,100,'Rotonda'),
        'Chalk': (40,20,90,100), 'Charcoal': (45,12,70,100), 'Pastel': (50,15,85,100),
        'Wax Crayon': (22,8,85,100), 'Dry Bristle': (50,4,100,100), 'Rake': (60,3,100,100)},
    'Tecniche umide': {
        'Watercolor Wet Edges': (60,25,30,100), 'Watercolor Wash': (140,12,0,35),
        'Ink Pen': (8,5,100,100,'Rotonda'), 'Oil Bristle': (70,3,100,100),
        'Gouache Flat': (40,5,90,100), 'Ink Wash Sponge': (70,30,80,60)},
    'Effetti speciali': {
        'Spatter': (60,60,100,100), 'Stipple': (40,50,100,100), 'Confetti': (24,120,100,100),
        'Foliage': (50,35,100,100), 'Grass': (70,25,100,100), 'Sparkle': (40,150,100,100),
        'Sponge Texture': (60,45,95,100), 'Canvas Texture': (50,25,80,100),
        'Halftone Dots': (80,25,50,100), 'Dual Grain': (50,25,60,100)}
}
PRESETS = {name: dict(size=size, spacing=spacing, hardness=hardness, flow=flow,
                       opacity=100, edge='Graduale', tip=tip[0] if tip else name, stabilization=0)
           for group in GROUPS.values() for name,(size,spacing,hardness,flow,*tip) in group.items()}
TIPS = tuple(name for name,p in PRESETS.items() if p['tip']==name)


def sampled(tip):
    return tip in TIPS or isinstance(tip,str) and bool(
        re.fullmatch(r'PNG-[a-f0-9]{20}',tip) or image_sampled(tip.removeprefix('TINT-')))


def image_sampled(tip):
    return isinstance(tip,str) and (tip=='RGBA-GRASS' or bool(re.fullmatch(r'RGBA-[a-f0-9]{20}',tip)))


def save_tip(image):
    if image.width*image.height>16000000:
        raise ValueError('Usa una punta di massimo 16 megapixel.')
    rgba=image.convert('RGBA')
    mask=rgba.getchannel('A')
    if mask.getextrema()==(255,255):
        mask=ImageOps.invert(rgba.convert('L'))
    if not mask.getbbox():
        raise ValueError('Punta vuota. Usa nero su bianco o una forma su trasparenza.')
    mask=ImageOps.pad(mask.crop(mask.getbbox()),(256,256),color=0)
    name='PNG-'+hashlib.sha256(mask.tobytes()).hexdigest()[:20]
    folder=config_dir()/'tips'
    folder.mkdir(exist_ok=True,parents=True)
    mask.save(folder/(name+'.png'))
    return name


def save_image_tip(image):
    """Store a full-colour image tip while retaining its transparency."""
    if image.width*image.height>16000000:
        raise ValueError('Usa una punta di massimo 16 megapixel.')
    rgba=image.convert('RGBA')
    bounds=rgba.getchannel('A').getbbox()
    if not bounds:
        raise ValueError('Punta vuota. Usa un’immagine con pixel visibili.')
    rgba=rgba.crop(bounds)
    payload=rgba.tobytes()
    name='RGBA-'+hashlib.sha256(payload).hexdigest()[:20]
    folder=config_dir()/'tips'
    folder.mkdir(exist_ok=True,parents=True)
    rgba.save(folder/(name+'.png'),optimize=True)
    _rgba_stamp.cache_clear()
    _rgba_source.cache_clear()
    return name


def _image_tip_path(tip):
    if tip=='RGBA-GRASS':
        root=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
        return root/'assets'/'brushes'/'Erba_realistica.png'
    if image_sampled(tip):
        return config_dir()/'tips'/(tip+'.png')
    raise ValueError('Punta a colori non valida.')


@lru_cache(maxsize=2)
def _rgba_source(tip):
    with Image.open(_image_tip_path(tip)) as source:
        return source.convert('RGBA')


@lru_cache(maxsize=4)
def _rgba_stamp(tip,diameter):
    rgba=ImageOps.pad(_rgba_source(tip),(diameter,diameter),method=Image.Resampling.LANCZOS,
                          color=(0,0,0,0),centering=(.5,.5))
    # A transparent one-pixel border lets the sampler clamp out-of-tip
    # coordinates to zero without allocating and applying a per-pixel mask.
    tile=np.zeros((diameter+2,diameter+2,4),dtype=np.uint8)
    tile[1:-1,1:-1]=np.asarray(rgba,dtype=np.uint8)
    return tile


def imprint_rgba(tip,dx,dy,radius):
    """Sample a colour stamp at brush-local coordinates, including its alpha."""
    n=min(2048,max(1,round(radius*2)))
    if radius>1024:
        dx,dy=dx*1024/radius,dy*1024/radius
    tile=_rgba_stamp(tip,n)
    ix=np.floor(dx+n/2).astype(int)+1;iy=np.floor(dy+n/2).astype(int)+1
    return tile[iy.clip(0,n+1),ix.clip(0,n+1)]


@lru_cache(maxsize=24)
def cursor_contours(tip,diameter):
    """Normalized silhouette of a representative dab, independent of pointer position."""
    import cv2
    tip=tip.removeprefix('TINT-')
    if image_sampled(tip):
        alpha=_rgba_stamp(tip,diameter)[1:-1,1:-1,3]
    else:
        alpha=_stamp(tip,diameter,0)
    peak=float(alpha.max())
    if not peak:return ()
    mask=(alpha>=peak*.12).astype(np.uint8)
    curves,_=cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    paths=[]
    for curve in sorted(curves,key=cv2.contourArea,reverse=True)[:64]:
        points=cv2.approxPolyDP(curve,.65,True).reshape(-1,2)
        if len(points)<3:
            x,y,w,h=cv2.boundingRect(curve)
            points=np.array([[x,y],[x+w,y],[x+w,y+h],[x,y+h]],float)-.5
        paths.append((np.vstack((points,points[0]))+.5)/diameter-.5)
    return tuple(paths)


@lru_cache(maxsize=128)
def _stamp(tip, diameter, variant):
    if tip.startswith('PNG-') and sampled(tip):
        with Image.open(config_dir()/'tips'/(tip+'.png')) as im:
            return np.asarray(im.convert('L').resize((diameter,diameter),Image.Resampling.LANCZOS),np.float32)/255
    n=128
    y,x=np.mgrid[:n,:n].astype(np.float32)/64-1
    r=np.hypot(x,y)
    rng=np.random.default_rng(42+variant)
    grain=rng.random(r.shape)
    if tip in ('Chalk','Charcoal','Pastel','Wax Crayon','Dual Grain'):
        density={'Chalk':.55,'Charcoal':.74,'Pastel':.38,'Wax Crayon':.26,'Dual Grain':.64}[tip]
        m=(grain>density)*(1-r*.45)
        if tip in ('Charcoal','Dual Grain'):
            m*=np.repeat(np.repeat(rng.random((16,16)),8,0),8,1)
        if tip=='Pastel':m*=.8+.2*np.cos(38*x)
    elif tip in ('Dry Bristle','Rake','Oil Bristle','Gouache Flat'):
        freq={'Dry Bristle':40,'Rake':17,'Oil Bristle':30,'Gouache Flat':0}[tip]
        m=(abs(x)<.1 if tip=='Rake' else abs(x)<.32)*(np.cos(freq*y)>.2)
        if tip=='Oil Bristle':m=m*.6+.4*(abs(x)<.3)
    elif tip=='Watercolor Wet Edges':m=.24+.72*np.exp(-((r-.91)/.065)**2)
    elif tip=='Watercolor Wash':m=(1-r*r)*(.8+.2*grain)
    elif tip=='Sparkle':m=np.exp(-110*abs(x*y))*(1-r)
    elif tip=='Canvas Texture':m=.5+.24*np.cos(x*42)+.24*np.cos(y*42)
    elif tip=='Halftone Dots':m=np.hypot(x% .2-.1,y% .2-.1)<.064
    elif tip in ('Sponge Texture','Ink Wash Sponge'):
        m=np.repeat(np.repeat(rng.random((18,18)),8,0),8,1)[:n,:n]*grain
        if tip=='Ink Wash Sponge':m*=1-r*.8
    else:
        count={'Grass':11,'Foliage':5,'Confetti':5,'Spatter':24,'Stipple':36}[tip]
        m=np.zeros_like(r)
        for _ in range(count):
            u,v=rng.uniform(-.72,.72,2)
            a=rng.uniform(-1,1)
            if tip=='Grass':
                # Taper each blade to its own tip and soften the root before the stamp edge.
                height=np.clip((y-(v*.45-.58))/(1.32-v*.45),0,1)
                axis=u*.73+a*(1-height)**2*.38
                shape=(abs(x-axis)<.065*height**.75)&(y<.83)
                m[shape]=np.maximum(m[shape],np.clip((.83-y[shape])*5,0,1))
                continue
            elif tip=='Foliage':shape=abs(x-u-a*(y-v))/.15+abs(y-v)/.34<1
            elif tip=='Confetti':shape=(abs(x-u-a*(y-v))<.17)&(abs(y-v)<.11)
            else:shape=(x-u)**2+(y-v)**2<(.046 if tip=='Stipple' else rng.uniform(.02,.115))**2
            m[shape]=1
    im=Image.fromarray(np.uint8(np.clip(m*(r<=1),0,1)*255))
    return np.asarray(im.resize((diameter,diameter),Image.Resampling.LANCZOS),np.float32)/255


def imprint(tip,dx,dy,radius,hardness,index):
    tip=tip.removeprefix('TINT-')
    if image_sampled(tip):
        return imprint_rgba(tip,dx,dy,radius)[:,:,3].astype(np.float32)/255
    n=min(512,max(1,round(radius*2)))
    if radius>256:dx,dy=dx*256/radius,dy*256/radius
    tile=_stamp(tip,n,index%8 if tip in ('Spatter','Confetti','Foliage','Grass','Stipple') else 0)
    ix=np.floor(dx+n/2).astype(int)
    iy=np.floor(dy+n/2).astype(int)
    keep=(ix>=0)&(iy>=0)&(ix<n)&(iy<n)
    result=tile[iy.clip(0,n-1),ix.clip(0,n-1)]*keep
    if hardness<100:
        radius=min(256,radius)
        result*=np.clip((1-np.hypot(dx,dy)/radius)/(1-hardness/100),0,1)
    return result


def confetti_rgb(x,y,width,height,diameter):
    # Anchor the palette to document coordinates across tile and event boundaries.
    step=max(2,round(diameter*.4))
    yy,xx=np.ogrid[y:y+height,x:x+width]
    palette=np.array([(248,88,111),(94,220,184),(254,206,93),(129,156,255),(223,123,246)],np.uint8)
    return palette[((xx//step)*3+yy//step)%len(palette)]
