"""Local super-resolution; RGB inference and separately resampled alpha."""
from pathlib import Path
import os
import subprocess,tempfile,time
import re
import numpy as np
from PIL import Image
from image_limits import check_upscale_memory
from app_paths import model_dir
ROOT=Path(__file__).resolve().parent
BASE=model_dir()/'upscale'
MODELS={'Real-ESRGAN — generale':'realesrgan-x4plus','Real-ESRGAN — anime':'realesrgan-x4plus-anime','Real-ESRGAN — anime veloce':'realesr-animevideov3','SPAN — Nomos8k veloce':'SPAN.pth','HAT-S — qualità (lento)':'HAT-S_SRx4.pth'}
MODELS.update({
    'Real-CUGAN Pro — illustrazioni':'cugan-pro',
    'SPAN HFA2k — illustrazioni':'2xHFA2kSPAN.pth',
    'RealPLKSR HFA2k — illustrazioni':'4xHFA2k_ludvae_realplksr_dysample.pth',
    'LexicaDAT2 — immagini IA':'4xLexicaDAT2_otf.pth',
    'Real-HAT Sharper — dettagli e strutture':'Real_HAT_GAN_sharper.pth',
    'ATD RealWebPhoto — strutture e texture':'4xRealWebPhoto_v3_atd.pth',
})
MODEL_INFO={
    'Real-ESRGAN — generale':('Medio','Immagini generiche; dettagli più marcati.',4),
    'Real-ESRGAN — anime':('Medio','Disegni e illustrazioni.',4),
    'Real-ESRGAN — anime veloce':('Leggero','Illustrazioni e animazione; rapido, scale native 2×/3×/4×.',0),
    'SPAN — Nomos8k veloce':('Leggero','Fotografie e immagini generiche degradate.',4),
    'HAT-S — qualità (lento)':('Pesante','Ricostruzione più conservativa; lento sul processore.',4),
    'Real-CUGAN Pro — illustrazioni':('Leggero','Illustrazioni; Vulkan su AMD/Intel/NVIDIA. A 4× esegue due passaggi 2×.',0),
    'SPAN HFA2k — illustrazioni':('Leggero','Modello dedicato alle illustrazioni, nativo 2×.',2),
    'RealPLKSR HFA2k — illustrazioni':('Medio','Restauro di illustrazioni con compressione e sfocatura.',4),
    'LexicaDAT2 — immagini IA':('Pesante','Addestrato su immagini generate con IA; ricostruisce texture.',4),
    'Real-HAT Sharper — dettagli e strutture':('Pesante','Più nitidezza e dettaglio ricostruito: consigliato per strutture e materiali.',4),
    'ATD RealWebPhoto — strutture e texture':('Pesante','Restauro percettivo di fotografie, edifici e texture; può modificare dettagli.',4),
}
MODEL_COMPONENTS={
    'SPAN HFA2k — illustrazioni':'upscale-hfa2k-span',
    'LexicaDAT2 — immagini IA':'upscale-lexica-dat2',
    'ATD RealWebPhoto — strutture e texture':'upscale-realwebphoto-atd',
}
_MODEL_CACHE=None
class Cancelled(Exception): pass

def model_path(name):
    model=MODELS.get(name,'')
    component_id=MODEL_COMPONENTS.get(name)
    if component_id:
        from external_components import component_path
        managed_path=component_path(component_id)
        if managed_path.is_file():return managed_path
    return BASE/model

def model_available(name):
    model=MODELS.get(name,'')
    if model.endswith('.pth'):return model_path(name).is_file()
    if model=='cugan-pro':
        return any(p.parent.joinpath('models-pro').is_dir() for p in (BASE/'cugan').rglob('realcugan-ncnn-vulkan.exe'))
    folder=BASE/'official'
    stems=[model] if model!='realesr-animevideov3' else [model+'-x'+str(f) for f in (2,3,4)]
    return (folder/'realesrgan-ncnn-vulkan.exe').is_file() and all(
        (folder/'models'/(stem+extension)).is_file() for stem in stems for extension in ('.param','.bin'))

def check(stop):
    if stop.is_set(): raise Cancelled('Ingrandimento annullato.')

_PERCENT_RE=re.compile(r'(?<![\d.])(\d{1,3}(?:\.\d+)?)\s*%')
_FRACTION_RE=re.compile(r'IA:\s*(\d+)\s*/\s*(\d+)\s*porzioni',re.IGNORECASE)

def parse_progress_percent(text):
    """Return a reported 0..100 progress value, or None when unavailable."""
    text=str(text)
    # Vulkan pass counters are context, not a progress fraction: an explicit
    # engine percentage must take precedence (e.g. "30% • passaggio 1/1").
    percentages=list(_PERCENT_RE.finditer(text))
    if percentages:
        return max(0.0,min(100.0,float(percentages[-1].group(1))))
    fractions=list(_FRACTION_RE.finditer(text))
    if fractions:
        done,total=map(int,fractions[-1].groups())
        if total>0:return max(0.0,min(100.0,100.0*done/total))
    return None

def infer_torch(rgb,path,stop,progress,tile=96,device='Auto'):
    global _MODEL_CACHE
    import torch
    from spandrel import ModelLoader,ImageModelDescriptor
    torch.set_num_threads(max(1,min(8,torch.get_num_threads())))
    if device=='GPU NVIDIA' and not torch.cuda.is_available():
        raise ValueError('GPU NVIDIA non disponibile per PyTorch. Sul fisso esegui Prepara GPU NVIDIA.cmd, poi riavvia. In alternativa scegli Processore.')
    target='cuda' if device!='Processore' and torch.cuda.is_available() else 'cpu'
    key=(str(path),target)
    if _MODEL_CACHE is None or _MODEL_CACHE[0]!=key:
        _MODEL_CACHE=None
        if torch.cuda.is_available():torch.cuda.empty_cache()
        loaded=ModelLoader().load_from_file(path)
        if not isinstance(loaded,ImageModelDescriptor):raise ValueError('Modello non compatibile con le immagini.')
        loaded.eval().to(target);_MODEL_CACHE=(key,loaded)
    model=_MODEL_CACHE[1]
    progress('Elaborazione con '+('GPU NVIDIA: '+torch.cuda.get_device_name(0) if target=='cuda' else 'processore'))
    if not isinstance(model,ImageModelDescriptor): raise ValueError('Modello non compatibile con le immagini.')
    model.eval();scale=model.scale
    w,h=rgb.size;out=Image.new('RGB',(w*scale,h*scale));overlap=32
    total=((w+tile-1)//tile)*((h+tile-1)//tile);done=0
    with torch.inference_mode():
        for y in range(0,h,tile):
            for x in range(0,w,tile):
                check(stop);right=min(w,x+tile);bottom=min(h,y+tile)
                box=(max(0,x-overlap),max(0,y-overlap),min(w,right+overlap),min(h,bottom+overlap))
                a=np.asarray(rgb.crop(box)).astype(np.float32)/255
                tensor=torch.from_numpy(a.transpose(2,0,1).copy()).unsqueeze(0).to(target)
                try:prediction=model(tensor).clamp(0,1)[0].permute(1,2,0).float().cpu().numpy()
                except torch.OutOfMemoryError as error:raise RuntimeError('Memoria GPU insufficiente: scegli porzioni da 64 px oppure Processore.') from error
                patch=Image.fromarray(np.rint(prediction*255).astype('uint8'))
                left=(x-box[0])*scale;top=(y-box[1])*scale
                out.paste(patch.crop((left,top,left+(right-x)*scale,top+(bottom-y)*scale)),(x*scale,y*scale))
                done+=1;progress(f'IA: {done}/{total} porzioni')
    return out

def upscale(image,model_name,factor,stop,progress=lambda s:None,tile=96,device='Auto'):
    check(stop)
    if model_name not in MODELS or factor not in (2,3,4): raise ValueError('Parametri di ingrandimento non validi.')
    if not model_available(model_name):
        if model_name in MODEL_COMPONENTS:
            raise ValueError(f'Modello non installato: {model_name}. Apri Immagine → Gestisci componenti IA… per installarlo.')
        raise ValueError(f'Modello non disponibile o non installato: {model_name}. Scegli un modello installato o un componente verificato nel gestore IA.')
    size=(image.width*factor,image.height*factor)
    native=MODEL_INFO[model_name][2] or factor
    check_upscale_memory(image.size,factor,native)
    rgba=np.array(image.convert('RGBA'));alpha=rgba[:,:,3]
    if not alpha.any(): return Image.new('RGBA',size)
    # Transparent RGB must not leak white or black into the neural model.
    invisible=alpha==0
    if invisible.any():
        from scipy.ndimage import distance_transform_edt
        indices=distance_transform_edt(invisible,return_distances=False,return_indices=True)
        rgba[invisible,:3]=rgba[indices[0][invisible],indices[1][invisible],:3]
    rgb=Image.fromarray(rgba[:,:,:3]);model=MODELS[model_name]
    native=MODEL_INFO[model_name][2] or factor
    if model.endswith(('.pth','.safetensors')):
        path=model_path(model_name)
        if not path.is_file(): raise ValueError(f'Modello mancante: {path.name}')
        out=infer_torch(rgb,path,stop,progress,tile,device)
    else:
        cugan=model=='cugan-pro'
        if cugan:
            candidates=list((BASE/'cugan').rglob('realcugan-ncnn-vulkan.exe'))
            if not candidates:raise ValueError('Motore Real-CUGAN non installato.')
            exe=candidates[0];folder=exe.parent
        else:folder=BASE/'official';exe=folder/'realesrgan-ncnn-vulkan.exe'
        if not exe.exists():raise ValueError('Motore Vulkan non installato.')
        with tempfile.TemporaryDirectory(prefix='scontorno_sr_') as tmp:
            src=Path(tmp)/'input.png';rgb.save(src)
            passes=[2,2] if cugan and factor==4 else [native]
            for number,scale in enumerate(passes):
                check(stop);dst=Path(tmp)/f'output{number}.png'
                pass_prefix=number/len(passes)*100
                pass_span=100/len(passes)
                progress(f'Vulkan: passaggio {number+1}/{len(passes)}')
                args=[str(exe),'-i',str(src),'-o',str(dst),'-s',str(scale),'-t',str(tile),'-j','1:1:1','-f','png']
                if cugan:args+=['-m',str(folder/'models-pro'),'-n','-1']
                else:
                    args+=['-m',str(folder/'models'),'-n',model]
                with (Path(tmp)/'log.txt').open('w+',encoding='utf-8') as log:
                    process=subprocess.Popen(args,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    try:
                        while process.poll() is None:
                            check(stop)
                            log.flush();log.seek(0);log_text=log.read()
                            reported=parse_progress_percent(log_text)
                            if reported is not None:
                                progress(f'Vulkan: {pass_prefix+reported*pass_span/100:.1f}% • passaggio {number+1}/{len(passes)}')
                            time.sleep(.2)
                        if process.returncode or not dst.exists():
                            log.seek(0);raise RuntimeError('Il motore Vulkan non riesce a elaborare l’immagine. Controlla il driver GPU oppure scegli un modello SPAN/RealPLKSR/HAT.\n'+log.read()[-1000:])
                    finally:
                        if process.poll() is None:process.terminate();process.wait()
                src=dst
            with Image.open(dst) as result:out=result.convert('RGB')
    check(stop)
    if out.size!=size:out=out.resize(size,Image.Resampling.LANCZOS)
    out=out.convert('RGBA');out.putalpha(Image.fromarray(alpha).resize(size,Image.Resampling.BICUBIC))
    return out
