"""Provisional straight sections of a brush stroke."""
import math
import tkinter as tk
from tkinter import ttk
from lasso_angles import constrain_point


def straighten(points,amount):
    # Interpolate towards the chord using distance, independent of input speed.
    if len(points)<3 or amount<=100:return points
    import numpy as np
    path=np.asarray(points,dtype=float)
    lengths=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    if lengths[-1]<1e-6:return points
    chord=path[0]+(path[-1]-path[0])*(lengths/lengths[-1])[:,None]
    strength=min(1,(amount-100)/400)
    result=chord+(path-chord)*(.01+.99*(1-strength)**2)
    result[0],result[-1]=path[0],path[-1]
    return list(map(tuple,result))


class BrushLineUI:
    def guide_stabilized(self,event):
        segment=getattr(self,'segment_drag',None)
        if not segment and not getattr(self,'paint_stroke',None):return False
        if self.tool.get() not in ('Pennello','Gomma') or self.brush_stabilization.get()<=100:return False
        anchor=segment[3][-1] if segment else self.last_point
        if anchor is None:return False
        p=self.point(event,bounded=not segment)
        if p is None:return True
        self.cursor_position=(event.x,event.y)
        if not getattr(self,'steady_path',None):self.steady_path=[anchor]
        if math.dist(p,self.steady_path[-1])>.1:self.steady_path.append(p)
        step=max(1,len(self.steady_path)//256)
        pts=straighten(self.steady_path[:-1:step]+self.steady_path[-1:],self.brush_stabilization.get())
        coords=[v for x,y in pts for v in (self.ox+x*self.scale,self.oy+y*self.scale)]
        self.canvas.delete('steady_trace')
        if len(coords)>=4:
            for width,color in ((3,'black'),(1,'white')):
                self.canvas.create_line(*coords,width=width,fill=color,tags='steady_trace')
        self.draw_brush_cursor()
        return True

    def flush_stabilized(self,endpoint=None):
        path=getattr(self,'steady_path',None)
        if not path:return
        self.steady_path=None
        self.canvas.delete('steady_trace')
        if endpoint is not None and endpoint!=path[-1]:path.append(endpoint)
        points=straighten(path,self.brush_stabilization.get())
        if getattr(self,'segment_drag',None):
            self.segment_drag[3].extend(points[1:])
        elif self.doc and self.paint_stroke==(id(self.doc),self.doc.layer.identity):
            from editor import stabilize_brush_point
            from brush_dynamics import smooth
            for raw in points[1:-1]:
                p=stabilize_brush_point(self.last_point,raw,100)
                p=smooth(self.last_point,p,self.brush_curve.get())
                if math.dist(self.last_point,p)<.35:continue
                self.paint_at(p,previous=self.last_point)
                self.last_point=p
            if math.dist(self.last_point,points[-1])>.01:
                self.paint_at(points[-1],previous=self.last_point)
            self.last_point=self.paint_smoothed_point=points[-1]
            self.schedule()

    def build_line_options(self, parent):
        self.brush_line=None
        self.brush_space=False
        self.line_enabled=tk.BooleanVar(value=True)
        self.line_step=tk.IntVar(value=10)
        row=ttk.Frame(parent)
        row.pack(fill='x')
        ttk.Checkbutton(row,text='Shift · Retta',variable=self.line_enabled,
                        command=self.cancel_brush_line).pack(side='left')
        ttk.Label(row,text='Spazio · Passo °').pack(side='left',padx=4)
        ttk.Spinbox(row,from_=1,to=90,width=4,textvariable=self.line_step).pack(side='left')
        self.line_step.trace_add('write',lambda *_:self.preview_brush_line())

    def cancel_brush_line(self):
        self.brush_space=False
        if getattr(self,'steady_path',None):
            self.steady_path=None
            self.canvas.delete('steady_trace')
        if getattr(self,'brush_line',None):
            self.brush_line=None
            self.canvas.delete('brush_line')
            self.paint_stroke=self.paint_stroke_state=self.last_point=None
            self.segment_drag=None

    def begin_brush_line(self,point,down=False):
        if self.brush_line:return
        self.flush_stabilized()
        segment=getattr(self,'segment_drag',None)
        if segment:point=segment[3][-1]
        elif self.paint_stroke and self.last_point is not None:point=self.last_point
        self.brush_line=dict(anchor=point,raw=point,end=point,down=down or bool(segment or self.paint_stroke),
                             doc=self.doc,layer=self.doc.layer.identity,revision=self.doc.revision)
        self.preview_brush_line()

    def brush_line_key(self,event,pressed):
        if self.tool.get()!='Pennello' or not self.line_enabled.get():return
        if event.keysym=='space':
            self.brush_space=pressed
            self.preview_brush_line()
            return 'break'
        if event.keysym not in ('Shift_L','Shift_R'):return
        if not pressed:
            if self.brush_line:self.commit_brush_line()
            return
        if (self.brush_line or self.doc is None or self.busy or event.state & 4
                or self.doc.layer.lock_pixels or self.free_transform_state is not None):return
        if self.cursor_position is None:return
        x,y=self.cursor_position
        p=((self.canvas.canvasx(x)-self.ox)/self.scale,(self.canvas.canvasy(y)-self.oy)/self.scale)
        if 0<=p[0]<self.doc.size[0] and 0<=p[1]<self.doc.size[1]:
            self.begin_brush_line(p)

    def preview_brush_line(self,event=None):
        state=self.brush_line
        if not state:return
        if event is not None:
            state['raw']=self.point(event,bounded=False)
            self.cursor_position=(event.x,event.y)
        a=state['anchor']
        p=state['raw']
        if self.brush_space:
            try:step=max(1,min(90,self.line_step.get()))
            except tk.TclError:step=10
            p=constrain_point(a,p,step,minimum=1)
        state['end']=p
        canvas=self.canvas
        canvas.delete('brush_line')
        coords=[v for x,y in (a,p) for v in (self.ox+x*self.scale,self.oy+y*self.scale)]
        for width,color in ((3,'black'),(1,'white')):
            canvas.create_line(*coords,width=width,fill=color,tags='brush_line')
        x,y=coords[-2:]
        canvas.create_oval(x-4,y-4,x+4,y+4,fill='#22ddff',outline='black',tags='brush_line')
        if self.brush_space:
            angle=math.degrees(math.atan2(p[1]-a[1],p[0]-a[0]))%360
            canvas.create_text(x+12,y-12,anchor='w',text=f'{angle:.0f}°',fill='#22ddff',tags='brush_line')

    def finish_segment_path(self,points,keep=False):
        import segment_brush
        doc=self.doc
        drag=getattr(self,'segment_drag',None)
        original=drag[4] if drag and len(drag)>4 else None
        before=doc.layer.pixels
        self.segment_drag=None
        self.canvas.delete('segment_trace')
        def draw():
            segment_brush.paint(doc,points,self.brush_segments,self.brush.get(),
                                self.brush_opacity.get(),original,curve=self.brush_curve.get(),effects=self.brush_effects)
        if original is None:self.action(draw)
        else:
            draw()
            self.render()
        if keep:
            self.segment_drag=(doc,doc.layer.identity,doc.revision,points,
                               before if original is None and doc.layer.pixels is not before else original)

    def commit_brush_line(self):
        state=self.brush_line
        if (self.doc is not state['doc'] or self.busy or self.doc.revision!=state['revision']
                or self.doc.layer.identity!=state['layer'] or self.doc.layer.lock_pixels):
            self.cancel_brush_line()
            return
        self.brush_line=None
        self.canvas.delete('brush_line')
        a,p=state['anchor'],state['end']
        if self.brush_segments and self.segment_enabled.get():
            points=self.segment_drag[3] if getattr(self,'segment_drag',None) else [a]
            points.append(p)
            self.finish_segment_path(points,state['down'])
            return
        if math.dist(a,p)>.01:
            if not self.paint_stroke:
                self.doc.checkpoint()
                base=self.doc.layer.pixels
                self.doc.layer.pixels=base.copy()
                self.paint_stroke=(id(self.doc),self.doc.layer.identity)
                self.paint_stroke_state=dict(base=base,coverage={},tile_size=32,spacing_residual=0.,dab_count=0)
                self.preview_ai.set(False)
                self.paint_at(a)
            self.paint_at(p,previous=a)
            self.schedule()
        if state['down']:
            self.last_point=self.paint_smoothed_point=p
            self.line_just_fixed=True
        else:
            from brush_effects import finish
            finish(self)
            self.last_point=self.paint_stroke=self.paint_stroke_state=self.paint_smoothed_point=None
