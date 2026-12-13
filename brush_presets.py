"""Validated, named presets for brush, eraser, and clone stroke controls."""
import math
from pathlib import Path
import json
import tkinter as tk
from tkinter import messagebox,ttk,filedialog,simpledialog
import color_picker as colorchooser
import brush_library as library
import segment_brush
import brush_effects
from layer_styles import normalize_layer_effects,render_layer_styles
from brush_collections import MAX_SIZE,BrushCollectionUI
import brush_dynamics as dynamics
import numpy as np
from PIL import Image, ImageTk
from editor import brush_coverage, calligraphic_tip_coverage
from app_paths import user_config_path
import localization

from automation_presets import PresetStore
from video_tools import _atomic_json

BRUSH_TOOLS=('Pennello','Gomma','Timbro clone')
BRUSH_TIPS=('Rotonda','Quadrata','Diamante','Calligrafica')

QUICK_BRUSH_PRESETS={
    'Pennello morbido':dict(size=32,opacity=100,hardness=0,edge='Graduale',tip='Rotonda',spacing=0,flow=100,stabilization=0),
    'Pennello duro':dict(size=16,opacity=100,hardness=100,edge='Netto',tip='Rotonda',spacing=0,flow=100,stabilization=0),
    'Matita':dict(size=4,opacity=100,hardness=100,edge='Netto',tip='Rotonda',spacing=0,flow=100,stabilization=0),
    'Aerografo':dict(size=48,opacity=70,hardness=0,edge='Graduale',tip='Rotonda',spacing=0,flow=18,stabilization=0),
    'Pennino calligrafico':dict(size=24,opacity=100,hardness=100,edge='Netto',tip='Calligrafica',spacing=0,flow=100,stabilization=0),
    'Quadrato netto':dict(size=16,opacity=100,hardness=100,edge='Netto',tip='Quadrata',spacing=0,flow=100,stabilization=0),
    'Erba realistica':dict(size=112,opacity=100,hardness=100,edge='Netto',tip='RGBA-GRASS',spacing=42,flow=100,
        stabilization=0,multicolor=False,colors=[],weights=[],gradient=None,
        dynamics=dict(angle=0,roundness=100,flip_x=0,flip_y=0,follow=0,jitter=8,rotation=24,
            scatter=35,both=1,count=1,count_jitter=0,grain=0,weave=0,period=8,transfer=0,fade=0)),
}


def render_brush_preview(config,size=(160,54),foreground='#20d7eb',background='#252a30',diameter=None):
    """Render an antialiased sample stroke with the same coverage as the brush."""
    width,height=map(int,size);width=max(1,width);height=max(1,height);scale=2
    settings=validate_brush(config)
    image=Image.new('RGBA',(width*scale,height*scale),background)
    try:color=tuple(int(foreground[index:index+2],16) for index in (1,3,5))
    except (ValueError,TypeError):color=(40,215,235)
    radius=max(2.0,min(10.0,settings['size']*.32))*scale
    if diameter is not None:radius=diameter*scale/2
    def compose(patch,origin=(0,0)):
        if settings['effects']:
            patch,pad=render_layer_styles(patch,settings['effects'])
            origin=(origin[0]-pad,origin[1]-pad)
        image.alpha_composite(patch,origin)
    if settings['segments'] and settings['composite']:
        if width<8:return image.resize((width,height))
        pts=[(x,height+height*.24*math.sin(6*x/(width*2))) for x in range(5,width*2-4,4)]
        try:result=segment_brush.ribbon(pts,settings['segments'],int(radius*2),image.size)
        except OSError:return image.resize((width,height))
        if result:
            origin,patch=result
            compose(patch,origin)
        return image.resize((width,height),Image.Resampling.LANCZOS)
    if (diameter is not None or settings['effects'] or settings['multicolor'] or settings['gradient']
            or settings['feather'] or library.image_sampled(settings['tip']) or dynamics.active(settings['dynamics'])):
        from editor import Document
        doc=Document(Image.new('RGBA',image.size))
        state=dict(base=doc.layer.pixels.copy(),coverage={},tile_size=32,palette_rng=np.random.default_rng(42),dynamics_rng=np.random.default_rng(42))
        start=(radius,height*scale/2)
        for previous,point in [(None,start),(start,(max(radius,width*scale-radius),start[1]))]:
            doc.paint(point,radius,False,previous,opacity=settings['opacity'],
                      hardness=100 if settings['edge']=='Netto' else settings['hardness'],
                      inplace=True,stroke_state=state,tip=settings['tip'],spacing=settings['spacing'],
                      flow=settings['flow'],palette=settings['colors'] if settings['multicolor'] else (),weights=settings['weights'],tip_gradient=settings['gradient'],color=foreground,feather=settings['feather'],options=settings['dynamics'])
        compose(doc.layer.pixels)
        return image.resize((width,height),Image.Resampling.LANCZOS)
    margin=int(radius+3*scale);center_y=height*scale*.52
    step=max(1.0,radius*.32)
    if settings['spacing']>0:step=max(1.0,radius*2*settings['spacing']/100)
    elif settings['flow']<100:step=max(1.0,radius*.24)
    x_values=np.arange(margin,max(margin+1,width*scale-margin),step,dtype=np.float32)
    if not len(x_values):x_values=np.asarray([width*scale/2],dtype=np.float32)
    mask=np.zeros((height*scale,width*scale),dtype=np.float32)
    hardness=100 if settings['edge']=='Netto' else settings['hardness']
    flow=settings['flow']/100;opacity=settings['opacity']/100
    for index,cx in enumerate(x_values):
        cy=center_y+math.sin(index*.18)*min(2.0,height*.04)*scale
        x0=max(0,int(math.floor(cx-radius-1)));x1=min(width*scale,int(math.ceil(cx+radius+2)))
        y0=max(0,int(math.floor(cy-radius-1)));y1=min(height*scale,int(math.ceil(cy+radius+2)))
        yy,xx=np.mgrid[y0:y1,x0:x1];dx=xx-cx;dy=yy-cy;tip=settings['tip']
        if library.sampled(tip):
            dab=library.imprint(tip,dx,dy,radius,hardness,index)*flow
        elif tip=='Calligrafica':
            diagonal=math.sqrt(.5)
            major=(dx+dy)*diagonal
            minor=(-dx+dy)*diagonal
            dab=calligraphic_tip_coverage(major,minor,radius,hardness)*flow
        else:
            if tip=='Quadrata':distance=np.maximum(np.abs(dx),np.abs(dy))/radius
            elif tip=='Diamante':distance=(np.abs(dx)+np.abs(dy))/radius
            else:distance=np.hypot(dx,dy)/radius
            dab=brush_coverage(distance,radius,hardness)*flow
        target=mask[y0:y1,x0:x1]
        if flow<1:target[:]=1-(1-target)*(1-dab)
        else:np.maximum(target,dab,out=target)
    color_layer=Image.new('RGBA',image.size,color+(255,))
    if settings['tip']=='Confetti':
        color_layer=Image.fromarray(library.confetti_rgb(0,0,*image.size,radius*2))
    color_layer.putalpha(Image.fromarray(np.rint(np.clip(mask*opacity,0,1)*255).astype(np.uint8),'L'))
    return Image.alpha_composite(image,color_layer).resize((width,height),Image.Resampling.LANCZOS)


def brush_defaults():
    return dict(effects={},composite=False,curve=0,dynamics=dynamics.DEFAULT.copy(),segments=None,feather=0,gradient=None,multicolor=False,colors=[],weights=[],size=15, opacity=100, hardness=100, edge='Graduale', tip='Rotonda',spacing=0,flow=100,stabilization=0,
                clone_rotation=0.0,clone_flip_horizontal=False,clone_flip_vertical=False)


def validate_brush(config):
    result=brush_defaults()
    for key in result:
        if key in config:result[key]=config[key]
    for key,low,high in (('curve',0,100),('feather',0,100),('size',1,MAX_SIZE),('opacity',0,100),('hardness',0,100),('spacing',0,200),('flow',1,100),('stabilization',0,500)):
        value=result[key]
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not low<=value<=high or int(value)!=value:
            raise ValueError(f'Valore non valido nel preset pennello: {key}')
        result[key]=int(value)
    if result['edge'] not in ('Netto','Graduale'):raise ValueError('Bordo pennello non valido.')
    if result['tip'] not in BRUSH_TIPS and not library.sampled(result['tip']):raise ValueError('Forma punta non valida.')
    import re
    result['effects']=normalize_layer_effects(result['effects'])
    segment_brush.validate(result['segments'])
    result['composite']=config.get('composite',bool(result['segments']))
    if type(result['composite'])!=bool:raise ValueError('Modalità pennello non valida.')
    result['dynamics']=dynamics.validate(result['dynamics'])
    g=result['gradient']
    if g is not None:
        from fill_gradient import MODES
        if not isinstance(g,dict) or g.get('mode') not in MODES or type(g.get('angle'))!=int:
            raise ValueError('Sfumatura non valida.')
        for key in ('colors','alpha'):
            rows=g.get(key)
            if not isinstance(rows,list) or not 2<=len(rows)<=101:raise ValueError('Punti non validi.')
            previous=-1
            for point in rows:
                if not isinstance(point,list) or len(point)!=2:raise ValueError('Punto non valido.')
                pos,v=point
                if type(pos)!=int or not previous<pos<=100:raise ValueError('Posizione non valida.')
                previous=pos
                if key=='colors':
                    if not isinstance(v,str) or not re.fullmatch('#[a-fA-F0-9]{6}',v):raise ValueError('Colore non valido.')
                elif type(v)!=int or not 0<=v<=100:raise ValueError('Opacità non valida.')
        result['gradient']=json.loads(json.dumps(g))
    colors=result['colors']
    if (not isinstance(result['multicolor'],bool) or not isinstance(colors,list)
            or len(colors)>32 or (result['multicolor'] and not colors)
            or any(not isinstance(c,dict) and (not isinstance(c,str) or not re.fullmatch('#[a-fA-F0-9]{6}',c)) for c in colors)):
        raise ValueError('Palette del pennello non valida.')
    weights=result['weights']
    if not isinstance(weights,list) or (weights and (len(weights)!=len(colors) or
            any(type(n)!=int or n<0 for n in weights) or sum(weights)!=100)):
        raise ValueError('Le percentuali dei colori devono totalizzare 100%.')
    result['weights']=weights.copy()
    result['colors']=[validate_brush({'gradient':c})['gradient'] if isinstance(c,dict) else c for c in colors]
    rotation=result['clone_rotation']
    if isinstance(rotation,bool) or not isinstance(rotation,(int,float)) or not math.isfinite(rotation) or not -360<=rotation<=360:
        raise ValueError('Rotazione del campione clone non valida.')
    result['clone_rotation']=float(rotation)
    for key in ('clone_flip_horizontal','clone_flip_vertical'):
        if not isinstance(result[key],bool):raise ValueError(f'Flip clone non valido: {key}')
    return result


def validate_tool_brush_settings(value):
    if not isinstance(value,dict):raise ValueError('Impostazioni pennello non valide.')
    result={tool:brush_defaults() for tool in BRUSH_TOOLS}
    for tool,config in value.items():
        if tool not in result:continue
        if not isinstance(config,dict):raise ValueError(f'Impostazioni non valide per {tool}.')
        result[tool]=validate_brush({**result[tool],**config})
    return result


class BrushToolSettings:
    """Persist independent brush controls per painting tool."""

    def init_brush_tool_settings(self):
        self.segment_enabled=tk.BooleanVar(value=False)
        self.brush_curve=tk.IntVar(value=0)
        self.dynamic_vars={k:tk.IntVar(value=v) for k,v in dynamics.DEFAULT.items()}
        self.brush_effects={}
        self.brush_segments=None
        self.brush_feather=tk.IntVar(value=0)
        self.brush_gradient=None
        self.brush_choices={}
        self.brush_weights=[]
        self.brush_colors=[]
        self.brush_multicolor=False
        self.brush_tool_settings_path=user_config_path('brush_tool_settings.json',
            legacy_path=Path(__file__).resolve().parent/'brush_tool_settings.json')
        try:
            saved=json.loads(self.brush_tool_settings_path.read_text(encoding='utf-8'))
            self.brush_tool_settings=validate_tool_brush_settings(saved)
        except (OSError,ValueError,TypeError):
            self.brush_tool_settings=validate_tool_brush_settings({})
        self.brush_settings_active_tool=None;self.loading_brush_tool_settings=False
        self.brush_settings_save_after=None
        for variable in (self.brush,self.brush_opacity,self.brush_hardness,self.brush_edge,self.brush_tip,
                         self.brush_spacing,self.brush_flow,self.brush_stabilization,self.clone_rotation,
                         self.clone_flip_horizontal,self.clone_flip_vertical):
            variable.trace_add('write',lambda *args:self.schedule_brush_tool_settings_save())
        self.tool.trace_add('write',lambda *args:self.switch_brush_tool_settings())
        self.switch_brush_tool_settings()

    def current_brush_settings(self):
        return validate_brush(dict(effects=getattr(self,'brush_effects',{}),composite=self.segment_enabled.get() if hasattr(self,'segment_enabled') else False,
            curve=self.brush_curve.get() if hasattr(self,'brush_curve') else 0,
            dynamics={k:v.get() for k,v in getattr(self,'dynamic_vars',{}).items()},segments=getattr(self,'brush_segments',None),feather=self.brush_feather.get() if hasattr(self,'brush_feather') else 0,gradient=getattr(self,'brush_gradient',None),weights=getattr(self,'brush_weights',[]),colors=getattr(self,'brush_colors',[]),multicolor=getattr(self,'brush_multicolor',False),size=self.brush.get(),opacity=self.brush_opacity.get(),
            hardness=self.brush_hardness.get(),edge=self.brush_edge.get(),tip=self.brush_tip.get(),
            spacing=self.brush_spacing.get(),flow=self.brush_flow.get(),stabilization=self.brush_stabilization.get(),
            clone_rotation=self.clone_rotation.get(),
            clone_flip_horizontal=self.clone_flip_horizontal.get(),
            clone_flip_vertical=self.clone_flip_vertical.get()))

    def apply_brush_settings(self,config):
        config=validate_brush(config);self.loading_brush_tool_settings=True
        try:
            if hasattr(self,'brush_feather'):self.brush_feather.set(config['feather'])
            self.brush_effects=config['effects']
            self.brush_segments=config['segments']
            if hasattr(self,'segment_enabled'):
                self.segment_enabled.set(config['composite'])
                self.brush_curve.set(config['curve'])
                for k,v in self.dynamic_vars.items():v.set(config['dynamics'][k])
            self.brush_gradient=config['gradient']
            self.brush_weights=config['weights']
            self.brush_colors=config['colors']
            self.brush_multicolor=config['multicolor']
            if hasattr(self,'palette_toggle'):self.refresh_palette()
            self.brush.set(config['size']);self.brush_opacity.set(config['opacity'])
            self.brush_hardness.set(config['hardness']);self.brush_edge.set(config['edge'])
            self.brush_tip.set(config['tip']);self.brush_spacing.set(config['spacing']);self.brush_flow.set(config['flow'])
            self.brush_stabilization.set(config['stabilization'])
            self.clone_rotation.set(config['clone_rotation'])
            self.clone_flip_horizontal.set(config['clone_flip_horizontal'])
            self.clone_flip_vertical.set(config['clone_flip_vertical'])
        finally:self.loading_brush_tool_settings=False

    def switch_brush_tool_settings(self):
        selected=self.tool.get()
        active=self.brush_settings_active_tool
        if active in BRUSH_TOOLS and active!=selected:
            if hasattr(self,'brush_choices'):
                self.brush_choices[active]=tuple(v.get() for v in (self.brush_quick_preset_var,self.brush_type_choice_var,self.brush_preset_selected,self.brush_preset_name))
            self.brush_tool_settings[active]=self.current_brush_settings()
            self.save_brush_tool_settings()
        if active!=selected:
            for name in ('brush_quick_preset_var','brush_type_choice_var'):
                variable=getattr(self,name,None)
                if variable is not None:variable.set('')
            self.refresh_quick_brush_preset_buttons()
        if selected not in BRUSH_TOOLS:
            self.brush_settings_active_tool=None;return
        if active==selected:return
        self.brush_settings_active_tool=selected
        self.apply_brush_settings(self.brush_tool_settings.get(selected,brush_defaults()))
        if hasattr(self,'brush_preset_selected'):self.brush_preset_selected.set('')
        if selected in getattr(self,'brush_choices',{}):
            for var,value in zip((self.brush_quick_preset_var,self.brush_type_choice_var,self.brush_preset_selected,self.brush_preset_name),self.brush_choices[selected]):
                var.set(value)
            self.refresh_quick_brush_preset_buttons()
            self.refresh_brush_preset_delete()
        if hasattr(self,'brush_preset_note'):
            self.brush_preset_note.set(f'Impostazioni indipendenti · {selected}')

    def schedule_brush_tool_settings_save(self):
        if self.loading_brush_tool_settings:return
        active=self.brush_settings_active_tool
        if active not in BRUSH_TOOLS:return
        try:self.brush_tool_settings[active]=self.current_brush_settings()
        except (ValueError,TypeError,tk.TclError):return
        if self.brush_settings_save_after is not None:
            try:self.root.after_cancel(self.brush_settings_save_after)
            except tk.TclError:pass
        self.brush_settings_save_after=self.root.after(250,self.save_brush_tool_settings)

    def save_brush_tool_settings(self):
        self.brush_settings_save_after=None
        try:_atomic_json(self.brush_tool_settings_path,validate_tool_brush_settings(self.brush_tool_settings))
        except (OSError,ValueError,TypeError,tk.TclError) as error:
            if hasattr(self,'status'):self.status.set('Impostazioni pennello non salvate: '+str(error))


class BrushPresetStore(PresetStore):
    default_factory=staticmethod(brush_defaults)
    validator=staticmethod(validate_brush)


class BrushPresetUI(BrushToolSettings,BrushCollectionUI):
    def build_brush_preset_controls(self,panel):
        self.brush_preset_store=BrushPresetStore(user_config_path('brush_presets.json',
            legacy_path=Path(__file__).resolve().parent/'brush_presets.json'))
        error=None
        try:
            self.brush_presets=self.brush_preset_store.load()
            if not self.brush_preset_store.path.exists():self.brush_preset_store.write(self.brush_presets)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            self.brush_presets={'Default':brush_defaults()}
            error=str(exc)
        self.brush_preset_selected=tk.StringVar(value='Default');self.brush_preset_name=tk.StringVar()
        self.brush_preset_note=tk.StringVar(value=error or 'Il preset si applica allo strumento selezionato: punta, raggio, opacità, flusso e spaziatura.')
        self.collection_path=user_config_path('photocraft_brushes.json')
        self.catalog=dict(QUICK_BRUSH_PRESETS)
        try:
            if json.loads(self.collection_path.read_text(encoding='utf8'))==library.PRESETS:
                self.catalog.update(library.PRESETS)
        except (OSError,ValueError):pass
        self.brush_quick_preset_by_label={localization.tr(name):name for name in self.catalog}
        self.brush_quick_preset_labels={name:label for label,name in self.brush_quick_preset_by_label.items()}
        self.brush_type_choice_var=tk.StringVar(value='')
        self.created_gallery=ttk.LabelFrame(panel,text='Pennelli creati',padding=4)
        self.created_gallery.pack(fill='x')
        self.refresh_created()
        group=ttk.LabelFrame(panel,text=localization.tr('Tipi e preset personalizzati'),padding=6);group.pack(fill='x',pady=5)
        ttk.Label(group,text=localization.tr('Anteprima pennello')).pack(anchor='w')
        self.brush_preview=tk.Canvas(group,height=58,bg='#252a30',highlightthickness=1,
                                    highlightbackground='#52616d')
        self.brush_preview.pack(fill='x',pady=(2,5))
        ttk.Label(group,text=localization.tr('Tipi di pennello')).pack(anchor='w')
        quick_grid=ttk.Frame(group);quick_grid.pack(fill='x',pady=2)
        self.brush_quick_preset_var=tk.StringVar(value='')
        self.brush_quick_preset_buttons={}
        self.brush_quick_preset_images=[]
        self.quick_grid=quick_grid
        self.category=ttk.Combobox(group,state='readonly')
        self.category.pack(fill='x',before=quick_grid)
        self.category.bind('<<ComboboxSelected>>',self.show_category)
        self.install_button=ttk.Button(group,text='Installa raccolta PhotoCraft',command=self.install_collection)
        if len(self.catalog)==len(QUICK_BRUSH_PRESETS):self.install_button.pack(fill='x')
        self.show_category()
        quick_grid.columnconfigure(0,weight=1);quick_grid.columnconfigure(1,weight=1)
        self.refresh_quick_brush_preset_buttons()
        self.init_brush_tool_settings()
        self.brush_preview_after=None
        self.brush_preview_canvases=[self.brush_preview]
        self.brush_preview_images={}
        for variable in (self.brush,self.brush_opacity,self.brush_hardness,self.brush_edge,
                         self.brush_tip,self.brush_spacing,self.brush_flow,self.brush_stabilization,self.foreground):
            variable.trace_add('write',lambda *args:self.schedule_brush_preview())
        self.brush_preview.bind('<Double-Button-1>',lambda e:brush_effects.large_preview(self))
        self.brush_preview.bind('<Configure>',lambda event:self.schedule_brush_preview(),add='+')
        self.schedule_brush_preview()

    def build_brush_actions(self,panel,tabs):
        bar=ttk.LabelFrame(panel,text='I miei pennelli',padding=4)
        bar.pack(fill='x',before=tabs)
        self.brush_actions=bar
        imports=ttk.Frame(bar)
        imports.pack(fill='x')
        ttk.Button(imports,text='Importa PNG a colori…',command=self.import_tip).pack(side='left',expand=True,fill='x')
        ttk.Button(imports,text='Punte recenti…',command=self.recent_image_tips).pack(side='left',expand=True,fill='x')
        self.png_original=tk.BooleanVar(master=bar)
        def change_png_color():
            base=self.brush_tip.get().removeprefix('TINT-')
            if library.image_sampled(base):
                self.brush_tip.set(base if self.png_original.get() else 'TINT-'+base)
                self.schedule_brush_preview()
                self.schedule_brush_tool_settings_save()
        original=ttk.Checkbutton(bar,text='Usa colori originali del PNG',
                                 variable=self.png_original,command=change_png_color)
        original.pack(anchor='w')
        hint=ttk.Label(bar,wraplength=275)
        hint.pack(anchor='w')
        def sync_png_color(*args):
            tip=self.brush_tip.get()
            available=library.image_sampled(tip.removeprefix('TINT-'))
            self.png_original.set(library.image_sampled(tip))
            original.configure(state='normal' if available else 'disabled')
            hint.configure(text=('Togli la spunta per usare colore, palette o sfumatura.'
                                 if self.png_original.get() else 'Usa colore, palette o sfumatura.')
                           if available else 'Importa un PNG a colori o scegli Erba realistica.')
        self.brush_tip.trace_add('write',sync_png_color)
        sync_png_color()
        def toggle_segments():
            if self.segment_enabled.get() and not self.brush_segments:
                self.brush_segments=dict(ids=segment_brush.ROPE.copy(),mode='Ripeti',reverse=False)
            self.palette_changed()
        ttk.Checkbutton(bar,text='Pennello componibile',variable=self.segment_enabled,command=toggle_segments).pack(anchor='w')
        line=ttk.Frame(bar);line.pack(fill='x')
        ttk.Label(line,text='Levigatura curve %').pack(side='left')
        tk.Scale(line,from_=0,to=100,variable=self.brush_curve,orient='horizontal',length=90,
                 bg='#272a30',fg='white',highlightthickness=0).pack(side='left',fill='x',expand=True)
        for var in [self.brush_curve,*self.dynamic_vars.values()]:
            var.trace_add('write',lambda *args:(self.schedule_brush_preview(),self.schedule_brush_tool_settings_save()))
        self.segment_button=ttk.Button(bar,command=lambda:segment_brush.dialog(self))
        self.segment_button.pack(fill='x')
        self.effects_button=ttk.Button(bar,command=lambda:brush_effects.BrushEffects(self))
        self.effects_button.pack(fill='x')
        self.palette_toggle=tk.BooleanVar(value=self.brush_multicolor)
        line=ttk.Frame(bar);line.pack(fill='x')
        ttk.Checkbutton(line,text='Colori casuali per impronta',variable=self.palette_toggle,
                        command=self.toggle_palette).pack(side='left')
        ttk.Button(line,text='+ Colore',command=self.pick_palette_color,width=9).pack(side='right')
        self.gradient_button=ttk.Button(bar,text='Sfumatura…',command=self.edit_tip_gradient)
        self.gradient_button.pack(fill='x')
        ttk.Button(bar,text='+ Gradiente nella palette',command=lambda:self.edit_tip_gradient(add=True)).pack(fill='x')
        row=ttk.Frame(bar);row.pack(fill='x')
        ttk.Label(row,text='Bordo sfumato %').pack(side='left')
        tk.Scale(row,from_=0,to=100,orient='horizontal',variable=self.brush_feather,
                 highlightthickness=0,bg='#272a30',fg='white',length=100).pack(side='left',fill='x',expand=True)
        self.brush_feather.trace_add('write',lambda *args:(self.schedule_brush_preview(),self.schedule_brush_tool_settings_save()))
        self.palette_row=ttk.Frame(bar)
        self.palette_row.pack(fill='x')
        self.refresh_palette()
        self.active_brush_text=tk.StringVar()
        def show_active(*args):
            name=self.brush_preset_selected.get() or self.brush_type_choice_var.get() or self.brush_tip.get()
            self.active_brush_text.set('Attivo · '+name)
        for var in (self.brush_preset_selected,self.brush_type_choice_var,self.brush_tip):
            var.trace_add('write',show_active)
        show_active()
        ttk.Label(bar,textvariable=self.active_brush_text).pack(anchor='w')
        self.brush_preset_combo=ttk.Combobox(bar,textvariable=self.brush_preset_selected,
            values=list(self.brush_presets),state='readonly',width=16)
        self.brush_preset_combo.pack(fill='x')
        self.brush_preset_combo.bind('<<ComboboxSelected>>',lambda event:self.load_brush_preset())
        buttons=ttk.Frame(bar)
        buttons.pack(fill='x')
        actions=[('Nuovo…',self.new_brush),('Modifica',self.edit_brush),
                 ('Salva modifiche',self.save_current_brush),('PNG come maschera…',lambda:self.import_tip(mask=True)),
                 ('Da selezione/livello',self.capture_tip),('Elimina',self.delete_brush_preset)]
        for i,(label,action) in enumerate(actions):
            button=ttk.Button(buttons,text=label,command=action,width=1)
            button.grid(row=i//2,column=i%2,sticky='ew',padx=1,pady=1)
        self.brush_preset_delete=button
        for col in (0,1):buttons.columnconfigure(col,weight=1,uniform='actions')
        ttk.Label(bar,textvariable=self.brush_preset_note,wraplength=280).pack(anchor='w')
        self.refresh_brush_preset_delete()

    def edit_tip_gradient(self,add=False,index=None):
        if add and index is None and len(self.brush_colors)>=32:
            self.brush_preset_note.set('Massimo 32 colori o gradienti.')
            return
        from fill_gradient import GradientPanel,stops
        owner=self.brush_actions.winfo_toplevel()
        win=tk.Toplevel(owner)
        win.title('Sfumatura del pennello')
        win.transient(owner)
        frame=ttk.Frame(win,padding=10)
        frame.pack(fill='both',expand=True)
        panel=GradientPanel(frame,self.foreground)
        panel.enabled.set(True)
        g=self.brush_colors[index] if index is not None else self.brush_gradient
        if g:
            panel.colors=[v.copy() for v in g['colors']]
            panel.alphas=[v.copy() for v in g['alpha']]
            panel.mode.set(g['mode']);panel.angle.set(g['angle'])
            panel.combo.set('')
        elif len(self.brush_colors)>1 and all(isinstance(c,str) for c in self.brush_colors):
            panel.colors=stops(self.brush_colors)
            panel.alphas=[[0,100],[100,100]]
            panel.combo.set('')
        panel.active=panel.colors[0]
        panel.draw()
        def apply():
            g=panel.config()
            if g:
                g['alpha']=[[p,round(a*panel.opacity.get()/100)] for p,a in g['alpha']]
                self.brush_multicolor=False
            if add:
                if not g:return
                if index is None:
                    self.brush_colors.append(g)
                    self.brush_weights=[]
                else:self.brush_colors[index]=g
                self.brush_multicolor=True
                self.brush_gradient=None
            else:self.brush_gradient=g
            win.destroy()
            self.palette_changed()
        row=ttk.Frame(win,padding=6);row.pack(fill='x')
        ttk.Button(row,text=('Salva nella palette' if add else 'Applica al pennello'),command=apply).pack(side='left')
        ttk.Button(row,text='Annulla',command=win.destroy).pack(side='right')
        win.grab_set()

    @staticmethod
    def palette_chip(parent,color,command=None):
        chip=tk.Button(parent,command=command,bd=1,highlightthickness=0) if command else tk.Label(parent)
        if isinstance(color,dict):
            from fill_gradient import render
            img=render((24,20),(0,0,24,20),color)
            chip.photo=ImageTk.PhotoImage(img,master=parent)
            chip.configure(image=chip.photo,bg='#343434')
        else:chip.configure(bg=color,width=2)
        return chip

    def refresh_palette(self):
        self.segment_button.configure(text='Segmenti attivi · Modifica…' if self.segment_enabled.get() else 'Pennello a segmenti · Corda…')
        self.effects_button.configure(text=f'Effetti pennello ({len(self.brush_effects)})…')
        self.gradient_button.configure(text='Sfumatura attiva · Modifica…' if self.brush_gradient else 'Sfumatura multicolore…')
        self.palette_toggle.set(self.brush_multicolor)
        for chip in self.palette_row.winfo_children():chip.destroy()
        for i,color in enumerate(self.brush_colors):
            chip=self.palette_chip(self.palette_row,color,
                           command=lambda n=i:self.pick_palette_color(n))
            chip.grid(row=i//8,column=i%8,padx=1,pady=1)
            chip.bind('<Button-3>',lambda event,n=i:self.remove_palette_color(n))
        if self.brush_colors:
            ttk.Button(self.palette_row,text='Percentuali colori…',command=self.edit_weights).grid(
                row=(len(self.brush_colors)+7)//8+1,columnspan=8,sticky='ew')
            ttk.Label(self.palette_row,text='Clic per modificare · Tasto destro per togliere').grid(
                row=(len(self.brush_colors)+7)//8,columnspan=8,sticky='w')

    def edit_weights(self):
        count=len(self.brush_colors)
        if not count:return
        win=tk.Toplevel(self.brush_actions)
        win.title('Percentuali colori')
        win.transient(self.brush_actions.winfo_toplevel())
        win.resizable(False,False)
        ttk.Label(win,text='Probabilità per impronta · Totale 100%\nUltimo colore calcolato automaticamente.',
                  padding=8).pack()
        grid=ttk.Frame(win,padding=6)
        grid.pack()
        values=[]
        equal=[100//count+int(i<100%count) for i in range(count)]
        for i,(color,weight) in enumerate(zip(self.brush_colors,self.brush_weights or equal)):
            row,col=i%8,(i//8)*3
            self.palette_chip(grid,color).grid(row=row,column=col,padx=3,pady=3)
            var=tk.StringVar(win,value=str(weight))
            values.append(var)
            ttk.Spinbox(grid,textvariable=var,from_=0,to=100,width=4,
                        state='readonly' if i==count-1 else 'normal').grid(row=row,column=col+1)
            ttk.Label(grid,text='%').grid(row=row,column=col+2,padx=(2,8))
        status=tk.StringVar(win)
        ttk.Label(win,textvariable=status).pack()
        buttons=ttk.Frame(win,padding=6)
        buttons.pack()
        def update(*args):
            try:
                parts=[int(v.get()) for v in values[:-1]]
                if any(n<0 for n in parts) or sum(parts)>100:raise ValueError
            except ValueError:
                values[-1].set('')
                status.set('Usa numeri interi da 0 a 100. Totale massimo 100%.')
                apply.configure(state='disabled')
                return
            values[-1].set(str(100-sum(parts)))
            status.set('Totale 100%')
            apply.configure(state='normal')
        def save():
            self.brush_weights=[int(v.get()) for v in values]
            win.destroy()
            self.palette_changed()
        def balance():
            for v,n in zip(values,equal):v.set(str(n))
        ttk.Button(buttons,text='Parti uguali',command=balance).pack(side='left')
        ttk.Button(buttons,text='Annulla',command=win.destroy).pack(side='left')
        apply=ttk.Button(buttons,text='Applica',command=save)
        apply.pack(side='left')
        for v in values[:-1]:v.trace_add('write',update)
        update()
        win.grab_set()

    def palette_changed(self):
        self.refresh_palette()
        self.schedule_brush_preview()
        self.schedule_brush_tool_settings_save()

    def toggle_palette(self):
        self.brush_multicolor=self.palette_toggle.get()
        if self.brush_multicolor:self.brush_gradient=None
        if self.brush_multicolor and not self.brush_colors:
            self.brush_colors=[self.foreground.get()]
        self.palette_changed()

    def pick_palette_color(self,index=None):
        if index is None and len(self.brush_colors)>=32:
            self.brush_preset_note.set('Massimo 32 colori. Tasto destro per rimuoverne uno.')
            return
        if index is not None and isinstance(self.brush_colors[index],dict):
            return self.edit_tip_gradient(add=True,index=index)
        initial=self.foreground.get() if index is None else self.brush_colors[index]
        color=colorchooser.askcolor(initialcolor=initial,parent=self.brush_actions)[1]
        if not color:return
        if index is None:
            self.brush_colors.append(color)
            self.brush_weights=[]
        else:self.brush_colors[index]=color
        self.brush_gradient=None
        self.brush_multicolor=True
        self.palette_changed()

    def remove_palette_color(self,index):
        self.brush_colors.pop(index)
        self.brush_weights=[]
        if not self.brush_colors:self.brush_multicolor=False
        self.palette_changed()

    def edit_brush(self):
        self.brush_options_tabs.select(0)
        self.brush_preset_note.set('Regola la punta e i parametri, poi premi Salva modifiche.')

    def new_brush(self):
        name=simpledialog.askstring('Nuovo pennello','Nome per la copia delle impostazioni attuali',
                                    initialvalue=self.brush_preset_name.get(),parent=self.brush_actions)
        if name is None:return
        self.brush_preset_name.set(name)
        self.save_brush_preset()
        if self.brush_preset_selected.get()==name.strip() and name.strip() not in ('','Default'):
            self.edit_brush()

    def save_current_brush(self):
        selected=self.brush_preset_selected.get()
        if selected in ('','Default'):
            self.new_brush()
            return
        self.brush_preset_name.set(selected)
        self.save_brush_preset()

    def register_brush_preview_canvas(self,canvas):
        canvas.bind('<Double-Button-1>',lambda e:brush_effects.large_preview(self))
        if canvas not in self.brush_preview_canvases:self.brush_preview_canvases.append(canvas)
        canvas.bind('<Configure>',lambda event:self.schedule_brush_preview(),add='+')
        self.schedule_brush_preview()

    def install_collection(self):
        if not messagebox.askokcancel('Raccolta PhotoCraft',
                '30 preset adattati da ArtCraft Team e collaboratori di PhotoCraft (MIT).\n'
                'https://github.com/storytold/photocraft\n\n'
                'Le punte sono ricreate per AutomAzioneHC. Texture e dinamiche possono differire. '
                'Le varianti a pressione sono escluse. Crediti e licenza in THIRD_PARTY_NOTICES.md.\n\n'
                'Installare i preset nel profilo locale senza download?',parent=self.quick_grid):return
        try:
            self.collection_path.parent.mkdir(parents=True,exist_ok=True)
            _atomic_json(self.collection_path,library.PRESETS)
        except OSError as exc:
            messagebox.showerror('PhotoCraft',str(exc),parent=self.quick_grid)
            return
        self.catalog.update(library.PRESETS)
        for name in library.PRESETS:
            label=localization.tr(name)
            self.brush_quick_preset_by_label[label]=name
            self.brush_quick_preset_labels[name]=label
        self.brush_type_choice.configure(values=list(self.brush_quick_preset_by_label))
        self.install_button.pack_forget()
        self.show_category()
        self.category.current(1)
        self.show_category()

    def import_tip(self,mask=False):
        path=filedialog.askopenfilename(parent=self.quick_grid,filetypes=[('PNG','*.png')])
        if not path:return
        try:
            with Image.open(path,formats=['PNG']) as im:self.use_tip(im,Path(path).stem,mask=mask)
        except (OSError,ValueError,Image.DecompressionBombError) as exc:
            messagebox.showerror('PNG',str(exc),parent=self.quick_grid)

    def recent_image_tips(self):
        folder=library.config_dir()/'tips'
        files=sorted((p for p in folder.glob('RGBA-*.png') if library.image_sampled(p.stem)),
                     key=lambda p:p.stat().st_mtime,reverse=True)
        if not files:
            messagebox.showinfo('Punte recenti','Importa prima un PNG a colori.',parent=self.brush_actions)
            return
        win=tk.Toplevel(self.brush_actions)
        win.title('Punte recenti')
        win.transient(self.brush_actions.winfo_toplevel())
        choice=ttk.Combobox(win,state='readonly',width=38)
        choice.pack(fill='x',padx=10,pady=8)
        preview=ttk.Label(win,anchor='center')
        preview.pack(fill='both',expand=True,padx=10)
        def apply():
            path=files[choice.current()]
            self.activate_image_tip(path.stem,'Punta PNG',reset_spacing=False)
            win.destroy()
        use=ttk.Button(win,text='Usa questa punta',command=apply)
        use.pack(pady=8)
        def show(event=None):
            try:
                with Image.open(files[choice.current()],formats=['PNG']) as src:
                    size=src.size
                    src.thumbnail((320,240),Image.Resampling.LANCZOS)
                    preview.photo=ImageTk.PhotoImage(src,master=win)
                preview.configure(image=preview.photo,text=f'{size[0]} × {size[1]} px',compound='top')
                use.configure(state='normal')
            except OSError:
                preview.configure(image='',text='PNG non disponibile')
                use.configure(state='disabled')
        choice.configure(values=[f'Punta {i+1}'+(' · attiva' if p.stem==self.brush_tip.get().removeprefix('TINT-') else '')
                                 for i,p in enumerate(files)])
        choice.bind('<<ComboboxSelected>>',show)
        choice.current(0)
        show()

    def capture_tip(self):
        if not self.doc:return
        layer=self.doc.layer
        image=layer.pixels.copy()
        if self.doc.selection is not None:
            from PIL import ImageChops
            mask=self.doc.selection.crop((layer.x,layer.y,layer.x+image.width,layer.y+image.height))
            image.putalpha(ImageChops.multiply(image.getchannel('A'),mask))
            if image.getbbox():image=image.crop(image.getbbox())
        if library.sampled(self.brush_tip.get()) and not messagebox.askokcancel(
                'Crea punta dal livello',
                f'Usare i pixel del livello “{layer.name}” ({image.width} × {image.height} px) come nuova punta?\n'
                'Le parti già tagliate resteranno tagliate. Per cambiare dimensione usa il cursore Dimensione.',
                parent=self.brush_actions,default='cancel'):return
        try:self.use_tip(image,layer.name)
        except (OSError,ValueError) as exc:messagebox.showerror('Punta',str(exc),parent=self.quick_grid)

    def use_tip(self,image,name,mask=False):
        tip=library.save_tip(image) if mask else library.save_image_tip(image)
        self.activate_image_tip(tip,name)

    def activate_image_tip(self,tip,name,reset_spacing=True):
        self.segment_enabled.set(False)
        self.refresh_palette()
        self.brush_preset_selected.set('')
        self.refresh_brush_preset_delete()
        self.brush_quick_preset_var.set('')
        self.refresh_quick_brush_preset_buttons()
        self.brush_tip.set(tip)
        if reset_spacing:self.brush_spacing.set(30)
        self.brush_preset_name.set(name)
        self.brush_type_choice_var.set('')
        self.brush_preset_note.set('Punta pronta. Regola i parametri e premi Salva modifiche.')

    def show_category(self,event=None):
        quick_grid=self.quick_grid
        groups={'Base':QUICK_BRUSH_PRESETS}
        if len(self.catalog)>len(QUICK_BRUSH_PRESETS):groups.update(library.GROUPS)
        self.category.configure(values=list(groups))
        if self.category.get() not in groups:self.category.current(0)
        names=groups[self.category.get()]
        for child in quick_grid.winfo_children():child.destroy()
        self.brush_quick_preset_buttons.clear()
        self.brush_quick_preset_images.clear()
        for index,name in enumerate(names):
            preview=ImageTk.PhotoImage(render_brush_preview(self.catalog[name],(108,38)),master=quick_grid)
            self.brush_quick_preset_images.append(preview)
            button=tk.Button(quick_grid,text=localization.tr(name),image=preview,compound='top',
                command=lambda key=name:self.select_quick_brush_preset(key),bd=1,relief='raised',
                bg='#29323a',fg='#e8f4f8',activebackground='#435665',activeforeground='white',
                highlightthickness=1,highlightbackground='#52616d',cursor='hand2',
                font=('Segoe UI',8),wraplength=120)
            button.grid(row=index//2,column=index%2,sticky='ew',padx=2,pady=2)
            button.bind('<Double-Button-1>',lambda e,n=name:(brush_effects.large_preview(self,self.catalog[n]),'break')[1])
            self.brush_quick_preset_buttons[name]=button
        self.refresh_quick_brush_preset_buttons()

    def select_quick_brush_preset(self,name):
        self.brush_quick_preset_var.set(name)
        for group,items in {'Base':QUICK_BRUSH_PRESETS,**library.GROUPS}.items():
            if name in items and self.category.get()!=group:
                self.category.set(group);self.show_category()
                break
        if hasattr(self,'brush_type_choice_var'):
            self.brush_type_choice_var.set(self.brush_quick_preset_labels.get(name,''))
        self.refresh_quick_brush_preset_buttons()
        self.apply_quick_brush_preset()

    def refresh_quick_brush_preset_buttons(self):
        variable=getattr(self,'brush_quick_preset_var',None)
        selected=variable.get() if variable is not None else ''
        for name,button in getattr(self,'brush_quick_preset_buttons',{}).items():
            active=name==selected
            try:
                button.configure(relief='sunken' if active else 'raised',
                    highlightbackground='#20d9f2' if active else '#52616d',
                    highlightcolor='#20d9f2' if active else '#52616d',
                    highlightthickness=3 if active else 1)
            except tk.TclError:pass

    def choose_brush_type_preset(self,event=None):
        name=self.brush_quick_preset_by_label.get(self.brush_type_choice_var.get())
        if name is not None:self.select_quick_brush_preset(name)

    def schedule_brush_preview(self):
        if not hasattr(self,'brush_preview') or not self.brush_preview.winfo_exists():return
        if self.brush_preview_after is not None:
            try:self.root.after_cancel(self.brush_preview_after)
            except tk.TclError:pass
        self.brush_preview_after=self.root.after(45,self.refresh_brush_preview)

    def refresh_brush_preview(self):
        self.brush_preview_after=None
        canvases=[canvas for canvas in getattr(self,'brush_preview_canvases',())
                  if canvas.winfo_exists()]
        if not canvases:return
        config=self.current_brush_settings()
        foreground=self.foreground.get()
        try:
            for canvas in canvases:
                width=max(180,canvas.winfo_width());height=54
                image=render_brush_preview(config,(width,height),foreground)
                photo=ImageTk.PhotoImage(image,master=self.root)
                self.brush_preview_images[canvas]=photo
                canvas.delete('all')
                canvas.create_image(0,0,image=photo,anchor='nw')
        except (ValueError,TypeError,tk.TclError):return

    def current_brush_settings(self):
        return validate_brush(dict(effects=getattr(self,'brush_effects',{}),composite=self.segment_enabled.get() if hasattr(self,'segment_enabled') else False,
            curve=self.brush_curve.get() if hasattr(self,'brush_curve') else 0,
            dynamics={k:v.get() for k,v in getattr(self,'dynamic_vars',{}).items()},segments=getattr(self,'brush_segments',None),feather=self.brush_feather.get() if hasattr(self,'brush_feather') else 0,gradient=getattr(self,'brush_gradient',None),weights=getattr(self,'brush_weights',[]),colors=getattr(self,'brush_colors',[]),multicolor=getattr(self,'brush_multicolor',False),size=self.brush.get(),opacity=self.brush_opacity.get(),
            hardness=self.brush_hardness.get(),edge=self.brush_edge.get(),tip=self.brush_tip.get(),
            spacing=self.brush_spacing.get(),flow=self.brush_flow.get(),stabilization=self.brush_stabilization.get(),
            clone_rotation=self.clone_rotation.get(),
            clone_flip_horizontal=self.clone_flip_horizontal.get(),
            clone_flip_vertical=self.clone_flip_vertical.get()))

    def apply_quick_brush_preset(self,event=None):
        name=self.brush_quick_preset_var.get()
        config=self.catalog.get(name)
        if config is None:return
        self.brush_preset_selected.set('')
        self.brush_preset_name.set(name+' personalizzato')
        self.refresh_brush_preset_delete()
        current=self.current_brush_settings();current.update(config);current['composite']=False
        try:
            self.apply_brush_settings(current)
            target=self.brush_settings_active_tool
            if target in BRUSH_TOOLS:
                self.brush_tool_settings[target]=self.current_brush_settings();self.save_brush_tool_settings()
            self.brush_preset_note.set(localization.tr('Preset rapido')+': '+localization.tr(name))
            self.schedule_brush_preview()
        except (ValueError,TypeError,KeyError,tk.TclError) as error:
            self.brush_preset_note.set(str(error))

    def load_brush_preset(self):
        try:
            name=self.brush_preset_selected.get();config=validate_brush(self.brush_presets[name])
            # Named presets can combine settings that do not match one of the
            # six built-in brush types. Clear both linked selectors so the UI
            # does not keep claiming, for example, that a custom tip is Pencil.
            for variable_name in ('brush_quick_preset_var','brush_type_choice_var'):
                variable=getattr(self,variable_name,None)
                if variable is not None:variable.set('')
            self.refresh_quick_brush_preset_buttons()
            self.apply_brush_settings(config)
            target=self.brush_settings_active_tool
            if target in BRUSH_TOOLS:
                self.brush_tool_settings[target]=self.current_brush_settings();self.save_brush_tool_settings()
            self.brush_preset_name.set('' if name=='Default' else name)
            self.brush_preset_note.set('Caricato: '+name)
            self.schedule_brush_preview()
        except (ValueError,TypeError,KeyError,tk.TclError) as error:self.brush_preset_note.set(str(error))
        self.refresh_brush_preset_delete()

    def save_brush_preset(self):
        try:
            name=self.brush_preset_name.get().strip();config=self.current_brush_settings()
            existing=next((key for key in self.brush_presets if key.casefold()==name.casefold()),None)
            if existing and existing!='Default' and not messagebox.askyesno('Aggiorna preset pennello',
                f'Sostituire «{existing}»?',parent=self.root):return
            name=self.brush_preset_store.save(name,config);self.brush_presets=self.brush_preset_store.load()
            self.brush_preset_combo.configure(values=list(self.brush_presets));self.brush_preset_selected.set(name)
            self.brush_quick_preset_var.set('')
            self.brush_type_choice_var.set('')
            self.refresh_quick_brush_preset_buttons()
            self.brush_preset_name.set(name);self.brush_preset_note.set('Salvato: '+name)
            self.refresh_created(name)
        except (OSError,ValueError,TypeError,KeyError,tk.TclError) as error:self.brush_preset_note.set(str(error))
        self.refresh_brush_preset_delete()

    def delete_brush_preset(self):
        name=self.brush_preset_selected.get()
        if not name or name=='Default':self.brush_preset_note.set('Default è protetto.');return
        if not messagebox.askyesno('Elimina preset pennello',f'Eliminare «{name}»?',parent=self.root):return
        try:
            self.brush_preset_store.delete(name);self.brush_presets=self.brush_preset_store.load()
            self.brush_preset_combo.configure(values=list(self.brush_presets));self.brush_preset_selected.set('')
            self.brush_preset_name.set('');self.brush_preset_note.set('Eliminato: '+name)
            self.refresh_created()
        except (OSError,ValueError,KeyError,tk.TclError) as error:self.brush_preset_note.set(str(error))
        self.refresh_brush_preset_delete()

    def refresh_brush_preset_delete(self):
        selected=getattr(self,'brush_preset_selected',None)
        if selected is not None and hasattr(self,'brush_preset_delete'):
            self.brush_preset_delete.configure(state='normal' if selected.get() not in ('','Default') and not self.busy else 'disabled')
