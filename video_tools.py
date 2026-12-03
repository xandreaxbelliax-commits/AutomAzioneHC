"""Streaming video extraction and transparent PNG frame batches."""
from pathlib import Path
import json,time,uuid
import os
import shutil
import sys
from concurrent.futures import FIRST_COMPLETED,ThreadPoolExecutor,wait
from PIL import Image
import imageio_ffmpeg
from editor import Document,MAX_PIXELS,cache_layer_alpha_info
from automation import automate_layer

LOSSLESS_PNG_COMPRESS_LEVEL=3
VIDEO_FRAME_COMPRESS_LEVEL=LOSSLESS_PNG_COMPRESS_LEVEL

def configure_video_ffmpeg():
    configured=os.environ.get('IMAGEIO_FFMPEG_EXE','').strip()
    if configured:
        executable=Path(configured).expanduser()
        if not executable.is_file():
            raise RuntimeError(f'Il percorso FFmpeg configurato non esiste: {executable}')
        return executable

    from external_components import MissingComponentError,component_path,component_status
    status=component_status('ffmpeg-lgpl')
    if status=='installed':
        root=component_path('ffmpeg-lgpl').resolve()
        for executable in root.rglob('ffmpeg.exe'):
            resolved=executable.resolve()
            if executable.is_file() and not executable.is_symlink() and resolved.is_relative_to(root):
                os.environ['IMAGEIO_FFMPEG_EXE']=str(resolved)
                return resolved
        raise MissingComponentError('ffmpeg-lgpl','Il componente FFmpeg LGPL è incompleto. Apri la scheda FFmpeg e reinstallalo.')
    if status=='corrupt':
        raise MissingComponentError('ffmpeg-lgpl','Il componente FFmpeg LGPL risulta danneggiato. Apri la scheda FFmpeg e reinstallalo.')

    if getattr(sys,'frozen',False):
        system_ffmpeg=shutil.which('ffmpeg.exe') or shutil.which('ffmpeg')
        if system_ffmpeg:
            os.environ['IMAGEIO_FFMPEG_EXE']=system_ffmpeg
            return Path(system_ffmpeg)
        raise MissingComponentError('ffmpeg-lgpl','Per aprire video installa FFmpeg. Ti porto alla scheda del componente.')
    return None

def extract_video(path,cache_root,stop,progress=lambda message:None):
    configure_video_ffmpeg()
    folder=Path(cache_root)/uuid.uuid4().hex
    folder.mkdir(parents=True)
    reader=imageio_ffmpeg.read_frames(str(path),pix_fmt='rgb24')
    count=0;last=0
    try:
        metadata=next(reader);size=tuple(metadata['size']);fps=float(metadata.get('fps',0))
        if min(size)<1 or size[0]*size[1]>MAX_PIXELS: raise ValueError('Frame oltre il limite di 320 megapixel.')
        workers=max(1,min(4,(os.cpu_count() or 1)//2))
        max_pending=workers*4
        def save_frame(index,data):
            image=Image.frombytes('RGB',size,data)
            image.save(folder/f'frame_{index:08d}.png',compress_level=VIDEO_FRAME_COMPRESS_LEVEL)
            image.thumbnail((180,120),Image.Resampling.BILINEAR)
            image.save(folder/f'thumb_{index:08d}.jpg',quality=80)
        with ThreadPoolExecutor(max_workers=workers,thread_name_prefix='video-frame-cache') as executor:
            pending=set()
            for data in reader:
                if stop.is_set():break
                count+=1
                pending.add(executor.submit(save_frame,count,data))
                if len(pending)>=max_pending:
                    done,pending=wait(pending,return_when=FIRST_COMPLETED)
                    for future in done:future.result()
                if time.monotonic()-last>.2:
                    progress(f'Lettura video: {count} frame estratti…');last=time.monotonic()
            for future in pending:future.result()
    finally: reader.close()
    info=dict(source=str(Path(path).resolve()),folder=str(folder),count=count,fps=fps,size=size,cancelled=stop.is_set())
    (folder/'video.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    return info

def chosen_frames(count,start=1,end=None,every=1):
    start=int(start);end=count if end is None else int(end);every=int(every)
    if not 1<=start<=end<=count: raise ValueError('Intervallo frame non valido.')
    if every<1: raise ValueError('Ogni N deve essere almeno 1.')
    return range(start,end+1,every)

class VideoBatchInterrupted(RuntimeError):
    def __init__(self,message,context):
        super().__init__(message);self.context=context

def _atomic_json(path,data):
    temporary=path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');temporary.replace(path)

def _atomic_png(image,path):
    temporary=path.with_suffix('.png.tmp');image.save(temporary,format='PNG',compress_level=LOSSLESS_PNG_COMPRESS_LEVEL);temporary.replace(path)

def process_frames(info,destination,engine,settings,start,end,every,stop,progress=lambda message:None,sources=None,prepared_masks=None,resume_folder=None):
    enabled=set(info.get('enabled',range(1,info['count']+1)))
    deleted=set(info.get('deleted',[]))
    indices=[index for index in chosen_frames(info['count'],start,end,every) if index in enabled and index not in deleted]
    folder=Path(resume_folder) if resume_folder else Path(destination)/(Path(info['source']).stem+'_scontorno_'+uuid.uuid4().hex[:8])
    folder.mkdir(parents=True,exist_ok=True);mask_folder=folder/'selezioni';mask_folder.mkdir(exist_ok=True)
    manifest_path=folder/'sequenza.json'
    if resume_folder:
        manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
        if manifest['source']!=info['source']:raise ValueError('La sequenza appartiene a un altro video.')
        settings=manifest['automation'];start=manifest['start'];end=manifest['end'];every=manifest['every']
        indices=manifest.get('planned_indices',indices)
    else:
        manifest=dict(source=info['source'],source_fps=info['fps'],every=every,start=start,end=end,automation=settings,frames=[],cancelled=False,format='PNG RGBA',planned_indices=indices)
    context=dict(info=info,destination=str(destination),settings=settings,start=start,end=end,every=every,sources=sources,resume_folder=str(folder))
    serial=dict(context);serial['sources']=None if sources is None else {str(i):[str(path),str(project) if project else None] for i,(path,project) in sources.items()}
    _atomic_json(folder/'riprendi.json',serial)
    def save_manifest():_atomic_json(manifest_path,manifest)
    manifest.pop('error',None);manifest['cancelled']=False;manifest['complete']=False
    save_manifest();current=None
    try:
        # Checkpoints survive inference errors without keeping every mask in RAM.
        if prepared_masks is not None:
            for index,mask in prepared_masks.items():
                path=mask_folder/f'frame_{index:08d}.png'
                if not path.exists():_atomic_png(mask,path)
        completed={entry['index'] for entry in manifest['frames'] if (folder/entry['file']).is_file()}
        manifest['frames']=[entry for entry in manifest['frames'] if entry['index'] in completed]
        need_recognition=sources is None and prepared_masks is None and settings['steps'].get('recognize',True)
        if need_recognition:
            from engine import adjust_mask
            for index in indices:
                current=index
                if stop.is_set():break
                path=mask_folder/f'frame_{index:08d}.png'
                if index in completed or path.exists():continue
                progress(f'Selezione soggetto: frame {index}…')
                with Image.open(Path(info['folder'])/f'frame_{index:08d}.png') as image:
                    raw=engine.predict(image.convert('RGBA'),'inspyrenet-onnx','Automatica')
                mask=adjust_mask(raw,*settings['mask']);_atomic_png(mask,path)
                del raw,mask
            if not settings.get('independent_selection',True):
                manifest['shared_mask']=next((i for i in indices if (mask_folder/f'frame_{i:08d}.png').exists()),None)
                save_manifest()
        for position,index in enumerate(indices,1):
            current=index
            if stop.is_set():break
            if index in completed:continue
            progress(f'Automazione video: frame {index} • {position}/{len(indices)}…')
            mask_index=manifest.get('shared_mask') or index
            mask_path=mask_folder/f'frame_{mask_index:08d}.png'
            mask=None
            if mask_path.exists():
                with Image.open(mask_path) as saved:mask=saved.convert('L')
            if sources is not None:
                sourcepath,project=sources[index]
                if project and Path(project).exists():pixels=Document.load(project)[0].composite()
                else:
                    with Image.open(sourcepath) as source:pixels=source.convert('RGBA')
                if mask is not None:
                    document=Document(pixels)
                    _,_,pixels,_=automate_layer(document.layer,document.size,engine,settings,prepared_mask=mask)
            else:
                with Image.open(Path(info['folder'])/f'frame_{index:08d}.png') as source:document=Document(source)
                _,_,pixels,_=automate_layer(document.layer,document.size,engine,settings,prepared_mask=mask)
            if stop.is_set():break
            filename=f'frame_{index:08d}.png';_atomic_png(pixels,folder/filename)
            manifest['frames'].append(dict(index=index,file=filename,time_seconds=(index-1)/info['fps'] if info['fps']>0 else None))
            manifest['frames'].sort(key=lambda entry:entry['index']);save_manifest()
        crop_box=None;result_size=None;output_folder=folder
        if settings.get('crop_content',False) and manifest['frames'] and not stop.is_set():
            current=None
            # Crop copies: a failure here must not corrupt the uncropped checkpoints.
            output_folder=folder/'ritagliati';output_folder.mkdir(exist_ok=True)
            for entry in manifest['frames']:
                with Image.open(folder/entry['file']) as image:_atomic_png(image,output_folder/entry['file'])
            crop_box=tight_crop_files([output_folder/entry['file'] for entry in manifest['frames']],progress)
            if crop_box:result_size=[crop_box[2]-crop_box[0],crop_box[3]-crop_box[1]]
            manifest['crop_box']=crop_box;manifest['size']=result_size
        manifest['cancelled']=stop.is_set();manifest['complete']=not stop.is_set();manifest['output_folder']=str(output_folder);save_manifest()
        return dict(folder=str(output_folder),indices=[entry['index'] for entry in manifest['frames']],cancelled=stop.is_set(),export=settings.get('export',False),size=result_size,crop_box=crop_box,resume_context=context if stop.is_set() else None,single_frame=settings.get('_single_frame'))
    except Exception as error:
        manifest['error']=str(error);manifest['failed_frame']=current
        try:save_manifest()
        except OSError:pass
        raise VideoBatchInterrupted(f'{error}\nLavoro conservato in: {folder}\nPremi «Continua dopo errore» per riprendere'+(f' dal frame {current}.' if current is not None else '.'),context) from error


def overlay_frames(sources,default_size,stop,progress=lambda message:None):
    canvas=None
    for position,(index,source,project) in enumerate(sources,1):
        if stop.is_set(): break
        if project is not None and Path(project).exists(): image=Document.load(project)[0].composite()
        else:
            with Image.open(source) as original: image=original.convert('RGBA')
        if canvas is None: canvas=Image.new('RGBA',image.size,(0,0,0,0))
        if image.width>canvas.width or image.height>canvas.height:
            expanded=Image.new('RGBA',(max(image.width,canvas.width),max(image.height,canvas.height)),(0,0,0,0));expanded.alpha_composite(canvas);canvas=expanded
        canvas.alpha_composite(image)
        if position%10==0: progress(f'Sovrapposizione: {position}/{len(sources)} frameÃ¢â‚¬Â¦')
    return canvas if canvas is not None else Image.new('RGBA',default_size,(0,0,0,0))

def crop_frames(sources,box,folder,stop,progress=lambda message:None):
    folder=Path(folder);folder.mkdir(parents=True)
    result={}
    for position,(index,source,project) in enumerate(sources,1):
        if stop.is_set(): break
        if project is not None and Path(project).exists(): image=Document.load(project)[0].composite()
        else:
            with Image.open(source) as original: image=original.convert('RGBA')
        output=folder/f'frame_{index:08d}.png';(image.crop(box) if box is not None else image).save(output)
        result[index]=str(output);progress(f'Ritaglio: {position}/{len(sources)} frameÃ¢â‚¬Â¦')
    return result


def overlay_document(sources,default_size,stop,offsets=None,progress=lambda message:None):
    from editor import Layer
    offsets=offsets or {};document=Document(Image.new('RGBA',default_size));document.layers=[];total=0
    for index,source,project in sources:
        if stop.is_set(): break
        image=Document.load(project)[0].composite() if project and Path(project).exists() else Image.open(source).convert('RGBA')
        total+=image.width*image.height
        if total>240_000_000: raise ValueError('Troppi frame attivi per la vista livelli: disattivane alcuni.')
        x,y=offsets.get(index,(0,0));layer=Layer(f'Frame {index}',image,x,y,True,f'video:{index}')
        cache_layer_alpha_info(layer);document.layers.append(layer)
    if not document.layers: document.layers=[Layer('Nessun frame attivo',Image.new('RGBA',default_size))]
    document.active=len(document.layers)-1;return document


def tight_crop_files(paths,progress=lambda message:None):
    bounds=[]
    for path in paths:
        with Image.open(path) as image:
            box=image.getchannel('A').getbbox()
            if box: bounds.append(box)
    if not bounds: return None
    box=(min(b[0] for b in bounds),min(b[1] for b in bounds),max(b[2] for b in bounds),max(b[3] for b in bounds))
    for number,path in enumerate(paths,1):
        with Image.open(path) as image: cropped=image.crop(box)
        cropped.save(path);progress(f'Ritaglio comune: {number}/{len(paths)} frameâ€¦')
    return box
