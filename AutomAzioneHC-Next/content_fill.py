"""Exemplar texture reconstruction with strictly unselected opaque donors."""
import cv2
import numpy as np
from PIL import Image

def auto_source_mask(rgb,hole,valid):
    """Choose donor pixels whose local colour and texture resemble the hole edge.

    Inspired by PhotoCraft's public Auto-sampling description (local border
    features plus a coherent sampling region); this is an independent, lighter
    implementation. It falls back when too little source texture remains.
    """
    hole=np.asarray(hole,dtype=bool)
    valid=np.asarray(valid,dtype=bool)&~hole
    height,width=hole.shape
    if not valid.any() or not hole.any(): return valid

    factor=max(1,int(np.ceil(max(height,width)/384)))
    if factor>1:
        size=(max(1,int(np.ceil(width/factor))),max(1,int(np.ceil(height/factor))))
        sample_rgb=cv2.resize(rgb,size,interpolation=cv2.INTER_AREA)
        sample_hole=cv2.resize(np.uint8(hole),size,interpolation=cv2.INTER_NEAREST).astype(bool)
        sample_valid=cv2.resize(np.uint8(valid),size,interpolation=cv2.INTER_AREA)>0
    else:
        sample_rgb=rgb
        sample_hole=hole
        sample_valid=valid
    sh,sw=sample_hole.shape
    if not sample_hole.any(): return valid

    lab=cv2.cvtColor(sample_rgb,cv2.COLOR_RGB2LAB).astype(np.float32)/255.0
    means=cv2.boxFilter(lab,-1,(7,7),normalize=True,borderType=cv2.BORDER_REPLICATE)
    luma=lab.mean(axis=2)
    local_mean=cv2.boxFilter(luma,-1,(7,7),normalize=True,borderType=cv2.BORDER_REPLICATE)
    local_square=cv2.boxFilter(luma*luma,-1,(7,7),normalize=True,borderType=cv2.BORDER_REPLICATE)
    contrast=2.0*np.sqrt(np.maximum(0.0,local_square-local_mean*local_mean))
    features=np.concatenate((means,contrast[:,:,None]),axis=2).reshape(-1,4)

    distance=cv2.distanceTransform(np.uint8(~sample_hole),cv2.DIST_L2,5)
    ring=(~sample_hole)&(distance<=6.0/factor+1.0)&sample_valid
    ring_indices=np.flatnonzero(ring)
    if not len(ring_indices): return valid
    ring_features=features[ring_indices]
    centers_count=min(6,len(ring_indices))
    initial=np.linspace(0,len(ring_indices)-1,centers_count,dtype=np.int64)
    centers=ring_features[initial].copy()
    for _ in range(8):
        distances=((ring_features[:,None,:]-centers[None,:,:])**2).sum(axis=2)
        labels=distances.argmin(axis=1)
        counts=np.bincount(labels,minlength=centers_count)
        sums=np.zeros_like(centers)
        np.add.at(sums,labels,ring_features)
        occupied=counts>0
        centers[occupied]=sums[occupied]/counts[occupied,None]

    ring_distance=np.sqrt(((ring_features[:,None,:]-centers[None,:,:])**2).sum(axis=2).min(axis=1))
    tolerance=max(float(np.quantile(ring_distance,0.9))*1.6,0.03)
    candidate=np.zeros(sw*sh,dtype=bool)
    for start in range(0,len(features),65536):
        block=features[start:start+65536]
        nearest=((block[:,None,:]-centers[None,:,:])**2).sum(axis=2).min(axis=1)
        candidate[start:start+len(block)]=nearest<=tolerance*tolerance
    candidate=candidate.reshape(sh,sw)&sample_valid&~sample_hole
    candidate[ring]=True

    # Retain only regions connected to the selection's immediate context.
    component_count,components=cv2.connectedComponents(np.uint8(candidate),8)
    if component_count>1:
        touches=cv2.dilate(np.uint8(sample_hole),np.ones((3,3),np.uint8))>0
        nearby=np.unique(components[touches&candidate])
        nearby=nearby[nearby>0]
        if len(nearby): candidate=np.isin(components,nearby)

    required=max(2*int(sample_hole.sum()),64)
    if int(candidate.sum())<required: return valid
    source=cv2.resize(np.uint8(candidate),(width,height),interpolation=cv2.INTER_NEAREST)>0
    source &= valid
    if int(source.sum())<max(2*int(hole.sum()),64): return valid
    return source

def photocraft_auto_source_mask(rgb,hole,valid):
    """Select a coherent Auto sampling region with a contrast-sensitive grid cut.

    The feature model and energy follow the public PhotoCraft Auto-sampling design:
    local colour/contrast around the hole, a small set of boundary clusters, then
    a graph cut whose smoothness weakens across image edges. The actual cut uses
    SciPy's sparse max-flow implementation rather than PhotoCraft's native solver.
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import breadth_first_order, maximum_flow

    hole=np.asarray(hole,dtype=bool)
    valid=np.asarray(valid,dtype=bool)&~hole
    height,width=hole.shape
    if not hole.any() or not valid.any(): return valid

    factor=max(1,int(np.ceil(max(height,width)/384)))
    if factor>1:
        sample_size=(max(1,int(np.ceil(width/factor))),max(1,int(np.ceil(height/factor))))
        sample_rgb=cv2.resize(rgb,sample_size,interpolation=cv2.INTER_AREA)
        sample_hole=cv2.resize(np.uint8(hole),sample_size,interpolation=cv2.INTER_AREA)>0
        sample_valid=cv2.resize(np.uint8(valid),sample_size,interpolation=cv2.INTER_AREA)>0
    else:
        sample_rgb=rgb
        sample_hole=hole
        sample_valid=valid
    sh,sw=sample_hole.shape
    if not sample_hole.any(): return valid

    color=sample_rgb.astype(np.float32)/255.0
    means=cv2.boxFilter(color,-1,(7,7),normalize=True,borderType=cv2.BORDER_REPLICATE)
    luma=color.mean(axis=2)
    local_mean=cv2.boxFilter(luma,-1,(7,7),normalize=True,borderType=cv2.BORDER_REPLICATE)
    local_square=cv2.boxFilter(luma*luma,-1,(7,7),normalize=True,borderType=cv2.BORDER_REPLICATE)
    contrast=2.0*np.sqrt(np.maximum(0.0,local_square-local_mean*local_mean))
    features=np.concatenate((means,contrast[:,:,None]),axis=2)

    distance=cv2.distanceTransform(np.uint8(~sample_hole),cv2.DIST_L2,5)
    ring=(~sample_hole)&(distance<=6.0/factor+1.0)&sample_valid
    ring_indices=np.flatnonzero(ring)
    if not len(ring_indices): return valid
    flat_features=features.reshape(-1,4)
    ring_features=flat_features[ring_indices]
    center_count=min(6,len(ring_indices))
    initial=np.linspace(0,len(ring_indices)-1,center_count,dtype=np.int64)
    centers=ring_features[initial].copy()
    for _ in range(8):
        distances=((ring_features[:,None,:]-centers[None,:,:])**2).sum(axis=2)
        labels=distances.argmin(axis=1)
        counts=np.bincount(labels,minlength=center_count)
        sums=np.zeros_like(centers)
        np.add.at(sums,labels,ring_features)
        occupied=counts>0
        centers[occupied]=sums[occupied]/counts[occupied,None]
    ring_distance=np.sqrt(((ring_features[:,None,:]-centers[None,:,:])**2).sum(axis=2).min(axis=1))
    tolerance=max(float(np.quantile(ring_distance,0.9))*1.6,0.03)

    nearest=np.empty(sh*sw,dtype=np.float32)
    for start in range(0,len(flat_features),65536):
        block=flat_features[start:start+65536]
        nearest[start:start+len(block)]=np.sqrt(((block[:,None,:]-centers[None,:,:])**2).sum(axis=2).min(axis=1))
    cost_fg=np.minimum((nearest.reshape(sh,sw)/tolerance)**2,256.0)
    cost_bg=np.ones((sh,sw),dtype=np.float32)

    # Keep the immediate surroundings fixed in the sampled region. For long,
    # thin selections preserve a band proportional to their thickness.
    inside=cv2.distanceTransform(np.uint8(sample_hole),cv2.DIST_L2,5)
    thickness=2.0*float(inside[sample_hole].max(initial=0.0))
    ys,xs=np.nonzero(sample_hole)
    extent=max(int(xs.max()-xs.min()+1),int(ys.max()-ys.min()+1))
    keep=max(thickness,1.5) if 4.0*thickness<=extent else 1.5
    fixed_fg=sample_hole|(distance<=keep)
    fixed_bg=(~sample_valid)&~sample_hole
    sampled_donors=sample_valid&~sample_hole
    near_context=(nearest.reshape(sh,sw)<=tolerance)&sampled_donors
    # If every possible donor already fits the boundary model and there are no
    # voids to constrain, PhotoCraft's unary terms prefer the full region; the
    # positive pairwise costs cannot make a smaller cut better. Skip max-flow.
    if sampled_donors.any() and not fixed_bg.any() and np.all(near_context[sampled_donors]):
        return valid
    free=~(fixed_fg|fixed_bg)
    if not free.any(): return valid

    ids=np.full((sh,sw),-1,dtype=np.int32)
    ids[free]=np.arange(int(free.sum()),dtype=np.int32)
    node_count=int(free.sum())
    terminal_fg=cost_fg[free].copy()
    terminal_bg=cost_bg[free].copy()
    edge_rows=[];edge_cols=[];edge_caps=[]
    directions=((0,1,1.0),(1,0,1.0),(1,1,1.41421356237),(-1,1,1.41421356237))

    for dy,dx,length in directions:
        y0=max(0,-dy);y1=min(sh,sh-dy)
        x0=max(0,-dx);x1=min(sw,sw-dx)
        py=slice(y0,y1);px=slice(x0,x1)
        qy=slice(y0+dy,y1+dy);qx=slice(x0+dx,x1+dx)
        p_free=free[py,px];q_free=free[qy,qx]
        if not p_free.any() and not q_free.any(): continue
        difference=means[py,px]-means[qy,qx]
        squared=np.sum(difference*difference,axis=2)
        weight=(8.0*np.exp(-squared/(2.0*0.05*0.05))+0.05)/length
        p_fg=fixed_fg[py,px];q_fg=fixed_fg[qy,qx]
        p_bg=fixed_bg[py,px];q_bg=fixed_bg[qy,qx]

        both=p_free&q_free
        if both.any():
            a=ids[py,px][both].astype(np.int64)+1
            b=ids[qy,qx][both].astype(np.int64)+1
            caps=weight[both]
            edge_rows.extend((a,b));edge_cols.extend((b,a));edge_caps.extend((caps,caps))
        if (p_free&q_fg).any(): terminal_bg[ids[py,px][p_free&q_fg]]+=weight[p_free&q_fg]
        if (p_free&q_bg).any(): terminal_fg[ids[py,px][p_free&q_bg]]+=weight[p_free&q_bg]
        if (p_fg&q_free).any(): terminal_bg[ids[qy,qx][p_fg&q_free]]+=weight[p_fg&q_free]
        if (p_bg&q_free).any(): terminal_fg[ids[qy,qx][p_bg&q_free]]+=weight[p_bg&q_free]

    # Quantise the floating-point energy for SciPy's integer-capacity solver.
    total=float(terminal_bg.sum()+terminal_fg.sum()+sum(float(c.sum()) for c in edge_caps))
    scale=max(1,min(20,int(1_000_000_000/max(total,1.0))))
    node_ids=np.arange(node_count,dtype=np.int64)+1
    source=node_count+1;sink=node_count+2
    rows=[np.full(node_count,source,dtype=np.int64),node_ids]
    cols=[node_ids,np.full(node_count,sink,dtype=np.int64)]
    caps=[np.rint(terminal_bg*scale).astype(np.int64),np.rint(terminal_fg*scale).astype(np.int64)]
    if edge_rows:
        rows.extend(edge_rows);cols.extend(edge_cols);caps.extend([np.rint(c*scale).astype(np.int64) for c in edge_caps])
    graph=coo_matrix((np.concatenate(caps).astype(np.int32),
                      (np.concatenate(rows),np.concatenate(cols))),
                     shape=(sink+1,sink+1),dtype=np.int32).tocsr()
    graph.sum_duplicates()
    flow=maximum_flow(graph,source,sink,method='dinic').flow
    residual=(graph-flow).tocsr();residual.eliminate_zeros()
    residual.data=(residual.data>0).astype(np.int8)
    reached=breadth_first_order(residual,source,directed=True,return_predecessors=False)
    labels=np.zeros(node_count,dtype=bool)
    reached_nodes=np.asarray(reached,dtype=np.int64)
    reached_nodes=reached_nodes[(reached_nodes>=1)&(reached_nodes<=node_count)]-1
    labels[reached_nodes]=True
    sampled_area=fixed_fg.copy()
    sampled_area[free]=labels
    rows_full=np.minimum(np.arange(height)//factor,sh-1)
    cols_full=np.minimum(np.arange(width)//factor,sw-1)
    source_mask=sampled_area[rows_full[:,None],cols_full[None,:]]&valid
    if int(source_mask.sum())<max(2*int(hole.sum()),64): return valid
    return source_mask

def _is_thin_hole(hole):
    """PhotoCraft's scale decision: classify a long hole by thickness, not bbox area."""
    hole=np.asarray(hole,dtype=bool)
    if not hole.any(): return False
    rows=np.flatnonzero(hole.any(axis=1));columns=np.flatnonzero(hole.any(axis=0))
    extent=max(int(rows[-1]-rows[0]+1),int(columns[-1]-columns[0]+1))
    thickness=2.0*float(cv2.distanceTransform(np.uint8(hole),cv2.DIST_L2,5)[hole].max(initial=0.0))
    return thickness*4.0<=extent

def _fit_patch_color(source,target,known,level='Predefinito'):
    """Fit a donor patch's per-channel gain/bias to its known target overlap."""
    limits={
        'Nessuno':((1.0,1.0),0.0),
        'Predefinito':((0.9,1.1),0.04),
        'Alto':((0.8,1.25),0.08),
        'Molto alto':((0.67,1.5),0.14),
    }
    (gain_min,gain_max),bias_limit=limits.get(level,limits['Predefinito'])
    source=np.asarray(source,dtype=np.float32)
    if bias_limit<=0:return source.copy()
    target=np.asarray(target,dtype=np.float32)
    known=np.asarray(known,dtype=bool)
    if not known.any():return source.copy()
    src=source[known];dst=target[known]
    source_mean=src.mean(axis=0);target_mean=dst.mean(axis=0)
    source_var=np.maximum(0.0,np.mean((src-source_mean)**2,axis=0))
    target_var=np.maximum(0.0,np.mean((dst-target_mean)**2,axis=0))
    gain=np.sqrt(target_var/np.maximum(source_var,1e-10))
    flat=(np.maximum(source_var,target_var)<0.02**2)&(np.abs(target_mean-source_mean)<=bias_limit)
    for channel in np.flatnonzero(flat&(source_mean>1e-6)):
        lo=max(gain_min,(target_mean[channel]-bias_limit)/source_mean[channel])
        hi=min(gain_max,(target_mean[channel]+bias_limit)/source_mean[channel])
        if lo<=hi:gain[channel]=np.clip(gain[channel],lo,hi)
    gain=np.clip(gain,gain_min,gain_max)
    bias=np.clip(target_mean-gain*source_mean,-bias_limit,bias_limit)
    return np.clip(source*gain[None,None,:]+bias[None,None,:],0.0,1.0)

def _contextual_fill_target(known,missing,radius):
    """Choose the next onion-peel pixel using only the active hole bounds."""
    height,width=missing.shape
    rows=np.flatnonzero(missing.any(axis=1))
    if not rows.size:return None
    y0=max(radius,int(rows[0]));y1=min(height-radius,int(rows[-1])+1)
    if y0>=y1:return None
    columns=np.flatnonzero(missing[y0:y1].any(axis=0))
    if not columns.size:return None
    x0=max(radius,int(columns[0]));x1=min(width-radius,int(columns[-1])+1)
    if x0>=x1:return None

    near=cv2.dilate(np.uint8(known[y0-1:y1+1,x0-1:x1+1]),np.ones((3,3),np.uint8))[1:-1,1:-1]>0
    frontier=missing[y0:y1,x0:x1]&near
    if not frontier.any():return None

    # Each eligible center has a complete patch-sized neighborhood. Computing
    # its support inside that neighborhood halo is identical to full-frame
    # boxFilter without filtering the entire canvas for every filled patch.
    support_source=known[y0-radius:y1+radius,x0-radius:x1+radius].astype(np.float32)
    support=cv2.boxFilter(support_source,-1,(2*radius+1,2*radius+1),normalize=False)
    support=support[radius:radius+y1-y0,radius:radius+x1-x0]
    local_y,local_x=np.unravel_index(np.where(frontier,support,-1).argmax(),frontier.shape)
    return y0+int(local_y),x0+int(local_x)

def contextual_patch_fill(rgb,hole,context,donors,patch=11,color_adaptation='Predefinito',progress=lambda message:None,iterations=5):
    """Fill a hole by matching known surroundings, copying only allowed donors.

    PhotoCraft assigns separate roles to context and copyable source pixels. The
    existing PyPatchMatch API couples those roles in its global mask, so this
    slower onion-peel variant keeps a separate query mask and donor mask.
    """
    work=np.asarray(rgb).copy()
    missing=np.asarray(hole,dtype=bool).copy()
    known=np.asarray(context,dtype=bool).copy()&~missing
    donor_mask=np.asarray(donors,dtype=bool).copy()&known
    if not missing.any(): return work
    if not donor_mask.any(): raise ValueError('Non ci sono pixel sorgente utilizzabili.')

    height,width=missing.shape
    # Downsample only thick selections; a one-pixel wire or hair must not vanish.
    thickness=2.0*float(cv2.distanceTransform(np.uint8(missing),cv2.DIST_L2,5)[missing].max(initial=0.0))
    factor=min(1.0,768.0/max(height,width)) if thickness>=2.0 and not _is_thin_hole(missing) else 1.0
    if factor<1.0:
        size=(max(1,round(width*factor)),max(1,round(height*factor)))
        work=cv2.resize(work,size,interpolation=cv2.INTER_AREA)
        missing=cv2.resize(np.uint8(missing),size,interpolation=cv2.INTER_NEAREST)>0
        known=cv2.resize(np.uint8(known),size,interpolation=cv2.INTER_NEAREST)>0
        donor_mask=cv2.resize(np.uint8(donor_mask),size,interpolation=cv2.INTER_NEAREST)>0
        if not missing.any() or not donor_mask.any():
            factor=1.0;work=np.asarray(rgb).copy();missing=np.asarray(hole,dtype=bool).copy()
            known=np.asarray(context,dtype=bool).copy()&~missing
            donor_mask=np.asarray(donors,dtype=bool).copy()&known

    height,width=missing.shape
    requested=max(1,round(max(1,int(patch)//2)*factor))
    donor_distance=cv2.distanceTransform(np.uint8(donor_mask),cv2.DIST_L2,5)
    radius=min(requested,max(1,int(np.floor(float(donor_distance.max(initial=0.0))-1.0))))
    radius=min(radius,max(1,(min(height,width)-1)//2))
    kernel=np.ones((2*radius+1,2*radius+1),np.uint8)
    usable=cv2.erode(np.uint8(donor_mask),kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)
    if not usable.any():
        radius=1;kernel=np.ones((3,3),np.uint8)
        usable=cv2.erode(np.uint8(donor_mask),kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)
    if not usable.any():
        fallback_mask=np.uint8(missing|~donor_mask)*255
        fallback=cv2.inpaint(work,fallback_mask,3,cv2.INPAINT_TELEA)
        if factor<1.0:
            fallback=cv2.resize(fallback,(np.asarray(rgb).shape[1],np.asarray(rgb).shape[0]),interpolation=cv2.INTER_CUBIC)
        return fallback
    diameter=2*radius+1

    # Restrict matching to candidate locations that can actually hold a full
    # donor patch. The old path computed a score for every location in the
    # image and then masked almost all of them out for localized custom donors.
    candidate_centers=usable[radius:height-radius,radius:width-radius].astype(bool)
    candidate_y,candidate_x=np.nonzero(candidate_centers)
    donor_image=work.copy();donor_float=donor_image.astype(np.float32)
    if candidate_y.size:
        search_y0=int(candidate_y.min());search_y1=int(candidate_y.max())+1
        search_x0=int(candidate_x.min());search_x1=int(candidate_x.max())+1
        search_image=donor_float[search_y0:search_y1+diameter-1,
                                 search_x0:search_x1+diameter-1].copy()
        search_centers=candidate_centers[search_y0:search_y1,search_x0:search_x1]
    else:
        search_y0=search_x0=0
        search_y1=height-diameter+1;search_x1=width-diameter+1
        search_image=donor_float
        search_centers=candidate_centers

    base_steps=max(2000,int(np.count_nonzero(missing)//max(1,diameter*diameter)*4))
    max_steps=min(12000,max(400,int(round(base_steps*max(1,min(10,int(iterations)))/5))))
    for step in range(max_steps):
        target=_contextual_fill_target(known,missing,radius)
        if target is None:break
        y,x=target
        region=(slice(y-radius,y+radius+1),slice(x-radius,x+radius+1))
        template=work[region].astype(np.float32)
        compare_mask=known[region].astype(np.float32)
        match=cv2.matchTemplate(search_image,template,cv2.TM_SQDIFF,mask=compare_mask)
        match[~search_centers]=np.inf
        match[~np.isfinite(match)]=np.inf
        if not np.isfinite(match).any(): break
        sy,sx=np.unravel_index(match.argmin(),match.shape)
        sy+=search_y0;sx+=search_x0
        fill=missing[region]
        piece=donor_image[sy:sy+diameter,sx:sx+diameter].astype(np.float32)/255.0
        target_patch=work[region].astype(np.float32)/255.0
        piece=_fit_patch_color(piece,target_patch,compare_mask,color_adaptation)
        work[region][fill]=np.rint(piece[fill]*255.0).astype(np.uint8)
        known[region][fill]=True
        missing[region][fill]=False
        if step%25==0: progress(f'Riempimento contestuale: {step+1} passaggi…')

    if missing.any():
        # Keep the selected donor restriction for any pixels left at the boundary.
        fallback_mask=np.uint8(missing|~donor_mask)*255
        fallback=cv2.inpaint(work,fallback_mask,max(1,min(15,diameter//2)),cv2.INPAINT_TELEA)
        work[missing]=fallback[missing]
    if factor<1.0:
        work=cv2.resize(work,(np.asarray(rgb).shape[1],np.asarray(rgb).shape[0]),interpolation=cv2.INTER_CUBIC)
    return work

def reconstruct(image,selection,method='Texture e dettagli',patch=11,context=96,progress=lambda message:None,engine='Standard',sampling='Rettangolare',source_mask=None,color_adaptation='Predefinito',iterations=5):
    # Keep the decoded layer and selection as read-only views. The old path
    # copied both full-resolution images into NumPy, then allocated full-canvas
    # float/boolean masks and one coordinate per selected pixel just to find
    # the selection bounds.
    original=np.asarray(image);selection_pixels=np.asarray(selection)
    selection_box=selection.getbbox() if hasattr(selection,'getbbox') else None
    if selection_box is None:
        if hasattr(selection,'getbbox'):return image.copy()
        occupied=selection_pixels>0
        rows=np.flatnonzero(occupied.any(axis=1));columns=np.flatnonzero(occupied.any(axis=0))
        if not len(rows) or not len(columns):return image.copy()
        box_left=int(columns[0]);box_right=int(columns[-1])+1;box_top=int(rows[0]);box_bottom=int(rows[-1])+1
    else:
        box_left,box_top,box_right,box_bottom=map(int,selection_box)
    def has_global_donors():
        return bool(np.any((selection_pixels==0)&(original[:,:,3]>=250)))
    custom_source=None
    if sampling=='Personalizzata':
        if source_mask is None:
            raise ValueError('Scegli prima l’area sorgente personalizzata.')
        custom_source=np.asarray(source_mask)
        if custom_source.ndim==3: custom_source=custom_source[:,:,0]
        if custom_source.shape!=selection_pixels.shape:
            raise ValueError('L’area sorgente personalizzata non corrisponde al livello attivo.')
        custom_source=custom_source>0
        selected_donors=custom_source&(original[:,:,3]>=250)&(selection_pixels==0)
        source_rows=np.flatnonzero(selected_donors.any(axis=1));source_columns=np.flatnonzero(selected_donors.any(axis=0))
        if not len(source_columns):
            if not has_global_donors():
                raise ValueError('Serve una zona non selezionata e visibile da cui copiare il contenuto.')
            raise ValueError('L’area sorgente personalizzata non contiene pixel opachi fuori dalla selezione.')
        left=min(box_left,int(source_columns[0]));right=max(box_right,int(source_columns[-1])+1)
        top=min(box_top,int(source_rows[0]));bottom=max(box_bottom,int(source_rows[-1])+1)
        if engine=='Riempimento contestuale':
            left=max(0,min(left,box_left-int(context)));right=min(image.width,max(right,box_right+int(context)))
            top=max(0,min(top,box_top-int(context)));bottom=min(image.height,max(bottom,box_bottom+int(context)))
    elif sampling in ('Auto','Auto simile al bordo'):
        # PhotoCraft's measured Auto sampling window is a square sized from the
        # selection, then slid inside the canvas. Keep the context control as a
        # minimum margin for users who need a broader source area.
        box_w=box_right-box_left;box_h=box_bottom-box_top
        side=max(int(np.ceil(4*np.sqrt(max(box_w,50)*max(box_h,50)))),max(box_w,box_h)+2*int(context))
        win_w=min(image.width,side);win_h=min(image.height,side)
        center_x=(box_left+box_right)/2;center_y=(box_top+box_bottom)/2
        left=max(0,min(image.width-win_w,int(np.floor(center_x-win_w/2))))
        top=max(0,min(image.height-win_h,int(np.floor(center_y-win_h/2))))
        right=left+win_w;bottom=top+win_h
    else:
        left=max(0,box_left-context);right=min(image.width,box_right+context)
        top=max(0,box_top-context);bottom=min(image.height,box_bottom+context)
    selection_window=selection_pixels[top:bottom,left:right]
    source_window=original[top:bottom,left:right]
    rgb=source_window[:,:,:3].copy();hole=selection_window>0
    context_valid=(selection_window==0)&(source_window[:,:,3]>=250)
    valid=context_valid.copy()
    if custom_source is not None: valid &= custom_source[top:bottom,left:right]
    if not valid.any():
        if custom_source is None and not has_global_donors():
            raise ValueError('Serve una zona non selezionata e visibile da cui copiare il contenuto.')
        raise ValueError('Nella finestra sorgenti non ci sono pixel visibili esterni alla selezione. Aumenta il margine o prova l’altra area sorgente.')
    if sampling=='Auto':
        progress('Auto: analisi del contesto e dei bordi…')
        valid=photocraft_auto_source_mask(rgb,hole,valid)
        progress('Auto: campionamento locale guidato dai bordi…')
    elif sampling=='Auto simile al bordo':
        valid=auto_source_mask(rgb,hole,valid)
        progress('Auto simile al bordo: filtro delle sorgenti per colore e texture…')
    if engine=='Automatico':
        # Measure edge density/energy away from the target. A high 0.05 threshold
        # classified regular bands and stripes as smooth, producing blurry fills.
        analysis=cv2.erode(np.uint8(valid),np.ones((5,5),np.uint8),borderType=cv2.BORDER_CONSTANT,borderValue=0).astype(bool)
        if not analysis.any(): analysis=valid
        gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY).astype(np.float32)/255
        edge_energy=float(np.mean(np.abs(cv2.Laplacian(gray,cv2.CV_32F)[analysis])))
        try:
            import patchmatch
            has_patchmatch=patchmatch.patchmatch_available
        except (ImportError,OSError):
            has_patchmatch=False
        thin_hole=_is_thin_hole(hole)
        contextual_cost=int(hole.sum())*int(valid.sum())
        if thin_hole and contextual_cost<=1<<24:
            engine='Riempimento contestuale'
            progress('Automatico: foro sottile, mantengo la scala e seguo il contesto…')
        elif edge_energy<0.005:
            engine='Standard';method='Navier–Stokes · linee e sfumature'
            progress('Automatico: superficie uniforme, uso Navier–Stokes…')
        elif has_patchmatch:
            engine='PatchMatch'
            progress('Automatico: texture o strutture, uso PatchMatch…')
        else:
            engine='Standard';method='Texture e dettagli'
            progress('Automatico: texture o strutture, uso Texture e dettagli…')
    if engine=='Riempimento contestuale':
        progress('Confronto con il contesto visibile; copie limitate alle sorgenti…')
        rebuilt=contextual_patch_fill(rgb,hole,context_valid,valid,patch,color_adaptation,progress,iterations)
    elif engine=='PatchMatch':
        import patchmatch
        if not patchmatch.patchmatch_available: raise RuntimeError('Motore PatchMatch non disponibile. Seleziona Standard.')
        if not valid.any(): raise ValueError('Nessun contenuto sorgente nella zona di campionamento: aumentala.')
        progress('PatchMatch: ricerca e ricostruzione del contenuto…')
        patchmatch.set_random_seed(42)
        rebuilt=patchmatch.inpaint(np.ascontiguousarray(rgb),np.uint8(hole)*255,global_mask=np.uint8((~valid)&(~hole))*255,patch_size=max(1,int(patch)//2))
    elif method in ('Superfici uniformi','Navier–Stokes · linee e sfumature'):
        rebuilt=cv2.inpaint(rgb,np.uint8(hole|~valid)*255,max(1,min(15,int(patch)//2)),cv2.INPAINT_NS if method.startswith('Navier') else cv2.INPAINT_TELEA)
    else:
        # Limit expensive matching resolution; restore full-resolution pixels outside the selection.
        factor=min(1.,640/max(rgb.shape[:2]));size=(max(1,round(rgb.shape[1]*factor)),max(1,round(rgb.shape[0]*factor)))
        work=cv2.resize(rgb,size,interpolation=cv2.INTER_AREA) if factor<1 else rgb.copy()
        missing=cv2.resize(np.uint8(hole),size,interpolation=cv2.INTER_NEAREST).astype(bool) if factor<1 else hole.copy()
        known=cv2.resize(np.uint8(valid),size,interpolation=cv2.INTER_NEAREST).astype(bool) if factor<1 else valid.copy()
        patch=max(3,int(patch)|1);patch=min(patch,min(work.shape[:2])//2*2-1)
        if patch<3: raise ValueError('Area troppo piccola per ricostruire una texture.')
        donor_image=work.copy();donor_image_float=donor_image.astype('float32');kernel=np.ones((patch,patch),np.uint8)
        donor_valid=cv2.erode(np.uint8(known),kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)
        radius=patch//2
        usable=donor_valid[radius:work.shape[0]-radius,radius:work.shape[1]-radius].astype(bool)
        if not usable.any():
            return reconstruct(image,selection,'Superfici uniformi',patch,context,progress)
        for step in range(2000):
            if not missing.any(): break
            frontier=missing & (cv2.dilate(np.uint8(known),np.ones((3,3),np.uint8))>0)
            support=cv2.boxFilter(known.astype('float32'),-1,(patch,patch),normalize=False)
            eligible=frontier.copy();eligible[:radius]=False;eligible[-radius:]=False;eligible[:,:radius]=False;eligible[:,-radius:]=False
            if not eligible.any(): break
            score=np.where(eligible,support,-1);y,x=np.unravel_index(score.argmax(),score.shape)
            sl=(slice(y-radius,y+radius+1),slice(x-radius,x+radius+1));template=work[sl].copy();mask=known[sl]
            # OpenCV broadcasts a one-channel mask across the RGB template.
            # This is score-identical to a repeated 3-channel mask, but avoids
            # both a large donor conversion and a replicated mask per patch.
            match_mask=mask.astype('float32')
            match=cv2.matchTemplate(donor_image_float,template.astype('float32'),cv2.TM_SQDIFF,mask=match_mask)
            match[~usable]=np.inf;match[~np.isfinite(match)]=np.inf
            sy,sx=np.unravel_index(match.argmin(),match.shape)
            fill=missing[sl];piece=donor_image[sy:sy+patch,sx:sx+patch]
            work[sl][fill]=piece[fill];known[sl][fill]=True;missing[sl][fill]=False
            if step%25==0: progress(f'Ricostruzione texture: {step+1} passaggiâ€¦')
        if missing.any(): work=cv2.inpaint(work,np.uint8(missing)*255,3,cv2.INPAINT_TELEA)
        rebuilt=cv2.resize(work,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_CUBIC) if factor<1 else work
    result=original.copy()
    # Only the selection's bounding box can change; avoid allocating a float
    # weight plane over the larger source-sampling window.
    target_box=(slice(box_top,box_bottom),slice(box_left,box_right))
    source_box=(slice(box_top-top,box_bottom-top),slice(box_left-left,box_right-left))
    w=selection_pixels[target_box].astype(np.float32)/255
    region=result[target_box];base=original[target_box]
    filled=rebuilt[source_box]
    region[:,:,:3]=np.rint(base[:,:,:3]*(1-w[:,:,None])+filled*w[:,:,None]).astype('uint8')
    region[:,:,3]=np.rint(base[:,:,3]*(1-w)+255*w).astype('uint8')
    return Image.fromarray(result)
