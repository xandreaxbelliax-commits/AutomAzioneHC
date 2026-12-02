"""Numba-accelerated, coverage-identical polygon rasterization for the lasso."""
import math

import numpy as np
from numba import njit


@njit(cache=True, nogil=True)
def _rasterize_edges(edges, x0, y0, width, height):
    factor=8
    output=np.zeros((height,width),dtype=np.uint8)
    edge_count=edges.shape[0]
    for tile_top in range(0,height,32):
        tile_height=min(32,height-tile_top)
        tile_bottom=y0+tile_top+tile_height
        delta=np.zeros((tile_height,width+1),dtype=np.int32)
        partial=np.zeros((tile_height,width+1),dtype=np.int32)
        active=np.empty(edge_count,dtype=np.int32)
        active_count=0
        for index in range(edge_count):
            ay=edges[index,1];by=edges[index,3]
            if min(ay,by)<tile_bottom and max(ay,by)>y0+tile_top:
                active[active_count]=index
                active_count+=1
        intersections=np.empty(active_count,dtype=np.float64)
        for subrow in range(tile_height*factor):
            scan_y=y0+tile_top+(subrow+.5)/factor
            count=0
            for active_index in range(active_count):
                index=active[active_index]
                ax=edges[index,0];ay=edges[index,1]
                bx=edges[index,2];by=edges[index,3]
                if ((ay<=scan_y and scan_y<by) or (by<=scan_y and scan_y<ay)):
                    intersections[count]=ax+(scan_y-ay)*(bx-ax)/(by-ay)
                    count+=1
            if count<2:
                continue
            xs=np.sort(intersections[:count])
            row=subrow//factor
            for pair in range(0,(count//2)*2,2):
                lo=math.ceil((xs[pair]-x0)*factor-.5)
                hi=math.ceil((xs[pair+1]-x0)*factor-.5)
                if lo<0:lo=0
                if hi>width*factor:hi=width*factor
                if hi<=lo:
                    continue
                lp=lo//factor;lm=lo%factor
                hp=hi//factor;hm=hi%factor
                if lp==hp:
                    partial[row,lp]+=hi-lo
                else:
                    partial[row,lp]+=factor-lm
                    partial[row,hp]+=hm
                    delta[row,lp+1]+=factor
                    delta[row,hp]-=factor
        for row in range(tile_height):
            running=0
            for column in range(width):
                running+=delta[row,column]
                coverage=running+partial[row,column]
                output[tile_top+row,column]=np.uint8(np.rint(coverage*(255.0/(factor*factor))))
    return output


def rasterize_polygon(points,bounds):
    """Return the same 8×8 antialiased coverage as editor.polygon_selection."""
    x0,y0,x1,y1=map(int,bounds)
    vertices=np.asarray(points,dtype=np.float64)
    ends=np.roll(vertices,-1,axis=0)
    edges=np.column_stack((vertices,ends))
    edges=edges[edges[:,1]!=edges[:,3]]
    return _rasterize_edges(edges,x0,y0,x1-x0,y1-y0)


def warm_polygon_rasterizer():
    """Compile the Numba signature without waiting for the first lasso stroke."""
    rasterize_polygon(((1.25,1.25),(6.5,1.5),(6.25,6.5),(1.5,6.0)),(0,0,8,8))
