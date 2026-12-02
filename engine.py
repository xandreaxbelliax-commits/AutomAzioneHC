"""Local segmentation and full-resolution alpha compositing. MIT."""
import os
import hashlib
import urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageFilter, ImageChops

ROOT = Path(__file__).resolve().parent
MODELS_ROOT = Path(os.environ.get('SCONTORNO_MODELS_DIR', ROOT / 'models'))
os.environ['U2NET_HOME'] = str(MODELS_ROOT)
os.environ['REMBG_HOME'] = str(MODELS_ROOT)
os.environ.setdefault('NUMBA_CACHE_DIR', str(ROOT / 'cache'))
os.environ.setdefault('OMP_NUM_THREADS', '4')

MODELS = {
    'InSPyReNet — 1024 px (RAM alta)': 'inspyrenet-onnx',
    'BiRefNet adattivo — consigliato': 'birefnet-dynamic',
    'Compatto — Silueta': 'silueta',
    'Equilibrato — BiRefNet Lite': 'birefnet-general-lite',
    'Qualità — General (RAM elevata)': 'birefnet-general',
    'Ritratti — BiRefNet Portrait': 'birefnet-portrait',
    'Alternativa — IS-Net': 'isnet-general-use',
}

INSPYRENET_URL = 'https://github.com/yashmishra12/inspyrenet-onnx/releases/download/v1.0.0/inspyrenet_base.onnx'
INSPYRENET_SHA256 = '31b7b16a77407d0c4a0d00c6c0e2790a53dacf8c0baf0eaa8ab0cc094951d016'
INSPYRENET_SIZE = 395399874


def _inspyrenet_model_path():
    path = MODELS_ROOT / 'inspyrenet' / 'inspyrenet_base.onnx'
    if MODELS_ROOT == ROOT / 'models':path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size != INSPYRENET_SIZE:
        if MODELS_ROOT != ROOT / 'models':
            raise RuntimeError('Il modello InSPyReNet condiviso è incompleto; il file originale è stato conservato.')
        path.unlink()
    if not path.exists():
        if MODELS_ROOT != ROOT / 'models':
            raise RuntimeError('Modello InSPyReNet assente nella cartella modelli condivisa; il download automatico è disattivato per proteggerla.')
        temporary = path.with_suffix('.onnx.part')
        try:
            with urllib.request.urlopen(INSPYRENET_URL, timeout=60) as response, temporary.open('wb') as target:
                while True:
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    target.write(block)
            temporary.replace(path)
        except Exception as e:
            temporary.unlink(missing_ok=True)
            raise RuntimeError('Download InSPyReNet non riuscito. Verifica la connessione Internet e riprova.') from e
    with path.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    if digest != INSPYRENET_SHA256:
        if MODELS_ROOT != ROOT / 'models':
            raise RuntimeError('Il modello InSPyReNet condiviso non supera il controllo d’integrità; il file originale è stato conservato.')
        path.unlink(missing_ok=True)
        raise RuntimeError('Il file InSPyReNet non supera il controllo d’integrità; è stato rimosso. Riprova il download.')
    return path

def load_image(path):
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        # Preserve existing transparency when importing PNGs.
        return im.convert('RGBA')

class Engine:
    def __init__(self):
        self.session = None
        self.model = None
        self.last_side = None
        self.progress_callback = None

    def predict(self, image, model, side='Automatica'):
        report=self.progress_callback or (lambda percent,label:None)
        report(0,'Avvio riconoscimento')
        from rembg import new_session, remove
        if self.model != model or self.session is None:
            report(5,'Caricamento modello IA')
            self.session = None
            self.model = None
            import gc
            gc.collect()
            import onnxruntime as ort
            options = ort.SessionOptions()
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
            options.enable_cpu_mem_arena = False
            options.enable_mem_pattern = False
            options.inter_op_num_threads = 1
            try:
                if model == 'birefnet-dynamic':
                    path = MODELS_ROOT / 'birefnet-dynamic' / 'model.onnx'
                    if not path.exists():
                        raise RuntimeError('Modello adattivo mancante. Ripristina la cartella models oppure usa Silueta.')
                    with path.open('rb') as source:
                        digest=hashlib.file_digest(source,'sha256').hexdigest()
                    if digest != '1e0da42f0fde010e32e938bad388457ecefe35806fde9d923421997861ae9391':
                        raise RuntimeError('Il file del modello adattivo è incompleto o corrotto.')
                    self.session = ort.InferenceSession(str(path), providers=['CPUExecutionProvider'], sess_options=options)
                elif model == 'inspyrenet-onnx':
                    # The 1024px SwinB graph otherwise reserves large per-thread MatMul workspaces.
                    options.intra_op_num_threads = 1
                    path = _inspyrenet_model_path()
                    self.session = ort.InferenceSession(str(path), providers=['CPUExecutionProvider'], sess_options=options)
                else:
                    self.session = new_session(model, providers=['CPUExecutionProvider'], sess_opts=options)
            except Exception as e:
                if 'allocation' in str(e).lower() or 'memory' in str(e).lower():
                    if model == 'inspyrenet-onnx':
                        raise RuntimeError('Memoria insufficiente per InSPyReNet a 1024 px. Chiudi le altre applicazioni e riprova; se l’errore continua, usa BiRefNet adattivo o Silueta.') from e
                    raise RuntimeError('Memoria insufficiente. Scegli BiRefNet adattivo con analisi Automatica, oppure Silueta.') from e
                raise
            self.model = model
        report(25,'Preparazione immagine')
        rgb = Image.new('RGB', image.size, 'white')
        rgb.paste(image, mask=image.getchannel('A'))
        if model == 'birefnet-dynamic':
            sizes = [512,384,256] if side == 'Automatica' else [int(side)]
            for size in sizes:
                if size not in [256,384,512,640,768,1024]:
                    raise ValueError('Risoluzione di analisi non supportata.')
                x = np.asarray(rgb.resize((size,size),Image.Resampling.BILINEAR),dtype=np.float32)/255
                x = ((x-np.array([.485,.456,.406],dtype=np.float32))/np.array([.229,.224,.225],dtype=np.float32)).transpose(2,0,1)[None]
                try:
                    report(40,'Analisi del soggetto in corso')
                    logits=self.session.run(None,{'input_image':x})[0][0,0]
                    report(90,'Ricostruzione maschera')
                    alpha=1/(1+np.exp(-np.clip(logits,-60,60)))
                    mask=Image.fromarray(np.clip(alpha*255,0,255).astype(np.uint8)).resize(image.size,Image.Resampling.LANCZOS)
                    self.last_side=size
                    break
                except Exception as e:
                    if not ('allocation' in str(e).lower() or 'memory' in str(e).lower()): raise
                    if size == sizes[-1]:
                        raise RuntimeError('Memoria insufficiente per questa risoluzione. Usa Automatica oppure il modello Silueta.') from e
            report(100,'Soggetto riconosciuto')
            return mask
        if model == 'inspyrenet-onnx':
            input_info = self.session.get_inputs()[0]
            shape = input_info.shape
            height = int(shape[2]) if isinstance(shape[2], (int, np.integer)) else 1024
            width = int(shape[3]) if isinstance(shape[3], (int, np.integer)) else 1024
            x = np.asarray(rgb.resize((width, height), Image.Resampling.BILINEAR), dtype=np.float32) / 255
            x = ((x-np.array([.485,.456,.406],dtype=np.float32))/np.array([.229,.224,.225],dtype=np.float32)).transpose(2,0,1)[None]
            try:
                report(40,'Analisi del soggetto in corso')
                prediction = self.session.run(None, {input_info.name: x})[0]
                report(90,'Ricostruzione maschera')
                alpha = np.squeeze(prediction)
                if alpha.ndim != 2 or not np.isfinite(alpha).all():
                    raise RuntimeError('Il modello ha restituito una maschera non valida.')
                mask = Image.fromarray(np.clip(alpha*255,0,255).astype(np.uint8)).resize(image.size, Image.Resampling.LANCZOS)
                self.last_side = max(height, width)
                report(100,'Soggetto riconosciuto')
                return mask
            except Exception as e:
                if 'allocation' in str(e).lower() or 'memory' in str(e).lower():
                    self.session = None
                    self.model = None
                    import gc
                    gc.collect()
                    raise RuntimeError('Memoria insufficiente durante l’inferenza InSPyReNet a 1024 px. Chiudi le altre applicazioni e riprova; se l’errore continua, usa BiRefNet adattivo o Silueta.') from e
                raise
        try:
            report(40,'Analisi del soggetto in corso')
            mask = remove(rgb, session=self.session, only_mask=True,
                          post_process_mask=False).convert('L')
            self.last_side = 320 if model=='silueta' else 1024
        except Exception as e:
            if 'allocation' in str(e).lower() or 'memory' in str(e).lower():
                raise RuntimeError('Memoria insufficiente. Usa BiRefNet adattivo con analisi Automatica oppure Silueta.') from e
            raise
        report(100,'Soggetto riconosciuto')
        return mask

def adjust_mask(mask, low=0, high=255, edge=0, feather=0, border_width=0, border_transparency=0):
    if not 0 <= low < high <= 255:
        raise ValueError('La soglia sfondo deve essere minore della soglia soggetto.')
    lut = [round(np.clip((x-low)*255/(high-low), 0, 255)) for x in range(256)]
    result = mask.point(lut)
    edge = int(edge)
    if edge:
        size = abs(edge)*2+1
        result = result.filter(ImageFilter.MaxFilter(size) if edge > 0 else ImageFilter.MinFilter(size))
    if feather > 0:
        result = result.filter(ImageFilter.GaussianBlur(float(feather)))
    border_width = int(border_width)
    border_transparency = int(border_transparency)
    if border_width > 0 and border_transparency > 0:
        hard = result.point([255 if value >= 128 else 0 for value in range(256)])
        size = border_width * 2 + 1
        dilated = hard.filter(ImageFilter.MaxFilter(size))
        eroded = hard.filter(ImageFilter.MinFilter(size))
        band = ImageChops.subtract(dilated, eroded)
        factor = 1 - np.clip(border_transparency, 0, 100) / 100
        reduced = result.point([round(value * factor) for value in range(256)])
        result = Image.composite(reduced, result, band)
    return result

def combine_selection(current, polygon, mode='replace', bounds=None):
    """Combine an 8-bit polygon mask with an existing lasso selection."""
    if current is not None and current.size != polygon.size:
        raise ValueError('La selezione deve avere le stesse dimensioni dell’immagine.')
    if mode == 'replace':
        return polygon.copy()
    if mode in ('add','subtract'):
        if current is None:
            return polygon.copy() if mode=='add' else None
        if bounds is None:bounds=polygon.getbbox()
        if bounds is None:return current.copy()
        area=(bounds[2]-bounds[0])*(bounds[3]-bounds[1])
        if area*6>=current.width*current.height:
            return (ImageChops.lighter(current,polygon) if mode=='add'
                    else ImageChops.darker(current,ImageOps.invert(polygon)))
        previous=current.crop(bounds);mask=polygon.crop(bounds)
        patch=(ImageChops.lighter(previous,mask) if mode=='add'
               else ImageChops.darker(previous,ImageChops.invert(mask)))
        result=current.copy();result.paste(patch,bounds[:2]);return result
    raise ValueError('Operazione di selezione non valida.')

def combine_selection_region(current, polygon, bounds, mode='add'):
    """Combine a cropped polygon mask with one existing selection."""
    if current is None or mode not in ('add','subtract'):
        raise ValueError('Combinazione locale non valida.')
    if bounds is None:return current.copy()
    x0,y0,x1,y1=map(int,bounds)
    if (x0<0 or y0<0 or x1>current.width or y1>current.height or
            x1<=x0 or y1<=y0 or polygon.size!=(x1-x0,y1-y0)):
        raise ValueError('La maschera locale non corrisponde alla selezione.')
    previous=current.crop((x0,y0,x1,y1))
    patch=(ImageChops.lighter(previous,polygon) if mode=='add'
           else ImageChops.darker(previous,ImageOps.invert(polygon)))
    result=current.copy();result.paste(patch,(x0,y0))
    return result

def clear_selection(mask, selected):
    """Remove the selected pixels from an 8-bit subject mask."""
    if mask.size != selected.size:
        raise ValueError('La selezione deve avere le stesse dimensioni della maschera.')
    return ImageChops.multiply(mask, ImageOps.invert(selected))

def compose(image, mask, decontaminate=False):
    alpha = np.asarray(mask, dtype=np.float32)/255
    alpha *= np.asarray(image.getchannel('A'), dtype=np.float32)/255
    rgb = np.asarray(image.convert('RGB'), dtype=np.float32)/255
    if decontaminate and np.any(alpha > .99) and np.any(alpha < .01):
        from pymatting import estimate_foreground_ml
        estimated = estimate_foreground_ml(rgb.astype(np.float64), alpha.astype(np.float64))
        soft = (alpha > 0) & (alpha < .99)
        rgb = np.where(soft[:, :, None], estimated, rgb)
    rgba = np.dstack((np.rint(np.clip(rgb*255, 0, 255)).astype(np.uint8),
                      np.clip(alpha*255, 0, 255).astype(np.uint8)))
    rgba[rgba[:,:,3] == 0] = 0
    cut = Image.fromarray(rgba)
    white = Image.alpha_composite(Image.new('RGBA', image.size, 'white'), cut).convert('RGB')
    return cut, white


def selection(image, mask):
    rgb = image.convert('RGB')
    tint = Image.blend(rgb, Image.new('RGB', rgb.size, '#21da86'), .45)
    return Image.composite(tint, rgb, mask)

def checkerboard(size):
    y = np.arange(size[1],dtype=np.uint16)[:,None]
    x = np.arange(size[0],dtype=np.uint16)[None,:]
    gray = np.where((x//16+y//16)%2, 210, 244).astype(np.uint8)
    return Image.fromarray(np.repeat(gray[:, :, None], 3, axis=2)).convert('RGBA')
