"""Optional per-imprint dynamics and smoothing for freehand strokes."""
import math
import tkinter as tk
from tkinter import ttk
import numpy as np

GROUPS={
    'Forma punta':[('angle','Angolo °',-180,180,0),('roundness','Rotondità %',5,100,100),
                   ('flip_x','Rifletti X',0,1,0),('flip_y','Rifletti Y',0,1,0),('follow','Segui direzione',0,1,0)],
    'Dinamica forme':[('jitter','Variazione misura %',0,95,0),('rotation','Rotazione casuale °',0,180,0)],
    'Dispersione':[('scatter','Dispersione %',0,200,0),('both','Entrambi gli assi',0,1,0),
                   ('count','Impronte per passo',1,12,1),('count_jitter','Variazione quantità %',0,100,0)],
    'Texture':[('grain','Grana %',0,100,0),('weave','Tela %',0,100,0),('period','Scala tela (px)',2,32,8)],
    'Trasferimento':[('transfer','Variazione opacità %',0,100,0),('fade','Dissolvi in N impronte',0,500,0)],
}
FIELDS=[field for group in GROUPS.values() for field in group]
DEFAULT={k:d for k,_,_,_,d in FIELDS}


def validate(settings):
    if not isinstance(settings,dict):raise ValueError('Dinamica pennello non valida.')
    result={}
    for key,label,lo,hi,default in FIELDS:
        value=settings.get(key,default)
        if type(value)!=int or not lo<=value<=hi:raise ValueError(label)
        result[key]=value
    return result


def active(settings):
    return any(settings[k]!=DEFAULT[k] for k in DEFAULT if k not in ('period','both'))


def setup(studio,tabs):
    panel=ttk.LabelFrame(tabs,text='Dinamiche',padding=5)
    panel.pack(fill='x',pady=4)
    side=ttk.Frame(panel);side.pack(side='left',fill='y')
    right=ttk.Frame(panel);right.pack(side='left',fill='both',expand=True,padx=(5,0))
    preview=tk.Canvas(right,width=120,height=56,bg='#252a30',highlightthickness=0)
    preview.pack(fill='x')
    studio.register_brush_preview_canvas(preview)
    box=ttk.Frame(right);box.pack(fill='x')
    def select(group):
        for widget in box.winfo_children():widget.destroy()
        for name,button in buttons.items():
            button.configure(bg='#465e71' if name==group else '#29323a')
        if group=='Forma punta':
            dial=tk.Canvas(box,width=88,height=88,bg='#252a30',highlightthickness=0)
            dial.pack()
            def draw(*args):
                dial.delete('all')
                a=math.radians(studio.dynamic_vars['angle'].get())
                r=studio.dynamic_vars['roundness'].get()/100
                pts=[]
                for t in np.linspace(0,math.tau,48):
                    x,y=34*math.cos(t),34*r*math.sin(t)
                    pts.extend((44+x*math.cos(a)-y*math.sin(a),44+x*math.sin(a)+y*math.cos(a)))
                dial.create_polygon(*pts,outline='#a7c7d7',fill='#354954')
                dial.create_line(44,44,44+37*math.cos(a),44+37*math.sin(a),fill='#18d5ef',arrow='last')
            def rotate(event):
                studio.dynamic_vars['angle'].set(round(math.degrees(math.atan2(event.y-44,event.x-44))))
            dial.bind('<Button-1>',rotate)
            dial.bind('<B1-Motion>',rotate)
            for key in ('angle','roundness'):
                var=studio.dynamic_vars[key]
                handle=var.trace_add('write',draw)
                dial.bind('<Destroy>',lambda e,v=var,h=handle:v.trace_remove('write',h),add='+')
            draw()
        for key,label,lo,hi,_ in GROUPS[group]:
            var=studio.dynamic_vars[key]
            if hi==1:
                ttk.Checkbutton(box,text=label,variable=var).pack(anchor='w')
            else:
                ttk.Label(box,text=label).pack(anchor='w')
                tk.Scale(box,variable=var,from_=lo,to=hi,length=90,orient='horizontal',
                         bg='#272a30',fg='white',highlightthickness=0).pack(fill='x')
    buttons={}
    for name in GROUPS:
        buttons[name]=tk.Button(side,text=name,fg='white',anchor='w',bd=0,pady=6,
                                command=lambda g=name:select(g))
        buttons[name].pack(fill='x',pady=1)
    def reset():
        for key,var in studio.dynamic_vars.items():var.set(DEFAULT[key])
    ttk.Button(right,text='Azzera dinamiche',command=reset).pack(fill='x',pady=6)
    ttk.Label(right,text='Per le punte normali. La spaziatura determina la distanza tra impronte.',wraplength=145).pack()
    select('Forma punta')


def smooth(previous,raw,amount):
    """Distance-dependent tether limits lag during fast movement."""
    distance=math.dist(previous,raw)
    if not amount or distance<.01:return raw
    lag=amount*.16
    k=distance/(distance+lag)
    return tuple(a+(b-a)*k for a,b in zip(previous,raw))


def transform(opts,rng,index,direction,radius,cx,cy):
    angle=math.radians(opts['angle']+rng.uniform(-1,1)*opts['rotation'])
    if opts['follow']:angle+=direction
    spread=radius*opts['scatter']/50
    across=rng.uniform(-spread,spread)
    along=rng.uniform(-spread,spread) if opts['both'] else 0
    cx+=along*math.cos(direction)-across*math.sin(direction)
    cy+=along*math.sin(direction)+across*math.cos(direction)
    size=max(.5,radius*(1-rng.random()*opts['jitter']/100))
    factor=1-rng.random()*opts['transfer']/100
    if opts['fade']:factor*=max(0,1-index/opts['fade'])
    return cx,cy,size,angle,factor


def texture(dab,x,y,options,rng):
    if options['grain']:dab*=1-rng.random(dab.shape)*options['grain']/100
    if options['weave']:
        phase=math.tau/options['period']
        dab*=1-(2+np.cos(x*phase)+np.cos(y*phase))*options['weave']/400
    return dab
