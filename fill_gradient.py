"""Gradient editor and bounded-memory RGBA renderer."""
import math
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
import color_picker as colorchooser
import json
import numpy as np
from PIL import Image, ImageColor, ImageTk
from app_paths import user_config_path

MODES=('Lineare','Circolare','Riflessa','Diamante','Angolare')
DEFAULTS={
    'Tramonto':['#35185f','#df3977','#ffab52','#fff1ac'],
    'Oceano':['#081844','#1568bb','#28d7cc'],
    'Bosco':['#123927','#479542','#d2dd70'],
    'Neon':['#04e6ff','#8126bf','#ff2685'],
    'Arcobaleno':['#ff3030','#ff9922','#ffff33','#24c653','#2585ff','#8328cd'],
    'Bianco e nero':['#ffffff','#000000'],
}


def stops(colors):
    return [[round(i*100/(len(colors)-1)),c] for i,c in enumerate(colors)]


def sample(config,t):
    colors=config['colors']
    rgb=np.array([ImageColor.getrgb(c) for _,c in colors])
    pos=[p/100 for p,_ in colors]
    alpha,values=zip(*config['alpha'])
    return np.rint(np.stack([np.interp(t,pos,ch) for ch in rgb.T]+[
        np.interp(t,np.asarray(alpha)/100,np.asarray(values)*2.55)],axis=-1)).astype('uint8')


def render(size,bounds,config,start=None,end=None):
    l,t,r,b=bounds
    w,h=r-l,b-t
    mode=config['mode']
    dx,dy=(0,0) if end is None else (end[0]-start[0],end[1]-start[1])
    length=math.hypot(dx,dy)
    if length>1e-6:
        cx,cy=start
        ux,uy=dx/length,dy/length
        offset=0
    else:
        angle=math.radians(config['angle'])
        ux,uy=math.cos(angle),math.sin(angle)
        cx,cy=(l+r-1)/2,(t+b-1)/2
        span=max(1,(w-1)*abs(ux)+(h-1)*abs(uy))
        length=span if mode=='Lineare' else span/2
        if mode in ('Circolare','Diamante'):length=max(1,max(w-1,h-1)/2)
        offset=.5 if mode=='Lineare' else 0
    out=Image.new('RGBA',size)
    x=(np.arange(l,r,dtype='f')-cx)/length
    for top in range(t,b,128):
        y=(np.arange(top,min(top+128,b),dtype='f')[:,None]-cy)/length
        u=x*ux+y*uy
        v=y*ux-x*uy
        if mode=='Circolare':a=np.hypot(x,y)
        elif mode=='Riflessa':a=abs(u)
        elif mode=='Diamante':a=abs(u)+abs(v)
        elif mode=='Angolare':a=np.arctan2(v,u)%(2*np.pi)/(2*np.pi)
        else:a=u+offset
        out.paste(Image.fromarray(sample(config,a)),(l,top))
    return out


class GradientPanel:
    def __init__(self,parent,foreground):
        self.foreground=foreground
        self.enabled=tk.BooleanVar(value=False)
        self.mode=tk.StringVar(value=MODES[0])
        self.angle=tk.IntVar(value=0)
        self.opacity=tk.IntVar(value=100)
        self.path=user_config_path('fill_gradients.json')
        self.saved={}
        try:
            data=json.loads(self.path.read_text(encoding='utf8'))
            for name,c in data.items():
                if c['mode'] in MODES and 0<=c['angle']<=360:
                    sample(c,np.array([0.,1.]))
                    self.saved[name]=c
        except (OSError,ValueError,TypeError,KeyError,AttributeError):pass
        ttk.Checkbutton(parent,text='Usa sfumatura',variable=self.enabled).pack(anchor='w')
        self.body=ttk.Frame(parent)
        self.enabled.trace_add('write',self.toggle)
        f=self.body
        self.combo=ttk.Combobox(f,state='readonly',width=16)
        self.combo.pack(fill='x')
        self.combo.bind('<<ComboboxSelected>>',self.load)
        self.refresh_names()
        self.combo.current(0)
        row=ttk.Frame(f);row.pack(fill='x')
        ttk.Combobox(row,textvariable=self.mode,values=MODES,width=11,state='readonly').pack(side='left')
        ttk.Label(row,text='Angolo °').pack(side='left')
        ttk.Spinbox(row,textvariable=self.angle,from_=0,to=360,width=4).pack(side='left')
        self.preview=tk.Canvas(f,width=220,height=70,highlightthickness=0)
        self.preview.pack(fill='x',pady=3)
        self.preview.bind('<Configure>',self.draw_preview)
        for var in (self.angle,self.mode,self.opacity):
            var.trace_add('write',self.draw_preview)
        ttk.Label(f,text='Opacità sopra · Colori sotto').pack(anchor='w')
        self.bar=tk.Canvas(f,width=220,height=72,bg='#272a30',highlightthickness=0)
        self.bar.pack(fill='x')
        self.bar.bind('<Configure>',self.draw)
        self.bar.bind('<Button-1>',self.press)
        self.bar.bind('<B1-Motion>',self.move)
        self.bar.bind('<Double-Button-1>',self.choose)
        row=ttk.Frame(f);row.pack(fill='x')
        self.chip=tk.Button(row,text='Colore',width=8,command=self.choose)
        self.chip.pack(side='left')
        ttk.Button(row,text='Elimina punto',command=self.remove).pack(side='left')
        ttk.Button(row,text='Inverti',width=7,command=self.reverse).pack(side='left')
        self.pos=tk.IntVar()
        self.alpha=tk.IntVar()
        for label,var,fn in [('Posizione %',self.pos,self.reposition),('Opacità %',self.alpha,self.change_alpha),
                             ('Totale %',self.opacity,None)]:
            row=ttk.Frame(f);row.pack(fill='x')
            ttk.Label(row,text=label,width=13).pack(side='left')
            tk.Scale(row,orient='horizontal',from_=0,to=100,variable=var,command=fn,
                     bg='#272a30',fg='white',highlightthickness=0,length=100).pack(fill='x',expand=True)
            if var is self.alpha:self.alpha_row=row
        row=ttk.Frame(f);row.pack(fill='x')
        ttk.Button(row,text='Salva combinazione…',command=self.save).pack(side='left')
        ttk.Button(row,text='Elimina preset',command=self.delete).pack(side='left')
        ttk.Label(f,text='Clic sopra o sotto per aggiungere un punto. Trascina sul foglio per direzione e lunghezza o raggio.',wraplength=255).pack()
        self.load()

    def toggle(self,*args):
        if self.enabled.get():
            self.body.pack(fill='x')
            if self.combo.current()==0:self.load()
        else:self.body.pack_forget()

    def refresh_names(self):
        self.combo.configure(values=['Primo piano → trasparente',*DEFAULTS,*self.saved])

    def config(self):
        if not self.enabled.get():return None
        try:angle=self.angle.get()%360
        except tk.TclError:angle=0
        return dict(colors=self.colors,alpha=self.alphas,angle=angle,mode=self.mode.get())

    def load(self,event=None):
        name=self.combo.get()
        if name in self.saved:
            c=self.saved[name]
            self.colors=[s.copy() for s in c['colors']]
            self.alphas=[s.copy() for s in c['alpha']]
            self.mode.set(c['mode']);self.angle.set(c['angle'])
            self.opacity.set(c.get('opacity',100))
        else:
            self.colors=stops(DEFAULTS.get(name,[self.foreground.get()]*2))
            self.alphas=[[0,100],[100,100 if name in DEFAULTS else 0]]
        self.active=self.colors[0]
        self.draw()

    def persist(self):
        from video_tools import _atomic_json
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            _atomic_json(self.path,self.saved)
        except OSError as exc:messagebox.showerror('Sfumatura',str(exc),parent=self.body)
        self.refresh_names()

    def save(self):
        name=(simpledialog.askstring('Salva sfumatura','Nome',parent=self.body) or '').strip()
        if not name:return
        if name in self.combo['values'] and name not in self.saved:
            messagebox.showwarning('Sfumatura','Scegli un nome diverso.',parent=self.body);return
        if name in self.saved and not messagebox.askyesno('Sfumatura','Sostituire il preset?',parent=self.body):return
        self.saved[name]=json.loads(json.dumps(dict(self.config(),opacity=self.opacity.get())))
        self.persist();self.combo.set(name)

    def delete(self):
        name=self.combo.get()
        if name in self.saved and messagebox.askyesno('Sfumatura','Eliminare il preset?',parent=self.body):
            del self.saved[name]
            self.persist();self.combo.current(0);self.load()

    def draw(self,event=None):
        w=max(2,self.bar.winfo_width()-24)
        self.width=w
        self.bar.delete('all')
        strip=sample(dict(colors=self.colors,alpha=self.alphas),np.linspace(0,1,w))
        y,x=np.ogrid[:32,:w]
        bg=150+70*((x//6+y//6)%2)
        a=strip[:,3:]/255
        rgb=strip[:,:3]*a+bg[:,:,None]*(1-a)
        self.photo=ImageTk.PhotoImage(Image.fromarray(rgb.astype('uint8')),master=self.bar)
        self.bar.create_image(12,20,image=self.photo,anchor='nw')
        for group,y in [(self.colors,61),(self.alphas,10)]:
            for stop in group:
                x=12+stop[0]*w/100
                color=stop[1] if group is self.colors else '#'+('%02x'%round(stop[1]*2.55))*3
                selected=stop is self.active
                self.bar.create_rectangle(x-6,y-6,x+6,y+6,fill=color,outline='#00eaff' if selected else 'white',width=2 if selected else 1)
        self.pos.set(self.active[0])
        opacity=self.active in self.alphas
        if opacity:self.alpha.set(self.active[1])
        self.alpha_row.winfo_children()[1].configure(state='normal' if opacity else 'disabled')
        self.chip.configure(bg='#444444' if opacity else self.active[1],state='disabled' if opacity else 'normal',
                            fg='white' if opacity or sum(ImageColor.getrgb(self.active[1]))<380 else 'black')

        self.draw_preview()

    def draw_preview(self,*args):
        if not self.enabled.get() or not hasattr(self,'colors'):return
        w=max(2,self.preview.winfo_width())
        h=70
        y,x=np.ogrid[:h,:w]
        bg=150+70*((x//6+y//6)%2)
        rgba=np.asarray(render((w,h),(0,0,w,h),self.config()))
        a=rgba[:,:,3:]*float(self.opacity.get())/25500
        rgb=rgba[:,:,:3]*a+bg[:,:,None]*(1-a)
        self.preview_photo=ImageTk.PhotoImage(Image.fromarray(rgb.astype('uint8')),master=self.preview)
        self.preview.delete('all')
        self.preview.create_image(0,0,image=self.preview_photo,anchor='nw')

    def position(self,e):return min(100,max(0,round((e.x-12)*100/self.width)))

    def press(self,e):
        group=self.alphas if e.y<36 else self.colors
        p=self.position(e)
        nearest=min(group,key=lambda s:abs(s[0]-p))
        if abs(nearest[0]-p)*self.width>700:
            rgba=sample(self.config(),p/100)
            value=round(int(rgba[3])/2.55) if group is self.alphas else '#%02x%02x%02x'%tuple(rgba[:3])
            nearest=[p,value];group.append(nearest);group.sort()
        self.active=nearest
        self.draw()

    def move(self,e):self.reposition(self.position(e))

    def reposition(self,value):
        group=self.colors if self.active in self.colors else self.alphas
        p=int(value)
        if p!=self.active[0] and not any(s[0]==p for s in group):
            self.active[0]=p;group.sort()
        self.draw()

    def change_alpha(self,value):
        if self.active in self.alphas:
            self.active[1]=int(value);self.draw()

    def choose(self,event=None):
        if self.active in self.colors:
            color=colorchooser.askcolor(initialcolor=self.active[1],parent=self.body)[1]
            if color:self.active[1]=color;self.draw()

    def remove(self):
        group=self.colors if self.active in self.colors else self.alphas
        if len(group)>2:
            group.remove(self.active);self.active=group[0];self.draw()

    def reverse(self):
        for group in (self.colors,self.alphas):
            for item in group:item[0]=100-item[0]
            group.reverse()
        self.draw()
