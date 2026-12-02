"""Check project dimensions and actual available RAM before decoding all layers."""
from PIL import Image

def available_memory():
    import os
    if os.name=='nt':
        import ctypes
        class Status(ctypes.Structure):
            _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(key,ctypes.c_ulonglong) for key in ('total','available','page_total','page_available','virtual_total','virtual_available','extended')]
        status=Status();status.length=ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):return status.available
    else:
        try:return os.sysconf('SC_AVPHYS_PAGES')*os.sysconf('SC_PAGE_SIZE')
        except (ValueError,OSError,AttributeError):pass
    return None

def check_project_memory(archive,meta,max_pixels):
    width,height=map(int,meta['size']);canvas=width*height
    total=0;largest=0
    for item in meta['layers']:
        with archive.open(item['file']) as stream:
            with Image.open(stream) as image:pixels=image.width*image.height
        if pixels>max_pixels:raise ValueError('Un livello supera 320 megapixel.')
        total+=pixels*4;largest=max(largest,pixels)
    names=list(meta.get('layer_selections',{}).values())
    if meta.get('selection'):names.append(meta['selection'])
    for name in names:
        with archive.open(name) as stream:
            with Image.open(stream) as image:
                if image.size!=(width,height):raise ValueError('Dimensioni selezione livello non valide.')
        total+=canvas
    # Include room for decoding one PNG, composites, and selection previews.
    required=total+max(512*1024**2,canvas*24,largest*12)
    free=available_memory()
    if free is not None and required>free*.8:
        raise ValueError(f'Memoria libera insufficiente per aprire tutti i livelli: stimati {required/1024**3:.1f} GB inclusi anteprime e caricamento; disponibili {free/1024**3:.1f} GB. Chiudi altri progetti o applicazioni e riprova. Il file salvato non è stato modificato.')
    return dict(data_bytes=total,estimated_bytes=required,available_bytes=free)
