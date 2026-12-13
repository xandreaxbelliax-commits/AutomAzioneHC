"""Canvas color sampling, clone strokes and pin deformation."""
import math
import queue
import threading
import time
import colorsys
import tkinter as tk
from tkinter import ttk
import numpy as np
from PIL import Image,ImageChops,ImageOps,ImageTk
from editor import brush_coverage,calligraphic_tip_coverage
import localization
from input_modifiers import ALT_MASK
from color_picker import hsv_color_plane,hue_strip
from puppet_mesh import (IdentityWarpMap, apply_rotation_chain, clip_mesh_segments_to_alpha,
                         warp_cancel_event, check_warp_cancelled, CancelledError,
                         default_puppet_rotation_radius, make_warp_map, mesh_segments)
from liquify import LiquifyField, blend_liquify_selection

def pin_warp(image,pins,destinations,strength=1,rotations=(),max_cells=20):
    import cv2
    w,h=image.size
    alpha=np.asarray(image.convert('RGBA').getchannel('A'),dtype=np.uint8)
    warp_map=make_warp_map(image.size,pins,destinations,strength,rotations,
                           alpha_mask=alpha,max_cells=max_cells)
    if isinstance(warp_map,IdentityWarpMap):return image.copy()
    return _render_pin_warp(image,warp_map)

def _render_pin_warp(image,warp_map,max_workers=None):
    import cv2
    w,h=image.size
    rgba_image=image.convert('RGBA')
    source=np.asarray(rgba_image,dtype=np.float32)/255.0
    source[:,:,:3]*=source[:,:,3:4]
    result=np.empty((h,w,4),dtype=np.uint8)
    chunk_rows=128 if max(w,h)<=512 else 64
    rows=range(0,h,chunk_rows)
    if max_workers is None:
        if w*h<262144:
            workers=1
        else:
            import os
            workers=min(4,os.cpu_count() or 1,len(rows))
    else:workers=max(1,min(int(max_workers),len(rows)))

    cancel_event=warp_cancel_event.get()
    def render_rows(top):
        if cancel_event is not None and cancel_event.is_set():raise CancelledError()
        bottom=min(h,top+chunk_rows);row_count=bottom-top
        grid_mapper=getattr(warp_map,'destination_grid_to_source',None)
        if callable(grid_mapper):
            mapping=grid_mapper(0,top,w,row_count).astype(np.float32,copy=False)
        else:
            yy,xx=np.mgrid[top:bottom,:w];points=np.column_stack((xx.ravel(),yy.ravel()))
            mapping=warp_map.destination_to_source(points).reshape((*xx.shape,2)).astype(np.float32)
        warped=cv2.remap(source,mapping[:,:,0],mapping[:,:,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
        alpha=warped[:,:,3:4]
        np.divide(warped[:,:,:3],alpha,out=warped[:,:,:3],where=alpha>1e-6)
        np.clip(warped,0.0,1.0,out=warped)
        warped*=255.0
        np.rint(warped,out=warped)
        result[top:bottom]=warped.astype(np.uint8)

    if workers>1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=workers,thread_name_prefix='puppet-warp-tile') as pool:
            for _ in pool.map(render_rows,rows):pass
    else:
        for top in rows:render_rows(top)
    if hasattr(warp_map,'pin_rotations') and hasattr(warp_map,'pin_sources'):
        # A silhouette mesh can omit fine alpha fringes. Keep disconnected
        # stationary artwork verbatim, including isolated single pixels.
        moving=(np.linalg.norm(warp_map.pin_targets-warp_map.pin_sources,axis=1)>1e-8) | (np.abs(warp_map.pin_rotations)>1e-8)
        if moving.any():
            original=np.asarray(rgba_image)
            mask=cv2.dilate((original[:,:,3]>0).astype(np.uint8),np.ones((7,7),np.uint8))
            count,labels=cv2.connectedComponents(mask)
            xy=np.rint(warp_map.pin_sources[moving]).astype(int)
            groups=labels[xy[:,1].clip(0,h-1),xy[:,0].clip(0,w-1)]
            if 0 not in groups and len(set(groups))<count-1:
                fixed=np.ones(count,dtype=bool)
                fixed[groups]=False;fixed[0]=False
                keep=fixed[labels]
                # Preserve overlap where moving triangles land on fixed art.
                centers=np.rint(warp_map.source_vertices[warp_map.triangles_array].mean(axis=1)).astype(int)
                displaced=~fixed[labels[centers[:,1].clip(0,h-1),centers[:,0].clip(0,w-1)]]
                ids=warp_map._target_triangle_map
                keep &= (ids<0) | ~displaced[ids]
                result[keep]=original[keep]
    return Image.fromarray(result)

def pin_warp_preview(image,pins,destinations,max_side=384,strength=1,include_map=False,rotations=(),
                     source_proxy=None,upscale=True,max_cells=20,previous_map=None):
    """Warp a cached small proxy; full-resolution rendering is reserved for Apply."""
    width,height=image.size;max_side=max(1,int(max_side))
    ratio=min(1.0,max_side/max(width,height))
    proxy_size=(max(1,round(width*ratio)),max(1,round(height*ratio)))
    if source_proxy is not None and source_proxy.size==proxy_size:
        source=source_proxy if source_proxy.mode=='RGBA' else source_proxy.convert('RGBA')
    else:
        source=image.convert('RGBA')
        if proxy_size!=image.size:source=source.resize(proxy_size,Image.Resampling.LANCZOS)
    sx,sy=proxy_size[0]/width,proxy_size[1]/height
    proxy_pins=[(x*sx,y*sy) for x,y in pins]
    proxy_destinations=[(x*sx,y*sy) for x,y in destinations]
    proxy_rotations=[]
    for operation in rotations:
        if isinstance(operation,dict):
            pivot,angle=operation['pivot'],operation['angle']
            proxy_rotations.append(dict(pivot=(pivot[0]*sx,pivot[1]*sy),angle=angle,
                                        radius=(operation.get('radius')*math.sqrt(sx*sy)
                                                if operation.get('radius') is not None else None),
                                        pin_index=operation.get('pin_index')))
        else:
            pivot,angle=operation
            proxy_rotations.append(((pivot[0]*sx,pivot[1]*sy),angle))
    alpha=np.asarray(source.getchannel('A'),dtype=np.uint8)
    warp_map=make_warp_map(proxy_size,proxy_pins,proxy_destinations,strength,proxy_rotations,
                           alpha_mask=alpha,max_cells=max_cells,previous_map=previous_map)
    if isinstance(warp_map,IdentityWarpMap):
        result=source.copy() if not upscale or source.size==image.size else source.resize(image.size,Image.Resampling.BICUBIC)
        if include_map:return result,source,warp_map,proxy_size
        return result,source
    warped=_render_pin_warp(source,warp_map)
    result=(warped.resize(image.size,Image.Resampling.BICUBIC)
            if upscale and warped.size!=image.size else warped.copy())
    if include_map:return result,warped,warp_map,proxy_size
    return result,warped

def clone_dab(target,source,point,source_point,radius,opacity,hardness,selection=None,mode='Normale',tip='Rotonda',flow=100,
              rotation=0,flip_horizontal=False,flip_vertical=False,in_place=False,
              scale_x=1.0,scale_y=1.0,invert=False):
    x,y=point;r=max(0.5,float(radius));box=(max(0,math.floor(x-r-1)),max(0,math.floor(y-r-1)),min(target.width,math.ceil(x+r+2)),min(target.height,math.ceil(y+r+2)))
    if box[2]<=box[0] or box[3]<=box[1]:return target
    yy,xx=np.mgrid[box[1]:box[3],box[0]:box[2]]
    if tip=='Quadrata':distance=np.maximum(np.abs(xx-x),np.abs(yy-y))/r
    elif tip=='Diamante':distance=(np.abs(xx-x)+np.abs(yy-y))/r
    elif tip=='Calligrafica':
        diagonal=math.sqrt(.5)
        major=(xx-x+yy-y)*diagonal
        minor=(-xx+x+yy-y)*diagonal
        coverage=calligraphic_tip_coverage(major,minor,r,hardness)
    else:distance=np.hypot(xx-x,yy-y)/r
    if tip!='Calligrafica':coverage=brush_coverage(distance,r,hardness)
    weight=coverage*opacity/100*max(0,min(100,float(flow)))/100
    if selection is not None:weight*=np.asarray(selection.crop(box))/255
    sx,sy=source_point
    angle=math.radians(float(rotation)%360)
    cosine,sine=math.cos(angle),math.sin(angle)
    flip_x=-1 if flip_horizontal else 1
    flip_y=-1 if flip_vertical else 1
    # Inverse map from the painted dab to the source image. Positive angles
    # rotate the sampled content clockwise on the canvas.
    a=cosine*flip_x;b=sine*flip_x;d=-sine*flip_y;e=cosine*flip_y
    scale_x=max(.05,min(20.0,float(scale_x)));scale_y=max(.05,min(20.0,float(scale_y)))
    a*=scale_x;b*=scale_x;d*=scale_y;e*=scale_y
    if abs(float(rotation)%360)<1e-9 and not flip_horizontal and not flip_vertical and scale_x==1 and scale_y==1:
        samplebox=(round(sx+box[0]-x),round(sy+box[1]-y),round(sx+box[2]-x),round(sy+box[3]-y))
        sample=source.crop(samplebox)
    else:
        c=sx+a*(box[0]-x)+b*(box[1]-y)
        f=sy+d*(box[0]-x)+e*(box[1]-y)
        # Pillow's affine sampler treats reflected axes asymmetrically around
        # integer pixel coordinates. Correct the half-pixel origin so the
        # clone anchor stays exactly under the target for flips and rotations.
        c+=(1-a-b)*.5;f+=(1-d-e)*.5
        sample=source.transform((box[2]-box[0],box[3]-box[1]),Image.Transform.AFFINE,
                                (a,b,c,d,e,f),resample=Image.Resampling.BICUBIC,
                                fillcolor=(0,0,0,0))
    old=target.crop(box)
    blend_modes={'Scurisci':ImageChops.darker,'Schiarisci':ImageChops.lighter,
                 'Moltiplica':ImageChops.multiply,'Scolora':ImageChops.screen,
                 'Sovrapponi':ImageChops.overlay,'Differenza':ImageChops.difference}
    blend=blend_modes.get(mode)
    if blend is not None:
        blended=blend(sample.convert('RGB'),old.convert('RGB'))
        sample=Image.merge('RGBA',(*blended.split(),sample.getchannel('A')))
    if invert:
        rgb=Image.merge('RGB',sample.split()[:3])
        sample=Image.merge('RGBA',(*ImageOps.invert(rgb).split(),sample.getchannel('A')))
    sample_alpha=np.asarray(sample.getchannel('A'),dtype=np.float32)/255
    sample.putalpha(Image.fromarray(np.rint(np.clip(weight*sample_alpha,0,1)*255).astype('uint8')))
    sample=Image.alpha_composite(old,sample)
    result=target if in_place else target.copy()
    result.paste(sample,box[:2]);return result

def clone_overlay_patch(source,source_point,radius,hardness,tip='Rotonda',opacity=50,
                        rotation=0,flip_horizontal=False,flip_vertical=False,
                        scale_x=1.0,scale_y=1.0,invert=False):
    """Render a transparent preview of the clone source at the brush tip."""
    radius=max(.5,float(radius));diameter=max(2,int(math.ceil(radius*2))+1)
    target=Image.new('RGBA',(diameter,diameter),(0,0,0,0))
    center=(diameter-1)/2
    preview=clone_dab(target,source,(center,center),source_point,radius,100,hardness,
        mode='Normale',tip=tip,flow=100,rotation=rotation,
        flip_horizontal=flip_horizontal,flip_vertical=flip_vertical,
        scale_x=scale_x,scale_y=scale_y,invert=invert)
    opacity=max(0,min(100,int(opacity)))
    if opacity<100:
        preview.putalpha(preview.getchannel('A').point(lambda value:value*opacity//100))
    return preview

class AdvancedEditingUI:
    def build_advanced_controls(self,panel):
        self.clone_source=None;self.clone_stroke=None;self.clone_sample_cache=None
        self.clone_overlay_photo=None;self.color_picker=None;self.color_picker_target=None;self.puppet=None
        self.liquify=None;self.liquify_events=queue.Queue();self.liquify_poll_id=None
        self.puppet_events=queue.Queue();self.puppet_worker_active=False;self.puppet_pending_request=None;self.puppet_poll_id=None
        self.puppet_active_request=None
        self.puppet_warm_started=False;self.puppet_warm_ready=threading.Event();self.puppet_warm_error=None
        self.puppet_apply_lock=None
        self.clone_aligned=tk.BooleanVar(value=True);self.clone_sample=tk.StringVar(value='Livello attivo');self.clone_mode=tk.StringVar(value='Normale')
        self.clone_offset_x=tk.IntVar(value=0);self.clone_offset_y=tk.IntVar(value=0)
        self.clone_scale_x=tk.DoubleVar(value=100.0);self.clone_scale_y=tk.DoubleVar(value=100.0)
        self.clone_invert=tk.BooleanVar(value=False);self.clone_clip_selection=tk.BooleanVar(value=True)
        self.clone_show_overlay=tk.BooleanVar(value=False);self.clone_overlay_opacity=tk.IntVar(value=50)
        self.clone_overlay_auto_hide=tk.BooleanVar(value=True)
        self.advanced_tool_sections={}
        group=ttk.LabelFrame(panel,text='Timbro clone',padding=6);self.advanced_tool_sections['Timbro clone']=group
        ttk.Label(group,text='Alt+clic sulla tela imposta la sorgente.').pack(anchor='w')
        ttk.Label(group,text='Campiona da').pack(anchor='w',pady=(4,0))
        sample_choice=ttk.Combobox(group,textvariable=self.clone_sample,
            values=('Livello attivo','Attivo e inferiori','Tutti i livelli visibili'),state='readonly')
        sample_choice.pack(fill='x',pady=3)
        sample_choice.bind('<<ComboboxSelected>>',lambda _event:self.draw_brush_cursor())
        ttk.Checkbutton(group,text='Allineato tra i tratti',variable=self.clone_aligned).pack(anchor='w')
        ttk.Checkbutton(group,text='Ritaglia alla selezione',variable=self.clone_clip_selection).pack(anchor='w')
        offsets=ttk.LabelFrame(group,text='Spostamento sorgente (px)',padding=5);offsets.pack(fill='x',pady=4)
        for axis,variable in (('X',self.clone_offset_x),('Y',self.clone_offset_y)):
            row=ttk.Frame(offsets);row.pack(fill='x',pady=1)
            ttk.Label(row,text=axis).pack(side='left')
            ttk.Spinbox(row,from_=-10000,to=10000,textvariable=variable,width=9).pack(side='right')
        scales=ttk.LabelFrame(group,text='Scala campione (%)',padding=5);scales.pack(fill='x',pady=4)
        for axis,variable in (('X',self.clone_scale_x),('Y',self.clone_scale_y)):
            row=ttk.Frame(scales);row.pack(fill='x',pady=1)
            ttk.Label(row,text=axis).pack(side='left')
            ttk.Spinbox(row,from_=5,to=2000,increment=5,textvariable=variable,width=9).pack(side='right')
        ttk.Label(group,text='Modalità fusione').pack(anchor='w')
        ttk.Combobox(group,textvariable=self.clone_mode,
            values=('Normale','Scurisci','Schiarisci','Moltiplica','Scolora','Sovrapponi','Differenza'),
            state='readonly').pack(fill='x',pady=3)
        ttk.Checkbutton(group,text='Inverti colori campionati',variable=self.clone_invert).pack(anchor='w')
        overlay=ttk.LabelFrame(group,text='Sovrapposizione sorgente',padding=5);overlay.pack(fill='x',pady=4)
        ttk.Checkbutton(overlay,text='Mostra anteprima della sorgente',variable=self.clone_show_overlay,
                        command=self.draw_brush_cursor).pack(anchor='w')
        ttk.Label(overlay,text='Opacità sovrapposizione (%)').pack(anchor='w')
        tk.Scale(overlay,variable=self.clone_overlay_opacity,from_=0,to=100,orient='horizontal',
                 highlightthickness=0,command=lambda _value:self.draw_brush_cursor()).pack(fill='x')
        ttk.Checkbutton(overlay,text='Nascondi durante la pennellata',variable=self.clone_overlay_auto_hide,
                        command=self.draw_brush_cursor).pack(anchor='w')
        brush=ttk.LabelFrame(group,text='Pennellata clone',padding=5);brush.pack(fill='x',pady=4)
        from brush_collections import diameter_control
        ttk.Label(brush,text='Dimensione (px)').pack(anchor='w')
        diameter_control(brush,self.brush)
        for label,variable,lo,hi in (('Opacità (%)',self.brush_opacity,0,100),
                                     ('Durezza (%)',self.brush_hardness,0,100),('Flusso (%)',self.brush_flow,1,100),
                                     ('Spaziatura (%)',self.brush_spacing,0,200)):
            ttk.Label(brush,text=label).pack(anchor='w')
            tk.Scale(brush,variable=variable,from_=lo,to=hi,orient='horizontal',highlightthickness=0).pack(fill='x')
        ttk.Label(brush,text='Forma punta').pack(anchor='w')
        ttk.Combobox(brush,textvariable=self.brush_tip,values=('Rotonda','Quadrata','Diamante','Calligrafica'),state='readonly').pack(fill='x')
        transform=ttk.LabelFrame(group,text='Rotazione e riflessione',padding=5);transform.pack(fill='x',pady=4)
        flip_row=ttk.Frame(transform);flip_row.pack(fill='x')
        ttk.Checkbutton(flip_row,text='Flip ↔',variable=self.clone_flip_horizontal).pack(side='left',expand=True,anchor='w')
        ttk.Checkbutton(flip_row,text='Flip ↕',variable=self.clone_flip_vertical).pack(side='left',expand=True,anchor='w')
        rotation_row=ttk.Frame(transform);rotation_row.pack(fill='x',pady=(3,0))
        ttk.Label(rotation_row,text='Rotazione °').pack(side='left')
        self.clone_rotation_spin=ttk.Spinbox(rotation_row,from_=-360,to=360,increment=1,
                                             textvariable=self.clone_rotation,width=8,wrap=True)
        self.clone_rotation_spin.pack(side='right')
        ttk.Button(transform,text='Azzera trasformazione',command=self.reset_clone_transform).pack(fill='x',pady=(4,0))
        ttk.Label(group,text='Ctrl+Z annulla un tratto.').pack(anchor='w',pady=3)
        liquify=ttk.LabelFrame(panel,text='Liquify',padding=6);self.advanced_tool_sections['Liquify']=liquify
        ttk.Label(liquify,text='Deforma e ricostruisci i pixel nella finestra di anteprima.',wraplength=280).pack(anchor='w')
        self.button(liquify,'Apri Liquify',self.begin_liquify).pack(fill='x',pady=4)
        puppet_group=ttk.LabelFrame(panel,text='Marionetta',padding=6);self.advanced_tool_sections['Marionetta']=puppet_group
        self.puppet_activate_button=self.button(puppet_group,'Attiva perni Marionetta',self.begin_puppet)
        self.puppet_activate_button.pack(fill='x',pady=(0,4))
        self.puppet_controls=ttk.LabelFrame(puppet_group,text='Controlli della deformazione',padding=6)
        self.puppet_apply_button=ttk.Button(self.puppet_controls,text='Applica',command=lambda:self.apply_puppet(self.puppet) if self.puppet else None)
        self.puppet_apply_button.pack(fill='x',pady=2)
        self.puppet_status_var=tk.StringVar(value='')
        ttk.Label(self.puppet_controls,textvariable=self.puppet_status_var,wraplength=260).pack(anchor='w',pady=(0,3))
        self.puppet_mesh_var=tk.BooleanVar(value=True)
        ttk.Checkbutton(self.puppet_controls,text='Mostra mesh (H)',variable=self.puppet_mesh_var,
                        command=lambda:self.toggle_puppet_mesh(self.puppet) if self.puppet else None).pack(anchor='w')
        self.puppet_density_var=tk.StringVar(value='Normale')
        density_row=ttk.Frame(self.puppet_controls);density_row.pack(fill='x',pady=2)
        ttk.Label(density_row,text='Dimensione poligoni').pack(side='left')
        density_box=ttk.Combobox(density_row,textvariable=self.puppet_density_var,
                                 values=('Grandi','Normali','Piccoli'),state='readonly',width=10)
        density_box.pack(side='right')
        density_box.bind('<<ComboboxSelected>>',self.puppet_density_changed)
        ttk.Label(self.puppet_controls,text=localization.tr('La densità regola sia la mesh mostrata sia il dettaglio della deformazione.'),
                  wraplength=260).pack(anchor='w')
        self.puppet_cancel_button=ttk.Button(self.puppet_controls,text='Annulla modifica',
                                             command=lambda:self.close_puppet(self.puppet) if self.puppet else None)
        self.puppet_cancel_button.pack(fill='x',pady=2)
        for section in self.advanced_tool_sections.values():section.pack_forget()

    def show_advanced_tool_options(self,tool):
        for section in getattr(self,'advanced_tool_sections',{}).values():section.pack_forget()
        section=getattr(self,'advanced_tool_sections',{}).get(tool)
        if section is not None:section.pack(fill='x',pady=4)
        if tool=='Marionetta':self.sync_puppet_controls()

    def sync_puppet_controls(self,state=None):
        """Keep the active controls visible whenever the tool panel is reopened."""
        state=self.puppet if state is None else state
        active=state is not None and not state.get('closed')
        if not active:
            self.puppet_controls.pack_forget()
            self.puppet_activate_button.configure(text='Attiva perni Marionetta',state='normal')
            self.puppet_status_var.set('')
            return
        if not self.puppet_controls.winfo_manager():
            self.puppet_controls.pack(fill='x',pady=5)
        applying=bool(state.get('applying'))
        self.puppet_activate_button.configure(text='Marionetta attiva',state='disabled')
        self.puppet_apply_button.configure(text='Calcolo…' if applying else 'Applica',
                                           state='disabled' if applying else 'normal')
        self.puppet_status_var.set(
            state.get('apply_status') or
            ('Calcolo della deformazione finale in corso. Puoi annullare senza modificare il livello.'
             if applying else 'Aggiungi o trascina i perni; premi Invio per applicare.')
        )

    def reset_clone_transform(self):
        self.clone_rotation.set(0.0)
        self.clone_flip_horizontal.set(False)
        self.clone_flip_vertical.set(False)

    def clone_sample_image(self):
        """Return a cached canvas-aligned sample image for the selected clone source mode."""
        doc=self.doc;mode=self.clone_sample.get()
        if doc is None:return None
        layer_signature=tuple((getattr(layer,'identity',id(layer)),id(layer.pixels),layer.pixels.size,
            layer.x,layer.y,getattr(layer,'visible',True),getattr(layer,'opacity',100),
            getattr(layer,'blend_mode','Normale'),getattr(layer,'clipped_to_below',False))
            for layer in doc.layers)
        key=(id(doc),getattr(doc,'composition_revision',None),getattr(doc,'active',0),mode,layer_signature)
        cached=self.clone_sample_cache
        if cached is not None and cached[0]==key:return cached[1]
        if mode=='Tutti i livelli visibili':
            image=doc.composite()
        elif mode=='Attivo e inferiori':
            image=Image.new('RGBA',doc.size)
            for sample in doc.layers[:doc.active+1]:
                if sample.visible:image.alpha_composite(doc.display_pixels(sample),(sample.x,sample.y))
        else:
            image=doc.render_layer()
        self.clone_sample_cache=(key,image)
        return image

    def begin_liquify(self):
        if self.doc is None or self.busy or getattr(self,'liquify',None) is not None:
            return False
        if self.puppet_apply_guard('avviare Liquify'):
            return False
        layer=self.doc.layer
        if layer.lock_pixels or layer.lock_alpha:
            self.status.set('Il livello attivo è bloccato e non può essere deformato con Liquify.')
            return False
        source=layer.pixels.convert('RGBA')
        max_dimension=max(source.size)
        initial_radius=max(2,min(80,round(max_dimension/24)))
        win=tk.Toplevel(self.root)
        win.title(f'Liquify · {layer.name}')
        win.geometry('1040x790');win.minsize(720,520)
        win.transient(self.root);win.grab_set()
        state={'window':win,'doc':self.doc,'layer_identity':layer.identity,'source':source,
               'selection':None,'selection_proxy':None,'strokes':[],'redo_strokes':[],
               'preview_model':LiquifyField(source.size,max_grid_nodes=350_000),
               'proxy':None,'photo':None,'transform':None,'radius':tk.IntVar(value=initial_radius),
               'strength':tk.IntVar(value=65),'rate_var':tk.IntVar(value=80),'stroke_rate':80,
               'points':None,'base_field':None,'preview_after':None,
               'drawing':False,'applying':False,'closed':False,'canvas':None,'status':None,
               'preview_size':(0,0),'last_cursor':None,'mode_var':tk.StringVar(value='Spingi'),
               'stroke_mode':None,'base_identity':True}
        if self.doc.selection is not None:
            box=(layer.x,layer.y,layer.x+source.width,layer.y+source.height)
            state['selection']=self.doc.selection.crop(box).copy()
        self.liquify=state
        self.status.set('Liquify: scegli uno strumento; il documento cambia solo con Applica.')

        header=ttk.Frame(win,padding=(10,8,10,4));header.pack(fill='x')
        ttk.Label(header,text='Liquify',font=('Segoe UI',11,'bold')).pack(side='left')
        ttk.Label(header,text='Strumento').pack(side='left',padx=(16,4))
        mode_box=ttk.Combobox(header,textvariable=state['mode_var'],state='readonly',width=21,
                              values=('Spingi','Ricostruisci','Leviga','Ruota oraria',
                                      'Ruota antioraria','Sgonfia (Pucker)','Gonfia (Bloat)'))
        mode_box.pack(side='left')
        state['mode_box']=mode_box
        mode_box.bind('<<ComboboxSelected>>',self.liquify_mode_changed)
        ttk.Label(header,text='Trascina sull’immagine; ogni tratto resta annullabile.',padding=(12,0)).pack(side='left')
        canvas=tk.Canvas(win,bg='#34383d',highlightthickness=0,cursor='crosshair')
        canvas.pack(fill='both',expand=True,padx=8,pady=4);state['canvas']=canvas
        controls=ttk.Frame(win,padding=8);controls.pack(fill='x')
        brush_row=ttk.Frame(controls);brush_row.pack(fill='x')
        ttk.Label(brush_row,text='Raggio').pack(side='left')
        radius_scale=tk.Scale(brush_row,from_=2,to=max(80,min(600,max_dimension//2)),
                              orient='horizontal',variable=state['radius'],showvalue=True,
                              length=230,highlightthickness=0)
        radius_scale.pack(side='left',padx=(4,16))
        ttk.Label(brush_row,text='Intensità').pack(side='left')
        strength_scale=tk.Scale(brush_row,from_=1,to=200,orient='horizontal',
                                variable=state['strength'],showvalue=True,length=190,
                                highlightthickness=0)
        strength_scale.pack(side='left',padx=4)
        ttk.Label(brush_row,text='Velocità').pack(side='left',padx=(12,0))
        rate_scale=tk.Scale(brush_row,from_=1,to=100,orient='horizontal',
                            variable=state['rate_var'],showvalue=True,length=150,
                            highlightthickness=0)
        rate_scale.pack(side='left',padx=4)
        state['stroke_controls']=(radius_scale,strength_scale,rate_scale)
        buttons=ttk.Frame(controls);buttons.pack(fill='x',pady=(5,0))
        state['undo_button']=ttk.Button(buttons,text='Annulla tratto',command=lambda:self.liquify_history('undo'))
        state['undo_button'].pack(side='left')
        ttk.Button(buttons,text='Ripeti tratto',command=lambda:self.liquify_history('redo')).pack(side='left',padx=5)
        ttk.Button(buttons,text='Ripristina tutto',command=self.reset_liquify).pack(side='left')
        state['status']=ttk.Label(buttons,text='Anteprima ridotta · il documento originale è intatto')
        state['status'].pack(side='left',padx=12)
        state['apply_button']=ttk.Button(buttons,text='Applica',command=self.apply_liquify)
        state['apply_button'].pack(side='right')
        ttk.Button(buttons,text='Annulla',command=self.close_liquify).pack(side='right',padx=6)
        canvas.bind('<Configure>',lambda event:self.draw_liquify_preview())
        canvas.bind('<ButtonPress-1>',self.liquify_press)
        canvas.bind('<B1-Motion>',self.liquify_drag)
        canvas.bind('<ButtonRelease-1>',self.liquify_release)
        win.bind('<Control-z>',lambda event:self.liquify_history('undo'))
        win.bind('<Control-y>',lambda event:self.liquify_history('redo'))
        win.protocol('WM_DELETE_WINDOW',self.close_liquify)
        state['proxy']=self._liquify_proxy(source)
        if state['selection'] is not None:
            state['selection_proxy']=state['selection'].resize(state['proxy'].size,Image.Resampling.BILINEAR)
        self.draw_liquify_preview()
        canvas.focus_set()
        return True

    def liquify_mode_changed(self,event=None):
        state=self.liquify
        if not self._liquify_current(state):return
        tool=state['mode_var'].get()
        layer=next(layer for layer in state['doc'].layers if layer.identity==state['layer_identity'])
        state['window'].title(f'Liquify · {tool} — {layer.name}')
        messages={
            'Spingi':'Spingi sposta i pixel seguendo la direzione del tratto.',
            'Ricostruisci':'Ricostruisci riduce gradualmente le deformazioni sotto il pennello.',
            'Leviga':'Leviga ammorbidisce le variazioni brusche della deformazione.',
            'Ruota oraria':'Ruota oraria torce i pixel intorno al centro del pennello.',
            'Ruota antioraria':'Ruota antioraria torce i pixel nel verso opposto.',
            'Sgonfia (Pucker)':'Sgonfia comprime i pixel verso il centro del pennello.',
            'Gonfia (Bloat)':'Gonfia espande i pixel dal centro del pennello.',
        }
        message=messages.get(tool,messages['Spingi'])
        state['status'].configure(text=message)
        self.status.set(f'Liquify: {message}')
        self.draw_liquify_preview()

    @staticmethod
    def _liquify_proxy(source,max_side=768):
        ratio=min(1.0,max_side/max(source.size))
        size=(max(1,round(source.width*ratio)),max(1,round(source.height*ratio)))
        return source.copy() if size==source.size else source.resize(size,Image.Resampling.BILINEAR)

    def _liquify_current(self,state=None):
        state=self.liquify if state is None else state
        return bool(state and not state.get('closed') and self.liquify is state and
                    state['doc'] is self.doc and any(layer.identity==state['layer_identity'] for layer in self.doc.layers))

    def draw_liquify_preview(self):
        state=self.liquify
        if not self._liquify_current(state) or state.get('applying'):return
        canvas=state['canvas'];width=max(1,canvas.winfo_width());height=max(1,canvas.winfo_height())
        model=state['preview_model']
        preview=model.render(state['proxy'],interpolation='preview',tile_rows=96)
        if state.get('selection_proxy') is not None:
            preview=blend_liquify_selection(state['proxy'],preview,state['selection_proxy'])
        ratio=min((width-24)/preview.width,(height-24)/preview.height)
        ratio=max(0.01,ratio)
        display_size=(max(1,round(preview.width*ratio)),max(1,round(preview.height*ratio)))
        shown=preview.resize(display_size,Image.Resampling.BILINEAR) if display_size!=preview.size else preview
        photo=ImageTk.PhotoImage(shown,master=canvas)
        state['photo']=photo;state['preview_size']=preview.size
        x=(width-display_size[0])/2;y=(height-display_size[1])/2
        state['transform']=(x,y,ratio,display_size)
        canvas.delete('liquify_preview')
        canvas.create_image(x,y,anchor='nw',image=photo,tags='liquify_preview')
        canvas.tag_lower('liquify_preview')
        if state.get('last_cursor') is not None:self.draw_liquify_cursor(state['last_cursor'])

    def _liquify_point(self,event):
        state=self.liquify
        if not self._liquify_current(state) or state.get('transform') is None:return None
        left,top,ratio,size=state['transform']
        px=(event.x-left)/ratio;py=(event.y-top)/ratio
        preview_w,preview_h=state['preview_size']
        if not (0<=px<preview_w and 0<=py<preview_h):return None
        return (px*state['source'].width/preview_w,py*state['source'].height/preview_h)

    def draw_liquify_cursor(self,point):
        state=self.liquify
        if not self._liquify_current(state) or state.get('transform') is None:return
        left,top,ratio,_=state['transform'];preview_w,preview_h=state['preview_size']
        sx=preview_w/state['source'].width;sy=preview_h/state['source'].height
        x=left+point[0]*sx*ratio;y=top+point[1]*sy*ratio
        radius=state['radius'].get()*math.sqrt(sx*sy)*ratio
        canvas=state['canvas'];canvas.delete('liquify_cursor')
        mode_colors={'Ricostruisci':'#ffd45a','Leviga':'#79d9ff','Ruota oraria':'#da92ff',
                     'Ruota antioraria':'#da92ff','Sgonfia (Pucker)':'#ff9f66',
                     'Gonfia (Bloat)':'#ff9f66'}
        color=mode_colors.get(state['mode_var'].get(),'white')
        canvas.create_oval(x-radius,y-radius,x+radius,y+radius,outline=color,width=1,tags='liquify_cursor')
        canvas.create_oval(x-radius+1,y-radius+1,x+radius-1,y+radius-1,outline='black',width=1,tags='liquify_cursor')

    def liquify_press(self,event):
        point=self._liquify_point(event)
        if point is None:return
        state=self.liquify;state['drawing']=True;state['points']=[point]
        mode_map={'Spingi':'push','Ricostruisci':'reconstruct','Leviga':'smooth',
                  'Ruota oraria':'twirl_cw','Ruota antioraria':'twirl_ccw',
                  'Sgonfia (Pucker)':'pucker','Gonfia (Bloat)':'bloat'}
        state['stroke_mode']=mode_map.get(state['mode_var'].get(),'push')
        state['stroke_rate']=state['rate_var'].get()
        state['mode_box'].configure(state='disabled')
        for control in state['stroke_controls']:control.configure(state='disabled')
        state['base_field']=state['preview_model'].field.copy()
        state['base_identity']=state['preview_model'].is_identity
        state['last_cursor']=point
        self.draw_liquify_cursor(point)

    def liquify_drag(self,event):
        state=self.liquify
        if not self._liquify_current(state):return
        point=self._liquify_point(event)
        if point is None:return
        previous=state['points'][-1]
        if math.dist(point,previous)<max(0.5,state['radius'].get()*0.04):
            state['last_cursor']=point;self.draw_liquify_cursor(point);return
        state['points'].append(point);state['last_cursor']=point
        if state['preview_after'] is None:
            state['preview_after']=self.root.after(45,self.update_liquify_stroke_preview)
        self.draw_liquify_cursor(point)

    def update_liquify_stroke_preview(self):
        state=self.liquify
        if not self._liquify_current(state):return
        state['preview_after']=None
        preview_model=state['preview_model']
        preview_model.field[:]=state['base_field']
        preview_model._identity=state.get('base_identity',True)
        stroke=(tuple(state['points']),float(state['radius'].get()),state['strength'].get()/100,
                state.get('stroke_mode') or 'push',state.get('stroke_rate',80))
        preview_model._apply_stroke(stroke)
        self.draw_liquify_preview()

    def liquify_release(self,event=None):
        state=self.liquify
        if not self._liquify_current(state) or not state.get('drawing'):return
        if event is not None:
            point=self._liquify_point(event)
            if point is not None and math.dist(point,state['points'][-1])>0.5:state['points'].append(point)
        if state['preview_after'] is not None:
            self.root.after_cancel(state['preview_after']);state['preview_after']=None
        mode=state.get('stroke_mode') or 'push'
        if len(state['points'])>1 or mode!='push':
            stroke=(tuple(state['points']),float(state['radius'].get()),
                    state['strength'].get()/100,mode,state.get('stroke_rate',80))
            state['strokes'].append(stroke)
            state['redo_strokes'].clear()
            preview_model=state['preview_model']
            preview_model.field[:]=state['base_field']
            preview_model._identity=state.get('base_identity',True)
            preview_model.add_stroke(*stroke[:3],mode=mode,rate=stroke[4])
        state['drawing']=False;state['points']=None;state['base_field']=None;state['stroke_mode']=None
        state['mode_box'].configure(state='readonly')
        for control in state['stroke_controls']:control.configure(state='normal')
        self.draw_liquify_preview()

    def liquify_history(self,action):
        state=self.liquify
        if not self._liquify_current(state) or state.get('applying'):return 'break'
        if state.get('drawing'):self.liquify_release()
        if action=='undo' and state['strokes']:
            state['redo_strokes'].append(state['strokes'].pop())
            changed=state['preview_model'].undo()
        elif action=='redo' and state['redo_strokes']:
            state['strokes'].append(state['redo_strokes'].pop())
            changed=state['preview_model'].redo()
        else:
            changed=False
        if changed:
            self.draw_liquify_preview()
        return 'break'

    def reset_liquify(self):
        state=self.liquify
        if not self._liquify_current(state) or state.get('applying'):return
        if state.get('drawing'):self.liquify_release()
        state['strokes'].clear();state['redo_strokes'].clear()
        state['preview_model'].reset()
        self.draw_liquify_preview()

    def apply_liquify(self):
        state=self.liquify
        if not self._liquify_current(state) or state.get('applying'):return
        layer=next(layer for layer in state['doc'].layers if layer.identity==state['layer_identity'])
        if layer.lock_pixels or layer.lock_alpha:
            state['status'].configure(text='Il livello è bloccato; Liquify non verrà applicato.')
            self.status.set('Il livello è bloccato; Liquify non è stato applicato.')
            return
        if state.get('drawing'):self.liquify_release()
        if state['preview_model'].is_identity:
            self.close_liquify();return
        source=state['source'];selection=state['selection']
        strokes=tuple(state['strokes'])
        state['applying']=True;state['apply_button'].configure(state='disabled')
        state['status'].configure(text='Rendering finale a piena risoluzione…')
        threading.Thread(target=self._liquify_apply_worker,
                         args=(state,strokes,source,selection),
                         name='liquify-render',daemon=True).start()
        self._ensure_liquify_poll()

    def _liquify_apply_worker(self,state,strokes,source,selection):
        try:
            model=LiquifyField.from_strokes(source.size,strokes)
            result=model.render(source,interpolation='final',tile_rows=64)
            result=blend_liquify_selection(source,result,selection)
            self.liquify_events.put((state,result,None))
        except Exception as error:
            self.liquify_events.put((state,None,error))

    def _ensure_liquify_poll(self):
        if self.liquify_poll_id is None:
            self.liquify_poll_id=self.root.after(35,self._poll_liquify_worker)

    def _poll_liquify_worker(self):
        self.liquify_poll_id=None
        try:state,result,error=self.liquify_events.get_nowait()
        except queue.Empty:
            if self.liquify is not None and self.liquify.get('applying'):self._ensure_liquify_poll()
            return
        if not self._liquify_current(state):return
        state['applying']=False
        if error is not None:
            state['apply_button'].configure(state='normal')
            state['status'].configure(text=f'Errore rendering: {error}')
            return
        layer=next(layer for layer in state['doc'].layers if layer.identity==state['layer_identity'])
        if layer.lock_pixels or layer.lock_alpha:
            state['applying']=False;state['apply_button'].configure(state='normal')
            state['status'].configure(text='Il livello è bloccato; Liquify non è stato applicato.')
            self.status.set('Il livello è bloccato; Liquify non è stato applicato.')
            return
        state['doc'].checkpoint();layer.pixels=result;state['doc'].changed()
        state['window'].grab_release();state['window'].destroy();state['closed']=True;self.liquify=None
        self.status.set('Liquify applicato al livello attivo.')
        self.render();self.refresh_layers()

    def close_liquify(self):
        state=self.liquify
        if state is None:return
        if state.get('applying'):
            state['status'].configure(text='Attendi il rendering finale prima di chiudere.')
            return
        state['closed']=True
        if state.get('preview_after') is not None:
            try:self.root.after_cancel(state['preview_after'])
            except tk.TclError:pass
        try:state['window'].grab_release();state['window'].destroy()
        except tk.TclError:pass
        self.liquify=None
        self.status.set('Liquify annullato: il livello non è stato modificato.')

    def open_color_picker(self,target=None):
        target=target or self.active_color_target.get()
        self.active_color_target.set(target);self.draw_color_swatches()
        if self.color_picker is not None and self.color_picker.winfo_exists():
            if self.color_picker_target==target:self.color_picker.lift();return
            self.color_picker.destroy();self.color_picker=None
        win=tk.Toplevel(self.root);self.color_picker=win;win.title('Scegli colore');win.transient(self.root);win.resizable(False,False)
        variable=self.foreground if target=='foreground' else self.background
        previous=variable.get();baseline={'color':previous,'target':target};self.color_picker_baseline=baseline
        self.color_picker_target=target
        value=tk.StringVar(value=previous)
        target_name='primo piano' if target=='foreground' else 'sfondo'
        from PIL import ImageColor
        rgb=ImageColor.getrgb(previous)[:3]
        hue,saturation,brightness=colorsys.rgb_to_hsv(*(channel/255 for channel in rgb))
        picker={'h':hue,'s':saturation,'v':brightness,'updating':False}
        variables=[tk.IntVar(value=v) for v in rgb]
        ttk.Label(win,text=f'Colore di {target_name} · seleziona tonalità e saturazione',padding=(10,8),font=('Segoe UI',9,'bold')).pack(anchor='w')
        swatch_row=ttk.Frame(win,padding=(10,0,10,7));swatch_row.pack(fill='x')
        def switch_picker_target(next_target):
            if next_target==target:return
            self.color_picker=None;self.color_picker_target=None;self.color_picker_baseline=None
            win.destroy();self.open_color_picker(next_target)
        def picker_swap_colors():
            self.swap_colors()
            self.color_picker=None;self.color_picker_target=None;self.color_picker_baseline=None
            win.destroy();self.open_color_picker(target)
        self.color_picker_swatch_buttons={}
        for key,label in (('foreground','Primo piano'),('background','Sfondo')):
            color_var=self.foreground if key=='foreground' else self.background
            button=tk.Button(swatch_row,text=label,bg=color_var.get(),fg='white' if key=='foreground' else 'black',
                activebackground=color_var.get(),relief='sunken' if key==target else 'raised',bd=2,
                highlightthickness=2 if key==target else 0,highlightbackground='#20d9f2',
                command=lambda value=key:switch_picker_target(value))
            button.pack(side='left',fill='x',expand=True,padx=(0,5))
            self.color_picker_swatch_buttons[key]=button
        ttk.Button(swatch_row,text='⇄ Inverti',command=picker_swap_colors).pack(side='right')
        color_area=ttk.Frame(win,padding=(10,0,10,6));color_area.pack(fill='x')
        plane_width,plane_height=240,205;hue_width=24
        plane_canvas=tk.Canvas(color_area,width=plane_width,height=plane_height,highlightthickness=1,highlightbackground='#777777',bd=0)
        plane_canvas.pack(side='left')
        hue_canvas=tk.Canvas(color_area,width=hue_width,height=plane_height,highlightthickness=1,highlightbackground='#777777',bd=0)
        hue_canvas.pack(side='left',padx=(8,0))
        plane_photo=ImageTk.PhotoImage(hsv_color_plane(picker['h'],(plane_width,plane_height)),master=win)
        hue_photo=ImageTk.PhotoImage(hue_strip((hue_width,plane_height)),master=win)
        plane_canvas.create_image(0,0,image=plane_photo,anchor='nw',tags=('color_plane',))
        hue_canvas.create_image(0,0,image=hue_photo,anchor='nw',tags=('hue_strip',))
        win._color_plane_photo=plane_photo;win._hue_strip_photo=hue_photo

        def marker():
            plane_canvas.delete('selection_marker')
            px=round(picker['s']*(plane_width-1));py=round((1-picker['v'])*(plane_height-1))
            plane_canvas.create_oval(px-5,py-5,px+5,py+5,outline='black',width=3,tags=('selection_marker',))
            plane_canvas.create_oval(px-4,py-4,px+4,py+4,outline='white',width=1,tags=('selection_marker',))
            hue_y=round(picker['h']*(plane_height-1))
            hue_canvas.delete('selection_marker')
            hue_canvas.create_line(0,hue_y,hue_width,hue_y,fill='black',width=3,tags=('selection_marker',))
            hue_canvas.create_line(0,hue_y,hue_width,hue_y,fill='white',width=1,tags=('selection_marker',))

        def draw_plane():
            image=ImageTk.PhotoImage(hsv_color_plane(picker['h'],(plane_width,plane_height)),master=win)
            win._color_plane_photo=image;plane_canvas.itemconfigure('color_plane',image=image)
            marker()

        def update_hsv_color(redraw=False):
            rgb=tuple(round(channel*255) for channel in colorsys.hsv_to_rgb(picker['h'],picker['s'],picker['v']))
            picker['updating']=True
            for var,channel in zip(variables,rgb):var.set(channel)
            picker['updating']=False
            color='#%02x%02x%02x'%rgb
            self.set_color(color,target);value.set(color);marker()
            if redraw:draw_plane()

        def update_from_rgb(*args):
            if picker['updating']:return
            try:
                rgb=tuple(max(0,min(255,int(var.get()))) for var in variables)
                h,s,v=colorsys.rgb_to_hsv(*(channel/255 for channel in rgb))
                hue_changed=s>0.001 and abs(h-picker['h'])>1e-6
                if s>0.001:picker['h']=h
                picker['s'],picker['v']=s,v
                color='#%02x%02x%02x'%rgb
                self.set_color(color,target);value.set(color)
                if hue_changed:draw_plane()
                else:marker()
            except (tk.TclError,ValueError):pass

        def pick_hue(event):
            picker['h']=max(0.0,min(1.0,event.y/(plane_height-1)))
            update_hsv_color(redraw=True)

        def pick_plane(event):
            picker['s']=max(0.0,min(1.0,event.x/(plane_width-1)))
            picker['v']=1.0-max(0.0,min(1.0,event.y/(plane_height-1)))
            update_hsv_color()

        plane_canvas.bind('<Button-1>',pick_plane);plane_canvas.bind('<B1-Motion>',pick_plane)
        hue_canvas.bind('<Button-1>',pick_hue);hue_canvas.bind('<B1-Motion>',pick_hue)
        controls=ttk.Frame(win,padding=(10,0));controls.pack(fill='x')
        for label,var in zip(('R','G','B'),variables):
            row=ttk.Frame(controls);row.pack(fill='x')
            ttk.Label(row,text=label,width=3).pack(side='left')
            tk.Scale(row,from_=0,to=255,orient='horizontal',variable=var,command=update_from_rgb,
                     length=310,showvalue=True,highlightthickness=0).pack(side='left',fill='x',expand=True)
        hex_row=ttk.Frame(win,padding=(10,7,10,2));hex_row.pack(fill='x')
        ttk.Label(hex_row,text='HEX').pack(side='left')
        entry=ttk.Entry(hex_row,textvariable=value,width=11);entry.pack(side='left',padx=7)
        def hex_apply(event=None):
            try:
                values=ImageColor.getrgb(value.get())[:3]
                picker['updating']=True
                for var,v in zip(variables,values):var.set(v)
                picker['updating']=False
                update_from_rgb()
                return True
            except ValueError:
                picker['updating']=False;self.status.set('Inserisci un colore #RRGGBB valido.');return False
        entry.bind('<Return>',hex_apply)
        self.color_variables=variables;self.color_update=update_from_rgb;self.color_picker_value=value
        ttk.Label(win,text=f'Puoi anche campionare il colore {target_name} direttamente sulla tela.',padding=(10,2,10,0),wraplength=370).pack(anchor='w')
        def choose_system_color():
            import color_picker as colorchooser
            chosen=colorchooser.askcolor(color=variable.get(),parent=win,title='Altri colori')[1]
            if not chosen:return
            values=ImageColor.getrgb(chosen)[:3]
            picker['updating']=True
            for var,v in zip(variables,values):var.set(v)
            picker['updating']=False
            update_from_rgb()
        def sample_image():
            self.color_picker=None
            self.color_picker_target=None
            self.color_picker_baseline=None
            win.destroy()
            self.tool.set('Contagocce');self.canvas.focus_set()
            self.active_color_target.set(target);self.draw_color_swatches()
            self.status.set('Contagocce attivo: clicca per campionare; Alt+clic sceglie l’altro colore.')
        button_row=ttk.Frame(win,padding=(10,5,10,0));button_row.pack(fill='x')
        ttk.Button(button_row,text='Altri colori…',command=choose_system_color).pack(side='left')
        ttk.Button(button_row,text='Contagocce sulla tela…',image=self.tool_icons['Contagocce'],compound='left',command=sample_image).pack(side='right')
        def close(cancel=False):
            if cancel:self.set_color(baseline['color'],target)
            self.color_picker_baseline=None
            self.color_picker=None;self.color_picker_target=None;win.destroy()
        row=ttk.Frame(win,padding=8);row.pack(fill='x')
        ttk.Button(row,text='Conferma',command=lambda:close() if hex_apply() else None).pack(side='left')
        ttk.Button(row,text='Annulla',command=lambda:close(True)).pack(side='right');win.protocol('WM_DELETE_WINDOW',lambda:close(True))
        marker()

    def sample_canvas_color(self,event,target=None):
        point=self.point(event)
        if point is None:return
        x,y=map(int,point)
        cached=getattr(self,'cached_document',None)
        cached_key=getattr(self,'cached_revision',None)
        only_selected=getattr(self,'only_selected',None)
        can_sample_cache=(cached is not None and cached_key==(id(self.doc),self.doc.composition_revision)
            and cached.size==self.doc.size and only_selected is not None and not only_selected.get()
            and not self.preview_ai.get() and getattr(self,'adjustment_preview',None) is None
            and getattr(self,'free_transform_state',None) is None
            and not getattr(self,'move_preview_active',False) and getattr(self,'puppet',None) is None)
        image=cached if can_sample_cache else self.doc.composite()
        rgba=image.getpixel((x,y))
        if not rgba[3]:self.status.set('Pixel trasparente: nessun colore campionato.');return
        target=target or self.active_color_target.get()
        color='#%02x%02x%02x'%rgba[:3];self.set_color(color,target)
        self.active_color_target.set(target);self.draw_color_swatches()
        if self.color_picker is not None:
            baseline=getattr(self,'color_picker_baseline',None)
            if baseline is not None and baseline.get('target')==target:baseline['color']=color
        self.status.set(('Colore di primo piano' if target=='foreground' else 'Colore di sfondo')+' campionato: '+color)

    def puppet_density_changed(self,event=None):
        state=self.puppet
        if state is None or state.get('closed') or state.get('applying'):return
        state['mesh_cells']={'Grandi':12,'Normali':20,'Piccoli':32}.get(self.puppet_density_var.get(),20)
        # Mesh density is also passed to the warp builder, so changing it updates
        # both the visible guide and the actual deformation detail.
        if state.get('show_mesh'):
            self.request_puppet_preview(state,delay=0,quality='settled')

    def advanced_press(self,event):
        if self.doc is None or self.busy:return False
        tool=self.tool.get()
        if self.color_picker is not None:
            self.sample_canvas_color(event,target=self.color_picker_target or self.active_color_target.get());return True
        if tool=='Contagocce':
            target=self.active_color_target.get()
            if event.state&ALT_MASK:target='background' if target=='foreground' else 'foreground'
            self.sample_canvas_color(event,target=target);return True
        if tool in ('Pennello','Riempi') and event.state&ALT_MASK:
            self.sample_canvas_color(event,target='foreground');return True
        if self.puppet is not None:self.puppet_press(event);return True
        if self.tool.get()!='Timbro clone':return False
        point=self.point(event)
        if point is None:return True
        if event.state&ALT_MASK:
            self.clone_source=dict(doc=self.doc,point=point,offset=None);self.draw_brush_cursor()
            self.status.set('Sorgente clone impostata. Trascina per clonare.');return True
        state=self.clone_source
        if state is None or state['doc'] is not self.doc:self.status.set('Prima scegli la sorgente con Alt+clic.');return True
        self.sync_independent_selection();layer=self.doc.layer
        image=self.clone_sample_image()
        base_offset=state['offset'] if self.clone_aligned.get() and state['offset'] is not None else (state['point'][0]-point[0],state['point'][1]-point[1])
        if self.clone_aligned.get():state['offset']=base_offset
        offset=(base_offset[0]+self.clone_offset_x.get(),base_offset[1]+self.clone_offset_y.get())
        self.doc.checkpoint();self.clone_stroke=dict(doc=self.doc,identity=layer.identity,image=image,offset=offset,last=point,
                                                      spacing_residual=0.0,spacing_degraded=False,dab_count=0,dab_work=0)
        self.clone_to(point);return True

    def clone_to(self,point):
        state=self.clone_stroke
        if state is None or state['doc'] is not self.doc or state['identity']!=self.doc.layer.identity:return
        layer=self.doc.layer;start=state['last'];distance=math.dist(start,point)
        if getattr(layer,'lock_pixels',False) or getattr(layer,'lock_alpha',False):
            self.status.set('Il livello attivo è bloccato e non può ricevere la clonazione.')
            return
        spacing=self.brush_spacing.get();radius=max(.5,float(self.brush.get())/2);positions=[]
        if spacing>0:
            if distance<=0:
                positions=[point];state['spacing_residual']=0.0
            else:
                pitch=max(1.0,radius*2*spacing/100)
                residual=state.get('spacing_residual',0.0);first=pitch-residual if residual>1e-6 else pitch
                count=max(0,int(math.floor((distance-first)/pitch))+1)
                estimated_work=count*(2*radius+3)**2
                if (not state.get('spacing_degraded') and count<=256 and estimated_work<=8_000_000
                        and state.get('dab_work',0)+estimated_work<=16_000_000):
                    for index in range(count):
                        ratio=(first+index*pitch)/distance
                        positions.append(tuple(a+(b-a)*ratio for a,b in zip(start,point)))
                    state['spacing_residual']=(residual+distance)%pitch
                    state['dab_work']=state.get('dab_work',0)+estimated_work
                else:
                    state['spacing_degraded']=True;state['spacing_residual']=0.0
                    steps=min(256,max(1,math.ceil(distance/max(1,radius/4))))
                    positions=[tuple(a+(b-a)*i/steps for a,b in zip(start,point)) for i in range(1,steps+1)]
        else:
            steps=max(1,math.ceil(distance/max(1,radius/4)))
            positions=[tuple(a+(b-a)*i/steps for a,b in zip(start,point)) for i in range(1,steps+1)]
        state['last']=point
        if not positions:return
        source=state['image'];mask=self.doc.selection
        localmask=(mask.crop((layer.x,layer.y,layer.x+layer.pixels.width,layer.y+layer.pixels.height))
                   if mask is not None and self.clone_clip_selection.get() else None)
        # Sample coordinates remain in canvas space while the destination uses layer-local space.
        previous_dabs=state.get('dab_count',0)
        for index,p in enumerate(positions):
            sp=(p[0]+state['offset'][0],p[1]+state['offset'][1])
            layer.pixels=clone_dab(layer.pixels,source,(p[0]-layer.x,p[1]-layer.y),sp,
                radius,self.brush_opacity.get(),self.brush_hardness.get(),localmask,
                self.clone_mode.get(),self.brush_tip.get(),self.brush_flow.get(),
                self.clone_rotation.get(),self.clone_flip_horizontal.get(),self.clone_flip_vertical.get(),
                in_place=previous_dabs+index>0,scale_x=self.clone_scale_x.get()/100,
                scale_y=self.clone_scale_y.get()/100,invert=self.clone_invert.get())
        layer._alpha_info_cache=None
        state['dab_count']+=len(positions)
        if state['spacing_degraded'] and not state.get('spacing_warning'):
            state['spacing_warning']=True;self.status.set('Timbro clone: spaziatura adattata su un tratto lungo per mantenere la fluidità.')
        self.doc.changed();self.preview_ai.set(False);self.schedule()

    def begin_puppet(self):
        if self.doc is None or self.busy or not self.finish_selection():return
        if self.puppet is not None:return
        if self.free_transform_state is not None:self.cancel_free_transform()
        self.warm_puppet_backend()
        self.preview_ai.set(False)
        layer=self.doc.layer
        if layer.lock_pixels or layer.lock_alpha:
            self.status.set('Il livello attivo è bloccato e non può essere deformato con Marionetta.')
            return
        original=layer.pixels.copy();selection=None
        if self.doc.selection is not None:
            selection=self.doc.selection.crop((layer.x,layer.y,layer.x+original.width,layer.y+original.height))
        preview_size=(max(1,round(original.width*min(1,384/max(original.size)))),max(1,round(original.height*min(1,384/max(original.size)))))
        initial_preview=original.resize(preview_size,Image.Resampling.LANCZOS) if preview_size!=original.size else original.copy()
        selection_preview=(selection.resize(preview_size,Image.Resampling.BILINEAR)
                           if selection is not None else None)
        fast_size=(max(1,round(original.width*min(1,160/max(original.size)))),max(1,round(original.height*min(1,160/max(original.size)))))
        fast_preview=initial_preview.resize(fast_size,Image.Resampling.LANCZOS) if fast_size!=preview_size else initial_preview
        fast_selection=(selection_preview.resize(fast_size,Image.Resampling.BILINEAR)
                        if selection_preview is not None and fast_size!=preview_size else selection_preview)
        self.puppet_mesh_var.set(True);self.puppet_density_var.set('Normale')
        state=dict(doc=self.doc,identity=layer.identity,revision=self.doc.revision,original=original,selection=selection,
                   source_proxy=initial_preview,selection_proxy=selection_preview,
                   preview_proxies={'settled':(initial_preview,selection_preview,384),
                                    'interactive':(fast_preview,fast_selection,160)},
                   pins=[],targets=[],drag=None,active_pin=None,rotation_ops=[],rotation_drag=None,
                   alt_down=False,rotation_hover=None,
                   window=self.root,preview_canvas=self.canvas,preview=initial_preview,version=0,debounce_id=None,
                   preview_transform=None,preview_photo=None,preview_result=None,applying=False,closed=False,
                   apply_waiting=False,apply_result=None,show_mesh=True,mesh_var=self.puppet_mesh_var,mesh_cells=20,
                   apply_status='',
                   preview_mapping=IdentityWarpMap(preview_size),preview_map_size=preview_size,
                   preview_version=0,last_preview_dispatch=0.0,mesh_cache_key=None,mesh_cache=None,
                   main_mesh_items=[],
                   mesh_selection_cache_key=None,mesh_selection_mask=None,canvas_bindings=[],key_bindings=[])
        state['mesh_cache_key']=(id(state['preview_mapping']),preview_size)
        state['mesh_cache']=()
        self.puppet=state;self.tool_caption.set('Marionetta · perni')
        self.show_advanced_tool_options('Marionetta')
        self.sync_puppet_controls(state)
        for sequence,handler in (('<Motion>',self.puppet_preview_motion),('<Leave>',self.puppet_preview_leave),
                                 ('<FocusOut>',self.puppet_preview_leave)):
            state['canvas_bindings'].append((sequence,self.canvas.bind(sequence,handler,add='+')))
        for key in ('Alt_L','Alt_R'):
            for sequence,pressed in ((f'<KeyPress-{key}>',True),(f'<KeyRelease-{key}>',False)):
                bind_id=self.root.bind(sequence,lambda event,value=pressed:self.puppet_rotation_modifier(event,value),add='+')
                state['key_bindings'].append((sequence,bind_id))
        self.select_panel('Strumento')
        self.tool.set('Marionetta');self.status.set('Marionetta attiva: clicca per aggiungere perni, trascinali per deformare; Alt vicino a un perno ruota dal cerchio blu. Applica o Annulla dalla barra laterale.')
        self.render();self.draw_puppet_preview(state);self.canvas.focus_set()
        self.request_puppet_preview(state,delay=0,quality='settled')

    def warm_puppet_backend(self):
        if self.puppet_warm_started:return
        self.puppet_warm_started=True;ready=self.puppet_warm_ready
        def warm():
            try:
                import cv2
                from scipy.interpolate import RBFInterpolator
                from scipy.spatial import Delaunay
            except Exception as error:self.puppet_warm_error=error
            finally:ready.set()
        threading.Thread(target=warm,name='puppet-warp-warmup',daemon=True).start()

    def puppet_is_current(self,state):
        if self.puppet is not state or state.get('closed') or self.doc is not state['doc']:return False
        try:return self.doc.layer.identity==state['identity'] and self.doc.revision==state['revision'] and bool(state['window'].winfo_exists())
        except tk.TclError:return False

    def invalidate_stale_puppet(self,state=None,redraw=False):
        state=self.puppet if state is None else state
        if state is None or self.puppet_is_current(state):return False
        self.close_puppet(state,redraw=redraw)
        return True

    def cancel_puppet_session(self,redraw=False):
        if self.puppet is None:return False
        self.close_puppet(self.puppet,redraw=redraw)
        return True

    def draw_puppet_preview(self,state=None):
        state=self.puppet if state is None else state
        if state is None or state.get('closed'):return
        if self.puppet is not state or not self.puppet_is_current(state):return
        layer=state['doc'].layer
        scale=getattr(self,'scale',1.0)
        state['preview_transform']=(scale,scale,self.ox+layer.x*scale,self.oy+layer.y*scale)
        self.draw_puppet_pins()

    def draw_puppet_rotation_cursor(self,state,mouse=None):
        canvas=state['preview_canvas']
        if not canvas.winfo_exists():return
        rotation=state.get('rotation_drag')
        hover=state.get('rotation_hover') if state.get('alt_down') else None
        index=rotation['index'] if rotation is not None else hover
        canvas.delete('puppet_rotation_cursor')
        if index is None or index>=len(state['targets']):
            canvas.configure(cursor='')
            return
        if mouse is None:
            pointer_x=canvas.winfo_pointerx()-canvas.winfo_rootx()
            pointer_y=canvas.winfo_pointery()-canvas.winfo_rooty()
            mouse=(canvas.canvasx(pointer_x),canvas.canvasy(pointer_y))
        canvas.configure(cursor='none')
        sx,sy,x0,y0=state['preview_transform']
        pivot=self.puppet_display_target(state,index)
        pivot_screen=(x0+pivot[0]*sx,y0+pivot[1]*sy)
        angle=math.atan2(mouse[1]-pivot_screen[1],mouse[0]-pivot_screen[0])
        radius=9.0
        for offset in (0.0,math.pi):
            start=angle+offset-1.85
            points=[]
            for step in range(13):
                theta=start+step*(2.2/12)
                points.extend((mouse[0]+math.cos(theta)*radius,mouse[1]+math.sin(theta)*radius))
            canvas.create_line(*points,smooth=True,fill='#111111',width=3,arrow='last',
                               arrowshape=(5,6,2),tags='puppet_rotation_cursor')
            canvas.create_line(*points,smooth=True,fill='#f3f6fa',width=1.4,arrow='last',
                               arrowshape=(4,5,2),tags='puppet_rotation_cursor')

    def puppet_selection_proxy(self,state):
        selection=state.get('selection')
        if selection is None:return None
        key=(id(selection),state['preview_map_size'])
        if state.get('mesh_selection_cache_key')!=key:
            state['mesh_selection_mask']=np.asarray(selection.resize(state['preview_map_size'],Image.Resampling.BILINEAR))
            state['mesh_selection_cache_key']=key
        return state['mesh_selection_mask']

    def puppet_visible_mesh_segments(self,state):
        warp_map=state.get('preview_mapping') or IdentityWarpMap(state['preview_map_size'])
        cache_key=(id(warp_map),state['preview_map_size'],int(state.get('mesh_cells',20)))
        if state.get('mesh_cache_key')!=cache_key:
            busy_for_state=(self.puppet_worker_active and self.puppet_active_request is not None and
                            self.puppet_active_request[0] is state)
            queued_for_state=(self.puppet_pending_request is not None and self.puppet_pending_request[0] is state)
            if not (busy_for_state or queued_for_state):
                size=state['preview_map_size']
                proxies=state.get('preview_proxies',{}).values()
                matching=next((item for item in proxies if item[0].size==size),None)
                if matching is None:
                    proxy,selection=state.get('source_proxy'),state.get('selection_proxy')
                else:proxy,selection=matching[:2]
                alpha=np.asarray(proxy.getchannel('A'),dtype=np.uint8) if proxy is not None else None
                if selection is not None and selection.size==size:
                    alpha=((alpha.astype(np.uint16)*np.asarray(selection,dtype=np.uint16)+127)//255).astype(np.uint8)
                state['mesh_cache']=mesh_segments(warp_map,size,max_cells=state.get('mesh_cells',20),alpha_mask=alpha)
                if proxy is not None:state['mesh_cache']=clip_mesh_segments_to_alpha(state['mesh_cache'],np.asarray(proxy.getchannel('A')))
                state['mesh_cache_key']=cache_key
        segments=state.get('mesh_cache') or ()
        return segments

    def puppet_display_layer_stack(self,layers,box,shown_size,scale,proxy_layer=None,proxy=None):
        image=Image.new('RGBA',shown_size,(0,0,0,0))
        x0,y0,x1,y1=box;doc_width,doc_height=self.doc.size
        for layer in layers:
            if not layer.visible:continue
            left=max(x0,0,layer.x);top=max(y0,0,layer.y)
            right=min(x1,doc_width,layer.x+layer.pixels.width)
            bottom=min(y1,doc_height,layer.y+layer.pixels.height)
            if right<=left or bottom<=top:continue
            target_x0=max(0,min(shown_size[0],round((left-x0)*scale)))
            target_y0=max(0,min(shown_size[1],round((top-y0)*scale)))
            target_x1=max(target_x0,min(shown_size[0],round((right-x0)*scale)))
            target_y1=max(target_y0,min(shown_size[1],round((bottom-y0)*scale)))
            target_size=(target_x1-target_x0,target_y1-target_y0)
            if min(target_size)<=0:continue
            source=proxy if layer is proxy_layer and proxy is not None else layer.pixels
            ratio_x=source.width/layer.pixels.width;ratio_y=source.height/layer.pixels.height
            sx0=max(0,min(source.width-1,round((left-layer.x)*ratio_x)))
            sy0=max(0,min(source.height-1,round((top-layer.y)*ratio_y)))
            sx1=max(sx0+1,min(source.width,round((right-layer.x)*ratio_x)))
            sy1=max(sy0+1,min(source.height,round((bottom-layer.y)*ratio_y)))
            tile=source.crop((sx0,sy0,sx1,sy1))
            if layer.opacity<100:tile=self.doc.display_pixels(layer,tile)
            if tile.size!=target_size:tile=tile.resize(target_size,Image.Resampling.LANCZOS)
            image.alpha_composite(tile,dest=(target_x0,target_y0))
        return image

    def puppet_display_composite(self,state,box,shown_size,scale):
        if (self.puppet is not state or state.get('preview_result') is None or
                state.get('closed') or state['doc'] is not self.doc):return None
        layers=([layer for layer in self.doc.layers if layer.identity in self.selected_layer_ids]
                if self.only_selected.get() else list(self.doc.layers))
        active_index=next((index for index,layer in enumerate(layers)
                           if layer.identity==state['identity']),None)
        if active_index is None:return None
        signature=tuple((layer.identity,id(layer.pixels),layer.visible,layer.opacity,layer.x,layer.y)
                        for layer in layers)
        cache_key=(id(self.doc),self.doc.revision,signature,active_index,tuple(box),tuple(shown_size),round(scale,8))
        if state.get('screen_layers_cache_key')!=cache_key:
            state['screen_under']=self.puppet_display_layer_stack(layers[:active_index],box,shown_size,scale)
            state['screen_over']=self.puppet_display_layer_stack(layers[active_index+1:],box,shown_size,scale)
            state['screen_layers_cache_key']=cache_key
        layer=layers[active_index]
        active=self.puppet_display_layer_stack((layer,),box,shown_size,scale,layer,state['preview'])
        output=state['screen_under'].copy();output.alpha_composite(active);output.alpha_composite(state['screen_over'])
        return output

    def puppet_pick_source(self,state,point):
        x,y=point;map_width,map_height=state['preview_map_size']
        sx=map_width/state['original'].width;sy=map_height/state['original'].height
        shown_point=np.asarray((x*sx,y*sy),dtype=np.float64)
        mask=self.puppet_selection_proxy(state)
        if mask is not None:
            px,py=round(shown_point[0]),round(shown_point[1])
            if 0<=px<map_width and 0<=py<map_height and mask[py,px]==0:
                return float(x),float(y)
        material=state['preview_mapping'].destination_to_source(shown_point)
        source_point=(float(material[0]/sx),float(material[1]/sy))
        if not all(math.isfinite(value) for value in source_point):return None
        if not (0<=source_point[0]<state['original'].width and
                0<=source_point[1]<state['original'].height):
            return float(x),float(y)
        return source_point

    def puppet_preview_point(self,event,allow_outside=False):
        state=self.puppet
        if state is None or state.get('applying') or state['preview_transform'] is None:return None
        canvas=state['preview_canvas'];event_x=canvas.canvasx(event.x);event_y=canvas.canvasy(event.y)
        sx,sy,x0,y0=state['preview_transform'];x=(event_x-x0)/sx;y=(event_y-y0)/sy
        if allow_outside or (0<=x<state['original'].width and 0<=y<state['original'].height):return x,y
        return None

    def puppet_rotation_modifier(self,event,pressed):
        state=self.puppet
        if state is None or state.get('closed'):return
        state['alt_down']=bool(pressed)
        canvas=state['preview_canvas']
        if canvas.winfo_exists():
            px=canvas.winfo_pointerx()-canvas.winfo_rootx();py=canvas.winfo_pointery()-canvas.winfo_rooty()
            canvas.event_generate('<Motion>',x=px,y=py,state=ALT_MASK if pressed else 0)
        else:self.draw_puppet_preview(state)
        return 'break'

    def puppet_preview_motion(self,event):
        state=self.puppet
        if state is None or state.get('closed') or state.get('applying'):return
        alt=bool(event.state&ALT_MASK or state.get('alt_down'))
        alt_changed=state.get('alt_down')!=alt
        if alt_changed:state['alt_down']=alt
        point=self.puppet_preview_point(event,allow_outside=True)
        hovered=None
        if alt and point is not None:
            scale=state['preview_transform'][0] if state.get('preview_transform') else 1.0
            candidates=[(math.dist(point,self.puppet_display_target(state,i))*scale,i)
                        for i in range(len(state['targets']))]
            candidates=[item for item in candidates if 14.0<=item[0]<=42.0]
            if candidates:hovered=min(candidates)[1]
        if hovered!=state.get('rotation_hover') or alt_changed:
            state['rotation_hover']=hovered
            self.draw_puppet_preview(state)
        canvas=state['preview_canvas']
        self.draw_puppet_rotation_cursor(state,(canvas.canvasx(event.x),canvas.canvasy(event.y)))
        return None

    def puppet_preview_leave(self,event=None):
        state=self.puppet
        if state is None or state.get('closed'):return
        if state.get('rotation_drag') is not None:return
        state['alt_down']=False;state['rotation_hover']=None
        self.draw_puppet_preview(state)

    def puppet_rotation_values(self,state):
        return [dict(pivot=tuple(operation['pivot']),angle=float(operation['angle']),
                     radius=operation.get('radius'))
                for operation in state.get('rotation_ops',())]

    def puppet_display_point(self,state,point):
        shown=apply_rotation_chain(point,self.puppet_rotation_values(state))
        return float(shown[0]),float(shown[1])

    def puppet_display_target(self,state,index):
        return self.puppet_display_point(state,state['targets'][index])

    def puppet_store_display_target(self,state,index,point):
        operations=state.get('rotation_ops',())
        pivot_ops=[i for i,operation in enumerate(operations) if operation.get('pin_index')==index]
        if pivot_ops:
            pivot_index=pivot_ops[-1]
            stage_point=apply_rotation_chain(point,operations[pivot_index+1:],inverse=True)
            operations[pivot_index]['pivot']=(float(stage_point[0]),float(stage_point[1]))
            base=apply_rotation_chain(stage_point,operations[:pivot_index],inverse=True)
        else:
            base=apply_rotation_chain(point,operations,inverse=True)
        return float(base[0]),float(base[1])

    def puppet_remove_pin(self,state,index):
        if not 0<=index<len(state['pins']):return False
        state['pins'].pop(index);state['targets'].pop(index)
        for operation in state.get('rotation_ops',()):
            pivot_index=operation.get('pin_index')
            if pivot_index==index:operation['pin_index']=None
            elif pivot_index is not None and pivot_index>index:operation['pin_index']=pivot_index-1
        state['drag']=None;state['rotation_drag']=None
        active=state.get('active_pin')
        state['active_pin']=None if active==index else (active-1 if active is not None and active>index else active)
        return True

    def puppet_drag_to(self,point,display_scale=1.0):
        state=self.puppet
        if state is None or state.get('applying') or point is None:return False
        rotation=state.get('rotation_drag')
        if rotation is not None:
            x,y=float(point[0]),float(point[1])
        else:
            x=max(0,min(state['original'].width-1,float(point[0])))
            y=max(0,min(state['original'].height-1,float(point[1])))
        if rotation is not None:
            pointer=(x,y);pivot=rotation['pivot']
            if math.dist(rotation['start_point'],pointer)*display_scale>=2.0:rotation['moved']=True
            if rotation['moved']:
                current_angle=math.atan2(y-pivot[1],x-pivot[0])
                delta=math.atan2(math.sin(current_angle-rotation['start_angle']),
                                 math.cos(current_angle-rotation['start_angle']))
                angle=rotation['base_angle']+delta
                operation=state['rotation_ops'][rotation['op_index']]
                if abs(angle-operation['angle'])>1e-5:
                    operation['angle']=angle
                    self.puppet_targets_changed(state,quality='interactive')
                    self.draw_puppet_preview(state)
            return rotation['moved']
        index=state.get('drag')
        if index is None:return False
        target=self.puppet_store_display_target(state,index,(x,y))
        if target!=state['targets'][index]:
            state['targets'][index]=target
            self.puppet_targets_changed(state,quality='interactive');self.draw_puppet_preview(state)
            return True
        return False

    def puppet_pointer_release(self,point=None,display_scale=1.0):
        state=self.puppet
        if state is None:return
        was_dragging=state.get('rotation_drag') is not None or state.get('drag') is not None
        rotation=state.get('rotation_drag')
        if rotation is not None:
            if point is not None:self.puppet_drag_to(point,display_scale)
            if not rotation['moved']:
                if rotation['created_op'] and rotation['op_index']<len(state['rotation_ops']):
                    state['rotation_ops'].pop(rotation['op_index'])
            state['rotation_drag']=None;state['drag']=None
        elif state.get('drag') is not None:
            if point is not None:self.puppet_drag_to(point,display_scale)
            state['drag']=None
        self.draw_puppet_preview(state)
        if was_dragging and state.get('preview_quality')=='interactive':
            self.request_puppet_preview(state,delay=0,quality='settled')

    def puppet_edit_press(self,point,event_state,display_scale):
        state=self.puppet
        if state is None or state.get('applying') or point is None:return
        x,y=point
        distances=[(math.dist((x,y),self.puppet_display_target(state,i))*display_scale,i)
                   for i in range(len(state['targets']))]
        center=next((i for distance,i in sorted(distances) if distance<=12),None)
        ring=next((i for distance,i in sorted(distances) if 14<=distance<=42),None)
        alt=bool(event_state&ALT_MASK or state.get('alt_down'))
        hit=center
        if alt:
            if ring is None:
                self.status.set('Tieni Alt e trascina il cerchio blu attorno al perno per ruotare.');return
            hit=ring
        if hit is not None and alt:
            pivot=self.puppet_display_target(state,hit)
            operations=state.setdefault('rotation_ops',[])
            created_op=True
            op_index=len(operations)
            base_angle=0.0
            if operations and operations[-1].get('pin_index')==hit and math.dist(operations[-1]['pivot'],pivot)<1e-6:
                created_op=False;op_index=len(operations)-1;base_angle=float(operations[op_index]['angle'])
            else:
                other_targets=[self.puppet_display_target(state,index) for index in range(len(state['targets']))
                               if index!=hit]
                radius=default_puppet_rotation_radius(pivot,other_targets,state['original'].size)
                operations.append(dict(pivot=pivot,angle=0.0,pin_index=hit,radius=radius))
            start_angle=math.atan2(y-pivot[1],x-pivot[0]) if math.dist((x,y),pivot)>1e-6 else 0.0
            state['rotation_drag']=dict(index=hit,op_index=op_index,pivot=pivot,start_point=(x,y),
                                        start_angle=start_angle,base_angle=base_angle,moved=False,created_op=created_op)
            state['drag']=None;state['active_pin']=hit
        elif hit is not None:state['drag']=hit;state['rotation_drag']=None;state['active_pin']=hit
        elif 0<=x<state['original'].width and 0<=y<state['original'].height:
            if len(state['pins'])>=64:self.status.set('Marionetta: massimo 64 perni.');return
            if state.get('preview_version',0)!=state['version']:
                self.status.set('Attendi l’aggiornamento dell’anteprima prima di aggiungere un perno.');return
            source_point=self.puppet_pick_source(state,(x,y))
            if source_point is None:
                self.status.set('Non riesco a fissare un perno in questo punto dell’anteprima.');return
            source_x=max(0,min(state['original'].width-1,round(source_point[0])))
            source_y=max(0,min(state['original'].height-1,round(source_point[1])))
            source_pixel=state['original'].getpixel((source_x,source_y))
            if 'A' in state['original'].getbands() and source_pixel[-1]==0:
                self.status.set('Non puoi aggiungere un perno in una zona trasparente.');return
            base_target=tuple(apply_rotation_chain((x,y),state.get('rotation_ops',()),inverse=True))
            state['pins'].append(source_point);state['targets'].append(base_target)
            state['drag']=len(state['pins'])-1;state['active_pin']=state['drag']
        else:return
        self.draw_puppet_preview(state)

    def puppet_preview_press(self,event):
        self.puppet_edit_press(self.puppet_preview_point(event),event.state,self.puppet['preview_transform'][0] if self.puppet and self.puppet['preview_transform'] else 1)

    def puppet_preview_drag(self,event):
        state=self.puppet
        point=self.puppet_preview_point(event,allow_outside=bool(state and state.get('rotation_drag')))
        if state is None or point is None:return
        display_scale=state['preview_transform'][0] if state['preview_transform'] else 1
        self.puppet_drag_to(point,display_scale)

    def puppet_preview_release(self,event):
        if self.puppet is None:return
        point=self.puppet_preview_point(event,allow_outside=bool(self.puppet.get('rotation_drag')))
        display_scale=self.puppet['preview_transform'][0] if self.puppet['preview_transform'] else 1
        self.puppet_pointer_release(point,display_scale)

    def toggle_puppet_mesh(self,state=None):
        state=self.puppet if state is None else state
        if state is None or state.get('closed'):return
        state['show_mesh']=bool(state['mesh_var'].get())
        expected=(id(state.get('preview_mapping')),state['preview_map_size'],int(state.get('mesh_cells',20)))
        if state['show_mesh'] and (state.get('mesh_cache_key')!=expected or not state.get('mesh_cache')):
            self.request_puppet_preview(state,delay=0,quality='settled')
        self.draw_puppet_preview(state)

    def delete_puppet_pin(self,state=None):
        state=self.puppet if state is None else state
        if state is None or state.get('applying'):return False
        index=state.get('active_pin')
        if index is None or not 0<=index<len(state['pins']):
            self.status.set('Seleziona un perno prima di eliminarlo.');return False
        self.puppet_remove_pin(state,index)
        self.puppet_targets_changed(state);self.draw_puppet_preview(state)
        return True

    def puppet_key_action(self,event):
        state=self.puppet
        if state is None or state.get('closed'):return None
        key=str(getattr(event,'keysym','')).lower()
        if key=='h':
            if not state.get('applying'):
                state['mesh_var'].set(not state['mesh_var'].get());self.toggle_puppet_mesh(state)
            return 'break'
        if key in ('return','kp_enter'):
            if not state.get('applying'):self.apply_puppet(state)
            return 'break'
        if key=='escape':
            self.close_puppet(state);return 'break'
        if key in ('delete','backspace'):
            self.delete_puppet_pin(state);return 'break'
        return None

    def puppet_targets_changed(self,state,quality='settled'):
        self.request_puppet_preview(state,delay=85,quality=quality)

    def request_puppet_preview(self,state,delay=85,quality='settled'):
        if not self.puppet_is_current(state) or state.get('applying'):return
        state['preview_quality']=quality
        state['version']+=1;version=state['version']
        if delay==0:
            if state['debounce_id'] is not None:
                try:self.root.after_cancel(state['debounce_id'])
                except tk.TclError:pass
                state['debounce_id']=None
            self.dispatch_puppet_request(state,version,'preview');return
        if self.puppet_worker_active:
            # The worker stays single-threaded; each move replaces this queued
            # snapshot so it always contains the latest pointer position.
            self.dispatch_puppet_request(state,version,'preview');return
        elapsed=(time.monotonic()-state['last_preview_dispatch'])*1000
        remaining=max(0,50-elapsed)
        if remaining<=0:
            self.dispatch_puppet_request(state,version,'preview')
        elif state['debounce_id'] is None:
            # Keep one cadence timer alive instead of restarting a trailing debounce.
            state['debounce_id']=self.root.after(max(1,math.ceil(remaining)),
                lambda:self.dispatch_puppet_request(state,state['version'],'preview'))

    def dispatch_puppet_request(self,state,version,mode):
        if not self.puppet_is_current(state) or state['version']!=version:return
        state['debounce_id']=None
        proxy,selection_proxy,max_side=state.get('preview_proxies',{}).get(
            state.get('preview_quality','settled'),(state['source_proxy'],state.get('selection_proxy'),384))
        request=dict(version=version,mode=mode,original=state['original'],selection=state['selection'],
                     source_proxy=proxy,selection_proxy=selection_proxy,max_side=max_side,
                     previous_map=state.get('preview_mapping'),
                     pins=tuple(state['pins']),targets=tuple(state['targets']),show_mesh=state.get('show_mesh',True),
                     mesh_cells=int(state.get('mesh_cells',20)),
                     rotation_ops=tuple(dict(pivot=tuple(op['pivot']),angle=float(op['angle']),
                                              radius=op.get('radius'),pin_index=op.get('pin_index'))
                                        for op in state.get('rotation_ops',())))
        if self.puppet_worker_active:
            self.puppet_pending_request=(state,request);return
        self.start_puppet_worker(state,request)

    def start_puppet_worker(self,state,request):
        self.puppet_worker_active=True
        self.puppet_active_request=(state,request)
        if request['mode']=='preview':state['last_preview_dispatch']=time.monotonic()
        self.ensure_puppet_poll()
        events=self.puppet_events
        cancel_event=state.setdefault('cancel_event',threading.Event())
        def work():
            token=warp_cancel_event.set(cancel_event)
            try:
                deadline=time.monotonic()+20
                while not self.puppet_warm_ready.wait(timeout=.05):
                    check_warp_cancelled()
                    if time.monotonic()>=deadline:raise RuntimeError('Preparazione del calcolo Marionetta non completata.')
                check_warp_cancelled()
                if self.puppet_warm_error is not None:raise RuntimeError(str(self.puppet_warm_error))
                original=request['original'];pins=request['pins'];targets=request['targets'];selection=request['selection']
                if request['mode']=='apply':
                    result=pin_warp(original,pins,targets,rotations=request.get('rotation_ops',()),
                                    max_cells=request.get('mesh_cells',20))
                    proxy_size=(max(1,round(result.width*min(1,384/max(result.size)))),max(1,round(result.height*min(1,384/max(result.size)))))
                    proxy=result.resize(proxy_size,Image.Resampling.LANCZOS) if proxy_size!=result.size else result.copy()
                    warp_map=None;mesh=()
                else:
                    result,proxy,warp_map,_=pin_warp_preview(original,pins,targets,max_side=request.get('max_side',384),include_map=True,
                                                              rotations=request.get('rotation_ops',()),
                                                              source_proxy=request.get('source_proxy'),upscale=False,
                                                              max_cells=request.get('mesh_cells',20),
                                                              previous_map=request.get('previous_map'))
                    if selection is not None and request.get('selection_proxy') is not None:
                        proxy=Image.composite(proxy,request['source_proxy'],request['selection_proxy'])
                    result=proxy
                    source_alpha=np.asarray(request['source_proxy'].getchannel('A'),dtype=np.uint8)
                    if request.get('selection_proxy') is not None:
                        selection_alpha=np.asarray(request['selection_proxy'],dtype=np.uint16)
                        source_alpha=((source_alpha.astype(np.uint16)*selection_alpha+127)//255).astype(np.uint8)
                    mesh=(mesh_segments(warp_map,proxy.size,max_cells=request.get('mesh_cells',20),
                                        alpha_mask=source_alpha)
                          if request.get('show_mesh',True) else ())
                    mesh=clip_mesh_segments_to_alpha(mesh,np.asarray(proxy.getchannel('A')))
                if selection is not None and request['mode']=='apply':
                    result=Image.composite(result,original,selection)
                    proxy=result.resize(proxy.size,Image.Resampling.LANCZOS)
                events.put((state,request['version'],request['mode'],result,proxy,warp_map,mesh,None))
            except Exception as error:events.put((state,request['version'],request['mode'],None,None,None,None,error))
            finally:warp_cancel_event.reset(token)
        threading.Thread(target=work,name='puppet-warp',daemon=True).start()

    def ensure_puppet_poll(self):
        if self.puppet_poll_id is None:self.puppet_poll_id=self.root.after(25,self.poll_puppet_workers)

    def poll_puppet_workers(self):
        self.puppet_poll_id=None
        while True:
            try:state,version,mode,result,proxy,warp_map,mesh,error=self.puppet_events.get_nowait()
            except queue.Empty:break
            active=self.puppet_active_request
            active_matches=(active is None or (active[0] is state and active[1]['version']==version and active[1]['mode']==mode))
            if not active_matches:
                # A newer request is already executing; never let its older
                # completion replace the image or mesh currently in progress.
                continue
            self.puppet_worker_active=False;self.puppet_active_request=None
            if not self.puppet_is_current(state):
                if self.puppet is state:self.invalidate_stale_puppet(state,redraw=True)
            else:
                pending=self.puppet_pending_request
                newer_preview_queued=(pending is not None and pending[0] is state and
                                      pending[1]['mode']=='preview' and
                                      pending[1]['version']==state['version'])
                accept_result=(state['version']==version or
                               (mode=='preview' and not state.get('applying') and newer_preview_queued))
                if accept_result:
                    if error is not None:
                        if state['version']==version:
                            state['applying']=False;state['apply_waiting']=False;state['apply_result']=None
                            state['apply_status']=f'Errore durante l’applicazione: {error}'
                            self.sync_puppet_controls(state);self.release_puppet_apply_lock(state)
                            self.status.set(f'{"Applica" if mode=="apply" else "Anteprima"} Marionetta: {error}')
                    elif mode=='apply':
                        if self.busy:state['apply_result']=result
                        else:self.finish_puppet_apply(state,result)
                    else:
                        state['preview_result']=result
                        state['preview']=proxy;state['preview_mapping']=warp_map or IdentityWarpMap(proxy.size)
                        state['preview_map_size']=proxy.size;state['preview_version']=version
                        state['mesh_cache']=mesh
                        state['mesh_cache_key']=(id(state['preview_mapping']),proxy.size,int(active[1].get('mesh_cells',20)))
                        self.render()
            pending=self.puppet_pending_request;self.puppet_pending_request=None
            if pending is not None:
                next_state,next_request=pending
                if self.puppet_is_current(next_state) and next_state['version']==next_request['version']:
                    if next_request['mode']=='preview':
                        elapsed=(time.monotonic()-next_state['last_preview_dispatch'])*1000
                        remaining=max(0,50-elapsed)
                        if remaining>0:
                            if next_state['debounce_id'] is None:
                                next_state['debounce_id']=self.root.after(max(1,math.ceil(remaining)),
                                    lambda:self.dispatch_puppet_request(next_state,next_state['version'],'preview'))
                            return
                    self.start_puppet_worker(next_state,next_request);return
        state=self.puppet
        if state is not None:
            if not self.puppet_is_current(state):
                self.invalidate_stale_puppet(state,redraw=True)
            elif state['apply_result'] is not None:
                if self.busy:self.ensure_puppet_poll();return
                result=state['apply_result'];state['apply_result']=None
                self.finish_puppet_apply(state,result);return
            elif state['apply_waiting']:
                if self.busy:self.ensure_puppet_poll();return
                state['apply_waiting']=False
                self.dispatch_puppet_request(state,state['version'],'apply');return
        if self.puppet_worker_active:self.ensure_puppet_poll()

    def apply_puppet(self,state):
        if not self.puppet_is_current(state) or state.get('applying'):return
        if self.doc.layer.lock_pixels or self.doc.layer.lock_alpha:
            self.status.set('Sblocca pixel e trasparenza del livello per applicare Marionetta.')
            return
        state['applying']=True;state['version']+=1;version=state['version']
        state['apply_status']='Calcolo della deformazione finale in corso. Puoi annullare senza modificare il livello.'
        self.sync_puppet_controls(state)
        self.puppet_apply_lock=state
        if state['debounce_id'] is not None:
            try:self.root.after_cancel(state['debounce_id'])
            except tk.TclError:pass
            state['debounce_id']=None
        if self.puppet_pending_request is not None and self.puppet_pending_request[0] is state:self.puppet_pending_request=None
        if self.busy:
            state['apply_waiting']=True;self.status.set('Attendo la fine dell’operazione attiva prima della deformazione finale…')
            self.ensure_puppet_poll();return
        self.status.set('Calcolo della deformazione finale ad alta qualità…')
        self.dispatch_puppet_request(state,version,'apply')

    def finish_puppet_apply(self,state,result):
        if not self.puppet_is_current(state):return
        if self.busy:
            state['apply_result']=result;self.ensure_puppet_poll();return
        layer=next((layer for layer in self.doc.layers if layer.identity==state['identity']),None)
        if layer is None or layer.lock_pixels or layer.lock_alpha:
            state['applying']=False;state['apply_result']=None
            state['apply_status']='Il livello è bloccato; sbloccalo e riprova.'
            self.sync_puppet_controls(state)
            self.release_puppet_apply_lock(state)
            self.status.set('Il livello è bloccato; Marionetta non è stata applicata.')
            return
        self.close_puppet(state,redraw=False)
        def change():self.doc.checkpoint();self.doc.layer.pixels=result;self.doc.changed()
        self.action(change,'Marionetta applicata. Ctrl+Z annulla.')

    def release_puppet_apply_lock(self,state):
        if self.puppet_apply_lock is state:self.puppet_apply_lock=None

    def close_puppet(self,state=None,redraw=True):
        state=self.puppet if state is None else state
        if state is None or state.get('closed'):return
        if 'cancel_event' in state:state['cancel_event'].set()
        state['closed']=True;state['version']+=1
        if state['debounce_id'] is not None:
            try:self.root.after_cancel(state['debounce_id'])
            except tk.TclError:pass
        if self.puppet_pending_request is not None and self.puppet_pending_request[0] is state:self.puppet_pending_request=None
        if self.puppet is state:self.puppet=None
        if self.adjustment_preview is state.get('preview_result'):self.adjustment_preview=None
        state['apply_waiting']=False;state['apply_result']=None;self.release_puppet_apply_lock(state)
        self.sync_puppet_controls(None)
        for sequence,bind_id in state.get('canvas_bindings',()):
            try:self.canvas.unbind(sequence,bind_id)
            except tk.TclError:pass
        for sequence,bind_id in state.get('key_bindings',()):
            try:self.root.unbind(sequence,bind_id)
            except tk.TclError:pass
        self.canvas.delete('puppet_pins');self.canvas.delete('puppet_mesh_main')
        self.canvas.delete('puppet_rotation_ring');self.canvas.delete('puppet_rotation_cursor')
        self.canvas.configure(cursor='')
        if hasattr(self,'puppet_controls'):self.puppet_controls.pack_forget()
        try:
            if state['window'] is not self.root and state['window'].winfo_exists():state['window'].destroy()
        except tk.TclError:pass
        if redraw:self.render()

    def draw_puppet_pins(self):
        if self.puppet is None or self.puppet['doc'] is not self.doc:
            self.canvas.delete('puppet_mesh_main');return
        layer=self.doc.layer
        state=self.puppet
        state['preview_transform']=(self.scale,self.scale,self.ox+layer.x*self.scale,self.oy+layer.y*self.scale)
        self.draw_puppet_mesh_main(state)
        pin_items=state.get('main_pin_items',())
        if (len(pin_items)!=len(state['targets']) or
                any(not self.canvas.type(oval) or not self.canvas.type(label) for oval,label in pin_items)):
            self.canvas.delete('puppet_pins')
            pin_items=[]
            for index in range(len(state['targets'])):
                oval=self.canvas.create_oval(0,0,0,0,outline='#102e54',width=2,tags='puppet_pins')
                label=self.canvas.create_text(0,0,text=str(index+1),font=('Segoe UI',-10,'bold'),tags='puppet_pins')
                pin_items.append((oval,label))
            state['main_pin_items']=pin_items
        for index in range(len(self.puppet['targets'])):
            x,y=self.puppet_display_target(self.puppet,index)
            x=self.ox+(x+layer.x)*self.scale;y=self.oy+(y+layer.y)*self.scale
            oval,label=pin_items[index]
            active=state.get('active_pin')==index
            radius=(9 if active else 8)+2*(len(str(index+1))-1)
            self.canvas.coords(oval,x-radius,y-radius,x+radius,y+radius)
            self.canvas.coords(label,x,y)
            self.canvas.itemconfigure(oval,fill='#0864cd' if active else '#edf7ff',
                                      outline='#ffffff' if active else '#155aa6')
            self.canvas.itemconfigure(label,fill='#ffffff' if active else '#123865')
        self.canvas.tag_raise('puppet_pins')
        rotation_pin=state.get('rotation_hover') if state.get('alt_down') else None
        if state.get('rotation_drag') is not None:rotation_pin=state['rotation_drag']['index']
        self.canvas.delete('puppet_rotation_ring')
        if rotation_pin is not None and 0<=rotation_pin<len(state['targets']):
            x,y=self.puppet_display_target(state,rotation_pin)
            x=self.ox+(x+layer.x)*self.scale;y=self.oy+(y+layer.y)*self.scale
            self.canvas.create_oval(x-34,y-34,x+34,y+34,outline='#398dff',width=2,tags='puppet_rotation_ring')
        self.draw_puppet_rotation_cursor(state)

    def draw_puppet_mesh_main(self,state=None):
        state=self.puppet if state is None else state
        if state is None or state.get('closed') or state['doc'] is not self.doc:
            self.canvas.delete('puppet_mesh_main');return
        layer=self.doc.layer
        key=(id(state.get('preview_result')),id(state.get('preview_mapping')),state['preview_map_size'],
             bool(state.get('show_mesh')),id(state.get('selection')),layer.identity,layer.x,layer.y,
             getattr(self,'scale',None),getattr(self,'ox',None),getattr(self,'oy',None),
             state.get('preview_version'))
        if state.get('main_mesh_draw_key')==key:return
        if (not state.get('show_mesh') or state.get('preview_mapping') is None or
                state['identity']!=layer.identity or
                not all(hasattr(self,name) for name in ('scale','ox','oy'))):
            self.canvas.delete('puppet_mesh_main');state['main_mesh_items']=[]
            state['main_mesh_draw_key']=key
            return
        map_width,map_height=state['preview_map_size']
        sx=map_width/state['original'].width;sy=map_height/state['original'].height
        coordinates=[]
        for a,b in self.puppet_visible_mesh_segments(state):
            x0=self.ox+(layer.x+a[0]/sx)*self.scale;y0=self.oy+(layer.y+a[1]/sy)*self.scale
            x1=self.ox+(layer.x+b[0]/sx)*self.scale;y1=self.oy+(layer.y+b[1]/sy)*self.scale
            coordinates.append((x0,y0,x1,y1))
        items=state.get('main_mesh_items',[])
        if len(items)!=len(coordinates):
            self.canvas.delete('puppet_mesh_main')
            items=[self.canvas.create_line(*coords,fill='#369aff',width=1,tags='puppet_mesh_main')
                   for coords in coordinates]
            state['main_mesh_items']=items
        else:
            for item,coords in zip(items,coordinates):self.canvas.coords(item,*coords)
        if items:self.canvas.tag_raise('puppet_mesh_main')
        state['main_mesh_draw_key']=key

    def puppet_press(self,event):
        state=self.puppet
        if state['doc'] is not self.doc or state.get('applying'):return
        self.canvas.focus_set()
        p=self.point(event)
        if p is None:return
        p=(p[0]-self.doc.layer.x,p[1]-self.doc.layer.y)
        self.puppet_edit_press(p,event.state,self.scale)
