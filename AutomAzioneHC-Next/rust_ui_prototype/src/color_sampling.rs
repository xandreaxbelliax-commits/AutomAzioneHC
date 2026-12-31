use image::{GrayImage, RgbaImage};

/// Copy the nearest nontransparent source RGB inside the document, preserving
/// the target alpha and pixels outside the selection.
pub fn take_colors(target: &RgbaImage, target_offset: (i32,i32), source: &RgbaImage,
    source_offset: (i32,i32), canvas: (u32,u32), selection: &GrayImage,
    selection_offset: (i32,i32), radius: u32) -> RgbaImage {
    let (tx,ty) = (i64::from(target_offset.0),i64::from(target_offset.1));
    let (sx,sy) = (i64::from(source_offset.0),i64::from(source_offset.1));
    let (mx,my) = (i64::from(selection_offset.0),i64::from(selection_offset.1));
    let (cw,ch) = (i64::from(canvas.0),i64::from(canvas.1));
    let r = i64::from(radius);
    let x0=tx.max(0); let x1=(tx+i64::from(target.width())).min(cw);
    let y0=ty.max(0); let y1=(ty+i64::from(target.height())).min(ch);
    let mut output=target.clone();
    if x0>=x1 || y0>=y1 { return output; }
    let sy0=sy.max(0).max(y0-r); let sy1=(sy+i64::from(source.height())).min(ch).min(y1+r);
    let sx0=sx.max(0).max(x0-r); let sx1=(sx+i64::from(source.width())).min(cw).min(x1+r);
    if sy0>=sy1 || sx0>=sx1 { return output; }
    let rows: Vec<Vec<i64>>=(sy0..sy1).map(|y| (sx0..sx1).filter(|&x|
        source.get_pixel((x-sx) as u32,(y-sy) as u32)[3]>0).collect()).collect();
    let radius2=(r as f64).powi(2);
    for x in x0..x1 {
        // Lower envelope of squared-distance parabolas for the closest
        // source in each row. Its construction and evaluation are linear.
        let mut sites: Vec<(i64,i64,f64)>=Vec::new();
        for (row,xs) in rows.iter().enumerate() {
            if xs.is_empty() { continue; }
            let p=xs.partition_point(|&v| v<x);
            let nearest=match (p.checked_sub(1).map(|i|xs[i]),xs.get(p).copied()) {
                (Some(a),Some(b)) => if x-a<=b-x {a} else {b},
                (Some(a),None)=>a, (None,Some(b))=>b, _=>continue
            };
            let y=sy0+row as i64;
            let cost=(x-nearest) as f64 * (x-nearest) as f64;
            let mut start=f64::NEG_INFINITY;
            while let Some(&(py,px,previous_start))=sites.last() {
                let pc=(x-px) as f64 * (x-px) as f64;
                start=(cost+(y as f64).powi(2)-pc-(py as f64).powi(2))/(2.0*(y-py) as f64);
                if start>previous_start {break;}
                sites.pop();
            }
            if sites.is_empty() { start=f64::NEG_INFINITY; }
            sites.push((y,nearest,start));
        }
        if sites.is_empty() {continue;}
        let mut site=0;
        for y in y0..y1 {
            while site+1<sites.len() && sites[site+1].2 < y as f64 {site+=1;}
            let (ny,nx,_)=sites[site];
            if ((x-nx) as f64).powi(2)+((y-ny) as f64).powi(2)>radius2 {continue;}
            let (mxp,myp)=(x-mx,y-my);
            if mxp<0 || myp<0 || mxp>=i64::from(selection.width()) || myp>=i64::from(selection.height())
                || selection.get_pixel(mxp as u32,myp as u32)[0]==0 {continue;}
            let pixel=output.get_pixel_mut((x-tx) as u32,(y-ty) as u32);
            if pixel[3]==0 {continue;}
            let donor=source.get_pixel((nx-sx) as u32,(ny-sy) as u32);
            pixel.0[..3].copy_from_slice(&donor.0[..3]);
        }
    }
    output
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn nearest_color_respects_radius_selection_offsets_and_alpha() {
        let target=RgbaImage::from_pixel(5,2,image::Rgba([1,2,3,128]));
        let mut source=RgbaImage::new(5,2);
        source.put_pixel(0,0,image::Rgba([255,0,0,255]));
        source.put_pixel(4,1,image::Rgba([0,0,255,255]));
        let mut mask=GrayImage::from_pixel(5,2,image::Luma([255]));
        mask.put_pixel(1,1,image::Luma([0]));
        let out=take_colors(&target,(1,0),&source,(1,0),(6,2),&mask,(1,0),1);
        assert_eq!(out.get_pixel(0,0).0,[255,0,0,128]);
        assert_eq!(out.get_pixel(4,0).0,[0,0,255,128]);
        assert_eq!(out.get_pixel(1,1).0,[1,2,3,128]);
        assert_eq!(out.get_pixel(2,0).0,[1,2,3,128]);
    }
}
