"""Folder batch UI kept separate from video frame automation."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import threading,json,shutil,uuid
from image_batch import image_files,image_batch
from PIL import Image
from video_tools import _atomic_png
from editor import Document,Layer,MAX_PIXELS
from engine import load_image
from app_paths import cache_dir
from localization import tr

class FolderBatchUI:
    def build_folder_upscale_controls(self,panel):
        from upscale import MODELS,MODEL_COMPONENTS,model_available
        self.folder_upscale_enabled=tk.BooleanVar(value=False)
        self.folder_upscale_model=tk.StringVar(value=next((name for name in MODELS if model_available(name)),next(iter(MODEL_COMPONENTS))))
        self.folder_upscale_factor=tk.IntVar(value=4);self.folder_upscale_tile=tk.IntVar(value=96);self.folder_upscale_device=tk.StringVar(value='Auto')
        group=ttk.LabelFrame(panel,text='Primo passaggio · cartelle immagini',padding=8);group.pack(fill='x',pady=6)
        ttk.Checkbutton(group,text='0. Aumenta risoluzione con IA',variable=self.folder_upscale_enabled).pack(anchor='w')
        ttk.Label(group,text='Prima del riconoscimento e di tutti gli altri passaggi.',wraplength=300).pack(anchor='w',pady=3)
        ttk.Label(group,text='Modello').pack(anchor='w')
        ttk.Combobox(group,textvariable=self.folder_upscale_model,values=list(MODELS),state='readonly',width=28).pack(fill='x',pady=3)
        ttk.Label(group,text='I modelli verificati si installano da Immagine → Gestisci componenti IA…',wraplength=300).pack(anchor='w',pady=(0,3))
        for label,var,values in [('Ingrandimento ×',self.folder_upscale_factor,(2,3,4)),('Calcolo',self.folder_upscale_device,('Auto','Processore','GPU NVIDIA')),('Porzioni (px)',self.folder_upscale_tile,(64,96,128,256))]:
            row=ttk.Frame(group);row.pack(fill='x',pady=2)
            ttk.Label(row,text=label).pack(side='left')
            ttk.Combobox(row,textvariable=var,values=values,state='readonly',width=14).pack(side='right')

    def folder_upscale_parameters(self,check_model=False):
        from upscale import MODELS,MODEL_COMPONENTS,model_available
        config=dict(enabled=self.folder_upscale_enabled.get(),model=self.folder_upscale_model.get(),factor=self.folder_upscale_factor.get(),tile=self.folder_upscale_tile.get(),device=self.folder_upscale_device.get())
        if config['model'] not in MODELS or config['factor'] not in (2,3,4) or config['tile'] not in (64,96,128,256) or config['device'] not in ('Auto','Processore','GPU NVIDIA'):
            raise ValueError('Parametri di aumento risoluzione non validi.')
        if check_model and config['enabled'] and not model_available(config['model']):
            message='Apri Immagine → Gestisci componenti IA… per installare il modello: ' if config['model'] in MODEL_COMPONENTS else 'Modello non verificato o non installato: '
            raise ValueError(message+config['model'])
        return config

    def build_folder_panel(self,panel):
        self.folder_document=None;self.folder_document_key=None;self.folder_layer_ids={}
        self.folder_review=None;self.folder_review_owner=None;self.folder_files=[];self.folder_result=None;self.folder_resume=None;self.folder_stop=threading.Event()
        self.folder_input=tk.StringVar();self.folder_output=tk.StringVar();self.folder_recursive=tk.BooleanVar(value=False);self.folder_save=tk.BooleanVar(value=True);self.folder_label=tk.StringVar(value='Scegli una cartella di immagini.')
        ttk.Label(panel,text='AUTOMAZIONE IMMAGINI',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=5)
        self.button(panel,'Carica cartella immagini…',self.choose_image_folder).pack(fill='x',pady=4)
        ttk.Label(panel,textvariable=self.folder_input,wraplength=345).pack(anchor='w',pady=4)
        ttk.Checkbutton(panel,text='Includi sottocartelle',variable=self.folder_recursive,command=self.scan_image_folder).pack(anchor='w',pady=4)
        frame=ttk.Frame(panel);frame.pack(fill='x',pady=5)
        self.folder_list=tk.Listbox(frame,height=9,exportselection=False);self.folder_list.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(frame,command=self.folder_list.yview);scroll.pack(side='right',fill='y');self.folder_list.configure(yscrollcommand=scroll.set)
        self.folder_list.bind('<<ListboxSelect>>',self.open_folder_image)
        self.folder_frame_label=tk.StringVar(value='Nessun livello')
        row=ttk.Frame(panel);row.pack(fill='x',pady=3)
        ttk.Button(row,text='◀',width=4,command=lambda:self.step_folder_frame(-1)).pack(side='left')
        ttk.Label(row,textvariable=self.folder_frame_label).pack(side='left',expand=True)
        ttk.Button(row,text='▶',width=4,command=lambda:self.step_folder_frame(1)).pack(side='right')
        ttk.Label(panel,text='Le immagini sono livelli dello stesso documento. Scegli i passaggi, poi premi Avvia automazione cartella.',wraplength=345).pack(anchor='w',pady=3)
        ttk.Label(panel,textvariable=self.folder_label,wraplength=345).pack(anchor='w',pady=5)
        ttk.Label(panel,text='Usa i passaggi e i parametri della scheda Automazioni. Ogni immagine ha la propria selezione. Il ritaglio, se attivo, si adatta alla singola immagine.',wraplength=345).pack(anchor='w',pady=5)
        self.button(panel,'Imposta parametri automazione',lambda:self.panels.select(self.panel_tabs['Automazioni'])).pack(fill='x',pady=4)
        ttk.Checkbutton(panel,text='Salva i PNG nella cartella di destinazione',variable=self.folder_save).pack(anchor='w',pady=5)
        ttk.Label(panel,text='Se disattivo, i risultati restano nel lavoro e puoi esportarli dopo.',wraplength=345).pack(anchor='w')
        self.button(panel,'Scegli destinazione…',self.choose_image_output).pack(fill='x',pady=4)
        ttk.Label(panel,textvariable=self.folder_output,wraplength=345).pack(anchor='w',pady=4)
        ttk.Checkbutton(panel,text='Controllo: pausa dopo tutte le selezioni',variable=self.automation_control).pack(anchor='w',pady=5)
        self.button(panel,'Avvia automazione cartella',self.run_image_folder).pack(fill='x',pady=6)
        self.button(panel,'Continua cartella',self.resume_image_folder).pack(fill='x',pady=4)
        ttk.Button(panel,text='Interrompi automazione',command=self.folder_stop.set).pack(fill='x',pady=4)
        self.button(panel,'Esporta risultati…',self.export_image_folder).pack(fill='x',pady=4)
        ttk.Label(panel,text='Originali conservati. Risultati PNG trasparenti con nomi distinti anche quando gli originali hanno lo stesso nome.',wraplength=345).pack(anchor='w',pady=8)
    def open_folder_image(self,event=None):
        if self.busy:return
        chosen=self.folder_list.curselection()
        if not chosen:return
        index=chosen[0]
        self.folder_frame_label.set(f'Immagine {index+1} / {self.folder_list.size()}')
        if self.activate_folder_layer(index):return
        if self.folder_result is not None:
            result=self.folder_result
            source=Path(result['folder'])/result['outputs'][index] if index in result['done'] else Path(result['files'][index])
        elif index<len(self.folder_files):source=self.folder_files[index]
        else:return
        if self.folder_review is not None:
            prepared=Path(self.folder_review['resume_folder'])/'ingrandite'/f'{index:08d}.png'
            if prepared.exists():source=prepared
        self.stash_folder_review()
        self.open(str(source))
        if self.folder_review is not None and self.doc is not None:
            mask_path=Path(self.folder_review['resume_folder'])/'selezioni'/f'{index:08d}.png'
            if mask_path.exists():
                with Image.open(mask_path) as saved:mask=saved.convert('L')
                if mask.size==self.doc.size:
                    self.doc.selection=mask;self.selection_maps={self.doc.layer.identity:mask};self.selection_owner=(id(self.doc),self.doc.layer.identity)
                    self.auto_selection=False;self.preview_ai.set(False);self.folder_review_owner=(id(self.doc),index);self.render()
                    self.status.set('Controllo cartella: correggi la selezione, apri altre immagini oppure premi Continua cartella.')

    def step_folder_frame(self,delta):
        if self.busy or not self.folder_list.size():return
        chosen=self.folder_list.curselection();index=max(0,min(self.folder_list.size()-1,(chosen[0] if chosen else 0)+delta))
        self.folder_list.selection_clear(0,'end');self.folder_list.selection_set(index);self.folder_list.see(index);self.open_folder_image()

    def activate_folder_layer(self,index):
        if self.folder_document is None or self.folder_document_key not in self.document_tabs.records:return False
        if self.doc is not self.folder_document and not self.document_tabs.activate(self.folder_document_key):return False
        identity=self.folder_layer_ids.get(index)
        position=next((n for n,layer in enumerate(self.doc.layers) if layer.identity==identity),None)
        if position is None:return False
        self.stash_folder_review();self.sync_independent_selection()
        self.doc.active=position;self.selected_layer_ids={identity};self.layers_deselected=False
        self.auto_selection=False;self.refresh_layers();self.sync_independent_selection();self.render()
        if self.folder_review is not None:self.folder_review_owner=(id(self.doc),index)
        return True

    def load_folder_layers(self):
        if not self.folder_files:return
        layers=[]
        for source in self.folder_files:
            pixels=load_image(source)
            layers.append(Layer(str(source.relative_to(self.folder_input.get())),pixels))
        size=(max(layer.pixels.width for layer in layers),max(layer.pixels.height for layer in layers))
        if size[0]*size[1]>MAX_PIXELS:raise ValueError('La tela dei livelli supera 320 megapixel.')
        document=Document(layers[0].pixels);document.layers=list(reversed(layers));document.size=size;document.active=len(layers)-1
        def create():
            self.doc=document;self.path=None;self.selection_maps={};self.selection_owner=(id(document),document.layer.identity)
            self.selected_layer_ids={document.layer.identity};self.only_selected.set(True);self.preview_ai.set(False)
            self.auto_selection=False;self.ai_mask=self.ai_layer=None;self.refresh_layers();self.fit()
            return True
        if self.document_tabs.open_one(None,create,new=True):
            self.folder_document=document;self.folder_document_key=self.document_tabs.active
            self.folder_layer_ids={index:layer.identity for index,layer in enumerate(layers)}
            self.document_tabs.records[self.folder_document_key]['name']=Path(self.folder_input.get()).name+' · livelli'
            self.document_tabs.refresh()
            self.item_panels.select(self.panel_tabs['Livelli'])

    def update_folder_layers(self,result):
        if self.folder_document is None or self.folder_document_key not in self.document_tabs.records:return
        if not self.document_tabs.activate(self.folder_document_key):return
        self.stash_folder_review();self.sync_independent_selection()
        folder=Path(result['folder']);updates={};masks={}
        for index in range(len(result['files'])):
            source=folder/result['outputs'][index] if index in result['done'] else folder/'ingrandite'/f'{index:08d}.png'
            if source.exists():updates[self.folder_layer_ids.get(index)]=load_image(source)
            mask_path=folder/'selezioni'/f'{index:08d}.png'
            if result.get('review') and mask_path.exists():
                with Image.open(mask_path) as image:masks[self.folder_layer_ids.get(index)]=image.convert('L')
        if not updates and not masks:return
        size=(max((updates[layer.identity].width if layer.identity in updates else layer.x+layer.pixels.width) for layer in self.doc.layers),max((updates[layer.identity].height if layer.identity in updates else layer.y+layer.pixels.height) for layer in self.doc.layers))
        if size[0]*size[1]>MAX_PIXELS:raise ValueError('La tela dei risultati supera 320 megapixel.')
        self.doc.checkpoint()
        for layer in self.doc.layers:
            if layer.identity in updates:layer.pixels=updates[layer.identity];layer.x=layer.y=0
        self.doc.size=size
        self.selection_maps={}
        for identity,mask in masks.items():
            canvas=Image.new('L',self.doc.size);canvas.paste(mask,(0,0));self.selection_maps[identity]=canvas
        self.doc.selection=self.selection_maps.get(self.doc.layer.identity);self.doc.selection_maps=self.selection_maps
        self.selection_owner=(id(self.doc),self.doc.layer.identity);self.doc.changed()
        self.ai_mask=self.ai_layer=None;self.auto_selection=False;self.refresh_layers();self.fit()

    def stash_folder_review(self):
        owner=self.folder_review_owner
        if self.folder_review is None or owner is None or self.doc is None or id(self.doc)!=owner[0]:return
        mask=self.doc.selection
        if mask is None:mask=Image.new('L',self.doc.size)
        identity=self.folder_layer_ids.get(owner[1])
        layer=next((layer for layer in self.doc.layers if layer.identity==identity),None)
        if self.doc is self.folder_document and layer is not None:
            mask=mask.crop((layer.x,layer.y,layer.x+layer.pixels.width,layer.y+layer.pixels.height))
        _atomic_png(mask,Path(self.folder_review['resume_folder'])/'selezioni'/f'{owner[1]:08d}.png')

    def choose_image_folder(self):
        if self.busy:return
        folder=filedialog.askdirectory(title='Carica immagini da una cartella')
        if not folder:return
        self.folder_input.set(folder);self.folder_output.set(str(Path(folder).parent/(Path(folder).name+'_scontornate')));self.scan_image_folder()
    def scan_image_folder(self):
        if self.busy or not self.folder_input.get():return
        try:self.folder_files=image_files(self.folder_input.get(),self.folder_recursive.get())
        except OSError as error:self.folder_label.set(str(error));return
        self.stash_folder_review();self.folder_review=None;self.folder_review_owner=None
        self.folder_document=None;self.folder_document_key=None;self.folder_layer_ids={}
        self.folder_result=None;self.folder_resume=None;self.folder_list.delete(0,'end')
        for index,source in enumerate(self.folder_files):self.folder_list.insert('end',f'{tr("Livello")} {index+1} · {source.relative_to(self.folder_input.get())}')
        self.folder_label.set(f'{len(self.folder_files)} immagini caricate come livelli. Scegli i passaggi e premi Avvia automazione cartella.')
        self.folder_frame_label.set('Nessun livello')
        try:self.load_folder_layers()
        except (OSError,ValueError,MemoryError) as error:self.folder_label.set(str(error) or 'Memoria insufficiente per caricare tutti i livelli.');return
        if self.folder_files:self.folder_list.selection_set(0)
    def choose_image_output(self):
        if self.busy:return
        folder=filedialog.askdirectory(title='Destinazione dei PNG trasparenti')
        if folder:self.folder_output.set(folder)
    def run_image_folder(self):
        if self.busy:return
        if not self.folder_files:self.folder_label.set('Carica prima una cartella di immagini.');return
        try:settings=dict(self.automation_parameters(),upscale=self.folder_upscale_parameters(check_model=True))
        except (ValueError,tk.TclError) as error:self.folder_label.set(str(error));return
        settings=dict(settings,independent_selection=True)
        destination=self.folder_output.get() if self.folder_save.get() else str(cache_dir()/'image_work')
        if not destination:self.choose_image_output();destination=self.folder_output.get()
        if not destination:return
        self.stash_folder_review();self.folder_review=None;self.folder_review_owner=None
        self.folder_resume=None;self.folder_stop.clear();files=list(self.folder_files)
        # Snapshot current layer pixels so manual edits are included in the batch.
        layers={layer.identity:layer.pixels for layer in self.folder_document.layers} if self.folder_document is not None else {}
        pixels={index:layers[identity] for index,identity in self.folder_layer_ids.items() if identity in layers}
        def worker():
            sources={}
            if pixels:
                folder=cache_dir()/'folder_inputs'/uuid.uuid4().hex;folder.mkdir(parents=True)
                for index,image in pixels.items():
                    path=folder/f'{index:08d}.png';_atomic_png(image,path);sources[str(index)]=str(path)
            return ('image_batch',image_batch(files,destination,self.engine,settings,self.folder_stop,self.folder_progress,sources=sources))
        self.run_job(worker,'Avvio automazione della cartella…')
    def folder_progress(self,position,total,name):self.events.put(('folder_progress',(position,total,name)))
    def resume_image_folder(self):
        if self.busy:return
        if self.folder_resume is None:self.folder_label.set('Nessuna elaborazione interrotta da continuare.');return
        self.stash_folder_review()
        self.folder_stop.clear();context=dict(self.folder_resume)
        if self.folder_review is not None:context['approve_review']=True
        self.run_job(lambda:('image_batch',image_batch(engine=self.engine,stop=self.folder_stop,progress=self.folder_progress,**context)),'Ripresa della cartella…')
    def show_folder_result(self,result):
        self.update_folder_layers(result)
        self.folder_result=result;self.folder_resume=result.get('resume_context');self.folder_review=self.folder_resume if result.get('review') else None
        self.folder_list.delete(0,'end')
        done=set(result['done'])
        for i,path in enumerate(result['files']):
            state='Controllo' if self.folder_review is not None and (Path(result['folder'])/'selezioni'/f'{i:08d}.png').exists() else ('OK' if i in done else ('ERRORE' if str(i) in result['failed'] else 'In attesa'))
            self.folder_list.insert('end',f'[{tr(state)}] {tr("Livello")} {i+1} · {Path(path).name}')
        self.folder_label.set(f"{len(done)}/{len(result['files'])} immagini pronte • {len(result['failed'])} errori"+(' • interrotto' if result.get('cancelled') else '')+f"\n{result['folder']}")
        self.status.set(self.folder_label.get());self.panels.select(self.panel_tabs['Cartella'])
        if self.folder_review is not None:
            self.folder_label.set('Controllo: selezioni pronte. Seleziona un frame per correggerlo, poi Continua cartella.')
            valid=next((i for i in range(len(result['files'])) if (Path(result['folder'])/'selezioni'/f'{i:08d}.png').exists()),None)
            if valid is not None:self.folder_list.selection_set(valid);self.open_folder_image()
        elif result['files']:
            self.folder_list.selection_set(0);self.open_folder_image()
    def folder_interrupted(self,error):
        self.folder_resume=error.context
        try:
            folder=Path(error.context['resume_folder']);state=json.loads((folder/'immagini.json').read_text(encoding='utf-8'))
            self.show_folder_result(dict(folder=str(folder),files=state['files'],outputs=state['outputs'],done=state['done'],failed=state['failed'],cancelled=True,resume_context=error.context))
        except (OSError,ValueError):pass
    def export_image_folder(self):
        if self.busy:return
        result=self.folder_result
        if result is None or not result['done']:self.folder_label.set('Non ci sono risultati pronti da esportare.');return
        destination=filedialog.askdirectory(title='Esporta immagini scontornate')
        if not destination:return
        def worker():
            folder=Path(destination)/('immagini_scontornate_'+uuid.uuid4().hex[:8]);folder.mkdir(parents=True)
            for i in result['done']:shutil.copy2(Path(result['folder'])/result['outputs'][i],folder/result['outputs'][i])
            return ('image_export',str(folder),len(result['done']))
        self.run_job(worker,'Esportazione dei PNG trasparenti…')
