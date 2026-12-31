"""Sequential still-image automation with bounded RAM and resumable PNG output."""
from pathlib import Path
import json,uuid,re
from PIL import Image
from engine import load_image,adjust_mask
from editor import Document
from automation import automate_layer
from video_tools import _atomic_json,_atomic_png

IMAGE_EXTENSIONS={'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff','.gif'}

def image_files(folder,recursive=False):
    folder=Path(folder).resolve()
    paths=folder.rglob('*') if recursive else folder.iterdir()
    def natural(path):return [int(p) if p.isdigit() else p.casefold() for p in re.split(r'(\d+)',str(path.relative_to(folder)))]
    return sorted((p for p in paths if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS),key=natural)

class ImageBatchInterrupted(RuntimeError):
    def __init__(self,message,context):super().__init__(message);self.context=context

def image_batch(files,destination,engine,settings,stop,progress=lambda position,total,name:None,resume_folder=None,approve_review=False,sources=None,review_output=False,prepared_masks=None,step_progress=None):
    files=[str(Path(p).resolve()) for p in files]
    folder=Path(resume_folder) if resume_folder else Path(destination)/('immagini_scontornate_'+uuid.uuid4().hex[:8])
    folder.mkdir(parents=True,exist_ok=True);path=folder/'immagini.json'
    if resume_folder:
        state=json.loads(path.read_text(encoding='utf-8'))
        files=state['files']
        # Output options can be changed while reviewing or after an interruption.
        # Already completed files remain untouched.
        for key in ('crop_content','export'):
            if key in settings:
                state['settings'][key]=bool(settings[key])
        if approve_review and state.get('review_ready') and not state.get('done'):
            if review_output:
                parent=Path(destination)
                if parent.resolve()!=folder.parent.resolve():
                    output=parent/('immagini_scontornate_'+uuid.uuid4().hex)
                    output.mkdir(parents=True,exist_ok=False)
                    state['review_output_dir']=str(output)
                else:
                    state.pop('review_output_dir',None)
        settings=state['settings']
    else:
        used=set();outputs=[]
        for source in files:
            stem=Path(source).stem;name=stem+'.png';i=2
            while name.casefold() in used:name=f'{stem}_{i}.png';i+=1
            used.add(name.casefold());outputs.append(name)
        state=dict(files=files,outputs=outputs,settings=settings,sources=sources or {},done=[],failed={},complete=False)
    context=dict(files=files,destination=str(destination),settings=settings,resume_folder=str(folder))
    def save():_atomic_json(path,state)
    def working_image(index,source):
        source=state.get('sources',{}).get(str(index),source)
        config=settings.get('upscale',{})
        if not config.get('enabled',False):return load_image(source)
        cached=folder/'ingrandite'/f'{index:08d}.png'
        if cached.exists():return load_image(cached)
        from upscale import upscale
        progress(index+1,len(files),'Aumento risoluzione: '+Path(source).name)
        image=upscale(load_image(source),config['model'],config.get('factor',4),stop,
                      lambda text:progress(index+1,len(files),f'{Path(source).name} · {text}'),
                      tile=config.get('tile',96),device=config.get('device','Auto'))
        cached.parent.mkdir(exist_ok=True);_atomic_png(image,cached)
        return image
    crop_boxes=state.setdefault('crop_boxes',{})
    output_dir=Path(state.get('review_output_dir',folder))
    done={i for i in state['done'] if (output_dir/state['outputs'][i]).is_file()};state['done']=sorted(done);state.pop('error',None);save()
    try:
        mask_folder=folder/'selezioni';needs_control=settings.get('control',False) and settings['steps'].get('recognize',True)
        if prepared_masks:
            if len(prepared_masks)!=len(files):
                raise ValueError('Il numero delle selezioni non corrisponde ai file.')
            mask_folder.mkdir(exist_ok=True)
            for index,source in enumerate(prepared_masks):
                with Image.open(source) as saved:
                    _atomic_png(saved.convert('L'),mask_folder/f'{index:08d}.png')
            needs_control=True
            state['review_approved']=True
            save()
        if needs_control and not prepared_masks:
            mask_folder.mkdir(exist_ok=True)
            for index,source in enumerate(files):
                if stop.is_set():break
                mask_path=mask_folder/f'{index:08d}.png'
                if index in done or mask_path.exists():continue
                progress(index+1,len(files),'Selezione: '+Path(source).name)
                try:
                    image=working_image(index,source);raw=engine.predict(image,'inspyrenet-onnx','Automatica')
                    mask=adjust_mask(raw,*settings['mask']);_atomic_png(mask,mask_path)
                    state['failed'].pop(str(index),None);save();del image,raw,mask
                except (MemoryError,RuntimeError):raise
                except Exception as error:state['failed'][str(index)]=str(error);save()
            if approve_review:state['review_approved']=True
            if not state.get('review_approved') or stop.is_set():
                ready=not stop.is_set();state['review_ready']=ready;save()
                return dict(folder=str(folder),files=files,outputs=state['outputs'],done=state['done'],failed=state['failed'],cancelled=stop.is_set(),review=ready,resume_context=context)
        for index,source in enumerate(files):
            if stop.is_set():break
            if index in done:continue
            progress(index+1,len(files),Path(source).name)
            try:
                image=working_image(index,source);document=Document.from_owned_image(image)
                prepared=None
                if needs_control:
                    mask_path=mask_folder/f'{index:08d}.png'
                    if not mask_path.exists():continue
                    with Image.open(mask_path) as saved:prepared=saved.convert('L')
                    if prepared.size!=image.size:raise ValueError('Dimensioni della selezione diverse dal livello.')
                report=(lambda percent,action:step_progress(index+1,len(files),percent,action)) if step_progress else None
                _,_,pixels,_=automate_layer(document.layer,document.size,engine,settings,prepared_mask=prepared,progress=report,stop=stop)
                if settings.get('crop_content'):
                    box=pixels.getchannel('A').getbbox()
                    if box:
                        crop_boxes[str(index)]=list(box)
                        pixels=pixels.crop(box)
                _atomic_png(pixels,output_dir/state['outputs'][index]);done.add(index)
                state['done']=sorted(done);state['failed'].pop(str(index),None);save()
                del image,document,pixels
            except InterruptedError:
                if stop.is_set():break
                raise
            except (MemoryError,RuntimeError):raise
            except Exception as error:
                state['failed'][str(index)]=str(error);save()
        state['complete']=not stop.is_set();save()
        return dict(folder=str(output_dir),files=files,outputs=state['outputs'],done=state['done'],failed=state['failed'],crop_boxes=crop_boxes,cancelled=stop.is_set(),resume_context=context if stop.is_set() else None)
    except Exception as error:
        state['error']=str(error);save()
        raise ImageBatchInterrupted(f'{error}\nRisultati conservati in: {folder}\nPremi «Continua cartella» per riprovare l’immagine interrotta.',context) from error
