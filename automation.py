"""Shared automation for still images and video frames."""
import numpy as np
from PIL import Image,ImageOps
from editor import Document
from engine import adjust_mask,compose
from dataclasses import replace
import math

def cleanup_parameters(settings):
    count=int(settings.get('cleanup_count',1))
    amount=float(str(settings.get('cleanup_expand',.6)).replace(',','.'))
    if not 1<=count<=100 or not math.isfinite(amount) or not 0<=amount<=200:
        raise ValueError('Pulizia aggiuntiva: da 1 a 100 ripetizioni, espansione da 0 a 200 px.')
    return count,amount

def automate_layer(layer,size,engine,settings,initial_selection=None,prepared_mask=None):
    layer=replace(layer)
    import numpy as np
    image=Image.new('RGBA',size,(0,0,0,0));image.alpha_composite(layer.pixels,dest=(layer.x,layer.y))
    recognize=settings['steps'].get('recognize',True)
    raw_mask=prepared_mask.copy() if prepared_mask is not None else (engine.predict(image,'inspyrenet-onnx','Automatica') if recognize else None)
    mask=(prepared_mask.copy() if prepared_mask is not None else adjust_mask(raw_mask,*settings['mask'])) if (recognize or prepared_mask is not None) else (initial_selection.copy() if initial_selection is not None else image.getchannel('A'))
    document=Document(layer.pixels);document.size=size;document.layers=[layer]
    original=layer.pixels
    steps=settings['steps']
    document.selection=mask.copy()
    if steps['invert_first']: document.selection=ImageOps.invert(document.selection)
    if steps['delete_first'] and document.selection.getbbox():
        for _ in range(settings['first_count']): document.delete()
        if recognize and settings['clean'] and steps['invert_first']:
            corrected=compose(image,mask,True)[0]
            box=(layer.x,layer.y,layer.x+layer.pixels.width,layer.y+layer.pixels.height)
            data=np.array(document.layer.pixels)
            data[:,:,:3]=np.asarray(corrected.crop(box).convert('RGB'))
            data[data[:,:,3]==0]=0;document.layer.pixels=Image.fromarray(data)
    if steps['select_layer']: document.visible_selection()
    if steps['invert_second']: document.selection=ImageOps.invert(document.selection)
    if steps['expand_enabled'] and settings['expand']: document.resize_selection(settings['expand'],settings.get('selection_flatten',False))
    if steps['delete_second'] and document.selection.getbbox():
        for _ in range(settings['second_count']): document.delete()
    if steps.get('repeat_cleanup',False):
        repeats,amount=cleanup_parameters(settings)
        for _ in range(repeats):
            if amount:document.resize_selection(amount,settings.get('cleanup_flatten',settings.get('selection_flatten',False)))
            if document.selection.getbbox():document.delete()
            document.history.clear()  # The caller keeps one undo state for the complete automation.
    count=int(np.any(np.asarray(original)!=np.asarray(document.layer.pixels),axis=2).sum())
    return raw_mask,document.selection,document.layer.pixels,count
