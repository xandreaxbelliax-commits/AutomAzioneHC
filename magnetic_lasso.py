"""Local edge snapping and short magnetic paths, without scanning the document."""
import heapq,math,sys
import numpy as np
from PIL import Image


def _edge_strength(pixels,color_threshold,opacity_threshold,use_color,use_opacity):
    """Build the exact color/alpha edge score, using preloaded OpenCV when available."""
    cv2=sys.modules.get('cv2')
    if cv2 is not None and not hasattr(cv2,'split'):cv2=None
    alpha=pixels[:,:,3];rgb=pixels[:,:,:3]
    color_change=np.zeros(alpha.shape,dtype=np.uint8);alpha_change=np.zeros_like(color_change)
    if use_color:
        visible_x=(alpha[:,1:]>0)&(alpha[:,:-1]>0)
        visible_y=(alpha[1:]>0)&(alpha[:-1]>0)
        if cv2 is None:
            rgb32=rgb.astype(np.int32)
            color_change[:,1:]=np.where(visible_x,np.max(np.abs(rgb32[:,1:]-rgb32[:,:-1]),axis=2),0)
            color_change[1:]=np.maximum(color_change[1:],np.where(visible_y,np.max(np.abs(rgb32[1:]-rgb32[:-1]),axis=2),0))
        else:
            red,green,blue=cv2.split(rgb)
            dx=cv2.max(cv2.absdiff(red[:,1:],red[:,:-1]),
                       cv2.max(cv2.absdiff(green[:,1:],green[:,:-1]),cv2.absdiff(blue[:,1:],blue[:,:-1])))
            dy=cv2.max(cv2.absdiff(red[1:],red[:-1]),
                       cv2.max(cv2.absdiff(green[1:],green[:-1]),cv2.absdiff(blue[1:],blue[:-1])))
            color_change[:,1:]=np.where(visible_x,dx,0)
            color_change[1:]=np.maximum(color_change[1:],np.where(visible_y,dy,0))
    if use_opacity:
        if cv2 is None:
            alpha32=alpha.astype(np.int16)
            dx=np.abs(alpha32[:,1:]-alpha32[:,:-1]);dy=np.abs(alpha32[1:]-alpha32[:-1])
        else:
            dx=cv2.absdiff(alpha[:,1:],alpha[:,:-1]);dy=cv2.absdiff(alpha[1:],alpha[:-1])
        alpha_change[:,1:]=dx
        alpha_change[1:]=np.maximum(alpha_change[1:],dy)
    color_edges=(color_change>0)&(color_change>=color_threshold)&bool(use_color)
    alpha_edges=(alpha_change>0)&(alpha_change>=opacity_threshold)&bool(use_opacity)
    return np.maximum(np.where(color_edges,color_change,0),np.where(alpha_edges,alpha_change,0)).astype(np.uint8)


def magnetic_trace(image,offset,point,previous=None,radius=12,color_threshold=12,opacity_threshold=12,use_color=True,use_opacity=True,return_hit=False):
    radius=max(2,min(64,int(round(radius))));px,py=point
    use_path=previous is not None and math.dist(point,previous)<=256
    anchor=previous if use_path else point
    x0=math.floor(min(px,anchor[0]))-radius-2;y0=math.floor(min(py,anchor[1]))-radius-2
    x1=math.ceil(max(px,anchor[0]))+radius+3;y1=math.ceil(max(py,anchor[1]))+radius+3
    ox,oy=offset
    color_threshold=max(0,min(255,float(color_threshold)));opacity_threshold=max(0,min(255,float(opacity_threshold)))
    pixels=np.asarray(image.crop((x0-ox,y0-oy,x1-ox,y1-oy)),dtype=np.uint8)
    strength=_edge_strength(pixels,color_threshold,opacity_threshold,use_color,use_opacity)
    yy,xx=np.ogrid[:strength.shape[0],:strength.shape[1]]
    distance=(xx+x0-px)**2+(yy+y0-py)**2
    candidates=(distance<=radius*radius)&(strength>0)
    if not candidates.any():return ([],False) if return_hit else [point]
    # Favor proximity; avoid jumping to a distant strong edge over a nearby one.
    score=np.where(candidates,strength.astype(np.float32)/(1+distance*.35),-1)
    ty,tx=np.unravel_index(score.argmax(),score.shape);target=(float(tx+x0),float(ty+y0))
    if not use_path:return ([target],True) if return_hit else [target]
    sx=max(0,min(strength.shape[1]-1,round(anchor[0]-x0)));sy=max(0,min(strength.shape[0]-1,round(anchor[1]-y0)))
    start=(sx,sy);goal=(int(tx),int(ty))
    if start==goal:return ([target],True) if return_hit else [target]
    cost=1+12*(1-strength.astype(np.float32)/255)**2
    heap=[(math.dist(start,goal),0.,start)];best={start:0.};parent={};visited=0
    moves=[(-1,0,1),(1,0,1),(0,-1,1),(0,1,1),(-1,-1,1.4142),(-1,1,1.4142),(1,-1,1.4142),(1,1,1.4142)]
    while heap and visited<12000:
        _,g,node=heapq.heappop(heap)
        if g!=best.get(node):continue
        if node==goal:break
        visited+=1;x,y=node
        for dx,dy,step in moves:
            nx,ny=x+dx,y+dy
            if not(0<=nx<strength.shape[1] and 0<=ny<strength.shape[0]):continue
            # Local corridor keeps the search close to the actual mouse movement.
            vx,vy=goal[0]-sx,goal[1]-sy;length=vx*vx+vy*vy
            t=max(0,min(1,((nx-sx)*vx+(ny-sy)*vy)/length)) if length else 0
            if (nx-sx-t*vx)**2+(ny-sy-t*vy)**2>(radius*2+3)**2:continue
            candidate=g+step*float(cost[ny,nx]);n=(nx,ny)
            if candidate<best.get(n,float('inf')):
                best[n]=candidate;parent[n]=node;heapq.heappush(heap,(candidate+math.dist(n,goal),candidate,n))
    else:return ([target],True) if return_hit else [target]
    if goal not in parent:return ([target],True) if return_hit else [target]
    route=[goal]
    while route[-1]!=start:route.append(parent[route[-1]])
    route.reverse()
    # Collapse straight runs so magnetic movement does not create thousands of anchors.
    reduced=[];direction=None
    for i,node in enumerate(route):
        current=None if i==0 else (node[0]-route[i-1][0],node[1]-route[i-1][1])
        if i==0 or current!=direction:
            if i>0 and reduced[-1]!=route[i-1]:reduced.append(route[i-1])
            reduced.append(node)
        direction=current
    if reduced[-1]!=goal:reduced.append(goal)
    route=[(float(x+x0),float(y+y0)) for x,y in reduced[1:]] or [target]
    return (route,True) if return_hit else route

