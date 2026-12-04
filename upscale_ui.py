"""Super-resolution configuration and preview window."""
import tkinter as tk
from tkinter import ttk,messagebox
from dataclasses import replace
import threading
from PIL import Image,ImageTk
from upscale import upscale,MODELS,MODEL_INFO,MODEL_COMPONENTS,model_available,parse_progress_percent
from upscale_preview import ComparePreview
from image_limits import check_upscale_memory
from localization import register_localized_refresher,tr


def _route_missing_model_to_component(owner, close_dialog, component_id):
    close_dialog()
    owner.open_component_manager(component_id)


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

class UpscaleUI:
    def open_upscale(self):
        if self.doc is None or self.busy:return
        if self.video_info is not None:
            messagebox.showinfo('Ingrandisci con IA','Per ora questo strumento ingrandisce progetti immagine con livelli. Copia i frame in un nuovo progetto immagine per ingrandirli.');return
        win=tk.Toplevel(self.root);win.title('Ingrandisci con IA locale');win.transient(self.root);win.grab_set()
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
        description=ttk.Label(win,padding=10,wraplength=900);description.pack(fill='x')
        info=tk.StringVar();ttk.Label(win,textvariable=info,padding=8).pack(fill='x')
        progress_bar=ttk.Progressbar(win,mode='indeterminate',maximum=100)
        progress_bar.pack(fill='x',padx=18,pady=(0,8))
        comparison=ComparePreview(win);comparison.pack(fill='both',expand=True,padx=10)
        state={'result':None,'stop':threading.Event(),'running':False,'closed':False}
        doc=self.doc;revision=doc.revision;original=doc.composite()
        def update_description(target):
            name=model.get();weight,detail,native=MODEL_INFO[name]
            if model_available(name):availability='Installato'
            elif name in MODEL_COMPONENTS:
                availability='Non installato. Apri Immagine → Gestisci componenti IA… per scaricarlo e verificarlo.'
            else:availability='Non installato. Questo modello non è ancora nel catalogo installabile della variante release.'
            target.configure(text=f'{tr(availability)}\n{tr(weight)} • {tr(detail)}\n{tr("Tutti i livelli vengono ingranditi mantenendo trasparenza e posizioni.")} {tr("Auto usa NVIDIA se disponibile per i modelli PyTorch; Real-ESRGAN usa Vulkan. I modelli pesanti sono lenti sul processore.")}')
        register_localized_refresher(description,update_description)
        def dimensions(*args):
            update_description(description)
            f=factor.get();info.set(f'{doc.size[0]} × {doc.size[1]} → {doc.size[0]*f} × {doc.size[1]*f} pixel');state['result']=None;apply.configure(state='disabled');comparison.set_images(original,None)
        def preview(result):
            comparison.set_images(original,result)
        def show_progress(text,percent=None):
            apply_progress_display(progress_bar,info,text,percent)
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
            try:check_upscale_memory(doc.size,f,MODEL_INFO[name][2] or f,[layer.pixels.size for layer in doc.layers],len(self.selection_maps)+(self.doc.selection is not None))
            except ValueError as error:messagebox.showerror('Ingrandimento non disponibile',str(error),parent=win);return
            state['running']=True;state['stop'].clear();state['result']=None
            progress_bar.stop();progress_bar.configure(mode='indeterminate');progress_bar.start(12)
            start_button.configure(state='disabled');apply.configure(state='disabled');model_box.configure(state='disabled');factor_box.configure(state='disabled');device_box.configure(state='disabled');tile_box.configure(state='disabled');self.busy=True
            events=__import__('queue').Queue()
            self.sync_independent_selection()
            layers=[replace(l) for l in doc.layers];masks=dict(self.selection_maps)
            def worker():
                try:
                    new=[]
                    weights=[max(1,l.pixels.width*l.pixels.height) for l in layers]
                    total_weight=sum(weights);completed_weight=0
                    for i,l in enumerate(layers):
                        label=f'Livello {i+1}/{len(layers)} • {l.name}'
                        def report(text):
                            local= parse_progress_percent(text)
                            overall=(completed_weight+(weights[i]*(local/100 if local is not None else 0)))/total_weight*100
                            events.put(('progress',(f'{label} • {text}',overall if local is not None else None)))
                        events.put(('progress',(label,None)))
                        pixels=upscale(l.pixels,name,f,state['stop'],report,tile=selected_tile,device=selected_device)
                        new.append(replace(l,pixels=pixels,x=l.x*f,y=l.y*f))
                        completed_weight+=weights[i]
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
                            if not state['closed']:show_progress(*value)
                        else:
                            self.busy=False;state['running']=False
                            if state['closed']:return
                            start_button.configure(state='normal');model_box.configure(state='readonly');factor_box.configure(state='readonly');device_box.configure(state='readonly');tile_box.configure(state='readonly')
                            if tag=='error':progress_bar.stop();progress_bar.configure(mode='determinate');info.set(value)
                            else:state['result']=value;preview(value[1]);apply.configure(state='normal');progress_bar.stop();progress_bar.configure(mode='determinate');progress_bar['value']=100;info.set('Anteprima completa: usa rotella e trascinamento per confrontare i dettagli. Applica quando sei soddisfatto.')
                            return
                except __import__('queue').Empty:self.root.after(100,poll)
            self.root.after(100,poll)
        def commit():
            if state['result'] is None:return
            if self.doc is not doc or doc.revision!=revision:
                messagebox.showerror('Documento cambiato','Ricalcola l’anteprima sul documento aggiornato.',parent=win);return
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
