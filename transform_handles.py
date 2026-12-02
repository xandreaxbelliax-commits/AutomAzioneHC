"""Rotated transform frame geometry and resizing around the opposite handle."""
import math

def rotate(x,y,angle):
    c,s=math.cos(math.radians(angle)),math.sin(math.radians(angle))
    return c*x-s*y,s*x+c*y

def frame_geometry(values,size):
    cx,cy,sx,sy,angle=values
    w,h=size[0]*sx/100,size[1]*sy/100
    if not all(math.isfinite(value) for value in values) or min(w,h)<=0:raise ValueError('Dimensioni positive richieste.')
    def world(x,y):
        x,y=rotate(x,y,angle);return cx+x,cy+y
    points=[world(x,y) for x,y in [(-w/2,-h/2),(0,-h/2),(w/2,-h/2),(-w/2,0),(w/2,0),(-w/2,h/2),(0,h/2),(w/2,h/2)]]
    return dict(center=(cx,cy),width=w,height=h,angle=angle,points=points,world=world)

def hit_frame(frame,point,scale,snap=12):
    scale=max(scale,.001);radius=snap/scale
    x,y=rotate(point[0]-frame['center'][0],point[1]-frame['center'][1],-frame['angle'])
    w,h=frame['width']/2,frame['height']/2
    if math.hypot(x,y+h+25/scale)<=10/scale:return 'rotate',()
    corners=[(-w,-h,(0,1)),(w,-h,(2,1)),(-w,h,(0,3)),(w,h,(2,3))]
    for px,py,edges in corners:
        if math.hypot(x-px,y-py)<=radius:return 'resize',edges
    candidates=[]
    if -h-radius<=y<=h+radius:candidates.extend([(abs(x+w),(0,)),(abs(x-w),(2,))])
    if -w-radius<=x<=w+radius:candidates.extend([(abs(y+h),(1,)),(abs(y-h),(3,))])
    if candidates:
        distance,edges=min(candidates)
        if distance<=radius:return 'resize',edges
    if -w<=x<=w and -h<=y<=h:return 'move',()
    distance=math.hypot(max(abs(x)-w,0),max(abs(y)-h,0))
    return ('rotate',()) if distance<=(snap+20)/scale else (None,())

def resize_frame(values,size,edges,delta,centered=False,proportional=False):
    values=list(values);w,h=size[0]*values[2]/100,size[1]*values[3]/100
    dx,dy=rotate(*delta,-values[4]);multiple=2 if centered else 1
    horizontal=0 in edges or 2 in edges;vertical=1 in edges or 3 in edges
    signx=-1 if 0 in edges else 1;signy=-1 if 1 in edges else 1
    fx=max(.001,1+multiple*dx*signx/w) if horizontal else 1
    fy=max(.001,1+multiple*dy*signy/h) if vertical else 1
    if proportional:
        factor=max(.001,1+multiple*(dx*signx*w+dy*signy*h)/(w*w+h*h)) if horizontal and vertical else fx if horizontal else fy
        fx=fy=factor
    if not centered:
        offset=rotate(signx*w*(fx-1)/2 if horizontal else 0,signy*h*(fy-1)/2 if vertical else 0,values[4])
        values[0]+=offset[0];values[1]+=offset[1]
    values[2]*=fx;values[3]*=fy
    return values
