"""Super-resolution configuration and preview window."""
import tkinter as tk
from tkinter import ttk,messagebox
from dataclasses import replace
from pathlib import Path
import threading
import uuid
from PIL import Image,ImageTk
from upscale import upscale,MODELS,MODEL_INFO,MODEL_COMPONENTS,model_available,parse_progress_percent
from upscale_preview import ComparePreview
from image_limits import check_upscale_memory
from localization import current_language,register_localized_refresher,tr

VIDEO_UPSCALE_SCOPE={
    'it':'Tutti i frame non eliminati, anche disattivati, vengono ingranditi alla stessa risoluzione.',
    'en':'All non-deleted frames, including disabled ones, are upscaled to the same resolution.',
    'zh-CN':'所有未删除的视频帧（包括已停用的帧）都会放大到相同分辨率。',
    'hi':'बंद फ़्रेमों सहित, हटाए नहीं गए सभी फ़्रेम एक ही रिज़ॉल्यूशन तक बड़े किए जाएँगे।',
    'es':'Todos los fotogramas no eliminados, incluidos los desactivados, se ampliarán a la misma resolución.',
    'ar':'سيتم تكبير جميع الإطارات غير المحذوفة، بما فيها المعطلة، إلى الدقة نفسها.',
    'fr':'Toutes les images non supprimées, y compris les images désactivées, seront agrandies à la même résolution.',
    'bn':'নিষ্ক্রিয় ফ্রেমসহ, মুছে না ফেলা সব ফ্রেম একই রেজোলিউশনে বড় করা হবে।',
    'pt-BR':'Todos os quadros não excluídos, inclusive os desativados, serão ampliados para a mesma resolução.',
    'id':'Semua frame yang tidak dihapus, termasuk yang dinonaktifkan, akan diperbesar ke resolusi yang sama.',
    'ur':'تمام غیر حذف شدہ فریم، بشمول غیر فعال فریم، ایک ہی ریزولوشن تک بڑے کیے جائیں گے۔',
}


def _route_missing_model_to_component(owner, close_dialog, component_id):
    close_dialog()
    owner.open_component_manager(component_id)


def aggregate_progress(completed_weight, current_weight, total_weight, local_percent):
    """Return weighted whole-operation progress from the current item progress."""
    if total_weight <= 0:
        return 0.0
    local = 0.0 if local_percent is None else max(0.0, min(100.0, float(local_percent)))
    completed = max(0.0, float(completed_weight))
    current = max(0.0, float(current_weight))
    return max(0.0, min(99.9, (completed + current * local / 100.0) * 100.0 / total_weight))


def apply_progress_display(progress_bar, info, text, percent=None):
    """Update a ttk-style progress bar using only measured progress values."""
    info.set(text)
    if percent is None:
        progress_bar.configure(mode='indeterminate')
        progress_bar.start(12)
    else:
        progress_bar.stop();progress_bar.configure(mode='determinate',maximum=100)
        # Only the successful terminal event may show 100%.
        progress_bar['value']=max(0,min(99.9,percent))


def _read_video_frame_canvas(source,project,size,offset=(0,0)):
    from editor import Document
    if project and Path(project).exists():pixels=Document.load(project)[0].composite()
    else:
        with Image.open(source) as image:pixels=image.convert('RGBA')
    size=tuple(map(int,size));x,y=map(int,offset)
    if pixels.size==size and (x,y)==(0,0):return pixels
    canvas=Image.new('RGBA',size)
    left=max(0,-x);top=max(0,-y);right=min(pixels.width,size[0]-x);bottom=min(pixels.height,size[1]-y)
    if right>left and bottom>top:
        canvas.alpha_composite(pixels.crop((left,top,right,bottom)),dest=(max(0,x),max(0,y)))
    return canvas

class UpscaleUI:
    def open_upscale(self):
        if self.doc is None or self.busy:return
        video_info=self.video_info
        video_indices=tuple(self.video_rows) if video_info is not None else ()
        video_specs=()
        video_preview_index=None
        base_size=tuple(video_info['size']) if video_info is not None else tuple(self.doc.size)
        if video_info is not None:
            if not video_indices:
                self.status.set('Il video non contiene frame disponibili da ingrandire.');return
            self.stash_video_frame()
            video_preview_index=self.video_current if self.video_current in video_indices else video_indices[0]
            video_specs=tuple(self.video_sources(video_indices,prefer_results=True))
            try:
                current_spec=next(item for item in video_specs if item[0]==video_preview_index)
                original=_read_video_frame_canvas(current_spec[1],current_spec[2],base_size,
                                                   self.video_offsets.get(video_preview_index,(0,0)))
            except (OSError,ValueError,StopIteration) as error:
                self.status.set(f'Impossibile leggere il frame video: {error}');return
        else:original=self.doc.composite()
        win=tk.Toplevel(self.root);win.title('Ingrandisci con IA locale');win.transient(self.root);win.grab_set()
        win.configure(background='#272a2e')
        win.geometry('950x690');win.minsize(760,580)
        default_model=next((name for name in MODELS if model_available(name)),next(iter(MODEL_COMPONENTS)))
        model=tk.StringVar(value=default_model);factor=tk.IntVar(value=2);device=tk.StringVar(value='Auto');tile=tk.IntVar(value=96)
        controls=ttk.Frame(win,padding=12);controls.pack(fill='x')
        ttk.Label(controls,text='Modello').grid(row=0,column=0,sticky='w')
        model_box=ttk.Combobox(controls,textvariable=model,values=tuple(MODELS),state='readonly',width=53);model_box.grid(row=0,column=1,padx=8)
        ttk.Label(controls,text='Ingrandimento').grid(row=0,column=2)
        factor_box=ttk.Combobox(controls,textvariable=factor,values=(2,3,4),state='readonly',width=5);factor_box.grid(row=0,column=3,padx=8)
        ttk.Label(controls,text='Calcolo PyTorch').grid(row=1,column=0,sticky='w',pady=8)
        device_box=ttk.Combobox(controls,textvariable=device,values=('Auto','Processore','GPU NVIDIA'),state='readonly',width=22);device_box.grid(row=1,column=1,sticky='w',padx=8)
        ttk.Label(controls,text='Porzioni (px)').grid(row=1,column=2)
        tile_box=ttk.Combobox(controls,textvariable=tile,values=(64,96,128,256),state='readonly',width=5);tile_box.grid(row=1,column=3,padx=8)
        selected_only=tk.BooleanVar(value=False)
        frame_choice=tk.StringVar()
        if video_info is not None:
            selected=tuple(self.video_rows[r] for r in self.video_list.curselection()
                           if r<len(self.video_rows)) or (video_preview_index,)
            selected_only.set(True)
            scope_button=ttk.Checkbutton(controls,text='Solo frame selezionati',variable=selected_only,
                                         command=lambda:dimensions())
            scope_button.grid(row=2,column=0,columnspan=2,sticky='w')
            frame_box=ttk.Combobox(controls,textvariable=frame_choice,state='readonly',width=18)
            frame_box.grid(row=2,column=2,columnspan=2)
        description=ttk.Label(win,padding=10,wraplength=900);description.pack(fill='x')
        info=tk.StringVar();ttk.Label(win,textvariable=info,padding=8).pack(fill='x')
        progress_bar=type(self.phase_progress)(win)
        progress_bar.pack(fill='x',padx=18,pady=(0,8))
        total_info=tk.StringVar(value=f'{tr("Totale")}: 0%')
        ttk.Label(win,textvariable=total_info,padding=(8,0)).pack(anchor='w')
        total_progress=type(self.phase_progress)(win)
        total_progress.pack(fill='x',padx=18,pady=(0,8))
        comparison=ComparePreview(win);comparison.pack(fill='both',expand=True,padx=10)
        state={'result':None,'stop':threading.Event(),'running':False,'closed':False}
        doc=self.doc;revision=doc.revision
        def update_description(target):
            name=model.get();weight,detail,native=MODEL_INFO[name]
            if model_available(name):availability='Installato'
            elif name in MODEL_COMPONENTS:
                availability='Non installato. Apri Immagine → Gestisci componenti IA… per scaricarlo e verificarlo.'
            else:availability='Non installato. Questo modello non è ancora nel catalogo installabile della variante release.'
            scope=(VIDEO_UPSCALE_SCOPE.get(current_language(),VIDEO_UPSCALE_SCOPE['it'])
                   if video_info is not None else tr('Tutti i livelli vengono ingranditi mantenendo trasparenza e posizioni.'))
            if selected_only.get():
                scope=f'{len(selected)} / {len(video_indices)} frame · ' + ', '.join(map(str,selected[:12])) + ('…' if len(selected)>12 else '')
            target.configure(text=f'{tr(availability)}\n{tr(weight)} • {tr(detail)}\n{scope} {tr("Auto usa NVIDIA se disponibile per i modelli PyTorch; Real-ESRGAN usa Vulkan. I modelli pesanti sono lenti sul processore.")}')
        register_localized_refresher(description,update_description)
        def dimensions(*args):
            nonlocal video_preview_index,video_specs
            if video_info is not None:
                targets=selected if selected_only.get() else video_indices
                video_specs=tuple(self.video_sources(targets,prefer_results=True))
                frame_box.configure(values=[f'Frame {i}' for i in targets])
                if video_preview_index not in targets:video_preview_index=targets[0]
                frame_box.current(targets.index(video_preview_index))
                show_frame(False)
            progress_bar['value']=0
            update_description(description)
            f=factor.get();info.set(f'{base_size[0]} × {base_size[1]} → {base_size[0]*f} × {base_size[1]*f} pixel');total_info.set(f'{tr("Totale")}: 0%');total_progress['value']=0;state['result']=None;apply.configure(state='disabled');comparison.set_images(original,None)
        def preview(result):
            comparison.set_images(original,result)
        def show_frame(with_result=True):
            nonlocal original,video_preview_index
            index,source,project=video_specs[frame_box.current()]
            try:
                before=_read_video_frame_canvas(source,project,base_size,self.video_offsets.get(index,(0,0)))
                after=None
                if with_result and state['result']:
                    with Image.open(state['result']['paths'][index]) as image:after=image.convert('RGBA')
            except (OSError,ValueError) as error:
                info.set(str(error));apply.configure(state='disabled');return
            original=before;video_preview_index=index
            comparison.set_images(before,after)
        if video_info is not None:frame_box.bind('<<ComboboxSelected>>',lambda event:show_frame())
        def show_progress(text,percent=None):
            apply_progress_display(progress_bar,info,text,percent)
        def update_global_progress(text,percent,local_percent=None):
            label=f'Ingrandimento IA • {text}'
            value=max(total_progress['value'],min(99.9,float(percent or 0)))
            total_info.set(f'{tr("Totale")}: {value:.1f}%')
            total_progress['value']=value
            self.update_dual_operation_progress(label,local_percent,value,
                                                item_caption='Frame' if video_info is not None else 'Livello')
        def finish_global_progress(success):
            if success:
                total_info.set(f'{tr("Totale")}: 100%')
                total_progress['value']=100
                self.commandbar_total_progress['value']=100
                self.phase_progress.stop();self.phase_progress.configure(mode='determinate')
                self.phase_progress['value']=100
                self.progress_text.set(f'{tr("Frame" if video_info is not None else "Livello")}: 100%')
                self.total_progress_text.set(f'{tr("Totale")}: 100%')
            else:
                total_info.set(f'{tr("Totale")}: {round(total_progress["value"])}%')
                self.phase_progress.stop();self.phase_progress.configure(mode='determinate')
                self.phase_progress['value']=0;self.progress_text.set('ERR')
            if self.progress_hide_after is not None:
                try:self.root.after_cancel(self.progress_hide_after)
                except tk.TclError:pass
            self.progress_hide_after=self.root.after(2200,self.hide_commandbar_progress)
        def close():
            state['stop'].set();state['closed']=True;win.destroy()
        win.protocol('WM_DELETE_WINDOW',close)
        def start():
            if state['running']:return
            f=factor.get();name=model.get();selected_device=device.get();selected_tile=tile.get()
            if not model_available(name):
                component_id=MODEL_COMPONENTS.get(name)
                if component_id:
                    _route_missing_model_to_component(self,close,component_id)
                else:
                    message='Questo modello non è disponibile o non è ancora verificato per l’installazione nella variante release.'
                    messagebox.showerror('Modello non installato',message,parent=win)
                return
            try:
                sizes=[base_size] if video_info is not None else [layer.pixels.size for layer in doc.layers]
                check_upscale_memory(base_size,f,MODEL_INFO[name][2] or f,sizes,
                                    len(self.selection_maps)+(self.doc.selection is not None))
            except ValueError as error:messagebox.showerror('Ingrandimento non disponibile',str(error),parent=win);return
            state['running']=True;state['stop'].clear();state['result']=None
            total_progress['value']=0
            if video_info is not None:
                scope_button.configure(state='disabled');frame_box.configure(state='disabled')
            self.phase_progress['value']=0;self.progress_text.set('0%')
            update_global_progress('Avvio',0,0)
            show_progress('Avvio',0)
            start_button.configure(state='disabled');apply.configure(state='disabled');model_box.configure(state='disabled');factor_box.configure(state='disabled');device_box.configure(state='disabled');tile_box.configure(state='disabled');self.busy=True
            events=__import__('queue').Queue()
            self.sync_independent_selection()
            layers=[replace(l) for l in doc.layers];masks=dict(self.selection_maps)
            def worker():
                def item_reporter(label,completed,weight,total):
                    last=0.0
                    def report(text):
                        nonlocal last
                        measured=parse_progress_percent(text)
                        if measured is not None:
                            if measured<last:return
                            last=min(99.9,measured)
                        overall=aggregate_progress(completed,weight,total,last)
                        events.put(('progress',(f'{label} • {text}' if text else label,overall,last)))
                    report('')
                    return report
                try:
                    if video_info is not None:
                        folder=Path(video_info['folder'])/f'upscaled_{uuid.uuid4().hex[:8]}'
                        folder.mkdir(parents=True,exist_ok=True)
                        paths={};preview_image=None;completed_weight=0
                        total_weight=max(1,base_size[0]*base_size[1]*len(video_specs))
                        for position,(index,source,project) in enumerate(video_specs,1):
                            if state['stop'].is_set():raise RuntimeError('Ingrandimento interrotto.')
                            label=f'Frame {position}/{len(video_specs)} • {index}'
                            frame=_read_video_frame_canvas(source,project,base_size,
                                                          self.video_offsets.get(index,(0,0)))
                            current_weight=max(1,frame.width*frame.height)
                            report=item_reporter(label,completed_weight,current_weight,total_weight)
                            pixels=upscale(frame,name,f,state['stop'],report,tile=selected_tile,device=selected_device)
                            path=folder/f'frame_{index:08d}.png';pixels.save(path);paths[index]=str(path)
                            if index==video_preview_index:preview_image=pixels.copy()
                            completed_weight+=current_weight
                            events.put(('progress',(label+' • 100%',aggregate_progress(completed_weight,0,total_weight,0),100)))
                        events.put(('done',{'video':True,'paths':paths,'preview':preview_image,
                                            'size':(base_size[0]*f,base_size[1]*f),
                                            'factor':f,'video_info':video_info,'masks':masks}))
                        return
                    new=[]
                    weights=[max(1,l.pixels.width*l.pixels.height) for l in layers]
                    total_weight=sum(weights);completed_weight=0
                    for i,l in enumerate(layers):
                        label=f'Livello {i+1}/{len(layers)} • {l.name}'
                        current_weight=weights[i]
                        report=item_reporter(label,completed_weight,current_weight,total_weight)
                        pixels=upscale(l.pixels,name,f,state['stop'],report,tile=selected_tile,device=selected_device)
                        new.append(replace(l,pixels=pixels,x=l.x*f,y=l.y*f))
                        completed_weight+=current_weight
                        events.put(('progress',(label+' • 100%',aggregate_progress(completed_weight,0,total_weight,0),100)))
                    from editor import Document
                    composite_doc=Document(Image.new('RGBA',(doc.size[0]*f,doc.size[1]*f)));composite_doc.layers=new
                    events.put(('done',(new,composite_doc.composite(),f,masks)))
                except Exception as e:events.put(('error',str(e)))
            threading.Thread(target=worker,daemon=True).start()
            def poll():
                try:
                    while True:
                        tag,value=events.get_nowait()
                        if tag=='progress':
                            text,overall,local=value
                            if not state['closed']:
                                show_progress(text,local)
                                update_global_progress(text,overall,local)
                        else:
                            self.busy=False;state['running']=False
                            finish_global_progress(tag=='done')
                            if state['closed']:return
                            if video_info is not None:
                                scope_button.configure(state='normal');frame_box.configure(state='readonly')
                            start_button.configure(state='normal');model_box.configure(state='readonly');factor_box.configure(state='readonly');device_box.configure(state='readonly');tile_box.configure(state='readonly')
                            if tag=='error':progress_bar.stop();progress_bar.configure(mode='determinate');info.set(value)
                            else:
                                state['result']=value
                                preview(value['preview'] if isinstance(value,dict) and value.get('video') else value[1])
                                apply.configure(state='normal');progress_bar.stop();progress_bar.configure(mode='determinate');progress_bar['value']=100
                                info.set('Anteprima completa: usa rotella e trascinamento per confrontare i dettagli. Applica quando sei soddisfatto.')
                            return
                except __import__('queue').Empty:self.root.after(100,poll)
            self.root.after(100,poll)
        def commit():
            if state['result'] is None:return
            if self.doc is not doc or doc.revision!=revision:
                messagebox.showerror('Documento cambiato','Ricalcola l’anteprima sul documento aggiornato.',parent=win);return
            result=state['result']
            if isinstance(result,dict) and result.get('video'):
                if self.video_info is not result['video_info']:
                    messagebox.showerror('Video cambiato','Ricalcola l’anteprima sul video aggiornato.',parent=win);return
                self.video_checkpoint()
                new_size=result['size'];self.video_info['size']=list(new_size)
                self.video_results.update(result['paths'])
                self.video_offsets.update({index:(0,0) for index in result['paths']})
                self.video_processed.set(True)
                affected={f'video:{i}' for i in result['paths']}
                def scale_mask(key,mask):
                    if mask is None:return None
                    if key in affected:return mask.resize(new_size,Image.Resampling.BICUBIC)
                    return mask.crop((0,0,*new_size))
                self.selection_maps={key:scale_mask(key,mask) for key,mask in result['masks'].items()}
                active_key=f'video:{self.video_current}'
                current_selection=scale_mask(active_key,doc.selection)
                if current_selection is not None:self.selection_maps[active_key]=current_selection
                self.overlay_saved_key=(id(doc),doc.revision)
                visible=set(self.video_enabled)
                if self.only_selected.get():visible.update(selected)
                if self.video_overlay.get() and len(visible)*new_size[0]*new_size[1]>240_000_000:
                    self.video_overlay.set(False)
                if self.video_overlay.get():
                    self.video_document=None;self.refresh_video_overlay()
                else:
                    self.video_document=None
                    self.load_video_frame(self.video_current if self.video_current in video_indices else video_preview_index)
                    if self.doc is not None:
                        self.doc.selection=current_selection
                        self.selection_owner=(id(self.doc),self.doc.layer.identity)
                        self.render()
                self.video_list.focus_set()
                self.status.set(f'Ingrandimento IA applicato a {len(result["paths"])} frame: {new_size[0]} × {new_size[1]} px. Ctrl+Z per annullare.')
                close();return
            layers,image,f,masks=state['result'];doc.checkpoint()
            self.upscale_undo_stack=(getattr(self,'upscale_undo_stack',[])+[(id(doc),id(doc.history[-1]),masks,self.selection_owner)])[-12:]
            doc.layers=layers;doc.size=image.size
            if doc.selection is not None:doc.selection=doc.selection.resize(doc.size,Image.Resampling.BICUBIC)
            self.selection_maps={k:(v.resize(doc.size,Image.Resampling.BICUBIC) if v is not None else None) for k,v in masks.items()}
            self.ai_mask=None;self.auto_selection=False;self.preview_ai.set(False);self.selection_owner=(id(doc),doc.layer.identity)
            self.lasso_points=[];self.lasso_history=[];self.closed_lasso_stack=[]
            doc.changed();self.refresh_layers();self.fit();self.status.set(f'Ingrandimento IA applicato: {doc.size[0]} × {doc.size[1]} px. Ctrl+Z per annullare.');close()
        actions=ttk.Frame(win,padding=12);actions.pack(fill='x')
        start_button=ttk.Button(actions,text='Calcola anteprima',command=start);start_button.pack(side='left',padx=5)
        apply=ttk.Button(actions,text='Applica al progetto',command=commit,state='disabled');apply.pack(side='left',padx=5)
        ttk.Button(actions,text='Interrompi',command=state['stop'].set).pack(side='left',padx=5)
        ttk.Button(actions,text='Chiudi',command=close).pack(side='right')
        factor.trace_add('write',dimensions);model.trace_add('write',dimensions);dimensions()
