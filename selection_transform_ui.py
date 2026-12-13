"""Selection weight controls and live free-transform handles."""
import math
import tkinter as tk
from tkinter import ttk
from PIL import Image
from free_transform import (TRANSFORM_PREVIEW_MAX_SIDE, prepare_transform,
                            transformed_layer, distorted_layer, _rotated_size)
from selection_weights import remap_selection_band, remove_selection_band, morph_selection_band
from transform_handles import frame_geometry,hit_frame,resize_frame,rotate
from input_modifiers import ALT_MASK

FREE_TRANSFORM_PREVIEW_CACHE_MAX_PIXELS=8_000_000
TRANSFORM_DRAG_PREVIEW_MAX_SIDE=256


class SelectionTransformUI:
    def build_selection_weights(self, panel, colors):
        self.weight_band = tk.StringVar(value='11–20% Verde')
        self.weight_low = tk.IntVar(value=11)
        self.weight_high = tk.IntVar(value=20)
        self.weight_delta = tk.DoubleVar(value=10)
        self.weight_target = tk.DoubleVar(value=100)
        group = ttk.LabelFrame(panel, text='Modifica il peso della selezione', padding=6)
        group.pack(fill='x', pady=8)
        choices = [f'{i*10+1}–{(i+1)*10}% {name}' for i, (name, _) in enumerate(colors)]
        box = ttk.Combobox(group, textvariable=self.weight_band, values=choices, state='readonly')
        box.pack(fill='x')
        def choose(event=None):
            index = choices.index(self.weight_band.get())
            self.weight_low.set(index*10+1); self.weight_high.set((index+1)*10)
        box.bind('<<ComboboxSelected>>', choose)
        row = ttk.Frame(group); row.pack(fill='x', pady=4)
        ttk.Label(row, text='Da %').pack(side='left')
        ttk.Spinbox(row, from_=0, to=100, textvariable=self.weight_low, width=4).pack(side='left')
        ttk.Label(row, text=' a %').pack(side='left')
        ttk.Spinbox(row, from_=0, to=100, textvariable=self.weight_high, width=4).pack(side='left')
        row = ttk.Frame(group); row.pack(fill='x', pady=4)
        ttk.Label(row, text='Variazione (punti %)').pack(side='left')
        ttk.Spinbox(row, from_=0, to=100, textvariable=self.weight_delta, width=6).pack(side='right')
        row = ttk.Frame(group); row.pack(fill='x')
        ttk.Button(row, text='Aumenta +', command=lambda: self.change_selection_weight(1)).pack(side='left', expand=True, fill='x')
        ttk.Button(row, text='Riduci −', command=lambda: self.change_selection_weight(-1)).pack(side='left', expand=True, fill='x')
        row = ttk.Frame(group); row.pack(fill='x', pady=4)
        ttk.Label(row, text='Imposta al %').pack(side='left')
        ttk.Spinbox(row, from_=0, to=100, textvariable=self.weight_target, width=5).pack(side='left')
        ttk.Button(row, text='Applica', command=lambda: self.change_selection_weight(absolute=True)).pack(side='right')
        row = ttk.Frame(group); row.pack(fill='x')
        ttk.Button(row, text='Escludi · 0%', command=lambda: self.change_selection_weight(target=0, absolute=True)).pack(side='left', expand=True, fill='x')
        ttk.Button(row, text='Completa · 100%', command=lambda: self.change_selection_weight(target=100, absolute=True)).pack(side='left', expand=True, fill='x')
        ttk.Button(group, text='Elimina fascia dalla selezione', command=self.remove_selection_weight_band).pack(fill='x', pady=(4, 0))
        row = ttk.Frame(group); row.pack(fill='x', pady=(4, 0))
        ttk.Button(row, text='Espandi +1 px', command=lambda: self.morph_selection_weight_band(True)).pack(side='left', expand=True, fill='x')
        ttk.Button(row, text='Contrai −1 px', command=lambda: self.morph_selection_weight_band(False)).pack(side='left', expand=True, fill='x')
        ttk.Label(group, text='Espandi/Contrai modificano di 1 px solo la fascia scelta: l’espansione copia il peso nei pixel trasparenti vicini, la contrazione rimuove il bordo della fascia. Gli altri intervalli e l’immagine restano invariati. Ctrl+Z annulla.', wraplength=300).pack(fill='x', pady=4)

    def change_selection_weight(self, direction=1, absolute=False, target=None):
        if self.doc is None or self.busy or not self.finish_selection(): return
        if getattr(self, 'free_transform_state', None):
            self.status.set('Applica o annulla prima la trasformazione.'); return
        try:
            low, high = self.weight_low.get(), self.weight_high.get()
            amount = (self.weight_target.get() if target is None else target) if absolute else abs(self.weight_delta.get())*direction
            self.sync_independent_selection()
            mask = self.adjusted_ai() if self.auto_selection and self.ai_mask is not None and self.ai_layer == self.doc.layer.identity else self.doc.selection
            result, count = remap_selection_band(mask, low, high, amount, absolute)
            if not count:
                self.status.set('Nessun peso da modificare nella fascia scelta.'); return
            def apply():
                self.doc.checkpoint(); self.doc.selection = result; self.doc.changed()
                self.auto_selection = False
                if self.independent_selection.get(): self.selection_maps[self.doc.layer.identity] = result
            self.action(apply, f'Peso della selezione modificato su {count:,} pixel. Immagine invariata; Ctrl+Z annulla.')
        except (ValueError, tk.TclError) as error:
            self.status.set(str(error))

    def remove_selection_weight_band(self):
        if self.doc is None or self.busy or not self.finish_selection(): return
        if getattr(self, 'free_transform_state', None):
            self.status.set('Applica o annulla prima la trasformazione.'); return
        try:
            low, high = self.weight_low.get(), self.weight_high.get()
            self.sync_independent_selection()
            mask = self.adjusted_ai() if self.auto_selection and self.ai_mask is not None and self.ai_layer == self.doc.layer.identity else self.doc.selection
            result, count = remove_selection_band(mask, low, high)
            if not count:
                self.status.set('Nessun pixel selezionato nella fascia scelta.'); return
            def apply():
                self.doc.checkpoint(); self.doc.selection = result; self.doc.changed()
                self.auto_selection = False
                if self.independent_selection.get(): self.selection_maps[self.doc.layer.identity] = result
            self.action(apply, f'Rimossi dalla selezione {count:,} pixel nella fascia {low}–{high}%. Ctrl+Z annulla.')
        except (ValueError, tk.TclError) as error:
            self.status.set(str(error))

    def morph_selection_weight_band(self, expand):
        if self.doc is None or self.busy or not self.finish_selection(): return
        if getattr(self, 'free_transform_state', None):
            self.status.set('Applica o annulla prima la trasformazione.'); return
        try:
            low, high = self.weight_low.get(), self.weight_high.get()
            self.sync_independent_selection()
            mask = self.adjusted_ai() if self.auto_selection and self.ai_mask is not None and self.ai_layer == self.doc.layer.identity else self.doc.selection
            result, count = morph_selection_band(mask, low, high, expand)
            if not count:
                self.status.set('Nessun pixel della fascia può essere modificato di 1 px.'); return
            direction = 'espansa' if expand else 'contratta'
            def apply():
                self.doc.checkpoint(); self.doc.selection = result; self.doc.changed()
                self.auto_selection = False
                if self.independent_selection.get(): self.selection_maps[self.doc.layer.identity] = result
            self.action(apply, f'Fascia {low}–{high}% {direction} di 1 px su {count:,} pixel. Ctrl+Z annulla.')
        except (ValueError, tk.TclError) as error:
            self.status.set(str(error))

    def begin_free_transform(self):
        if self.doc is None or self.busy or not self.finish_selection(): return
        if getattr(self, 'free_transform_state', None):
            if self.free_transform_state['doc'] is self.doc:
                self.free_transform_state['window'].lift(); return
            self.cancel_free_transform(redraw=False)
        if not self.selected_layer_indices():
            self.status.set('Seleziona un livello da trasformare.'); return
        if self.doc.layer.lock_pixels or self.doc.layer.lock_alpha or self.doc.layer.lock_position:
            self.status.set(f'Il livello «{self.doc.layer.name}» è bloccato per la trasformazione.');return
        self.sync_independent_selection()
        mask = self.adjusted_ai() if self.auto_selection and self.ai_mask is not None and self.ai_layer == self.doc.layer.identity else self.doc.selection
        try: source = prepare_transform(self.doc.layer, mask)
        except ValueError as error:
            self.status.set(str(error)); return
        box = source['box']
        win = tk.Toplevel(self.root); win.title('Trasforma · Ctrl+T'); win.resizable(False, False)
        vars = [tk.DoubleVar(value=v) for v in ((box[0]+box[2])/2, (box[1]+box[3])/2, 100, 100, 0)]
        self.free_transform_state = dict(doc=self.doc, revision=self.doc.revision, identity=self.doc.layer.identity,
            source=source, selection=mask, vars=vars, window=win, drag=None, result=None, key=None)
        ttk.Label(win, text='Selezione del livello' if mask is not None else 'Livello intero', padding=8).pack()
        body = ttk.Frame(win, padding=8); body.pack(fill='x')
        for row, (label, var) in enumerate(zip(('Centro X (px)', 'Centro Y (px)', 'Larghezza (%)', 'Altezza (%)', 'Rotazione (° orari)'), vars)):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky='w', padx=3, pady=3)
            ttk.Spinbox(body, from_=-100000, to=100000, increment=1, textvariable=var, width=11).grid(row=row, column=1, padx=3, pady=3)
            var.trace_add('write', lambda *args: self.schedule())
        state = self.free_transform_state
        state['quad']=None;state['distort']=tk.BooleanVar(value=False)
        ttk.Checkbutton(win,text='Distorsione libera · oppure Ctrl+trascina',variable=state['distort']).pack(anchor='w',padx=8)
        state['proportions'] = tk.BooleanVar(value=True)
        ttk.Checkbutton(win, text='Proporzioni agli angoli · Shift inverte', variable=state['proportions']).pack(anchor='w', padx=8)
        state['snap']=tk.IntVar(value=12);state['hover']=None
        row=ttk.Frame(win,padding=8);row.pack(fill='x')
        ttk.Label(row,text='Aggancio al bordo (px)').pack(side='left')
        ttk.Spinbox(row,from_=4,to=30,textvariable=state['snap'],width=5).pack(side='right')
        ttk.Label(win, text='Lati: larghezza o altezza. Angoli: proporzioni. Shift inverte il vincolo; Alt ridimensiona dal centro. Trascina fuori dal bordo per ruotare; Shift scatta di 15°. Invio applica, Esc annulla.', wraplength=300, padding=8).pack()
        row = ttk.Frame(win, padding=8); row.pack(fill='x')
        ttk.Button(row, text='Applica · Invio', command=self.apply_free_transform).pack(side='left')
        ttk.Button(row, text='Annulla · Esc', command=self.cancel_free_transform).pack(side='right')
        win.protocol('WM_DELETE_WINDOW', self.cancel_free_transform)
        win.bind('<Escape>', lambda e: self.cancel_free_transform())
        win.bind('<Return>', lambda e: self.apply_free_transform())
        self.tool.set('Trasforma'); self.tool_caption.set('Trasforma · Ctrl+T')
        self.canvas.focus_set(); self.render()
        self.status.set('Trasforma: trascina le maniglie. Invio applica, Esc annulla. Nessuna modifica finché non confermi.')

    def sync_free_transform_quad(self,state,values):
        if state.get('quad') and state.get('quad_values',values)!=values:
            old=state['quad_values'];quad=[]
            for x,y in state['quad']:
                x,y=rotate(x-old[0],y-old[1],-old[4])
                x*=values[2]/old[2];y*=values[3]/old[3]
                x,y=rotate(x,y,values[4]);quad.append((x+values[0],y+values[1]))
            state['quad']=quad;state['quad_values']=values
        return state.get('quad')

    def free_transform_result(self,preview_scale=None):
        state = getattr(self, 'free_transform_state', None)
        if state is None: return None
        if state['doc'] is not self.doc or state['revision'] != self.doc.revision or state['identity'] != self.doc.layer.identity:
            self.cancel_free_transform(redraw=False); return None
        try:
            values=tuple(v.get() for v in state['vars'])
            quad=self.sync_free_transform_quad(state,values)
            dragging=state.get('drag') is not None
            key=values+(tuple(quad) if quad else ())+(dragging,preview_scale)
            if key != state['key']:
                resample=Image.Resampling.BILINEAR if dragging else Image.Resampling.BICUBIC
                state['result'] = (distorted_layer(state['source'],quad,self.doc.size,preview_scale=preview_scale)
                    if quad else transformed_layer(
                        state['source'],values[:2],(values[2]/100,values[3]/100),values[4],
                        self.doc.size,resample=resample,
                        preview_max_side=TRANSFORM_DRAG_PREVIEW_MAX_SIDE if dragging else None,
                        preview_scale=preview_scale))
                state['key'] = key
            return state['result']
        except (ValueError, OverflowError, tk.TclError) as error:
            self.status.set(str(error)); return None

    def free_transform_preview(self,box=None,display_size=None):
        state = self.free_transform_state
        if box is None:box=(0,0,*self.doc.size)
        left=max(0,min(self.doc.size[0],int(box[0])));top=max(0,min(self.doc.size[1],int(box[1])))
        right=max(left,min(self.doc.size[0],int(box[2])));bottom=max(top,min(self.doc.size[1],int(box[3])))
        if right<=left or bottom<=top:return None
        box=(left,top,right,bottom);region_size=(right-left,bottom-top)
        advanced_layers=self.doc._has_advanced_layers()
        screen_preview=(display_size is not None and not advanced_layers and not self.preview_selection.get() and
                        region_size[0]*region_size[1]<=FREE_TRANSFORM_PREVIEW_CACHE_MAX_PIXELS)
        preview_scale=None
        if screen_preview:
            values=tuple(value.get() for value in state['vars'])
            quad=self.sync_free_transform_quad(state,values)
            if quad:
                quad_left=math.floor(min(point[0] for point in quad));quad_top=math.floor(min(point[1] for point in quad))
                quad_right=math.ceil(max(point[0] for point in quad));quad_bottom=math.ceil(max(point[1] for point in quad))
                rotated_size=(max(1,quad_right-quad_left),max(1,quad_bottom-quad_top))
            else:
                source_size=state['source']['patch'].size
                transformed_size=(max(1,round(source_size[0]*values[2]/100)),
                                  max(1,round(source_size[1]*values[3]/100)))
                rotated_size=_rotated_size(*transformed_size,values[4])
            screen_scale=min(display_size[0]/region_size[0],display_size[1]/region_size[1])
            preview_limit=(TRANSFORM_DRAG_PREVIEW_MAX_SIDE if state.get('drag') is not None
                           else TRANSFORM_PREVIEW_MAX_SIDE)
            preview_scale=min(1.0,screen_scale,preview_limit/max(rotated_size))
        result = (self.free_transform_result(preview_scale=preview_scale)
                  if preview_scale is not None else self.free_transform_result())
        if result is None: return None
        only_selected=bool(self.only_selected.get())
        selected_ids=tuple(sorted(self.selected_layer_ids)) if only_selected else ()
        candidate=result[0]
        if advanced_layers:
            snapshot=self.doc.snapshot_for_composition()
            selected=set(selected_ids)
            snapshot.layers=[candidate if layer.identity==state['identity'] else layer
                             for layer in snapshot.layers
                             if not only_selected or layer.identity in selected]
            return snapshot._composite_advanced(box),(left,top)
        if screen_preview:
            output_size=tuple(max(1,int(value)) for value in display_size)
            def composite_mapped(target,pixels,bounds,opacity=100):
                bx0,by0,bx1,by1=bounds
                x0=max(left,bx0);y0=max(top,by0);x1=min(right,bx1);y1=min(bottom,by1)
                if x1<=x0 or y1<=y0:return
                sx0=max(0,math.floor((x0-bx0)*pixels.width/(bx1-bx0)))
                sy0=max(0,math.floor((y0-by0)*pixels.height/(by1-by0)))
                sx1=min(pixels.width,math.ceil((x1-bx0)*pixels.width/(bx1-bx0)))
                sy1=min(pixels.height,math.ceil((y1-by0)*pixels.height/(by1-by0)))
                if sx1<=sx0 or sy1<=sy0:return
                dx0=round((x0-left)*output_size[0]/region_size[0])
                dy0=round((y0-top)*output_size[1]/region_size[1])
                dx1=round((x1-left)*output_size[0]/region_size[0])
                dy1=round((y1-top)*output_size[1]/region_size[1])
                if dx1<=dx0 or dy1<=dy0:return
                source=pixels.crop((sx0,sy0,sx1,sy1))
                if opacity<100:
                    source.putalpha(source.getchannel('A').point(lambda alpha:round(alpha*opacity/100)))
                source=source.resize((dx1-dx0,dy1-dy0),Image.Resampling.BILINEAR)
                target.alpha_composite(source,(dx0,dy0))

            cache_key=(id(self.doc),self.doc.composition_revision,box,output_size,only_selected,
                       getattr(self,'selected_layer_revision',None) if only_selected else None,selected_ids)
            if state.get('preview_composite_key')!=cache_key:
                underlay=Image.new('RGBA',output_size);overlay=Image.new('RGBA',output_size)
                after_active=False;active_visible=False;selected=set(selected_ids)
                for layer in self.doc.layers:
                    if not layer.visible or (only_selected and layer.identity not in selected):continue
                    if layer.identity==state['identity']:
                        after_active=True;active_visible=True
                        continue
                    target=overlay if after_active else underlay
                    composite_mapped(target,layer.pixels,
                        (layer.x,layer.y,layer.x+layer.pixels.width,layer.y+layer.pixels.height),layer.opacity)
                state['preview_underlay']=underlay;state['preview_overlay']=overlay
                state['preview_active_visible']=active_visible;state['preview_composite_key']=cache_key
            image=state['preview_underlay'].copy()
            if state['preview_active_visible']:
                base=state['source'].get('base')
                if base is not None:
                    layer=state['source']['layer']
                    base_key=(id(base),layer.x,layer.y,layer.opacity,box,output_size)
                    if state.get('preview_active_base_key')!=base_key:
                        active_base=Image.new('RGBA',output_size)
                        composite_mapped(active_base,base,
                            (layer.x,layer.y,layer.x+base.width,layer.y+base.height),layer.opacity)
                        state['preview_active_base']=active_base
                        state['preview_active_base_key']=base_key
                    image.alpha_composite(state['preview_active_base'])
                composite_mapped(image,candidate.pixels,result[2],candidate.opacity)
            image.alpha_composite(state['preview_overlay'])
            return image,(left,top),True

        def composite_layer(target,layer):
            x0=max(left,layer.x);y0=max(top,layer.y)
            x1=min(right,layer.x+layer.pixels.width);y1=min(bottom,layer.y+layer.pixels.height)
            if x1<=x0 or y1<=y0:return
            source_box=(x0-layer.x,y0-layer.y,x1-layer.x,y1-layer.y)
            source=(layer.pixels if source_box==(0,0,*layer.pixels.size)
                    else layer.pixels.crop(source_box))
            if layer.opacity<100:
                if source is layer.pixels:source=source.copy()
                source.putalpha(source.getchannel('A').point(lambda alpha:round(alpha*layer.opacity/100)))
            target.alpha_composite(source,(x0-left,y0-top))

        if region_size[0]*region_size[1]>FREE_TRANSFORM_PREVIEW_CACHE_MAX_PIXELS:
            # Keep memory bounded for very large fit-to-window documents. The
            # viewport result is composed once, without retaining two more canvases.
            state.pop('preview_composite_key',None)
            state.pop('preview_underlay',None);state.pop('preview_overlay',None)
            image=Image.new('RGBA',region_size);selected=set(selected_ids)
            for layer in self.doc.layers:
                if not layer.visible or (only_selected and layer.identity not in selected):continue
                composite_layer(image,candidate if layer.identity==state['identity'] else layer)
            return image,(left,top)

        cache_key=(id(self.doc),self.doc.composition_revision,box,only_selected,
                   getattr(self,'selected_layer_revision',None) if only_selected else None,selected_ids)
        if state.get('preview_composite_key')!=cache_key:
            underlay=Image.new('RGBA',region_size);overlay=Image.new('RGBA',region_size)
            after_active=False;active_visible=False;selected=set(selected_ids)
            for layer in self.doc.layers:
                if not layer.visible or (only_selected and layer.identity not in selected):continue
                if layer.identity==state['identity']:
                    after_active=True;active_visible=True
                    continue
                composite_layer(overlay if after_active else underlay,layer)
            state['preview_underlay']=underlay;state['preview_overlay']=overlay
            state['preview_active_visible']=active_visible;state['preview_composite_key']=cache_key
        image=state['preview_underlay'].copy()
        if state['preview_active_visible']:composite_layer(image,candidate)
        image.alpha_composite(state['preview_overlay'])
        return image,(left,top)

    def draw_free_transform(self):
        self.canvas.delete('free_transform')
        frame=self.free_transform_geometry()
        if frame is None:return
        state=self.free_transform_state
        def screen(point):return self.ox+point[0]*self.scale,self.oy+point[1]*self.scale
        points=list(map(screen,frame['points']));cx,cy=screen(frame['center'])
        border=[points[index] for index in (0,2,7,5,0)]
        self.canvas.create_line(*[value for point in border for value in point],fill='#69baff',width=2,tags=('render_overlay','free_transform'))
        hover=state.get('hover');edges=hover[1] if hover and hover[0]=='resize' else ()
        for edge,indices in [(0,(0,5)),(1,(0,2)),(2,(2,7)),(3,(5,7))]:
            if edge in edges:self.canvas.create_line(*points[indices[0]],*points[indices[1]],fill='#ffd64d',width=4,tags=('render_overlay','free_transform'))
        for x,y in points:
            self.canvas.create_rectangle(x-4,y-4,x+4,y+4, fill='white', outline='#1769aa', tags=('render_overlay','free_transform'))
        top=points[1];rx,ry=screen(frame['world'](0,-frame['height']/2-25/max(self.scale,.001)))
        self.canvas.create_line(*top,rx,ry,fill='#69baff',tags=('render_overlay','free_transform'))
        self.canvas.create_oval(rx-5,ry-5,rx+5,ry+5,fill='#ffd64d',tags=('render_overlay','free_transform'))
        self.canvas.create_line(cx-7,cy,cx+7,cy,fill='#ffd64d',tags=('render_overlay','free_transform'))
        self.canvas.create_line(cx,cy-7,cx,cy+7,fill='#ffd64d',tags=('render_overlay','free_transform'))

    def free_transform_geometry(self):
        state=getattr(self,'free_transform_state',None)
        if state is None:return None
        try:
            frame=frame_geometry(tuple(var.get() for var in state['vars']),state['source']['patch'].size)
            if state.get('quad'):
                a,b,c,d=state['quad'];mid=lambda x,y:((x[0]+y[0])/2,(x[1]+y[1])/2)
                frame['points']=[a,mid(a,b),b,mid(a,d),mid(b,c),d,mid(d,c),c]
            return frame
        except (ValueError,tk.TclError):return None

    def free_transform_hit(self,event):
        frame=self.free_transform_geometry()
        if frame is None:return None,()
        try:snap=max(4,min(30,self.free_transform_state['snap'].get()))
        except tk.TclError:snap=12
        if self.free_transform_state.get('quad'):
            import cv2,numpy as np
            point=self.point(event,bounded=False);quad=self.free_transform_state['quad'];radius=snap/max(self.scale,.001)
            for index,edges in enumerate(((0,1),(2,1),(2,3),(0,3))):
                if math.dist(point,quad[index])<=radius:return 'resize',edges
            for i,edge in enumerate((1,2,3,0)):
                a,b=quad[i],quad[(i+1)%4];dx,dy=b[0]-a[0],b[1]-a[1];t=max(0,min(1,((point[0]-a[0])*dx+(point[1]-a[1])*dy)/max(.0001,dx*dx+dy*dy)))
                if math.dist(point,(a[0]+t*dx,a[1]+t*dy))<=radius:return 'resize',(edge,)
            distance=cv2.pointPolygonTest(np.asarray(quad,dtype=np.float32),point,True)
            return ('move',()) if distance>=0 else ('rotate',()) if distance>=-(snap+20)/max(self.scale,.001) else (None,())
        return hit_frame(frame,self.point(event,bounded=False),self.scale,snap)

    def free_transform_hover(self,event=None):
        state=getattr(self,'free_transform_state',None)
        if not state:return
        if event is not None:state['hover']=self.free_transform_hit(event)
        hit=state['hover'];self.canvas.delete('transform_cursor')
        mode,edges=hit if hit else (None,())
        cursor='fleur' if mode=='move' else 'exchange' if mode=='rotate' else 'arrow'
        if mode=='resize':
            angle=state['vars'][4].get()+(0 if len(edges)==1 and edges[0]%2==0 else 90 if len(edges)==1 else 45 if edges in ((0,1),(2,3)) else 135)
            cursor=('sb_h_double_arrow','size_nw_se','sb_v_double_arrow','size_ne_sw')[round(angle/45)%4]
        try:self.canvas.configure(cursor=cursor)
        except tk.TclError:self.canvas.configure(cursor='sizing' if mode=='resize' else 'crosshair')
        self.draw_free_transform()
        if mode=='rotate' and event is not None:
            x,y=self.canvas.canvasx(event.x)+17,self.canvas.canvasy(event.y)-17
            self.canvas.create_arc(x-9,y-9,x+9,y+9,start=35,extent=285,style='arc',outline='#ffd64d',width=2,tags='transform_cursor')
            self.canvas.create_line(x+7,y-5,x+9,y+1,x+3,y-1,fill='#ffd64d',width=2,tags='transform_cursor')

    def free_transform_press(self, event):
        state = self.free_transform_state; point = self.point(event, bounded=False)
        if state is None or state.get('applying') or self.free_transform_geometry() is None:return
        mode,edges=self.free_transform_hit(event)
        if mode is None:return
        state['hover']=(mode,edges);self.free_transform_hover()
        state['drag'] = dict(start=point, values=tuple(v.get() for v in state['vars']), mode=mode, edges=edges)
        frame=self.free_transform_geometry();state['drag']['quad']=[frame['points'][i] for i in (0,2,7,5)]

    def free_transform_drag(self, event):
        state = getattr(self, 'free_transform_state', None)
        if not state or state.get('applying') or not state['drag']: return
        drag = state['drag']; point = self.point(event, bounded=False)
        values = list(drag['values']); dx,dy = point[0]-drag['start'][0],point[1]-drag['start'][1]
        if drag['mode']=='resize' and (event.state&4 or state['distort'].get()):
            quad=list(drag['quad']);edges=drag['edges'];mapping={(0,1):0,(2,1):1,(2,3):2,(0,3):3}
            indices=[mapping[edges]] if len(edges)==2 else {0:[0,3],1:[0,1],2:[1,2],3:[2,3]}[edges[0]]
            if event.state&1:
                if edges[0] in (0,2):dx=0
                else:dy=0
            for index in indices:quad[index]=(quad[index][0]+dx,quad[index][1]+dy)
            if event.state&ALT_MASK and event.state&1 and len(indices)==1:
                opposite=(indices[0]+2)%4;quad[opposite]=(quad[opposite][0]-dx,quad[opposite][1]-dy)
            state['quad']=quad;state['quad_values']=tuple(v.get() for v in state['vars']);self.schedule();return
        if drag['mode']=='move': values[0]+=dx; values[1]+=dy
        elif drag['mode']=='rotate':
            cx,cy=values[:2]
            a=math.atan2(point[1]-cy,point[0]-cx)-math.atan2(drag['start'][1]-cy,drag['start'][0]-cx)
            values[4]+=math.degrees(a)
            if event.state & 1: values[4]=round(values[4]/15)*15
        else:
            edges=drag['edges']
            proportional=(len(edges)==2 and state['proportions'].get()) ^ bool(event.state&1)
            values=resize_frame(values,state['source']['patch'].size,edges,(dx,dy),centered=bool(event.state&ALT_MASK),proportional=proportional)
        if state.get('quad'):
            old=drag['values'];quad=[]
            for x,y in drag['quad']:
                x,y=rotate(x-old[0],y-old[1],-old[4]);x*=values[2]/old[2];y*=values[3]/old[3];x,y=rotate(x,y,values[4]);quad.append((x+values[0],y+values[1]))
            state['quad']=quad
            state['quad_values']=tuple(round(v,3) for v in values)
        for var,value in zip(state['vars'],values): var.set(round(value,3))
        self.schedule()

    def apply_free_transform(self):
        state=getattr(self,'free_transform_state',None)
        if state is None or self.busy or state.get('applying'):return False
        try:
            values=tuple(float(var.get()) for var in state['vars'])
            quad=tuple(tuple(map(float,point)) for point in self.sync_free_transform_quad(state,values)) if state.get('quad') else ()
        except (TypeError,ValueError,tk.TclError) as error:
            self.status.set(str(error));return False
        document=state['doc'];source=state['source'];document_id=id(document)
        revision=state['revision'];identity=state['identity'];state_id=id(state)
        snapshot=(values,quad);canvas_size=document.size

        def render_full_quality():
            try:
                if quad:
                    result=distorted_layer(source,quad,canvas_size)
                else:
                    result=transformed_layer(source,values[:2],(values[2]/100,values[3]/100),
                                             values[4],canvas_size)
                candidate,selected,bounds=result
                return ('transform_apply',state_id,document_id,revision,identity,snapshot,
                        candidate,selected,bounds)
            except Exception as error:
                return ('transform_apply_failed',state_id,str(error))

        state['applying']=True
        if not self.run_job(render_full_quality,'Calcolo trasformazione ad alta qualità…'):
            state['applying']=False;return False
        try:state['window'].attributes('-disabled',True)
        except (AttributeError,tk.TclError):pass
        return True

    def finish_free_transform_apply(self,state_id,document_id,revision,identity,snapshot,
                                    candidate,selected):
        state=getattr(self,'free_transform_state',None)
        if state is None or id(state)!=state_id:return False
        current_document=self.doc
        try:
            values=tuple(float(var.get()) for var in state['vars'])
            quad=tuple(tuple(map(float,point)) for point in state['quad']) if state.get('quad') else ()
            current_snapshot=(values,quad)
        except (TypeError,ValueError,tk.TclError):
            current_snapshot=None
        valid=(current_document is state['doc'] and id(current_document)==document_id and
               current_document.revision==revision and current_document.layer.identity==identity and
               state.get('revision')==revision and state.get('identity')==identity and
               current_snapshot==snapshot)
        if not valid:
            try:state['window'].attributes('-disabled',False)
            except (AttributeError,tk.TclError):pass
            state['applying']=False
            self.status.set('La trasformazione è cambiata durante il calcolo. Premi Applica di nuovo.')
            return False
        original=state['source']['layer']
        if candidate.pixels is original.pixels and (candidate.x,candidate.y)==(original.x,original.y):
            self.cancel_free_transform();return True
        def apply():
            maps=dict(self.selection_maps); owner=self.selection_owner
            self.doc.checkpoint()
            self.doc.layers[self.doc.active]=candidate
            if state['selection'] is not None:
                self.doc.selection=selected
                if self.independent_selection.get(): self.selection_maps[candidate.identity]=selected
            self.doc.changed()
            stack=getattr(self,'layer_transform_undo_stack',[])
            stack.append((id(self.doc),id(self.doc.history[-1]),maps,owner)); self.layer_transform_undo_stack=stack[-12:]
            self.ai_mask=self.ai_layer=None; self.preview_ai.set(False)
        self.cancel_free_transform(redraw=False)
        self.action(apply, 'Trasformazione applicata. Ctrl+Z annulla; Ctrl+Y ripristina.')
        return True

    def cancel_free_transform(self, redraw=True):
        state = getattr(self, 'free_transform_state', None)
        self.free_transform_state=None
        if state is not None:
            state['window'].destroy()
            self.canvas.delete('free_transform')
            self.canvas.delete('transform_cursor');self.canvas.configure(cursor='')
            if self.tool.get()=='Trasforma': self.tool.set('Sposta livello'); self.tool_caption.set('Sposta livello')
            if redraw: self.render(); self.status.set('Trasformazione annullata. Immagine invariata.')
