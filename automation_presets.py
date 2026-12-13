"""Named automation presets; the built-in Default cannot be changed or deleted."""
from pathlib import Path
from copy import deepcopy
import json,math
from tkinter import ttk,messagebox
import tkinter as tk
from app_paths import user_config_path
from video_tools import _atomic_json

STEP_KEYS=('recognize','invert','delete','select_layer','expand','contract','feather','repeat_cleanup')
STEP_LABELS={
    'recognize':'Riconosci soggetto con InSPyReNet',
    'invert':'Inverti selezione',
    'delete':'Cancellazione',
    'select_layer':'Seleziona pixel del livello',
    'expand':'Espandi selezione',
    'contract':'Contrai selezione',
    'feather':'Applica sfumatura',
    'repeat_cleanup':'Ripeti espansione + cancellazione',
}
LEGACY_STEP_KEYS=('recognize','invert_first','delete_first','select_layer','invert_second','expand_enabled','delete_second','repeat_cleanup')

def _step(identifier,action,enabled=True,**options):
    return dict(id=identifier,action=action,enabled=bool(enabled),**options)

def default_workflow():
    return [
        _step('recognize','recognize'),
        _step('invert_first','invert'),
        _step('delete_1','delete',count=3),
        _step('select_layer','select_layer'),
        _step('invert_second','invert'),
        _step('expand','expand'),
        _step('delete_2','delete',count=1),
        _step('repeat_cleanup','repeat_cleanup',enabled=False,count=1,amount=.6,flatten=False),
    ]

DEFAULT_STEP_ORDER=[item['id'] for item in default_workflow()]

def normalize_workflow(config):
    """Load current workflow rows, migrating the older fixed first/second format."""
    stored=config.get('workflow')
    if isinstance(stored,list):
        result=[];used=set();delete_number=0
        for raw in stored:
            if not isinstance(raw,dict):continue
            action=raw.get('action')
            if action not in STEP_KEYS or action=='recognize':continue
            identifier=str(raw.get('id') or action)
            if identifier in used:identifier=f'{action}_{len(result)+1}'
            if action=='delete':
                delete_number+=1
                count=int(raw.get('count',1))
                if not 1<=count<=100:count=1
            elif action=='repeat_cleanup':
                count=int(raw.get('count',1));amount=float(str(raw.get('amount',.6)).replace(',','.'))
                if not 1<=count<=100:count=1
                if not math.isfinite(amount) or not 0<=amount<=200:amount=.6
                raw=dict(raw,count=count,amount=amount,flatten=bool(raw.get('flatten',False)))
            elif action=='feather':
                amount=float(str(raw.get('amount',1.0)).replace(',','.'))
                if not math.isfinite(amount) or not 0<=amount<=100:amount=1.0
                raw=dict(raw,amount=amount,intensity=max(1,min(100,int(raw.get('intensity',100)))),
                         sharpness=max(0,min(100,int(raw.get('sharpness',0)))))
            result.append(_step(identifier,action,bool(raw.get('enabled',True)),**{
                key:raw[key] for key in ('count','amount','flatten','intensity','sharpness') if key in raw
            }))
            used.add(identifier)
        recognition=_step('recognize','recognize',True)
        return [recognition,*result]

    # Old projects and presets used fixed names and a shared `steps` map.
    old_order=config.get('step_order')
    if not isinstance(old_order,(list,tuple)):old_order=LEGACY_STEP_KEYS
    old_flags=config.get('steps',{}) if isinstance(config.get('steps',{}),dict) else {}
    defaults={item['id']:item for item in default_workflow()}
    converted=[];delete_number=0;invert_number=0;seen=set()
    for old in old_order:
        if old=='recognize':continue
        if old=='delete_first':action='delete';identifier='delete_1';delete_number+=1;count=int(config.get('first_count',3))
        elif old=='delete_second':action='delete';identifier='delete_2';delete_number+=1;count=int(config.get('second_count',1))
        elif old in ('invert_first','invert_second'):
            action='invert';identifier=old;invert_number+=1
        elif old=='expand_enabled':action='expand';identifier='expand'
        elif old in ('select_layer','repeat_cleanup'):action=old;identifier=old
        else:continue
        if identifier in seen:continue
        source=defaults.get(old,{})
        enabled=bool(old_flags.get(old,source.get('enabled',True)))
        options={}
        if action=='delete':options['count']=count if 1<=count<=100 else 1
        if action=='repeat_cleanup':
            options.update(count=int(config.get('cleanup_count',1)),amount=float(str(config.get('cleanup_expand',.6)).replace(',','.')),flatten=bool(config.get('cleanup_flatten',config.get('selection_flatten',False))))
        converted.append(_step(identifier,action,enabled,**options));seen.add(identifier)
    return [_step('recognize','recognize',True),*converted]

def normalize_step_order(config):
    return [item['id'] for item in normalize_workflow(config)]

def insert_workflow_step(workflow,item,position):
    result=deepcopy(list(workflow));index=max(1,min(len(result),int(position)-1))
    result.insert(index,deepcopy(item));return result

def add_step(order,key,position=None):
    """Compatibility helper for ordered action IDs; position is zero-based."""
    result=list(order)
    if key=='recognize' or (key!='delete' and key in result):return result
    index=len(result) if position is None else max(1,min(len(result),int(position)))
    result.insert(index,key);return result

def remove_step(order,index):
    result=list(order)
    if 0<=index<len(result) and result[index]!='recognize':result.pop(index)
    return result

def move_step(order,index,direction):
    result=list(order);target=index+direction
    if 0<=index<len(result) and (result[index]=='recognize' or (0<=target<len(result) and result[target]=='recognize')):return result
    if 0<=index<len(result) and 0<=target<len(result):result[index],result[target]=result[target],result[index]
    return result

def default_preset():
    workflow=default_workflow()
    return dict(cleanup_count=1,cleanup_expand=.6,cleanup_flatten=False,version=6,model='inspyrenet-onnx',independent_selection=True,control=True,crop_content=False,export=False,first_count=3,second_count=1,expand=.2,steps={k:any(item['action']==k and item['enabled'] for item in workflow) for k in STEP_KEYS},workflow=workflow,step_order=[item['id'] for item in workflow],mask=[0,255,0,0,0,0],clean=False,export_format='PNG trasparente',folder_save=True,folder_recursive=False,video_every=1,upscale=dict(enabled=False,model='Real-ESRGAN — generale',factor=4,tile=96,device='Auto'))

def validate_preset(config):
    result=default_preset();result.update(deepcopy(config));result['workflow']=normalize_workflow(config);result['step_order']=[item['id'] for item in result['workflow']]
    result['steps']={key:any(item['action']==key and item['enabled'] for item in result['workflow']) for key in STEP_KEYS}
    result['steps']['recognize']=True
    from automation import cleanup_parameters
    result['cleanup_count'],result['cleanup_expand']=cleanup_parameters(config)
    result['cleanup_flatten']=bool(config.get('cleanup_flatten',config.get('selection_flatten',False)))
    mask=result['mask']
    if not isinstance(mask,(list,tuple)) or len(mask)!=6:raise ValueError('Parametri IA del preset non validi.')
    if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in mask):raise ValueError('Parametri IA del preset non validi.')
    low,high,edge,feather,width,transparency=mask
    if not(0<=low<high<=255 and -5<=edge<=5 and 0<=feather<=3 and 0<=width<=20 and 0<=transparency<=100):raise ValueError('Parametri IA del preset fuori intervallo.')
    if not math.isfinite(float(result['expand'])) or not 0<=float(result['expand'])<=200:raise ValueError('Espansione del preset non valida.')
    if not all(1<=int(result[k])<=100 for k in ('first_count','second_count')):raise ValueError('Numero Canc del preset non valido.')
    if int(result['video_every'])<1:raise ValueError('Intervallo frame non valido.')
    if result['export_format'] not in ('PNG trasparente','PNG su bianco','JPEG su bianco'):raise ValueError('Formato del preset non valido.')
    from upscale import MODELS
    config=dict(default_preset()['upscale'],**config.get('upscale',{}));result['upscale']=config
    if config['model'] not in MODELS or config['factor'] not in (2,3,4) or config['tile'] not in (64,96,128,256) or config['device'] not in ('Auto','Processore','GPU NVIDIA'):raise ValueError('Parametri di aumento risoluzione del preset non validi.')
    result['selection_flatten']=bool(result.get('selection_flatten',False))
    return result

class PresetStore:
    default_factory=staticmethod(default_preset)
    validator=staticmethod(validate_preset)
    def __init__(self,path):self.path=Path(path)
    def load(self):
        if not self.path.exists():return {'Default':self.default_factory()}
        data=json.loads(self.path.read_text(encoding='utf-8'))
        presets=data['presets']
        if not isinstance(presets,dict):raise ValueError('Archivio preset non valido.')
        result={'Default':self.default_factory()}
        for name,config in presets.items():
            if name.strip().casefold()!='default':result[name]=self.validator(config)
        return result
    def write(self,presets):
        data={'Default':self.default_factory()}
        for name,config in presets.items():
            if name.strip().casefold()!='default':data[name]=self.validator(config)
        _atomic_json(self.path,dict(version=1,presets=data))
    def save(self,name,config):
        name=name.strip()
        if not name:raise ValueError('Inserisci un nome per il preset.')
        if name.casefold()=='default':raise ValueError('Default è protetto. Usa un altro nome.')
        presets=self.load();existing=next((key for key in presets if key.casefold()==name.casefold()),name)
        presets[existing]=self.validator(config);self.write(presets);return existing
    def delete(self,name):
        if name.strip().casefold()=='default':raise ValueError('Il preset Default non può essere eliminato.')
        presets=self.load()
        if name not in presets:raise ValueError('Preset non trovato.')
        del presets[name];self.write(presets)

class PresetUI:
    def remember_selection_animation(self):
        path=user_config_path('ui_preferences.json',legacy_path=Path(__file__).resolve().parent/'ui_preferences.json')
        try:
            data=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            data['selection_animation']=bool(self.selection_animation.get());_atomic_json(path,data)
        except (OSError,ValueError,tk.TclError) as error:self.status.set('Impostazione animazione non salvata: '+str(error))

    def remember_brush_tip(self):
        path=user_config_path('ui_preferences.json',legacy_path=Path(__file__).resolve().parent/'ui_preferences.json')
        try:
            value=self.brush_tip.get()
            if value not in ('Rotonda','Quadrata','Diamante'):return
            data=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            data['brush_tip']=value;_atomic_json(path,data)
        except (OSError,ValueError,tk.TclError) as error:self.status.set('Forma punta non salvata: '+str(error))

    def remember_preferred_preset(self):
        path=user_config_path('ui_preferences.json',legacy_path=Path(__file__).resolve().parent/'ui_preferences.json')
        try:
            data=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            data['automation_preset']=self.preset_selected.get();data['automation_settings']=self.current_preset_settings()
            _atomic_json(path,data)
        except (OSError,ValueError,tk.TclError) as error:self.status.set('Preset attivo, ma preferenza non salvata: '+str(error))

    def restore_preferred_preset(self):
        path=user_config_path('ui_preferences.json',legacy_path=Path(__file__).resolve().parent/'ui_preferences.json')
        try:
            data=json.loads(path.read_text(encoding='utf-8'));name=data.get('automation_preset')
            if 'selection_animation' in data:self.selection_animation.set(bool(data['selection_animation']))
            if data.get('brush_tip') in ('Rotonda','Quadrata','Diamante'):self.brush_tip.set(data['brush_tip'])
            if not name:return
            self.apply_automation_preset(data.get('automation_settings',self.automation_presets.get(name,default_preset())))
            self.preset_selected.set(name);self.preset_name.set('' if name=='Default' else name)
            self.preset_note.set('Preset ricordato: '+name)
        except (OSError,ValueError,KeyError,TypeError,tk.TclError):pass

    def build_preset_controls(self,panel):
        self.preset_store=PresetStore(user_config_path('automation_presets.json',
            legacy_path=Path(__file__).resolve().parent/'automation_presets.json'))
        self.preset_error=None
        try:
            self.automation_presets=self.preset_store.load()
            if not self.preset_store.path.exists():
                old=self.preset_store.path.with_name('automation_config.json')
                if old.exists():self.preset_store.save('Configurazione precedente',json.loads(old.read_text(encoding='utf-8')))
                else:self.preset_store.write(self.automation_presets)
                self.automation_presets=self.preset_store.load()
        except (OSError,ValueError,KeyError,TypeError) as error:self.automation_presets={'Default':default_preset()};self.preset_error=str(error)
        self.preset_selected=tk.StringVar(value='');self.preset_name=tk.StringVar()
        group=ttk.LabelFrame(panel,text='PRESET AUTOMAZIONE',padding=8);group.pack(fill='x',pady=(0,10))
        self.preset_combo=ttk.Combobox(group,textvariable=self.preset_selected,values=list(self.automation_presets),state='readonly');self.preset_combo.pack(fill='x',pady=3)
        self.preset_combo.bind('<<ComboboxSelected>>',lambda e:self.load_automation_preset())
        ttk.Label(group,text='Nome del preset da salvare').pack(anchor='w',pady=(5,0))
        ttk.Entry(group,textvariable=self.preset_name).pack(fill='x',pady=3)
        row=ttk.Frame(group);row.pack(fill='x')
        self.button(row,'Salva preset',self.save_automation_preset).pack(side='left',fill='x',expand=True,padx=(0,3))
        self.preset_delete_button=self.button(row,'Elimina preset',self.delete_automation_preset);self.preset_delete_button.pack(side='left',fill='x',expand=True)
        self.preset_note=tk.StringVar(value='Scegli un preset per caricarlo. Default è protetto.')
        ttk.Label(group,textvariable=self.preset_note,wraplength=330).pack(anchor='w',pady=4)
        if self.preset_error:self.preset_note.set('Archivio preset non leggibile: '+self.preset_error)
        self.refresh_preset_delete_state()
    def refresh_preset_delete_state(self):
        selected=self.preset_selected.get()
        self.preset_delete_button.configure(state='normal' if selected and selected!='Default' and not self.busy else 'disabled')
    def current_preset_settings(self):
        result=self.automation_parameters();result.update(export_format=self.export_format.get(),folder_save=self.folder_save.get(),folder_recursive=self.folder_recursive.get(),upscale=self.folder_upscale_parameters(),video_every=int(self.video_every.get()))
        return validate_preset(result)
    def apply_automation_preset(self,config):
        config=validate_preset(config)
        self.selection_flatten.set(config['selection_flatten'])
        self.automation_cleanup_count.set(str(config['cleanup_count']));self.automation_cleanup_expand.set(str(config['cleanup_expand']))
        self.automation_cleanup_flatten.set(config['cleanup_flatten'])
        for key,var in [('independent_selection',self.independent_selection),('control',self.automation_control),('crop_content',self.automation_crop),('export',self.automation_export),('expand',self.automation_expand),('first_count',self.automation_first_count),('second_count',self.automation_second_count),('clean',self.clean),('export_format',self.export_format),('folder_save',self.folder_save),('video_every',self.video_every)]:var.set(config[key])
        self.set_automation_workflow(config['workflow'])
        if hasattr(self,'automation_sequence_rows'):self.refresh_automation_steps()
        for var,value in zip([self.low,self.high,self.edge,self.feather,self.border_width,self.border_transparency],config['mask']):var.set(value)
        for key,var in [('enabled',self.folder_upscale_enabled),('model',self.folder_upscale_model),('factor',self.folder_upscale_factor),('tile',self.folder_upscale_tile),('device',self.folder_upscale_device)]:var.set(config['upscale'][key])
        changed=self.folder_recursive.get()!=bool(config['folder_recursive']);self.folder_recursive.set(bool(config['folder_recursive']))
        if changed:self.scan_image_folder()
        self.schedule()
    def load_automation_preset(self):
        if self.busy:return
        try:
            name=self.preset_selected.get();self.apply_automation_preset(self.automation_presets[name]);self.preset_name.set('' if name=='Default' else name)
            self.preset_note.set(f'Caricato: {name}');self.status.set(f'Preset automazione caricato: {name}')
            self.remember_preferred_preset()
        except (ValueError,TypeError,KeyError,tk.TclError) as error:self.preset_note.set(str(error))
        self.refresh_preset_delete_state()
    def save_automation_preset(self):
        if self.busy:return
        try:
            name=self.preset_name.get().strip();config=self.current_preset_settings()
            existing=next((key for key in self.automation_presets if key.casefold()==name.casefold()),None)
            if existing and existing!='Default' and not messagebox.askyesno('Aggiorna preset',f'Sostituire le impostazioni del preset «{existing}»?',parent=self.root):return
            name=self.preset_store.save(name,config);self.automation_presets=self.preset_store.load()
            self.preset_combo.configure(values=list(self.automation_presets));self.preset_selected.set(name);self.preset_name.set(name);self.preset_note.set(f'Salvato: {name}');self.status.set(f'Preset salvato: {name}')
            self.remember_preferred_preset()
        except (OSError,ValueError,TypeError,KeyError,tk.TclError) as error:self.preset_note.set(str(error))
        self.refresh_preset_delete_state()
    def delete_automation_preset(self):
        if self.busy:return
        name=self.preset_selected.get()
        if not name or name=='Default':self.preset_note.set('Default è protetto e non può essere eliminato.');return
        if not messagebox.askyesno('Elimina preset',f'Eliminare il preset «{name}»?',parent=self.root):return
        try:
            self.preset_store.delete(name);self.automation_presets=self.preset_store.load();self.preset_combo.configure(values=list(self.automation_presets));self.preset_selected.set('');self.preset_name.set('');self.preset_note.set(f'Preset eliminato: {name}. Le impostazioni correnti restano attive.')
        except (OSError,ValueError,KeyError) as error:self.preset_note.set(str(error))
        self.refresh_preset_delete_state()
