"""Brush-only style controls and resizable previews."""
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageTk,ImageChops
from layer_styles import render_layer_styles,EFFECT_KEYS,EFFECT_DEFAULTS
from layer_styles_ui import LayerStylesUI,EFFECT_LABELS,PATTERN_LABELS,POSITION_LABELS,tr


def finish(studio):
    state=studio.paint_stroke_state
    if not state or not state.get('style_tiles') or studio.doc is None:return
    layer=studio.doc.layer
    if studio.paint_stroke!=(id(studio.doc),layer.identity):return
    tiles=state.pop('style_tiles')
    x=min(k[0] for k in tiles);y=min(k[1] for k in tiles)
    r=max(k[0]+im.width for k,im in tiles.items())
    b=max(k[1]+im.height for k,im in tiles.items())
    patch=Image.new('RGBA',(r-x,b-y))
    for (l,t),im in tiles.items():patch.paste(im,(l-x,t-y))
    styled,pad=render_layer_styles(patch,studio.brush_effects)
    x-=pad;y-=pad
    selection=studio.doc.selection
    if selection is not None:
        l=x+layer.x;t=y+layer.y
        mask=selection.crop((l,t,l+styled.width,t+styled.height))
        styled.putalpha(ImageChops.darker(styled.getchannel('A'),mask))
    base=state['base']
    if layer.lock_alpha:
        old=base.crop((x,y,x+styled.width,y+styled.height))
        mask=ImageChops.multiply(styled.getchannel('A'),old.getchannel('A').point(lambda a:255 if a else 0))
        styled.putalpha(old.getchannel('A'))
        styled=Image.composite(styled,old,mask)
    else:
        styled=Image.alpha_composite(base.crop((x,y,x+styled.width,y+styled.height)),styled)
    layer.pixels.paste(styled,(x,y))
    layer._alpha_info_cache=None
    studio.doc.changed()
    studio.paint_dirty=None
    studio.cached_revision=None
    studio.schedule()


def large_preview(studio,config=None):
    from brush_presets import render_brush_preview
    win=tk.Toplevel(studio.brush_actions)
    win.title('Anteprima pennello')
    win.geometry('760x510')
    win.minsize(320,210)
    row=ttk.Frame(win,padding=6);row.pack(fill='x')
    info=ttk.Label(row);info.pack(side='right')
    canvas=tk.Canvas(win,bg='#252a30',highlightthickness=0)
    canvas.pack(fill='both',expand=True)
    state={'zoom':None,'dx':0,'dy':0,'key':None}
    def draw(*args):
        c=config or studio.current_brush_settings()
        diameter=c['size']
        w,h=canvas.winfo_width(),canvas.winfo_height()
        if min(w,h)<4:return
        zoom=state['zoom'] or min((w-10)/(diameter*3),(h-10)/(diameter*1.6))
        state['actual']=zoom
        info.configure(text=f"{diameter} px   ·   {zoom*100:.1f}%")
        d=max(1,round(diameter*zoom))
        key=(str(c),studio.foreground.get(),d)
        if key!=state['key']:
            sample=min(d,192)
            im=render_brush_preview(c,(3*sample+4,int(sample*1.6)+4),studio.foreground.get(),diameter=sample)
            state.update(image=im,key=key)
        im=state['image']
        k=min(d,192)/d
        cx=w/2+state['dx'];cy=h/2+state['dy']
        view=im.transform((w,h),Image.Transform.AFFINE,(k,0,im.width/2-cx*k,0,k,im.height/2-cy*k),
                          resample=Image.Resampling.BILINEAR,fillcolor='#252a30')
        canvas.photo=ImageTk.PhotoImage(view,master=win)
        canvas.delete('all')
        canvas.create_image(0,0,image=canvas.photo,anchor='nw')
    def zoom(value):
        state.update(zoom=value,dx=0,dy=0)
        draw()
    def change(factor):zoom(max(.01,min(1000,state['actual']*factor)))
    def pan(e):
        x,y=state['start']
        state.update(dx=e.x-x,dy=e.y-y)
        draw()
    for label,fn in [('Adatta',lambda:zoom(None)),('100%',lambda:zoom(1)),('−',lambda:change(.8)),('+',lambda:change(1.25))]:
        ttk.Button(row,text=label,width=7,command=fn).pack(side='left')
    canvas.bind('<Button-1>',lambda e:state.update(start=(e.x-state['dx'],e.y-state['dy'])))
    canvas.bind('<B1-Motion>',pan)
    canvas.bind('<MouseWheel>',lambda e:change(1.25 if e.delta>0 else .8))
    canvas.bind('<Configure>',draw)
    win.bind('<Escape>',lambda e:win.destroy())
    if not config:
        trace=studio.brush.trace_add('write',draw)
        canvas.bind('<Destroy>',lambda e:studio.brush.trace_remove('write',trace))


class BrushEffects(LayerStylesUI):
    def __init__(self,studio):
        from brush_presets import render_brush_preview
        win=self.layer_style_dialog=tk.Toplevel(studio.brush_actions)
        win.title('Effetti pennello')
        win.transient(studio.brush_actions.winfo_toplevel())
        win.grab_set()
        self.layer_style_angle_dials={}
        self.layer_style_values={}
        self.layer_style_enabled={}
        self.layer_style_color_buttons={}
        body=ttk.Frame(win,padding=10);body.pack()
        side=ttk.Frame(body);side.grid(row=0,column=0,sticky='n')
        options=ttk.Frame(body,width=410,height=335);options.grid(row=0,column=1,sticky='n')
        options.pack_propagate(False)
        preview=ttk.Label(body);preview.grid(row=1,column=0,columnspan=2)
        pages={}
        def show(key):
            for page in pages.values():page.pack_forget()
            pages[key].pack(fill='x')
        def draw():
            c=studio.current_brush_settings()
            c['effects']=self._collect_layer_style_effects()
            preview.photo=ImageTk.PhotoImage(render_brush_preview(c,(540,126),studio.foreground.get(),diameter=50),master=win)
            preview.configure(image=preview.photo)
        pending=[None]
        def update(*args):
            if pending[0]:win.after_cancel(pending[0])
            pending[0]=win.after(70,draw)
        for i,key in enumerate(EFFECT_KEYS):
            flag=self.layer_style_enabled[key]=tk.BooleanVar(win,value=key in studio.brush_effects)
            ttk.Checkbutton(side,variable=flag,command=lambda k=key:show(k)).grid(row=i,column=0)
            ttk.Button(side,text=tr(EFFECT_LABELS[key]),command=lambda k=key:show(k)).grid(row=i,column=1,sticky='ew')
            page=pages[key]=ttk.LabelFrame(options,text=tr(EFFECT_LABELS[key]),padding=8)
            self.layer_style_values[key]={}
            for field,value in studio.brush_effects.get(key,EFFECT_DEFAULTS[key]).items():
                if field not in EFFECT_DEFAULTS[key]:continue
                self._build_layer_style_field(page,key,field,self.layer_style_values,self.layer_style_color_buttons,win)
                var=self.layer_style_values[key][field]
                if field=='position':value=tr(POSITION_LABELS[value])
                if field=='pattern':value=PATTERN_LABELS[value]
                var.set(value)
                var.trace_add('write',update)
            flag.trace_add('write',update)
        show(next(iter(studio.brush_effects),EFFECT_KEYS[0]))
        draw()
        def apply():
            studio.brush_effects=self._collect_layer_style_effects()
            studio.palette_changed()
            win.destroy()
        row=ttk.Frame(win,padding=6);row.pack()
        ttk.Button(row,text='Disattiva tutti',command=lambda:[v.set(False) for v in self.layer_style_enabled.values()]).pack(side='left')
        ttk.Button(row,text='Annulla',command=win.destroy).pack(side='left')
        ttk.Button(row,text='Applica',command=apply).pack(side='left')
