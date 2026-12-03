"""Small antialiased toolbox symbols and delayed hover labels."""
import tkinter as tk
from PIL import Image, ImageDraw, ImageTk

from lasso_modes import LASSO_SHARED_TOOL,LASSO_INDEPENDENT_TOOL
from wand_modes import WAND_SHARED_TOOL,WAND_INDEPENDENT_TOOL

COLOR_INTENSITY_TOOL='Selezione per intensità'
TOOLS=['Naviga','Sposta livello','Sposta selezione','Sposta pixel selezionati','Trasforma','Seleziona livelli con riquadro',LASSO_SHARED_TOOL,LASSO_INDEPENDENT_TOOL,WAND_SHARED_TOOL,WAND_INDEPENDENT_TOOL,COLOR_INTENSITY_TOOL,'Pennello','Gomma','Riempi','Ritaglia','Contagocce','Timbro clone','Marionetta','Liquify']

def tool_images(master,size=36):
    result={};factor=5
    for name in TOOLS:
        im=Image.new('RGBA',(32*factor,32*factor));d=ImageDraw.Draw(im)
        base='#202832';line_color='#f1f7ff';cyan='#20e4f2';pink='#ff3f91';gold='#ffd166'
        d.rounded_rectangle((2*factor,2*factor,30*factor,30*factor),radius=6*factor,
                            fill=base,outline='#3a4a59',width=factor)
        def line(points,fill=line_color,width=1.8):
            d.line([(round(x*factor),round(y*factor)) for x,y in points],fill=fill,
                   width=max(1,round(width*factor)),joint='curve')
        def poly(points,fill):d.polygon([(round(x*factor),round(y*factor)) for x,y in points],fill=fill)
        def oval(box,fill=None,outline=line_color,width=1.4):
            d.ellipse(tuple(round(v*factor) for v in box),fill=fill,outline=outline,
                      width=max(1,round(width*factor)))
        def corner(x,y,dx,dy,fill=cyan):
            line([(x+dx*4,y),(x,y),(x,y+dy*4)],fill,width=1.5)
        def star(cx,cy,r,fill=gold):
            import math
            points=[]
            for index in range(8):
                angle=-math.pi/2+index*math.pi/4
                radius=r if index%2==0 else r*.24
                points.append((cx+radius*math.cos(angle),cy+radius*math.sin(angle)))
            poly(points,fill)
        def scope_badge(shared):
            badge_fill=cyan if shared else pink
            oval((18.5,18.5,30.5,30.5),badge_fill,line_color,1.0)
            if shared:
                line([(23,21),(25,20),(25,27)],'#10171c',2.0)
                line([(22,27),(27,27)],'#10171c',1.8)
            else:
                import math
                points=[]
                for step in range(49):
                    t=step*2*math.pi/48;denom=1+math.sin(t)**2
                    points.append((24.5+3.7*math.cos(t)/denom,
                                   24.5+3.7*math.sin(t)*math.cos(t)/denom))
                line(points,'#10171c',1.7)
        if name=='Naviga':
            # Four fingers plus thumb, with small separators so the count reads at 32 px.
            d.rounded_rectangle((9*factor,13*factor,26*factor,25*factor),radius=3*factor,fill=line_color)
            for x,top in ((9,8),(13,6),(17,4),(21,7)):
                d.rounded_rectangle((x*factor,top*factor,(x+4)*factor,17*factor),
                                    radius=2*factor,fill=line_color)
            poly([(10,15),(7,12),(4,14),(5,18),(10,22)],line_color)
            for x in (13,17,21):line([(x,7),(x,15)],base,0.8)
            line([(10,25),(15,27),(21,26)],cyan,1.6)
            oval((22,19,25,22),pink,pink,.4)
        elif name=='Sposta livello':
            line([(14,8),(14,20)],cyan,2);line([(8,14),(20,14)],cyan,2)
            for pts in [[(10,8),(14,4),(18,8)],[(10,20),(14,24),(18,20)],
                        [(8,10),(4,14),(8,18)],[(20,10),(24,14),(20,18)]]:line(pts,width=1.8)
            d.rounded_rectangle((11*factor,11*factor,17*factor,17*factor),radius=1.5*factor,
                                fill=base,outline=pink,width=factor)
        elif name=='Sposta selezione':
            # Dashed marquee with a four-way cursor: moves the mask, not its pixels.
            for x1,y1,x2,y2 in ((6,7,26,7),(6,25,26,25),(6,7,6,25),(26,7,26,25)):
                for step in range(0,20,4):
                    if x1==x2:
                        line([(x1,y1+step),(x2,min(y1+step+2,y2))],line_color,1.3)
                    else:
                        line([(x1+step,y1),(min(x1+step+2,x2),y2)],line_color,1.3)
            line([(16,11),(16,21)],cyan,1.8);line([(11,16),(21,16)],cyan,1.8)
            for pts in [[(14,12),(16,9),(18,12)],[(14,20),(16,23),(18,20)],
                        [(12,14),(9,16),(12,18)],[(20,14),(23,16),(20,18)]]:
                line(pts,pink,1.5)
        elif name=='Sposta pixel selezionati':
            # Selection with a visibly detached pixel patch and movement arrow.
            for x1,y1,x2,y2 in ((5,8,17,8),(5,20,17,20),(5,8,5,20),(17,8,17,20)):
                for step in range(0,12,3):
                    if x1==x2:line([(x1,y1+step),(x2,min(y1+step+1.5,y2))],line_color,1.2)
                    else:line([(x1+step,y1),(min(x1+step+1.5,x2),y2)],line_color,1.2)
            d.rectangle((19*factor,5*factor,26*factor,12*factor),fill=pink,outline=line_color,width=factor)
            line([(13,14),(21,14)],cyan,1.8);line([(18,11),(21,14),(18,17)],cyan,1.8)
        elif name=='Trasforma':
            # Standard transform box: object bounds, eight handles and rotation cue.
            d.rectangle((7*factor,7*factor,25*factor,25*factor),outline=line_color,width=round(1.5*factor))
            for x,y in [(7,7),(16,7),(25,7),(7,16),(25,16),(7,25),(16,25),(25,25)]:
                d.rectangle(((x-1.2)*factor,(y-1.2)*factor,(x+1.2)*factor,(y+1.2)*factor),
                            fill=pink,outline=line_color,width=max(1,factor//2))
            d.arc((10*factor,3*factor,27*factor,20*factor),190,320,fill=cyan,width=round(1.4*factor))
            poly([(23,5),(27,5),(25,9)],cyan)
        elif name=='Seleziona livelli con riquadro':
            for x,y,dx,dy in [(5,6,1,1),(24,6,-1,1),(5,24,1,-1),(24,24,-1,-1)]:corner(x,y,dx,dy)
            line([(8,9),(21,9),(21,20),(8,20),(8,9)],line_color,1.2)
            line([(11,12),(24,12),(24,23),(11,23),(11,12)],cyan,1.4)
            for x,y in [(8,9),(21,9),(8,20),(21,20),(11,12),(24,12),(11,23),(24,23)]:
                oval((x-1,y-1,x+1,y+1),pink,pink,.4)
        elif name in (LASSO_SHARED_TOOL,LASSO_INDEPENDENT_TOOL):
            # Classic hand-drawn loop with its loose cord clearly visible.
            line([(6,11),(7,8),(11,6),(17,5),(22,7),(25,11),(24,15),
                  (21,18),(16,20),(11,19),(8,17),(6,14),(6,11)],line_color,2.0)
            line([(6,11),(7,8),(11,6)],cyan,1.2)
            oval((4.5,9.5,7.5,12.5),pink,pink,.4)
            line([(10,19),(8,22),(10,25),(14,24),(14,21)],cyan,1.5)
            scope_badge(name==LASSO_SHARED_TOOL)
        elif name in (WAND_SHARED_TOOL,WAND_INDEPENDENT_TOOL):
            # Magic wand: a tapered handle plus unmistakable four-point sparks.
            line([(5,24),(19,10)],line_color,4.0);line([(6,24),(19,11)],pink,2.0)
            line([(4,26),(7,27)],cyan,1.4);line([(18,8),(21,11)],cyan,1.3)
            star(22,6,4,gold);star(27,13,2.4,cyan)
            scope_badge(name==WAND_SHARED_TOOL)
        elif name==COLOR_INTENSITY_TOOL:
            # A sampled grayscale ramp indicates proportional, partial selection.
            d.rounded_rectangle((4*factor,6*factor,27*factor,25*factor),radius=3*factor,
                                fill='#111820',outline=cyan,width=round(1.4*factor))
            for index in range(7):
                level=round(index*255/6);color=f'#{level:02x}{level:02x}{level:02x}'
                x=7+index*2.7
                d.rectangle((round(x*factor),10*factor,round((x+2.3)*factor),21*factor),fill=color)
            line([(7,24),(24,24)],line_color,1.2)
            oval((16.5,21.5,19.5,26.5),pink,line_color,0.8)
            line([(18,22),(23,16)],gold,1.5)
        elif name=='Pennello':
            # Round tuft, ferrule and wooden handle make it read as a paintbrush.
            line([(6,24),(15,15)],pink,4.2)
            line([(7,25),(10,22)],gold,1.2)
            poly([(12,12),(15,9),(21,15),(18,18)],gold)
            oval((17,3.5,28,14.5),cyan,line_color,1.1)
            line([(19,6),(22,10),(25,12)],line_color,1.0)
            line([(23,5),(24,9),(26,11)],pink,1.0)
            line([(21,17),(25,18),(28,17)],cyan,1.4)
        elif name=='Gomma':
            # Familiar two-piece block eraser shown tilted above the rubbed edge.
            poly([(5,18),(15,6),(27,16),(18,27),(11,27)],line_color)
            poly([(5,18),(10,12),(22,22),(18,27),(11,27)],pink)
            line([(10,12),(22,22)],cyan,1.5)
            line([(16,27),(27,27)],line_color,1.6)
            for x,y in [(25,23),(27,20),(23,20)]:oval((x-0.5,y-0.5,x+0.5,y+0.5),gold,gold,.4)
        elif name=='Riempi':
            # Paint bucket with a handle, colored paint inside and a falling drop.
            d.arc((8*factor,4*factor,24*factor,20*factor),180,360,fill=line_color,width=round(1.6*factor))
            poly([(8,13),(24,13),(21,25),(11,25)],line_color)
            poly([(10,16),(22,16),(20,23),(12,23)],cyan)
            line([(10,15),(22,15)],pink,1.5)
            line([(26,17),(26,21)],gold,1.5);oval((24.7,21,27.3,24),gold,gold,.4)
            line([(9,26),(23,26)],line_color,1.4)
        elif name=='Ritaglia':
            # Photoshop-style crossed crop brackets: two offset right-angle guides.
            line([(12,4),(5,4),(5,21),(22,21)],line_color,2.6)
            line([(20,28),(27,28),(27,11),(10,11)],cyan,2.6)
            line([(12,4),(12,11)],pink,1.2);line([(20,21),(20,28)],gold,1.2)
        elif name=='Contagocce':
            # Pipette with visible bulb, glass barrel and pointed sampling tip.
            poly([(18,7),(22,3),(27,8),(23,13)],pink)
            line([(20,11),(9,22)],line_color,4.2);line([(20,11),(10,22)],cyan,1.8)
            line([(8,21),(5,25),(9,24),(12,21)],line_color,1.5)
            line([(5,26),(9,26)],gold,1.4);oval((4,25,6,27),gold,gold,.3)
        elif name=='Timbro clone':
            d.rounded_rectangle((10*factor,5*factor,20*factor,9*factor),radius=2*factor,
                                fill=cyan,outline=line_color,width=factor)
            poly([(12,9),(18,9),(19,15),(22,18),(8,18),(11,15)],line_color)
            line([(12,12),(18,12)],pink,1.4)
            d.rounded_rectangle((5*factor,19*factor,25*factor,24*factor),radius=1.5*factor,
                                fill=pink,outline=line_color,width=factor)
            for px in (9,14,19):oval((px-1,20,px+1,22),base,base,.4)
        elif name=='Marionetta':
            line([(7,7),(21,7),(24,19),(12,24),(7,7)],'#8292a3',1)
            line([(7,7),(18,15),(21,7)],cyan,1.4);line([(18,15),(24,19),(12,24)],pink,1.4)
            for x,y in [(7,7),(21,7),(24,19),(12,24),(18,15)]:
                oval((x-2.1,y-2.1,x+2.1,y+2.1),cyan if (x,y)!=(18,15) else pink,line_color,.7)
        elif name=='Liquify':
            # Finger push over a distorted mesh: the standard liquify metaphor.
            for y in (9,15,21):
                points=[]
                for x in range(6,27,2):
                    offset=max(0,5-abs(x-17))*((y-15)/6)
                    points.append((x,y+offset))
                line(points,cyan if y!=15 else pink,1.1)
            for x in (8,14,20,26):
                points=[]
                for y in range(7,25,2):
                    offset=max(0,4-abs(y-15))*((x-17)/9)
                    points.append((x+offset,y))
                line(points,'#8aa1b4',.8)
            oval((14,10,22,18),base,line_color,1.2)
            line([(18,6),(18,14)],gold,2.2);oval((16.5,4.5,19.5,7.5),gold,gold,.4)
        result[name]=ImageTk.PhotoImage(im.resize((size,size),Image.Resampling.LANCZOS),master=master)
    return result

class ToolTip:
    def __init__(self,widget,text):
        self.widget=widget;self.text=text;self.timer=None;self.window=None
        widget.bind('<Enter>',self.enter,add='+')
        for event in ('<Leave>','<ButtonPress>','<Destroy>'):widget.bind(event,self.hide,add='+')
    def enter(self,event=None):
        self.hide();self.timer=self.widget.after(450,self.show)
    def show(self):
        self.timer=None
        if not self.widget.winfo_exists():return
        self.window=tk.Toplevel(self.widget);self.window.withdraw();self.window.overrideredirect(True)
        tk.Label(self.window,text=self.text,bg='#171717',fg='white',padx=9,pady=6,relief='solid',bd=1,font=('Segoe UI',9)).pack()
        self.window.update_idletasks()
        x=min(self.widget.winfo_rootx()+self.widget.winfo_width()+8,self.widget.winfo_screenwidth()-self.window.winfo_reqwidth()-8)
        y=min(self.widget.winfo_rooty(),self.widget.winfo_screenheight()-self.window.winfo_reqheight()-8)
        self.window.geometry(f'+{max(0,x)}+{max(0,y)}');self.window.deiconify()
    def hide(self,event=None):
        if self.timer is not None:
            self.widget.after_cancel(self.timer);self.timer=None
        if self.window is not None:self.window.destroy();self.window=None
