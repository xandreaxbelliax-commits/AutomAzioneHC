"""Angular constraints and the provisional segment of the polygonal lasso."""
import math
import tkinter as tk
from lasso_modes import is_lasso_tool


def constrain_point(anchor,point,step,*,minimum=15):
    step=float(step)
    if not math.isfinite(step) or not minimum<=step<=90:raise ValueError('Passo angolare: da 15° a 90°.')
    dx,dy=point[0]-anchor[0],point[1]-anchor[1]
    if not dx and not dy:return tuple(anchor)
    angle=math.degrees(math.atan2(dy,dx))%360
    directions=[index*step for index in range(math.ceil(360/step))]
    snapped=min(directions,key=lambda value:abs((angle-value+180)%360-180))
    radians=math.radians(snapped);cx,cy=math.cos(radians),math.sin(radians)
    distance=max(0,dx*cx+dy*cy)
    x,y=distance*cx,distance*cy
    return (anchor[0]+(0 if abs(x)<1e-10 else x),anchor[1]+(0 if abs(y)<1e-10 else y))


class LassoAngleUI:
    def lasso_angle_active(self):
        return is_lasso_tool(self.tool.get()) and getattr(self,'lasso_key_space',False)

    def angle_lasso_point(self,point,anchor=None):
        if anchor is None:anchor=self.lasso_points[-1] if self.lasso_points else None
        if anchor is None:return point
        try:step=self.lasso_angle_step.get()
        except (AttributeError,tk.TclError):step=45
        return constrain_point(anchor,point,step)

    def draw_lasso_preview(self):
        if not hasattr(self,'canvas'):return
        self.canvas.delete('lasso_preview')
        if (not is_lasso_tool(self.tool.get()) or self.doc is None or self.busy
                or self.cursor_position is None or not hasattr(self,'scale')
                or self.root.grab_current() is not None):return
        x,y=self.cursor_position
        point=((self.canvas.canvasx(x)-self.ox)/self.scale,(self.canvas.canvasy(y)-self.oy)/self.scale)
        angle=self.lasso_angle_active()
        dragging=getattr(self,'lasso_angle_drag',None)
        anchor=(dragging['anchor'] if angle and dragging and self.lasso_dragging
                else self.lasso_points[-1] if self.lasso_points else None)
        if angle:
            target=self.angle_lasso_point(point,anchor)
            self.lasso_magnet_target=None;hit=False
        else:
            route,hit=self.lasso_trace_points(point,self.cursor_modifier_state,return_hit=True)
            target=route[-1] if route else point
        if anchor is None or target==anchor or self.lasso_edit_drag is not None:return
        valid=not (self.lasso_is_magnetic(self.cursor_modifier_state)
                   and self.lasso_magnet_only_append.get() and not hit)
        color={'subtract':'#ff4242','add':'#4285ff'}.get(self.lasso_mode,'#21da86') if valid else '#999999'
        ax,ay=self.ox+anchor[0]*self.scale,self.oy+anchor[1]*self.scale
        bx,by=self.ox+target[0]*self.scale,self.oy+target[1]*self.scale
        self.canvas.create_line(ax,ay,bx,by,fill='#111111',width=4,dash=(6,4),tags=('render_overlay','lasso_preview'))
        self.canvas.create_line(ax,ay,bx,by,fill=color,width=2,dash=(6,4),tags=('render_overlay','lasso_preview','lasso_preview_line'))
        self.canvas.create_oval(bx-4,by-4,bx+4,by+4,outline=color,width=2,tags=('render_overlay','lasso_preview'))
        if angle:
            degrees=math.degrees(math.atan2(-(target[1]-anchor[1]),target[0]-anchor[0]))%360
            text=f'{degrees:.0f}°'
            self.canvas.create_text(bx+12,by-12,text=text,anchor='sw',fill='#111111',font=('Segoe UI',10,'bold'),tags=('render_overlay','lasso_preview'))
            self.canvas.create_text(bx+11,by-13,text=text,anchor='sw',fill='#ffd24a',font=('Segoe UI',10,'bold'),tags=('render_overlay','lasso_preview'))
        elif not valid:
            self.canvas.create_text(bx+10,by-10,text='Nessun aggancio',anchor='sw',fill=color,tags=('render_overlay','lasso_preview'))

    def update_lasso_angle_drag(self,event):
        drag=getattr(self,'lasso_angle_drag',None)
        if drag is None or drag['document']!=(id(self.doc),self.doc.revision):return
        point=self.angle_lasso_point(self.point(event,bounded=False),drag['anchor'])
        if point==drag['anchor']:return
        index=drag['index']
        if index is None:
            self.lasso_checkpoint(append=True);self.append_lasso_point(point)
            drag['index']=len(self.lasso_points)-1
        elif index<len(self.lasso_points):
            self.invalidate_lasso_path();self.lasso_points[index]=point
        self.draw_lasso_trace()
