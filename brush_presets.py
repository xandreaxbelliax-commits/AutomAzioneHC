"""Validated, named presets for brush, eraser, and clone stroke controls."""
import math
from pathlib import Path
import json
import tkinter as tk
from tkinter import messagebox,ttk
from app_paths import user_config_path

from automation_presets import PresetStore
from video_tools import _atomic_json

BRUSH_TOOLS=('Pennello','Gomma','Timbro clone')


def brush_defaults():
    return dict(size=15, opacity=100, hardness=100, edge='Graduale', tip='Rotonda',spacing=0,flow=100,
                clone_rotation=0.0,clone_flip_horizontal=False,clone_flip_vertical=False)


def validate_brush(config):
    result=brush_defaults()
    for key in result:
        if key in config:result[key]=config[key]
    for key,low,high in (('size',1,150),('opacity',0,100),('hardness',0,100),('spacing',0,200),('flow',1,100)):
        value=result[key]
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not low<=value<=high or int(value)!=value:
            raise ValueError(f'Valore non valido nel preset pennello: {key}')
        result[key]=int(value)
    if result['edge'] not in ('Netto','Graduale'):raise ValueError('Bordo pennello non valido.')
    if result['tip'] not in ('Rotonda','Quadrata','Diamante'):raise ValueError('Forma punta non valida.')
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
                         self.brush_spacing,self.brush_flow,self.clone_rotation,
                         self.clone_flip_horizontal,self.clone_flip_vertical):
            variable.trace_add('write',lambda *args:self.schedule_brush_tool_settings_save())
        self.tool.trace_add('write',lambda *args:self.switch_brush_tool_settings())
        self.switch_brush_tool_settings()

    def current_brush_settings(self):
        return validate_brush(dict(size=self.brush.get(),opacity=self.brush_opacity.get(),
            hardness=self.brush_hardness.get(),edge=self.brush_edge.get(),tip=self.brush_tip.get(),
            spacing=self.brush_spacing.get(),flow=self.brush_flow.get(),
            clone_rotation=self.clone_rotation.get(),
            clone_flip_horizontal=self.clone_flip_horizontal.get(),
            clone_flip_vertical=self.clone_flip_vertical.get()))

    def apply_brush_settings(self,config):
        config=validate_brush(config);self.loading_brush_tool_settings=True
        try:
            self.brush.set(config['size']);self.brush_opacity.set(config['opacity'])
            self.brush_hardness.set(config['hardness']);self.brush_edge.set(config['edge'])
            self.brush_tip.set(config['tip']);self.brush_spacing.set(config['spacing']);self.brush_flow.set(config['flow'])
            self.clone_rotation.set(config['clone_rotation'])
            self.clone_flip_horizontal.set(config['clone_flip_horizontal'])
            self.clone_flip_vertical.set(config['clone_flip_vertical'])
        finally:self.loading_brush_tool_settings=False

    def switch_brush_tool_settings(self):
        selected=self.tool.get()
        active=self.brush_settings_active_tool
        if active in BRUSH_TOOLS and active!=selected:
            self.brush_tool_settings[active]=self.current_brush_settings()
            self.save_brush_tool_settings()
        if selected not in BRUSH_TOOLS:
            self.brush_settings_active_tool=None;return
        if active==selected:return
        self.brush_settings_active_tool=selected
        self.apply_brush_settings(self.brush_tool_settings.get(selected,brush_defaults()))
        if hasattr(self,'brush_preset_selected'):self.brush_preset_selected.set('')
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


class BrushPresetUI(BrushToolSettings):
    def build_brush_preset_controls(self,panel):
        self.brush_preset_store=BrushPresetStore(user_config_path('brush_presets.json',
            legacy_path=Path(__file__).resolve().parent/'brush_presets.json'))
        error=None
        try:
            self.brush_presets=self.brush_preset_store.load()
            if not self.brush_preset_store.path.exists():self.brush_preset_store.write(self.brush_presets)
        except (OSError,ValueError,KeyError,TypeError) as error:
            self.brush_presets={'Default':brush_defaults()}
            error=str(error)
        self.brush_preset_selected=tk.StringVar(value='Default');self.brush_preset_name=tk.StringVar()
        self.brush_preset_note=tk.StringVar(value=error or 'Il preset si applica allo strumento selezionato: punta, raggio, opacità, flusso e spaziatura.')
        group=ttk.LabelFrame(panel,text='PRESET PENNELLO / GOMMA / CLONE',padding=6);group.pack(fill='x',pady=5)
        self.brush_preset_combo=ttk.Combobox(group,textvariable=self.brush_preset_selected,
            values=list(self.brush_presets),state='readonly')
        self.brush_preset_combo.pack(fill='x',pady=3)
        self.brush_preset_combo.bind('<<ComboboxSelected>>',lambda event:self.load_brush_preset())
        ttk.Label(group,text='Nome del preset da salvare').pack(anchor='w')
        ttk.Entry(group,textvariable=self.brush_preset_name).pack(fill='x',pady=3)
        row=ttk.Frame(group);row.pack(fill='x')
        ttk.Button(row,text='Salva preset',command=self.save_brush_preset).pack(side='left',expand=True,fill='x')
        self.brush_preset_delete=ttk.Button(row,text='Elimina',command=self.delete_brush_preset);self.brush_preset_delete.pack(side='left',padx=3)
        ttk.Label(group,textvariable=self.brush_preset_note,wraplength=320).pack(anchor='w',pady=3)
        self.refresh_brush_preset_delete()
        self.init_brush_tool_settings()

    def current_brush_settings(self):
        return validate_brush(dict(size=self.brush.get(),opacity=self.brush_opacity.get(),
            hardness=self.brush_hardness.get(),edge=self.brush_edge.get(),tip=self.brush_tip.get(),
            spacing=self.brush_spacing.get(),flow=self.brush_flow.get(),
            clone_rotation=self.clone_rotation.get(),
            clone_flip_horizontal=self.clone_flip_horizontal.get(),
            clone_flip_vertical=self.clone_flip_vertical.get()))

    def load_brush_preset(self):
        try:
            name=self.brush_preset_selected.get();config=validate_brush(self.brush_presets[name])
            self.apply_brush_settings(config)
            target=self.brush_settings_active_tool
            if target in BRUSH_TOOLS:
                self.brush_tool_settings[target]=self.current_brush_settings();self.save_brush_tool_settings()
            self.brush_preset_name.set('' if name=='Default' else name)
            self.brush_preset_note.set('Caricato: '+name)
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
            self.brush_preset_name.set(name);self.brush_preset_note.set('Salvato: '+name)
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
        except (OSError,ValueError,KeyError,tk.TclError) as error:self.brush_preset_note.set(str(error))
        self.refresh_brush_preset_delete()

    def refresh_brush_preset_delete(self):
        selected=getattr(self,'brush_preset_selected',None)
        if selected is not None and hasattr(self,'brush_preset_delete'):
            self.brush_preset_delete.configure(state='normal' if selected.get() not in ('','Default') and not self.busy else 'disabled')
