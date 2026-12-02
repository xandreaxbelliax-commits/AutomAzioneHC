"""Two synchronized image viewports for local AI previews."""
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageTk

class ComparePreview(ttk.Frame):
    def __init__(self,parent):
        super().__init__(parent)
        self.images=(None,None);self.size=(1,1);self.center=(.5,.5);self.zoom=1.;self.fit_mode=True;self.pending=None;self.drag=None
        bar=ttk.Frame(self);bar.pack(fill='x',pady=(0,5))
        ttk.Button(bar,text='Mostra tutta',command=self.fit).pack(side='left',padx=3)
        ttk.Button(bar,text='100%',command=lambda:self.set_zoom(1.)).pack(side='left',padx=3)
        ttk.Button(bar,text='−',command=lambda:self.set_zoom(self.zoom/1.25)).pack(side='left',padx=3)
        ttk.Button(bar,text='+',command=lambda:self.set_zoom(self.zoom*1.25)).pack(side='left',padx=3)
        self.zoom_label=ttk.Label(bar);self.zoom_label.pack(side='left',padx=8)
        ttk.Label(bar,text='Rotella: zoom • trascina con sinistro o centrale: sposta').pack(side='right',padx=5)
        panes=ttk.Frame(self);panes.pack(fill='both',expand=True);panes.columnconfigure((0,1),weight=1,uniform='preview');panes.rowconfigure(0,weight=1)
        self.canvases=[]
        for i,title in enumerate(('Prima — ingrandimento convenzionale','Dopo — IA')):
            frame=ttk.Frame(panes);frame.grid(row=0,column=i,sticky='nsew',padx=4)
            ttk.Label(frame,text=title).pack(anchor='w',pady=4)
            canvas=tk.Canvas(frame,bg='#222222',highlightthickness=0,cursor='fleur',width=300,height=300);canvas.pack(fill='both',expand=True)
            canvas.bind('<Configure>',self.resized);canvas.bind('<MouseWheel>',self.wheel)
            for button in (1,2):
                canvas.bind(f'<ButtonPress-{button}>',self.press);canvas.bind(f'<B{button}-Motion>',self.motion);canvas.bind(f'<ButtonRelease-{button}>',self.release)
            self.canvases.append(canvas)
    def set_images(self,before,after):
        self.images=(before,after);self.size=(after or before).size
        self.center=(self.size[0]/2,self.size[1]/2);self.fit_mode=True;self.fit()
    def fit(self):
        self.fit_mode=True
        w=max(1,min(c.winfo_width() for c in self.canvases)-16);h=max(1,min(c.winfo_height() for c in self.canvases)-16)
        self.zoom=min(w/self.size[0],h/self.size[1],1.)
        self.center=(self.size[0]/2,self.size[1]/2);self.schedule()
    def resized(self,event):
        if self.fit_mode:self.fit()
        else:self.schedule()
    def set_zoom(self,value,anchor=None):
        old=self.zoom;self.zoom=max(.001,min(32.,value));self.fit_mode=False
        if anchor:
            canvas,x,y=anchor;dx=x-canvas.winfo_width()/2;dy=y-canvas.winfo_height()/2
            self.center=(self.center[0]+dx*(1/old-1/self.zoom),self.center[1]+dy*(1/old-1/self.zoom))
        self.clamp();self.schedule()
    def wheel(self,event):
        self.set_zoom(self.zoom*1.25**(event.delta/120), (event.widget,event.x,event.y));return 'break'
    def press(self,event):
        self.drag=(event.x,event.y,self.center);return 'break'
    def motion(self,event):
        if self.drag:
            x,y,center=self.drag;self.fit_mode=False
            self.center=(center[0]-(event.x-x)/self.zoom,center[1]-(event.y-y)/self.zoom)
            self.clamp();self.schedule()
        return 'break'
    def release(self,event):self.drag=None;return 'break'
    def clamp(self):
        self.center=(max(0,min(self.size[0],self.center[0])),max(0,min(self.size[1],self.center[1])))
    def schedule(self):
        if self.pending is None:self.pending=self.after(16,self.draw)
    def viewport(self,image,w,h):
        rx=image.width/self.size[0];ry=image.height/self.size[1]
        sx=rx/self.zoom;sy=ry/self.zoom
        left=(self.center[0]-w/(2*self.zoom))*rx;top=(self.center[1]-h/(2*self.zoom))*ry
        part=image.transform((w,h),Image.Transform.AFFINE,(sx,0,left,0,sy,top),resample=Image.Resampling.NEAREST if self.zoom>=8 else Image.Resampling.BICUBIC,fillcolor=(0,0,0,0))
        bg=Image.new('RGBA',(w,h),'#222222');bg.alpha_composite(part);return bg
    def draw(self):
        self.pending=None;self.zoom_label.configure(text=f'{self.zoom*100:.1f}%')
        for canvas,image in zip(self.canvases,self.images):
            canvas.delete('all');w=max(1,canvas.winfo_width());h=max(1,canvas.winfo_height())
            if image is None:
                canvas.photo=None;canvas.create_text(w/2,h/2,text='Premi «Calcola anteprima»',fill='#dddddd');continue
            canvas.photo=ImageTk.PhotoImage(self.viewport(image,w,h));canvas.create_image(0,0,image=canvas.photo,anchor='nw')
    def destroy(self):
        if self.pending is not None:self.after_cancel(self.pending);self.pending=None
        super().destroy()
