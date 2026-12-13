"""Three-part RGBA brushes, parameterized by arc length."""
import hashlib
import re
from functools import lru_cache
import numpy as np
from PIL import Image, ImageChops, ImageTk
from app_paths import config_dir

ROPE=['rope-start','rope-body','rope-end']


def validate(parts):
    if parts is None:return
    if not isinstance(parts,dict) or parts.get('mode') not in ('Ripeti','Allunga') or type(parts.get('reverse'))!=bool:
        raise ValueError('Pennello a segmenti non valido.')
    ids=parts.get('ids')
    if not isinstance(ids,list) or len(ids)!=3 or any(not isinstance(i,str) or
            (i not in ROPE and not re.fullmatch('[a-f0-9]{64}',i)) for i in ids):
        raise ValueError('Segmenti non validi.')


def rope(part):
    # Periodic helical strands with brass ferrules on the two ends.
    y,x=np.mgrid[:96,:96].astype('f')
    y=(y-47.5)/48
    u=(x+.5)/96
    phase=(u*2-y*.48)%1
    light=(.53+.47*np.sin(np.pi*phase)**.45)*(.55+.45*np.sqrt(np.maximum(0,1-y*y)))
    light*=.95+.05*np.cos(phase*55)
    rgb=light[:,:,None]*[226,168,91]
    alpha=abs(y)<.82+.045*np.sin(np.pi*phase)
    if part!='rope-body':
        d=u if part=='rope-start' else 1-u
        band=d<.70
        shine=(.58+.42*np.cos(y*2.7)+.42*np.exp(-((y+.34)/.11)**2))
        shine*=np.where((d<.07)|(abs(d-.55)<.03)|(d>.65),.5,1)
        rgb[band]=(shine[:,:,None]*[226,178,92])[band]
        alpha[band]=(abs(y)<.96)[band]
    return Image.fromarray(np.dstack((np.clip(rgb,0,255),alpha*255)).astype('uint8'))


def store_part(im):
    if im.width*im.height>16000000:raise ValueError('Immagine oltre 16 megapixel.')
    im=im.convert('RGBA')
    if not im.getbbox():raise ValueError('Immagine vuota.')
    im.thumbnail((2048,1024),Image.Resampling.LANCZOS)
    key=hashlib.sha256(str(im.size).encode()+im.tobytes()).hexdigest()
    folder=config_dir()/'segments'
    folder.mkdir(parents=True,exist_ok=True)
    im.save(folder/(key+'.png'))
    return key


@lru_cache(maxsize=24)
def part(key):
    if key in ROPE:return rope(key)
    if not re.fullmatch('[a-f0-9]{64}',key):raise ValueError('Punta non valida.')
    with Image.open(config_dir()/'segments'/(key+'.png')) as im:return im.convert('RGBA')


def ribbon(points,parts,width,bounds,curve=0):
    import cv2
    from scipy.ndimage import gaussian_filter1d
    validate(parts)
    p=np.asarray(points,dtype=float)
    if parts['reverse']:p=p[::-1]
    p=p[np.r_[True,np.linalg.norm(np.diff(p,axis=0),axis=1)>.001]]
    if len(p)<2:return None
    def distances(a):return np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))]
    dist=distances(p)
    samples=np.linspace(0,dist[-1],max(2,int(dist[-1]/max(2,width/8))+2))
    p=np.column_stack([np.interp(samples,dist,c) for c in p.T])
    if len(p)>3:p[1:-1]=gaussian_filter1d(p,1+curve*.04,axis=0,mode='nearest')[1:-1]
    dist=distances(p)
    length=dist[-1]
    if length<1:return None
    h=max(2,int(width))
    texture_h=min(512,h)
    imgs=[]
    for key in parts['ids']:
        im=part(key)
        imgs.append(im.resize((max(1,min(4096,round(im.width*texture_h/im.height))),texture_h),Image.Resampling.LANCZOS))
    ratio=texture_h/h
    first,body,last=[im.width/ratio for im in imgs]
    # Short strokes shrink both caps proportionally and retain a piece of body.
    cap=min(1,length/(first+last+min(body,h*.5)))
    left,right=first*cap,last*cap
    middle=length-left-right
    repeats=max(1,round(middle/body)) if parts['mode']=='Ripeti' else 1
    strip=Image.new('RGBA',(sum(im.width for im in imgs),texture_h))
    for im,x in zip(imgs,(0,imgs[0].width,imgs[0].width+imgs[1].width)):strip.paste(im,(x,0))
    l,t=np.maximum(0,np.floor(p.min(0)-h).astype(int))
    r,b=np.minimum(bounds,np.ceil(p.max(0)+h+1).astype(int))
    if r<=l or b<=t:return None
    # Find the nearest sample within each continuous visit to a pixel.
    # A later visit paints over the previous one in drawing order.
    texture=np.asarray(strip.convert('RGBa'))
    def sample(mapping):
        s=mapping[:,:,0]
        middle_pos=(s-left)*repeats/middle
        s[:]=np.where(s<left,s/cap,np.where(s>=length-right,first+body+(s-length+right)/cap,
                      first+(middle_pos%1)*body))
        s[:]=np.clip(s*ratio-.5,0,strip.width-1)
        if ratio!=1:
            y=mapping[:,:,1]
            y[:]=np.where(y<=-10,-10,(y+.5)*ratio-.5)
        return cv2.remap(texture,mapping,None,cv2.INTER_LINEAR)

    coords=np.full((b-t,r-l,2),-10,dtype='f')
    nearest=np.full((b-t,r-l),np.inf,dtype='f')
    seen=np.full(nearest.shape,-2,dtype=np.int32)
    under=None
    order=range(len(p)-1)
    if parts['reverse']:order=reversed(order)
    for step,i in enumerate(order):
        a,z=p[i],p[i+1]
        x0,y0=np.maximum([l,t],np.floor(np.minimum(a,z)-h).astype(int))
        x1,y1=np.minimum([r,b],np.ceil(np.maximum(a,z)+h+1).astype(int))
        if x1<=x0 or y1<=y0:continue
        y,x=np.ogrid[y0:y1,x0:x1]
        dx,dy=z-a
        span=dist[i+1]-dist[i]
        if span<1e-8:continue
        along=((x-a[0])*dx+(y-a[1])*dy)/span
        projected=np.clip(along,0,span)
        normal=((y-a[1])*dx-(x-a[0])*dy)/span
        distance2=normal**2+(along-projected)**2
        region=np.s_[y0-t:y1-t,x0-l:x1-l]
        best=nearest[region]
        inside=distance2<=(h/2+.5)**2
        if i==0:inside&=along>=0
        if i==len(p)-2:inside&=along<=span
        view=coords[region]
        last_seen=seen[region]
        revisit=inside & (last_seen>=0) & (last_seen<step-1)
        if revisit.any():
            if under is None:under=np.zeros((*nearest.shape,4),dtype=np.uint8)
            # Only resolve pixels touched by both branches. Keep RGB premultiplied.
            previous=sample(view[revisit][:,None,:])[:,0].astype(np.uint16)
            base=under[region][revisit].astype(np.uint16)
            under[region][revisit]=previous+(base*(255-previous[:,3:])+127)//255
            best[revisit]=np.inf
        last_seen[inside]=step
        ok=inside & (distance2<=best+1e-5)
        best[ok]=distance2[ok]
        view[:,:,0][ok]=dist[i]+projected[ok]
        view[:,:,1][ok]=np.copysign(np.sqrt(distance2[ok]),normal[ok])+(h-1)/2
    image=sample(coords)
    if under is not None:
        mask=under[:,:,3]>0
        top=image[mask].astype(np.uint16)
        image[mask]=top+(under[mask].astype(np.uint16)*(255-top[:,3:])+127)//255
    return (int(l),int(t)),Image.fromarray(image,'RGBa').convert('RGBA')


def paint(doc,points,parts,width,opacity,original=None,curve=0,effects=None):
    layer=doc.layer
    if layer.lock_pixels:raise ValueError('Livello bloccato.')
    result=ribbon([(x-layer.x,y-layer.y) for x,y in points],parts,width,layer.pixels.size,curve=curve)
    if not result:return
    (x,y),patch=result
    if effects:
        from layer_styles import render_layer_styles
        patch,pad=render_layer_styles(patch,effects)
        x-=pad;y-=pad
    box=x,y,x+patch.width,y+patch.height
    source=layer.pixels if original is None else original
    base=source.crop(box)
    alpha=patch.getchannel('A').point(lambda a:round(a*opacity/100))
    if doc.selection is not None:
        sel=doc.selection.crop((x+layer.x,y+layer.y,box[2]+layer.x,box[3]+layer.y))
        alpha=ImageChops.multiply(alpha,sel)
    if layer.lock_alpha:
        alpha=ImageChops.multiply(alpha,base.getchannel('A').point(lambda a:255 if a else 0))
        patch.putalpha(base.getchannel('A'))
        final=Image.composite(patch,base,alpha)
    else:
        patch.putalpha(alpha)
        final=Image.alpha_composite(base,patch)
    if not alpha.getbbox():return
    if original is None:doc.checkpoint()
    layer.pixels=source.copy()
    layer.pixels.paste(final,(x,y))
    doc.changed()


def dialog(studio):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    win=tk.Toplevel(studio.brush_actions)
    win.title('Pennello a segmenti')
    win.transient(studio.brush_actions.winfo_toplevel())
    win.grab_set()
    frame=ttk.Frame(win,padding=12);frame.pack()
    old=studio.brush_segments or {}
    ids=list(old.get('ids',ROPE))
    mode=tk.StringVar(win,value=old.get('mode','Ripeti'))
    reverse=tk.BooleanVar(win,value=old.get('reverse',False))
    def settings():return dict(ids=ids.copy(),mode=mode.get(),reverse=reverse.get())
    ttk.Label(frame,text='Tre PNG orizzontali, da sinistra a destra. Allinea i bordi di giunzione.').pack()
    row=ttk.Frame(frame);row.pack(fill='x',pady=8)
    thumbs=[]
    def load(i):
        path=filedialog.askopenfilename(parent=win,filetypes=[('PNG','*.png')])
        if not path:return
        try:
            with Image.open(path,formats=['PNG']) as im:ids[i]=store_part(im)
            refresh()
        except (ValueError,OSError,Image.DecompressionBombError) as exc:messagebox.showerror('PNG',str(exc),parent=win)
    for i,name in enumerate(('Testa','Corpo','Coda')):
        button=tk.Button(row,text=name+' · PNG…',compound='top',command=lambda i=i:load(i),
                         bg='#292d33',fg='white')
        button.pack(side='left',expand=True,fill='x')
        thumbs.append(button)
    view=tk.Canvas(frame,width=396,height=116,bg='#252a30',highlightthickness=0)
    view.pack()
    def refresh(*args):
        for key,button in zip(ids,thumbs):
            im=part(key).copy()
            im.thumbnail((110,66))
            button.photo=ImageTk.PhotoImage(im,master=win)
            button.configure(image=button.photo)
        pts=[(x,58+23*np.sin(x/47)) for x in range(18,380,4)]
        (l,t),image=ribbon(pts,settings(),32,(396,116))
        view.photo=ImageTk.PhotoImage(image,master=win)
        view.delete('all')
        view.create_image(l,t,image=view.photo,anchor='nw')
    controls=ttk.Frame(frame);controls.pack(fill='x',pady=6)
    for name in ('Ripeti','Allunga'):
        ttk.Radiobutton(controls,text=name,variable=mode,value=name,command=refresh).pack(side='left')
    ttk.Checkbutton(controls,text='Inverti direzione',variable=reverse,command=refresh).pack(side='right')
    def example():
        ids[:]=ROPE
        mode.set('Ripeti');reverse.set(False);refresh()
    def apply(enabled):
        studio.brush_segments=settings()
        studio.segment_enabled.set(enabled)
        studio.brush_preset_selected.set('')
        studio.brush_preset_name.set('Corda' if ids==ROPE else 'Segmenti')
        studio.brush_quick_preset_var.set('')
        studio.brush_type_choice_var.set('')
        studio.refresh_quick_brush_preset_buttons()
        studio.refresh_brush_preset_delete()
        if enabled and studio.brush.get()<16:studio.brush.set(36)
        studio.brush_preset_note.set('Trascina per disegnare. Salva modifiche per conservare il pennello.' if enabled else 'Pennello normale')
        studio.refresh_palette()
        studio.schedule_brush_tool_settings_save()
        studio.schedule_brush_preview()
        win.destroy()
    actions=ttk.Frame(frame);actions.pack(fill='x')
    for name,fn in [('Esempio corda',example),('Punta normale',lambda:apply(False)),('Annulla',win.destroy),('Usa pennello',lambda:apply(True))]:
        ttk.Button(actions,text=name,command=fn).pack(side='left',expand=True)
    refresh()
