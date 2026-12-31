"""Shared image ceiling and RAM-aware super-resolution preflight."""
from project_memory import available_memory
from PIL import Image
MAX_PIXELS=320_000_000
Image.MAX_IMAGE_PIXELS=MAX_PIXELS

def check_upscale_memory(size,factor,native=None,layer_sizes=None,mask_count=0):
    factor=int(factor);native=int(native or factor);w,h=map(int,size)
    target=w*h*factor*factor
    if target>MAX_PIXELS:
        raise ValueError(f'Il risultato sarebbe {w*factor} × {h*factor} ({target/1e6:.1f} megapixel), oltre il limite di 320 megapixel. Scegli un ingrandimento inferiore.')
    sizes=layer_sizes or [size]
    largest=max(a*b for a,b in sizes)
    if largest*max(factor,native)**2>MAX_PIXELS:
        raise ValueError('La risoluzione interna del modello supera 320 megapixel: scegli un modello nativo ×2, come SPAN HFA2k, oppure riduci prima l’immagine.')
    persistent=sum(a*b*factor*factor*4 for a,b in sizes)+target*mask_count*2
    peak=largest*(native*native*12+12)
    required=persistent+peak+target*12+512*1024**2
    free=available_memory()
    if free is not None and required>free*.8:
        raise ValueError(f'Ingrandimento {w*factor} × {h*factor}: servono circa {required/1024**3:.1f} GB di RAM libera; ora disponibili {free/1024**3:.1f} GB. Prova ×2, un modello leggero, oppure chiudi altri progetti e riprova.')
    return dict(size=(w*factor,h*factor),pixels=target,estimated_bytes=required)
