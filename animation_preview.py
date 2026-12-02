"""Read-only frame player; disk reads and resizing stay off the Tk thread."""
import tkinter as tk
from tkinter import ttk
import importlib,threading,queue,time
from collections import OrderedDict
from PIL import Image,ImageTk
from engine import checkerboard


def _cached_background(cache,size,mode):
    size=tuple(size)
    key=(size,mode)
    if key in cache:
        cache.move_to_end(key)
        return cache[key]
    if mode=='Trasparenza':background=checkerboard(size)
    else:background=Image.new('RGBA',size,'white' if mode=='Bianco' else '#202020')
    cache[key]=background
    while len(cache)>8 or sum(im.width*im.height*4 for im in cache.values())>16_000_000:
        if len(cache)==1:break
        cache.popitem(last=False)
    return background


_cv2_ready=threading.Event()
_cv2_lock=threading.Lock()
_cv2_module=None
_cv2_warmup_started=False


def _load_cv2():
    global _cv2_module
    try:module=importlib.import_module('cv2')
    except Exception:module=None
    with _cv2_lock:_cv2_module=module
    _cv2_ready.set()


def _start_cv2_warmup():
    global _cv2_warmup_started
    with _cv2_lock:
        if _cv2_warmup_started:return
        _cv2_warmup_started=True
    threading.Thread(target=_load_cv2,daemon=True).start()


def _preview_resampler(playing):
    if not playing:return 'lanczos'
    _start_cv2_warmup()
    return 'area' if _cv2_ready.is_set() and _cv2_module is not None else 'box'


def _fit_size(source_size,bounds):
    width,height=map(int,source_size);max_width,max_height=map(int,bounds)
    if width<=0 or height<=0:return (max(1,width),max(1,height))
    scale=min(1.0,max_width/width,max_height/height)
    if scale>=1:return width,height
    return max(1,round(width*scale)),max(1,round(height*scale))


def _resize_preview_image(image,bounds,resampler='lanczos'):
    """Resize a playback frame quickly, preserving transparent edge colors."""
    target=_fit_size(image.size,bounds)
    if target==image.size:return image
    if resampler in ('lanczos','box'):
        image.thumbnail(bounds,Image.Resampling.LANCZOS if resampler=='lanczos' else Image.Resampling.BOX)
        return image
    cv2=_cv2_module or importlib.import_module('cv2')
    import numpy as np
    if image.mode not in ('RGB','RGBA'):image=image.convert('RGBA')
    pixels=np.asarray(image,dtype=np.uint8)
    if image.mode!='RGBA' or image.getchannel('A').getextrema()==(255,255):
        resized=cv2.resize(pixels,target,interpolation=cv2.INTER_AREA)
    else:
        alpha=pixels[:,:,3].astype(np.uint16)
        premultiplied=((pixels[:,:,:3].astype(np.uint16)*alpha[:,:,None]+127)//255).astype(np.uint8)
        source=np.concatenate((premultiplied,pixels[:,:,3:4]),axis=2)
        resized=cv2.resize(source,target,interpolation=cv2.INTER_AREA)
        out_alpha=resized[:,:,3].astype(np.uint32)
        out_rgb=np.zeros_like(resized[:,:,:3])
        visible=out_alpha>0
        denominator=out_alpha[visible,None]
        numerator=resized[:,:,:3][visible].astype(np.uint32)*255+denominator//2
        out_rgb[visible]=np.minimum(255,numerator//denominator).astype(np.uint8)
        resized=np.concatenate((out_rgb,resized[:,:,3:4]),axis=2)
    return Image.fromarray(resized,mode=image.mode)


def _prepare_preview_frame(image,size,mode,background_cache,resampler='lanczos'):
    if image.mode not in ('RGB','RGBA'):image=image.convert('RGBA')
    image=_resize_preview_image(image,size,resampler)
    if image.mode=='RGB' or image.getchannel('A').getextrema()==(255,255):return image
    background=_cached_background(background_cache,image.size,mode)
    return Image.alpha_composite(background,image)


def _position_frame(image,size,offset):
    """Avoid a document-sized copy for the common full-frame, zero-offset case."""
    size=tuple(map(int,size));offset=tuple(map(int,offset))
    if image.mode not in ('RGB','RGBA'):image=image.convert('RGBA')
    if offset==(0,0) and image.size==size:return image
    result=Image.new('RGBA',size,(0,0,0,0))
    if image.mode=='RGB':result.paste(image,offset)
    else:result.alpha_composite(image,dest=offset)
    return result

class AnimationPreview:
    def __init__(self,parent,indices,loader,fps=12):
        self.indices=list(indices);self.loader=loader;self.position=0;self.playing=False;self.closed=False;self.token=0;self.next_id=None;self.poll_id=None
        self.requests=queue.Queue(maxsize=1);self.results=queue.Queue();self.stop=threading.Event()
        self.window=tk.Toplevel(parent);self.window.title('Animazione dei frame');self.window.geometry('900x700');self.window.minsize(780,380)
        self.window.protocol('WM_DELETE_WINDOW',self.close)
        row=ttk.Frame(self.window,padding=8);row.pack(fill='x')
        self.play_button=ttk.Button(row,text='Pausa',command=self.toggle);self.play_button.pack(side='left',padx=3)
        ttk.Button(row,text='Ferma',command=self.rewind).pack(side='left',padx=3)
        ttk.Button(row,text='Precedente',command=lambda:self.step(-1)).pack(side='left',padx=3)
        ttk.Button(row,text='Successivo',command=lambda:self.step(1)).pack(side='left',padx=3)
        ttk.Label(row,text='FPS').pack(side='left',padx=(12,3));self.fps=tk.StringVar(value=str(round(fps or 12,2)))
        ttk.Spinbox(row,from_=.5,to=120,increment=1,textvariable=self.fps,width=6).pack(side='left')
        self.loop=tk.BooleanVar(value=True);ttk.Checkbutton(row,text='Ripeti',variable=self.loop).pack(side='left',padx=8)
        self.background=tk.StringVar(value='Trasparenza');combo=ttk.Combobox(row,textvariable=self.background,values=['Trasparenza','Fondo scuro','Bianco'],state='readonly',width=14);combo.pack(side='right');combo.bind('<<ComboboxSelected>>',lambda e:self.request())
        self.canvas=tk.Canvas(self.window,bg='#242831',highlightthickness=0);self.canvas.pack(fill='both',expand=True)
        self.photo=None;self.photo_mode=None;self.canvas_item=None
        self.timeline=tk.DoubleVar(value=0);self.slider=ttk.Scale(self.window,from_=0,to=max(1,len(indices)-1),variable=self.timeline,command=self.seek);self.slider.pack(fill='x',padx=10,pady=6)
        self.label=tk.StringVar(value='Caricamento…');ttk.Label(self.window,textvariable=self.label,padding=8).pack(fill='x')
        self.canvas.bind('<Configure>',lambda e:self.request())
        self.window.bind('<space>',lambda e:self.toggle())
        self.window.bind('<Escape>',lambda e:self.close())
        _start_cv2_warmup();threading.Thread(target=self.worker,daemon=True).start()
        self.window.update_idletasks();self.playing=True;self.request();self.poll()
    def worker(self):
        cache=OrderedDict();backgrounds=OrderedDict()
        def frame(position,size,bg,playing):
            resampler=_preview_resampler(playing)
            key=(position,size,bg,resampler)
            if key in cache:cache.move_to_end(key);return cache[key]
            result=_prepare_preview_frame(self.loader(self.indices[position]),size,bg,backgrounds,resampler);cache[key]=result
            while len(cache)>12 or sum(im.width*im.height*4 for im in cache.values())>32_000_000:
                if len(cache)==1:break
                cache.popitem(last=False)
            return result
        while not self.stop.is_set():
            try:token,position,size,bg,playing=self.requests.get(timeout=.2)
            except queue.Empty:continue
            try:
                result=frame(position,size,bg,playing)
                if self.stop.is_set():break
                self.results.put((token,result,None))
                # A seek/resize supersedes this frame; don't spend time prefetching
                # its successor before handling the request the user just made.
                if position+1<len(self.indices) and not self.stop.is_set() and token==self.token:
                    frame(position+1,size,bg,playing)
            except Exception as error:self.results.put((token,None,str(error)))
    def request(self):
        if self.closed:return
        if self.next_id is not None:self.window.after_cancel(self.next_id);self.next_id=None
        self.token+=1;self.started=time.monotonic()
        item=(self.token,self.position,(max(1,self.canvas.winfo_width()-20),max(1,self.canvas.winfo_height()-20)),self.background.get(),self.playing)
        try:self.requests.get_nowait()
        except queue.Empty:pass
        self.requests.put_nowait(item)
    def poll(self):
        if self.closed:return
        try:
            while True:
                token,image,error=self.results.get_nowait()
                if token!=self.token:continue
                if error:self.pause(refresh=False);self.label.set(error);continue
                self.show_frame(image)
                self.timeline.set(self.position);self.label.set(f'Frame {self.indices[self.position]} • {self.position+1}/{len(self.indices)}')
                if self.playing:
                    try:fps=max(.5,min(120,float(self.fps.get().replace(',','.'))))
                    except ValueError:fps=12
                    self.next_id=self.window.after(max(1,round(1000/fps-(time.monotonic()-self.started)*1000)),self.advance)
        except queue.Empty:pass
        self.poll_id=self.window.after(10,self.poll)
    def show_frame(self,image):
        if (self.photo is None or self.photo.width()!=image.width or
                self.photo.height()!=image.height or self.photo_mode!=image.mode):
            self.photo=ImageTk.PhotoImage(image,master=self.window)
            self.photo_mode=image.mode
        else:
            self.photo.paste(image)
        x=self.canvas.winfo_width()/2;y=self.canvas.winfo_height()/2
        if self.canvas_item is None or not self.canvas.type(self.canvas_item):
            self.canvas_item=self.canvas.create_image(x,y,image=self.photo)
        else:
            self.canvas.coords(self.canvas_item,x,y)
            self.canvas.itemconfigure(self.canvas_item,image=self.photo)
    def advance(self):
        self.next_id=None
        if not self.playing:return
        if self.position+1>=len(self.indices):
            if not self.loop.get():self.pause();return
            self.position=0
        else:self.position+=1
        self.request()
    def pause(self,refresh=True):
        was_playing=self.playing
        self.playing=False;self.play_button.configure(text='Riproduci')
        if self.next_id is not None:self.window.after_cancel(self.next_id);self.next_id=None
        if refresh and was_playing:self.request()
    def toggle(self):
        if self.playing:self.pause()
        else:self.playing=True;self.play_button.configure(text='Pausa');self.request()
    def rewind(self):self.pause(refresh=False);self.position=0;self.request()
    def step(self,delta):self.pause(refresh=False);self.position=max(0,min(len(self.indices)-1,self.position+delta));self.request()
    def seek(self,value):
        position=max(0,min(len(self.indices)-1,round(float(value))))
        if position!=self.position:self.pause(refresh=False);self.position=position;self.request()
    def close(self):
        if self.closed:return
        self.closed=True;self.stop.set()
        for timer in (self.next_id,self.poll_id):
            if timer is not None:self.window.after_cancel(timer)
        self.window.destroy()
