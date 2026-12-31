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

def automate_layer(layer,size,engine,settings,initial_selection=None,prepared_mask=None,progress=None,stop=None):
    layer=replace(layer)
    import numpy as np
    image=Image.new('RGBA',size,(0,0,0,0));image.alpha_composite(layer.pixels,dest=(layer.x,layer.y))
    document=Document(layer.pixels);document.size=size;document.layers=[layer]
    original=layer.pixels
    document.selection=initial_selection.copy() if initial_selection is not None else image.getchannel('A')
    from automation_presets import normalize_workflow
    workflow=normalize_workflow(settings)
    raw_mask=None;ai_mask=None;ai_source=None;ai_inverted=False
    active_steps=[step for step in workflow if step.get('enabled',True)]
    for step_index,step in enumerate(active_steps):
        if stop is not None and stop.is_set():raise InterruptedError('Automazione interrotta.')
        action=step['action']
        if progress:progress(round(step_index*100/max(1,len(active_steps))),action)
        if action=='recognize':
            if prepared_mask is not None:
                raw_mask=prepared_mask.copy();mask=prepared_mask.copy()
                ai_source=document.composite().convert('RGBA')
            else:
                ai_source=document.composite().convert('RGBA')
                raw_mask=engine.predict(ai_source,'inspyrenet-onnx','Automatica')
                mask=adjust_mask(raw_mask,*settings['mask'])
            ai_mask=mask.copy();ai_inverted=False;document.selection=mask.copy()
        elif action=='invert':
            if document.selection is None:document.selection=image.getchannel('A')
            document.selection=ImageOps.invert(document.selection)
            if ai_mask is not None:ai_inverted=not ai_inverted
        elif action=='delete':
            if document.selection is not None and document.selection.getbbox():
                for _ in range(step.get('count',1)):
                    if stop is not None and stop.is_set():raise InterruptedError('Automazione interrotta.')
                    document.delete()
                if raw_mask is not None and settings.get('clean') and ai_inverted and ai_source is not None:
                    corrected=compose(ai_source,ai_mask,True)[0]
                    box=(layer.x,layer.y,layer.x+layer.pixels.width,layer.y+layer.pixels.height)
                    data=np.array(document.layer.pixels)
                    data[:,:,:3]=np.asarray(corrected.crop(box).convert('RGB'))
                    data[data[:,:,3]==0]=0;document.layer.pixels=Image.fromarray(data)
        elif action=='select_layer':document.visible_selection()
        elif action=='expand' and settings['expand']:
            document.resize_selection(settings['expand'],settings.get('selection_flatten',False))
        elif action=='contract' and settings['expand']:
            document.resize_selection(-settings['expand'],settings.get('selection_flatten',False))
        elif action=='feather':
            amount=float(str(step.get('amount',1.0)).replace(',','.'))
            sharpness=step.get('sharpness',0)
            if document.selection is not None and (amount>0 or sharpness):
                document.feather_selection(amount,intensity=step.get('intensity',100),sharpness=sharpness)
        elif action=='repeat_cleanup':
            repeats,amount=cleanup_parameters(dict(cleanup_count=step.get('count',1),cleanup_expand=step.get('amount',.6)))
            for _ in range(repeats):
                if amount:document.resize_selection(amount,step.get('flatten',False))
                if document.selection is not None and document.selection.getbbox():document.delete()
                document.history.clear()  # The caller keeps one undo state for the complete automation.
    if progress:progress(100,'Passaggi completati')
    count=int(np.any(np.asarray(original)!=np.asarray(document.layer.pixels),axis=2).sum())
    return raw_mask,document.selection,document.layer.pixels,count
