"""Independent presets for lasso and magnetic snapping settings."""
from pathlib import Path
import math
import tkinter as tk
from tkinter import ttk,messagebox
from automation_presets import PresetStore
from app_paths import user_config_path

FIELDS={
 'antialias':('selection_antialias',True,None,None),
 'feather':('selection_feather',0.,0,100),
 'feather_intensity':('selection_feather_intensity',100,1,100),
 'feather_sharpness':('selection_feather_sharpness',0,0,100),
 'strength':('lasso_strength',100,1,100),
 'angle_step':('lasso_angle_step',45,15,90),
 'radius':('lasso_magnet_radius',12,2,40),
 'color':('lasso_magnet_color',12,0,255),
 'opacity':('lasso_magnet_opacity',5.,0,100),
 'use_color':('lasso_magnet_use_color',True,None,None),
 'use_opacity':('lasso_magnet_use_opacity',True,None,None),
 'magnet_only_append':('lasso_magnet_only_append',False,None,None)}
def lasso_defaults():return {key:default for key,(_,default,_,_) in FIELDS.items()}
def validate_lasso(config):
    result=lasso_defaults();result.update({k:v for k,v in config.items() if k in FIELDS})
    for key,(_,default,lo,hi) in FIELDS.items():
        value=result[key]
        if lo is None:
            if not isinstance(value,bool):raise ValueError('Opzioni del preset laccio non valide.')
        else:
            value=float(value)
            if not math.isfinite(value) or not lo<=value<=hi:raise ValueError(f'Valore non valido nel preset: {key}')
            if isinstance(default,int):
                if value!=int(value):raise ValueError(f'Valore intero richiesto: {key}')
                value=int(value)
            result[key]=value
    return result
class LassoPresetStore(PresetStore):
    default_factory=staticmethod(lasso_defaults)
    validator=staticmethod(validate_lasso)

class LassoPresetUI:
    def build_lasso_presets(self,panel):
        self.lasso_preset_store=LassoPresetStore(user_config_path('lasso_presets.json',
            legacy_path=Path(__file__).resolve().parent/'lasso_presets.json'))
        error=None
        try:
            self.lasso_presets=self.lasso_preset_store.load()
            if not self.lasso_preset_store.path.exists():self.lasso_preset_store.write(self.lasso_presets)
        except (OSError,ValueError,KeyError,TypeError) as e:self.lasso_presets={'Default':lasso_defaults()};error=str(e)
        self.lasso_preset_selected=tk.StringVar();self.lasso_preset_name=tk.StringVar();self.lasso_preset_note=tk.StringVar(value=error or 'Preset del laccio e della calamita. Default è protetto.')
        group=ttk.LabelFrame(panel,text='PRESET LACCIO',padding=8);group.pack(fill='x',pady=6)
        self.lasso_preset_combo=ttk.Combobox(group,textvariable=self.lasso_preset_selected,values=list(self.lasso_presets),state='readonly');self.lasso_preset_combo.pack(fill='x',pady=3)
        self.lasso_preset_combo.bind('<<ComboboxSelected>>',lambda e:self.load_lasso_preset())
        ttk.Label(group,text='Nome del preset da salvare').pack(anchor='w');ttk.Entry(group,textvariable=self.lasso_preset_name).pack(fill='x',pady=3)
        row=ttk.Frame(group);row.pack(fill='x')
        self.button(row,'Salva preset laccio',self.save_lasso_preset).pack(side='left',expand=True,fill='x')
        self.lasso_preset_delete=self.button(row,'Elimina',self.delete_lasso_preset);self.lasso_preset_delete.pack(side='left',padx=3)
        ttk.Label(group,textvariable=self.lasso_preset_note,wraplength=330).pack(anchor='w',pady=4)
        self.refresh_lasso_preset_delete()
    def refresh_lasso_preset_delete(self):self.lasso_preset_delete.configure(state='normal' if self.lasso_preset_selected.get() not in ('','Default') and not self.busy else 'disabled')
    def current_lasso_settings(self):return validate_lasso({k:getattr(self,attr).get() for k,(attr,_,_,_) in FIELDS.items()})
    def load_lasso_preset(self):
        if self.busy:return
        try:
            name=self.lasso_preset_selected.get();config=validate_lasso(self.lasso_presets[name])
            for key,(attr,_,_,_) in FIELDS.items():getattr(self,attr).set(config[key])
            self.lasso_preset_name.set('' if name=='Default' else name);self.lasso_preset_note.set('Caricato: '+name);self.refresh_lasso_magnet_preview()
        except (ValueError,TypeError,KeyError,tk.TclError) as e:self.lasso_preset_note.set(str(e))
        self.refresh_lasso_preset_delete()
    def save_lasso_preset(self):
        if self.busy:return
        try:
            name=self.lasso_preset_name.get().strip();config=self.current_lasso_settings()
            existing=next((key for key in self.lasso_presets if key.casefold()==name.casefold()),None)
            if existing and existing!='Default' and not messagebox.askyesno('Aggiorna preset laccio',f'Sostituire «{existing}»?',parent=self.root):return
            name=self.lasso_preset_store.save(name,config);self.lasso_presets=self.lasso_preset_store.load();self.lasso_preset_combo.configure(values=list(self.lasso_presets));self.lasso_preset_selected.set(name);self.lasso_preset_note.set('Salvato: '+name)
        except (OSError,ValueError,TypeError,KeyError,tk.TclError) as e:self.lasso_preset_note.set(str(e))
        self.refresh_lasso_preset_delete()
    def delete_lasso_preset(self):
        if self.busy:return
        name=self.lasso_preset_selected.get()
        if name in ('','Default'):self.lasso_preset_note.set('Default è protetto.');return
        if not messagebox.askyesno('Elimina preset laccio',f'Eliminare «{name}»?',parent=self.root):return
        try:
            self.lasso_preset_store.delete(name);self.lasso_presets=self.lasso_preset_store.load();self.lasso_preset_combo.configure(values=list(self.lasso_presets));self.lasso_preset_selected.set('');self.lasso_preset_name.set('');self.lasso_preset_note.set('Eliminato: '+name)
        except (OSError,ValueError,KeyError) as e:self.lasso_preset_note.set(str(e))
        self.refresh_lasso_preset_delete()
