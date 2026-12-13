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


def askcolor(color=None, *, initialcolor=None, parent, title='Scegli colore'):
    """HSV picker shared by modal editors. Restore the caller's grab and stacking."""
    import tkinter as tk
    from tkinter import ttk
    from PIL import ImageColor, ImageTk
    owner=parent.winfo_toplevel()
    grab=parent.grab_current()
    win=tk.Toplevel(owner)
    win.withdraw()
    win.title(title)
    win.transient(owner)
    win.resizable(False,False)
    win.configure(bg='#24272d')
    rgb=ImageColor.getrgb(initialcolor or color or '#000000')[:3]
    original='#%02x%02x%02x'%rgb
    hsv=list(colorsys.rgb_to_hsv(*(v/255 for v in rgb)))
    result=[None,None]
    plane=tk.Canvas(win,width=256,height=256,highlightthickness=0,cursor='crosshair')
    plane.grid(row=0,column=0,padx=(14,6),pady=14)
    hue=tk.Canvas(win,width=22,height=256,highlightthickness=0,cursor='sb_v_double_arrow')
    hue.grid(row=0,column=1)
    hue.photo=ImageTk.PhotoImage(hue_strip((22,256)),master=win)
    hue.create_image(0,0,image=hue.photo,anchor='nw')
    side=ttk.Frame(win,padding=10)
    side.grid(row=0,column=2,sticky='ns',padx=8,pady=10)
    ttk.Label(side,text='Prima       Nuovo').grid(row=0,columnspan=2)
    samples=tk.Canvas(side,width=132,height=48,highlightthickness=0,bg=original)
    samples.grid(row=1,columnspan=2,pady=(4,10))
    fields=[]
    for i,label in enumerate(('R','G','B','HEX')):
        ttk.Label(side,text=label).grid(row=i+2,column=0,sticky='w')
        entry=ttk.Entry(side,width=11)
        entry.grid(row=i+2,column=1,pady=3)
        fields.append(entry)

    def update(redraw=True):
        current=tuple(round(v*255) for v in colorsys.hsv_to_rgb(*hsv))
        code='#%02x%02x%02x'%current
        samples.delete('new')
        samples.create_rectangle(66,0,132,48,fill=code,outline='',tags='new')
        for field,v in zip(fields,(*current,code)):
            field.delete(0,'end');field.insert(0,str(v))
        if redraw:
            plane.delete('all')
            plane.photo=ImageTk.PhotoImage(hsv_color_plane(hsv[0],(256,256)),master=win)
            plane.create_image(0,0,image=plane.photo,anchor='nw')
        plane.delete('mark');hue.delete('mark')
        x,y=hsv[1]*255,(1-hsv[2])*255
        for line,width in [('black',4),('white',2)]:
            plane.create_oval(x-5,y-5,x+5,y+5,outline=line,width=width,tags='mark')
            hue.create_line(0,hsv[0]*255,22,hsv[0]*255,fill=line,width=width,tags='mark')

    def move(e):
        limit=lambda n:max(0,min(1,n/255))
        if e.widget is hue:hsv[0]=limit(e.y)
        else:hsv[1:]=[limit(e.x),1-limit(e.y)]
        update(e.widget is hue)

    def parse(field):
        try:
            if field is fields[-1]:
                v=ImageColor.getrgb('#'+field.get().strip().lstrip('#'))[:3]
            else:v=tuple(int(f.get()) for f in fields[:3])
            if any(n<0 or n>255 for n in v):raise ValueError
        except ValueError:
            win.bell();return False
        hsv[:]=colorsys.rgb_to_hsv(*(n/255 for n in v))
        update()
        return True

    def accept():
        focus=win.focus_get()
        if focus in fields and not parse(focus):return
        result[:]=[ImageColor.getrgb(fields[-1].get()),fields[-1].get()]
        win.destroy()

    for field in fields:
        field.bind('<Return>',lambda e:parse(e.widget))
        field.bind('<FocusOut>',lambda e:parse(e.widget) if win.winfo_exists() else None)
    for widget in (plane,hue):
        widget.bind('<Button-1>',move);widget.bind('<B1-Motion>',move)
    ttk.Button(side,text='OK',command=accept).grid(row=6,columnspan=2,sticky='ew',pady=4)
    ttk.Button(side,text='Annulla',command=win.destroy).grid(row=7,columnspan=2,sticky='ew')
    win.bind('<Escape>',lambda e:win.destroy())
    update()
    win.update_idletasks()
    x=max(0,min(owner.winfo_screenwidth()-win.winfo_reqwidth(),owner.winfo_rootx()-win.winfo_reqwidth()-8))
    y=max(0,min(owner.winfo_screenheight()-win.winfo_reqheight()-50,parent.winfo_rooty()))
    win.geometry(f'+{x}+{y}')
    win.deiconify();win.lift();win.grab_set();win.focus_set()
    win.wait_window()
    if owner.winfo_exists():
        owner.lift()
        if grab and grab.winfo_exists():grab.grab_set()
    return tuple(result)
