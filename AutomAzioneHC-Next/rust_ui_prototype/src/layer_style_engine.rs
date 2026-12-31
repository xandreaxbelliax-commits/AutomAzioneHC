#[path="frame_edges.rs"]
mod frame_edges;
use std::collections::{HashMap, VecDeque};

use image::{GrayImage, Luma, Rgba, RgbaImage, imageops};
use serde_json::{Map, Value};

const EFFECTS: [&str; 11] = [
    "drop_shadow",
    "inner_shadow",
    "outer_glow",
    "inner_glow",
    "bevel",
    "satin",
    "color_overlay",
    "gradient_overlay",
    "pattern_overlay",
    "stroke",
    "frame",
];
const MAX_LAYER_PIXELS: u64 = 320_000_000;

fn instances(config: &Map<String, Value>) -> impl Iterator<Item=&Map<String,Value>> {
    std::iter::once(config).chain(config.get("copies").and_then(Value::as_array)
        .into_iter().flatten().filter_map(Value::as_object))
}

pub fn has_active_layer_styles(effects: &Value) -> bool {
    let Some(source) = effects.as_object() else { return false; };
    source.get("fill_opacity").and_then(Value::as_u64).is_some_and(|v|v<100) || EFFECTS.iter().any(|key| source.get(*key).and_then(Value::as_object)
        .is_some_and(|config| config.get("enabled").and_then(Value::as_bool) != Some(false)))
}

/// Render enabled project effects without changing the source pixels.
/// The returned margin is the uniform origin padding in rendered pixels.
pub fn render_layer_styles(
    source: &RgbaImage,
    effects: &Value,
) -> Result<Option<(RgbaImage, u32)>, String> {
    render_styles_scaled(source,effects,1)
}

// The margin remains in document units even for a magnified preview.
pub fn render_styles_scaled(source:&RgbaImage,effects:&Value,scale:u32)->Result<Option<(RgbaImage,u32)>,String>{
    if source.width() == 0 || source.height() == 0 {
        return Err("Lo stile richiede un livello con pixel.".to_owned());
    }
    let active = active_effects(effects);
    let fill = effects.get("fill_opacity").and_then(Value::as_u64).unwrap_or(100).min(100) as u16;
    if active.is_empty() && fill==100 {
        return Ok(None);
    }
    let padding = style_extent(&active);
    let width = source
        .width()
        .checked_add(padding.saturating_mul(2))
        .ok_or_else(|| "La larghezza dello stile supera il limite.".to_owned())?;
    let height = source
        .height()
        .checked_add(padding.saturating_mul(2))
        .ok_or_else(|| "L’altezza dello stile supera il limite.".to_owned())?;
    if u64::from(width) * u64::from(height) > MAX_LAYER_PIXELS {
        return Err("Lo stile supererebbe il limite di pixel supportato.".to_owned());
    }
    let mut alpha = GrayImage::new(width, height);
    for (x, y, pixel) in source.enumerate_pixels() {
        alpha.put_pixel(x + padding, y + padding, Luma([pixel[3]]));
    }
    let mut output = RgbaImage::new(width, height);

    for key in ["drop_shadow", "outer_glow"] {
        let Some(config) = active.get(key) else {
            continue;
        };
        for config in instances(config) {
        let size = int(config, "size", 8, 0, 100);
        let spread = int(config, "spread", 0, 0, 100);
        let expanded = morphology(&alpha, ((size * spread + 99) / 100) as u32, true);
        let mut mask = blur_mask(&expanded, size as f32);
        if key == "outer_glow" {
            mask = subtract_masks(&mask, &alpha);
        } else {
            let angle = float(config, "angle", 45.0).to_radians();
            let distance = int(config, "distance", 5, -100, 100) as f32;
            mask = offset_mask(
                &mask,
                (angle.cos() * distance).round() as i32,
                (angle.sin() * distance).round() as i32,
            );
        }
        paint_mask(
            &mut output,
            &mask,
            color(config, "color", [0, 0, 0]),
            opacity(config),
        );
        }
    }

    if fill == 100 && !active.contains_key("outer_glow") && !active.contains_key("drop_shadow") {
        imageops::replace(&mut output,source,padding.into(),padding.into());
    } else if fill == 100 {
        imageops::overlay(&mut output, source, padding.into(), padding.into());
    } else if fill > 0 {
        let mut filled = source.clone();
        for p in filled.pixels_mut() {p[3]=((p[3] as u16*fill+50)/100) as u8;}
        imageops::overlay(&mut output,&filled,padding.into(),padding.into());
    }

    for config in active.get("inner_shadow").into_iter().flat_map(instances) {
        let size = int(config, "size", 6, 0, 100);
        let spread = int(config, "spread", 0, 0, 100);
        let blurred = blur_mask(
            &morphology(&alpha, ((size * spread + 99) / 100) as u32, true),
            size as f32,
        );
        let angle = float(config, "angle", 45.0).to_radians();
        let distance = int(config, "distance", 3, -100, 100) as f32;
        let shifted = offset_mask(
            &blurred,
            (angle.cos() * distance).round() as i32,
            (angle.sin() * distance).round() as i32,
        );
        let mask = multiply_complement(&alpha, &shifted);
        tint_mask(
            &mut output,
            &mask,
            color(config, "color", [0, 0, 0]),
            opacity(config),
        );
    }

    if let Some(config) = active.get("inner_glow") {
        let size = int(config, "size", 6, 0, 100);
        let eroded = morphology(&alpha, size.max(1) as u32, false);
        let edge = blur_mask(&subtract_masks(&alpha, &eroded), size as f32 / 3.0);
        tint_mask(
            &mut output,
            &multiply_masks(&edge, &alpha),
            color(config, "color", [255, 255, 255]),
            opacity(config),
        );
    }

    if let Some(config) = active.get("satin") {
        let angle = float(config, "angle", 45.0).to_radians();
        let distance = int(config, "distance", 4, -100, 100) as f32;
        let wavelength = int(config, "size", 12, 2, 100) as f32;
        let shift_x = angle.cos() * distance;
        let shift_y = angle.sin() * distance;
        let mut mask = GrayImage::new(width, height);
        for y in 0..height {
            for x in 0..width {
                let phase = ((x as f32 + shift_x) * angle.cos()
                    + (y as f32 + shift_y) * angle.sin())
                    * std::f32::consts::TAU
                    / wavelength;
                let wave = ((0.5 + 0.5 * phase.sin()) * f32::from(alpha.get_pixel(x, y)[0]))
                    .round()
                    .clamp(0.0, 255.0) as u8;
                mask.put_pixel(x, y, Luma([wave]));
            }
        }
        tint_mask(
            &mut output,
            &mask,
            color(config, "color", [0, 0, 0]),
            opacity(config),
        );
    }

    if let Some(config) = active.get("bevel") {
        render_bevel(&mut output, &alpha, config);
    }

    for config in active.get("color_overlay").into_iter().flat_map(instances) {
        tint_mask(
            &mut output,
            &alpha,
            color(config, "color", [255, 0, 0]),
            opacity(config),
        );
    }
    for config in active.get("gradient_overlay").into_iter().flat_map(instances) {
        render_gradient(&mut output, &alpha, config);
    }
    if let Some(config) = active.get("pattern_overlay") {
        render_pattern(&mut output, &alpha, config);
    }
    if let Some(config)=active.get("frame") {
        render_frame(&mut output,&alpha,config,padding,if active.contains_key("stroke"){1}else{scale});
    }
    for config in active.get("stroke").into_iter().flat_map(instances) {
        render_stroke(&mut output, &alpha, config);
    }

    Ok(Some((output, padding)))
}

fn active_effects(effects: &Value) -> HashMap<String, Map<String, Value>> {
    let Some(source) = effects.as_object() else {
        return HashMap::new();
    };
    EFFECTS
        .iter()
        .filter_map(|key| {
            let config = source.get(*key)?.as_object()?;
            if config.get("enabled").and_then(Value::as_bool) == Some(false) {
                return None;
            }
            Some(((*key).to_owned(), config.clone()))
        })
        .collect()
}

fn style_extent(effects: &HashMap<String, Map<String, Value>>) -> u32 {
    effects
        .iter()
        .flat_map(|(key,config)|instances(config).map(move |item|(key,item)))
        .map(|(key, config)| {
            let size = int(config, "size", 0, 0, 100) as u32;
            let spread = (size * int(config, "spread", 0, 0, 100) as u32 + 99) / 100;
            match key.as_str() {
                "drop_shadow" => {
                    size * 3 + spread + int(config, "distance", 5, -100, 100).unsigned_abs() + 1
                }
                "outer_glow" => size * 3 + spread + 1,
                "frame" => frame_widths(config).1 * if config.get("variant").and_then(Value::as_i64)==Some(22) && config.get("bottom").and_then(Value::as_bool)!=Some(false) {3} else {1},
                "stroke" if config.get("position").and_then(Value::as_str) != Some("inside") => {
                    size
                }
                _ => 0,
            }
        })
        .max()
        .unwrap_or(0)
        .min(512)
}

fn int(config: &Map<String, Value>, key: &str, default: i32, low: i32, high: i32) -> i32 {
    config
        .get(key)
        .and_then(Value::as_f64)
        .filter(|value| value.is_finite())
        .map(|value| value.round() as i32)
        .unwrap_or(default)
        .clamp(low, high)
}

fn float(config: &Map<String, Value>, key: &str, default: f32) -> f32 {
    config
        .get(key)
        .and_then(Value::as_f64)
        .filter(|value| value.is_finite())
        .map(|value| value as f32)
        .unwrap_or(default)
}

fn opacity(config: &Map<String, Value>) -> f32 {
    int(config, "opacity", 100, 0, 100) as f32 / 100.0
}

fn color(config: &Map<String, Value>, key: &str, default: [u8; 3]) -> [u8; 3] {
    let Some(value) = config.get(key).and_then(Value::as_str) else {
        return default;
    };
    let Some(hex) = value.strip_prefix('#') else {
        return default;
    };
    if hex.len() != 6 {
        return default;
    }
    let Ok(value) = u32::from_str_radix(hex, 16) else {
        return default;
    };
    [
        ((value >> 16) & 255) as u8,
        ((value >> 8) & 255) as u8,
        (value & 255) as u8,
    ]
}

fn morphology(image: &GrayImage, radius: u32, expand: bool) -> GrayImage {
    if radius == 0 {
        return image.clone();
    }
    let (w,h) = (image.width() as usize, image.height() as usize);
    if w == 0 || h == 0 { return image.clone(); }
    let r = radius as usize;
    let mut horizontal = GrayImage::new(image.width(), image.height());
    let workers = if w*h >= 262144 { std::thread::available_parallelism().map_or(1, |n| n.get()).min(8) } else { 1 };
    let chunk = h.div_ceil(workers) * w;
    std::thread::scope(|scope| {
        for (src, dst) in image.as_raw().chunks(chunk).zip(horizontal.as_mut().chunks_mut(chunk)) {
            let mut process = move || {
                for (line, row) in src.chunks_exact(w).zip(dst.chunks_exact_mut(w)) {
                    row.copy_from_slice(&morph_line(line,r,expand));
                }
            };
            if workers == 1 { process(); } else { scope.spawn(process); }
        }
    });
    // Vertical prefix/suffix extrema in contiguous rows, independent of radius.
    let stride = 2*r+1;
    let mut out = GrayImage::new(image.width(), image.height());
    let raw = horizontal.as_raw();
    let dst = out.as_mut();
    let mut suffix = vec![0u8; stride.min(h)*w];
    let mut prefix = vec![0u8; w];
    let combine = |a: &mut [u8], b: &[u8]| {
        if expand { for (x,y) in a.iter_mut().zip(b) { *x = (*x).max(*y); } }
        else { for (x,y) in a.iter_mut().zip(b) { *x = (*x).min(*y); } }
    };
    for start in (0..h).step_by(stride) {
        let end = (start+stride).min(h);
        for y in (start..end).rev() {
            let (left,right) = suffix.split_at_mut((y-start+1)*w);
            let line = &mut left[(y-start)*w..];
            line.copy_from_slice(&raw[y*w..(y+1)*w]);
            if y+1 < end { combine(line,&right[..w]); }
        }
        prefix.fill(if expand {0} else {255});
        for y in start..end {
            combine(&mut prefix,&raw[y*w..(y+1)*w]);
            if y >= r {
                let row = &mut dst[(y-r)*w..(y-r+1)*w];
                if y < 2*r { row.copy_from_slice(&prefix); }
                else { combine(row,&prefix); }
            }
            if y+r < h {
                dst[(y+r)*w..(y+r+1)*w].copy_from_slice(&suffix[(y-start)*w..(y-start+1)*w]);
            }
        }
        if end == h {
            for y in h.saturating_sub(r)..h {
                let row = &mut dst[y*w..(y+1)*w];
                if y < r { row.copy_from_slice(&prefix); }
                else if y-r < start { combine(row,&prefix); }
            }
        }
    }
    out
}

#[test]
fn morphology_matches_reference_for_edges_and_partial_blocks() {
    for h in [1,2,5,16,27,64] {
        let a = GrayImage::from_fn(29,h,|x,y| Luma([((x*43+y*129)%256) as u8]));
        for r in [1,2,4,8,33] {
            for expand in [true,false] {
                let got = morphology(&a,r,expand);
                for (x,y,p) in got.enumerate_pixels() {
                    let mut expected = if expand {0} else {255};
                    for yy in y.saturating_sub(r)..=(y+r).min(h-1) {
                        for xx in x.saturating_sub(r)..=(x+r).min(28) {
                            let v = a.get_pixel(xx,yy)[0];
                            expected = if expand {expected.max(v)} else {expected.min(v)};
                        }
                    }
                    assert_eq!(expected,p[0],"{x} {y} {h} {r} {expand}");
                }
            }
        }
    }
}

fn morph_line(line: &[u8], radius: usize, expand: bool) -> Vec<u8> {
    if line.is_empty() {
        return Vec::new();
    }
    let boundary_value = if expand { 0 } else { 255 };
    let mut deque = VecDeque::<(isize, u8)>::new();
    let add = |index: isize, deque: &mut VecDeque<(isize, u8)>| {
        let value = usize::try_from(index)
            .ok()
            .and_then(|index| line.get(index).copied())
            .unwrap_or(boundary_value);
        while deque.back().is_some_and(|(_, tail)| {
            if expand {
                *tail <= value
            } else {
                *tail >= value
            }
        }) {
            deque.pop_back();
        }
        deque.push_back((index, value));
    };
    for index in -(radius as isize)..=radius as isize {
        add(index, &mut deque);
    }
    let mut result = Vec::with_capacity(line.len());
    for position in 0..line.len() {
        let low = position as isize - radius as isize;
        while deque.front().is_some_and(|(index, _)| *index < low) {
            deque.pop_front();
        }
        result.push(deque.front().map_or(boundary_value, |(_, value)| *value));
        if position + 1 < line.len() {
            add(position as isize + radius as isize + 1, &mut deque);
        }
    }
    result
}

fn blur_mask(mask: &GrayImage, sigma: f32) -> GrayImage {
    if sigma <= 0.01 {
        mask.clone()
    } else {
        imageops::blur(mask, sigma.clamp(0.0, 128.0))
    }
}

fn subtract_masks(left: &GrayImage, right: &GrayImage) -> GrayImage {
    GrayImage::from_fn(left.width(), left.height(), |x, y| {
        Luma([left.get_pixel(x, y)[0].saturating_sub(right.get_pixel(x, y)[0])])
    })
}

fn multiply_masks(left: &GrayImage, right: &GrayImage) -> GrayImage {
    GrayImage::from_fn(left.width(), left.height(), |x, y| {
        Luma([
            ((u16::from(left.get_pixel(x, y)[0]) * u16::from(right.get_pixel(x, y)[0])) / 255)
                as u8,
        ])
    })
}

fn multiply_complement(left: &GrayImage, right: &GrayImage) -> GrayImage {
    GrayImage::from_fn(left.width(), left.height(), |x, y| {
        let a = u16::from(left.get_pixel(x, y)[0]);
        let b = 255 - u16::from(right.get_pixel(x, y)[0]);
        Luma([((a * b) / 255) as u8])
    })
}

fn offset_mask(mask: &GrayImage, dx: i32, dy: i32) -> GrayImage {
    if dx == 0 && dy == 0 {
        return mask.clone();
    }
    let mut output = GrayImage::new(mask.width(), mask.height());
    for y in 0..mask.height() {
        for x in 0..mask.width() {
            let sx = x as i64 - i64::from(dx);
            let sy = y as i64 - i64::from(dy);
            if sx >= 0 && sy >= 0 && sx < i64::from(mask.width()) && sy < i64::from(mask.height()) {
                output.put_pixel(x, y, *mask.get_pixel(sx as u32, sy as u32));
            }
        }
    }
    output
}

fn paint_mask(image: &mut RgbaImage, mask: &GrayImage, rgb: [u8; 3], strength: f32) {
    for (x, y, coverage) in mask.enumerate_pixels() {
        let alpha = (f32::from(coverage[0]) * strength).round() as u8;
        if alpha > 0 {
            over_pixel(image.get_pixel_mut(x, y), rgb, alpha);
        }
    }
}

fn tint_mask(image: &mut RgbaImage, mask: &GrayImage, rgb: [u8; 3], strength: f32) {
    for (x, y, coverage) in mask.enumerate_pixels() {
        if coverage[0] == 0 {
            continue;
        }
        tint_pixel(
            image.get_pixel_mut(x, y),
            rgb,
            f32::from(coverage[0]) / 255.0 * strength,
        );
    }
}

fn tint_pixel(pixel: &mut Rgba<u8>, rgb: [u8; 3], amount: f32) {
    for channel in 0..3 {
        pixel[channel] = (f32::from(pixel[channel]) * (1.0 - amount)
            + f32::from(rgb[channel]) * amount)
            .round() as u8;
    }
}

fn over_pixel(pixel: &mut Rgba<u8>, rgb: [u8; 3], alpha: u8) {
    let amount = f32::from(alpha) / 255.0;
    let old_alpha = f32::from(pixel[3]) / 255.0;
    let output_alpha = amount + old_alpha * (1.0 - amount);
    if output_alpha <= f32::EPSILON {
        *pixel = Rgba([0, 0, 0, 0]);
        return;
    }
    for channel in 0..3 {
        let value = f32::from(rgb[channel]) * amount
            + f32::from(pixel[channel]) * old_alpha * (1.0 - amount);
        pixel[channel] = (value / output_alpha).round() as u8;
    }
    pixel[3] = (output_alpha * 255.0).round() as u8;
}

pub(crate) fn gradient_mode(config: &Map<String, Value>) -> crate::fill_engine::GradientMode {
    config.get("gradient_mode").and_then(|v| serde_json::from_value(v.clone()).ok()).unwrap_or_default()
}

fn render_gradient(output: &mut RgbaImage, alpha: &GrayImage, config: &Map<String, Value>) {
    let start = color(config, "color", [255, 0, 0]);
    let end = color(config, "end_color", [0, 0, 255]);
    let geometry = crate::fill_engine::GradientGeometry::new(gradient_mode(config), float(config, "angle", 0.0));
    let reverse = config.get("reverse").and_then(Value::as_bool).unwrap_or(false);
    let (width, height) = alpha.dimensions();
    let strength = opacity(config);
    for y in 0..height {
        for x in 0..width {
            let coverage = alpha.get_pixel(x, y)[0];
            if coverage == 0 {
                continue;
            }
            let t = geometry.position_in_bounds(x as f32, y as f32, width, height);
            let t = if reverse { 1.0 - t } else { t };
            let rgb = std::array::from_fn(|channel| {
                (f32::from(start[channel]) * (1.0 - t) + f32::from(end[channel]) * t).round() as u8
            });
            let amount = f32::from(coverage) / 255.0 * strength;
            tint_pixel(output.get_pixel_mut(x, y), rgb, amount);
        }
    }
}

fn render_pattern(output: &mut RgbaImage, alpha: &GrayImage, config: &Map<String, Value>) {
    let start = color(config, "color", [32, 32, 32]);
    let end = color(config, "end_color", [224, 224, 224]);
    let scale = int(config, "scale", 30, 2, 100) as f32;
    let angle = float(config, "angle", 45.0).to_radians();
    let pattern = config
        .get("pattern")
        .and_then(Value::as_str)
        .unwrap_or("stripes");
    let strength = opacity(config);
    for y in 0..alpha.height() {
        for x in 0..alpha.width() {
            let coverage = alpha.get_pixel(x, y)[0];
            if coverage == 0 {
                continue;
            }
            let u = (x as f32 * angle.cos() + y as f32 * angle.sin()) / scale;
            let v = (-(x as f32) * angle.sin() + y as f32 * angle.cos()) / scale;
            let alternate = match pattern {
                "dots" => {
                    let dx = (u.fract().abs() - 0.5).abs();
                    let dy = (v.fract().abs() - 0.5).abs();
                    dx * dx + dy * dy < 0.055
                }
                "checker" => (u.floor() as i64 + v.floor() as i64).rem_euclid(2) != 0,
                _ => (0.5 + 0.5 * (u * std::f32::consts::TAU).sin()) >= 0.5,
            };
            let rgb = if alternate { end } else { start };
            let amount = f32::from(coverage) / 255.0 * strength;
            tint_pixel(output.get_pixel_mut(x, y), rgb, amount);
        }
    }
}

fn frame_widths(c:&Map<String,Value>)->(u32,u32) {
    let size=int(c,"size",24,1,250) as u32;
    match c.get("position").and_then(Value::as_str) {
        Some("outside")=>(0,size),
        Some("center")=>(size-size/2,size/2),
        _=>(size,0)
    }
}

// Both sides share a chamfer distance field. Crossing an alpha boundary
// starts a new distance, with the area beyond the bitmap treated as empty.
fn frame_distances(alpha:&GrayImage)->Vec<u16> {
    let w=alpha.width() as usize;
    let h=alpha.height() as usize;
    let mut d=vec![1024u16;w*h];
    let threshold=if alpha.as_raw().iter().any(|&a|a>=128) {128} else {1};
    let inside=|i:usize| alpha.as_raw()[i]>=threshold;
    for reverse in [false,true] {
        for k in 0..d.len() {
            let i=if reverse {d.len()-1-k} else {k};
            let x=k%w;
            let y=k/w;
            let filled=inside(i);
            let mut best=d[i];
            if filled && (x==0 || y==0) {best=3;}
            let mut check=|step:usize,cost:u16|{
                let j=if reverse {i+step} else {i-step};
                best=best.min(if filled!=inside(j) {cost} else {d[j]+cost});
            };
            if x>0 {check(1,3);}
            if y>0 {
                check(w,3);
                if x>0 {check(w+1,4);}
                if x+1<w {check(w-1,4);}
            }
            d[i]=best;
        }
    }
    for (i,v) in d.iter_mut().enumerate() {
        if inside(i) {*v|=0x8000;}
    }
    d
}

fn frame_noise(x:u32,y:u32)->f32 {
    let mut n=x.wrapping_mul(0x9e3779b9)^y.wrapping_mul(0x85ebca6b);
    n=(n^(n>>16)).wrapping_mul(0x7feb352d);
    n=(n^(n>>15)).wrapping_mul(0x846ca68b);
    (n^(n>>16)) as f32 / u32::MAX as f32
}

// Smooth noise at several scales keeps worn ink in clusters instead of
// scattering independent pixels. The fibre coordinate follows the alpha edge.
fn ink_noise(x:f32,y:f32)->f32 {
    let (a,b)=(x.floor() as i32 as u32,y.floor() as i32 as u32);
    let (u,v)=(x-x.floor(),y-y.floor());
    let (r,d)=(a.wrapping_add(1),b.wrapping_add(1));
    let mix=|a:f32,b:f32,t:f32|a+(b-a)*t;
    mix(mix(frame_noise(a,b),frame_noise(r,b),u),mix(frame_noise(a,d),frame_noise(r,d),u),v)
}

fn distressed_ink(kind:i32,x:f32,y:f32,t:f32,size:f32,rough:f32,corner:f32,grain:f32)->f32 {
    let (u,v)=(x/size,y/size);
    let amplitude=0.25+rough;
    let t=(t+(grain-0.5)*(rough-0.75).max(0.)).clamp(0.,1.);
    let wide=ink_noise(u*0.68,v*0.68);
    let mid=ink_noise(u*3.1,v*3.1);
    let fine=ink_noise(u*11.,v*11.);
    let fleck=0.36*mid+0.34*fine+0.30*grain;
    let modulate=|v:f32|0.5+(v-0.5)*amplitude;
    let (wide,fine,fleck,grain)=(modulate(wide),modulate(fine),modulate(fleck),modulate(grain));
    let cloud=0.38*wide+0.62*fleck;
    let hard=|a:f32| (a*32.+0.5).clamp(0.,1.);
    let coverage=match kind {
        10=>{
            let drift=ink_noise(u*0.32,v*0.32);
            let fibres=ink_noise((u+v)*0.46,(t+0.24*wide+0.21*drift)*size*0.83);
            let load=0.19+0.27*corner+0.69*(wide-0.5);
            hard(load-t+0.62*(fibres-0.5)+0.23*(fleck-0.5))
        }
        11=>hard(0.32-t+0.13*(wide-0.5)+0.36*(ink_noise((u+v)*6.,v*2.)-0.5)
            +0.21*(fine-0.5)+0.10*(grain-0.5)),
        12=>{
            let depth=0.07+0.46*corner+0.18*wide;
            hard(depth-t+1.32*(fleck-0.5))*hard(cloud-0.29)
        }
        13=>hard(0.69-t+0.52*(wide-0.5)+0.61*(fleck-0.5)),
        14=>{
            let coat=hard(0.49-t+0.60*(cloud-0.5))*hard(fleck-0.20);
            let drops=hard(fleck-0.49-t*0.33);
            coat.max(drops)
        }
        _=>((0.42+0.32*corner-t+1.38*(cloud-0.5))*2.4+0.26).clamp(0.,1.)
    };
    coverage
}

// Distances to the four paper edges, in source coordinates.
fn paper_edges(x:f32,y:f32,w:f32,h:f32)->[f32;4] {
    [x,w-x,y,h-y]
}

// Two rotated bands prevent square single-pixel islands at high zoom.
fn round_grain(x:f32,y:f32,f:f32)->f32{
    let (a,b)=((0.8*x+0.6*y)*f, (0.8*y-0.6*x)*f);
    let g=0.76*ink_noise(a*0.28,b*0.28)+0.24*ink_noise(x*f*0.55,y*f*0.55);
    (0.5+(g-0.5)*1.85).clamp(0.,1.)
}

fn paper_grunge(kind:i32,x:f32,y:f32,w:f32,h:f32,t:f32,size:f32,rough:f32,samples:u32,frequency:f32,rounded:bool)->f32 {
    let dx=x.min(w-x);
    let dy=y.min(h-y);
    let u=(x+71.)/size+(kind-16) as f32*7.31;
    let v=(y+39.)/size;
    let sx=(x/w).clamp(0.,1.);
    let sy=(y/h).clamp(0.,1.);
    let corner=(1.-dx.abs().max(dy.abs())/(size*2.2)).max(0.);
    let diagonal=(sx-sy).abs();
    let along=if dx.abs()<dy.abs(){sy}else{sx};
    let coarse=ink_noise(u*1.7,v*1.7)-0.5;
    let mid=ink_noise(u*6.,v*6.)-0.5;
    let fine=ink_noise(u*19.*frequency,v*19.*frequency)-0.5;
    let dust=(if rounded {round_grain(x,y,frequency)} else {frame_noise(((x+1024.)*samples as f32) as u32,((y+1024.)*samples as f32) as u32)})-0.5;
    let rough=0.15+rough*0.8;
    let grit=rough*(0.39*coarse+0.38*mid+0.52*fine+0.69*dust);
    let cut=|a:f32|(a*28.+0.5).clamp(0.,1.);
    // Random droplets with sparse centres and a denser spray near the edge.
    let drop_at=|scale:f32|{
        let (a,b)=(u*scale,v*scale);
        let (i,j)=(a.floor() as i32 as u32,b.floor() as i32 as u32);
        let r=frame_noise(i,j);
        let px=a-a.floor()-0.25-0.5*frame_noise(j,i);
        let py=b-b.floor()-0.25-0.5*frame_noise(i^75,j);
        let radius=0.05+0.2*frame_noise(j^819,i);
        cut(r-0.61-0.34*t)*cut(radius-(px*px+py*py).sqrt())
    };
    let drops=||drop_at(6.).max(drop_at(13.));
    let ink=match kind {
        16=>((0.16+0.25*sx+corner*(0.17+0.41*sx)-t+grit)*2.65+0.28).clamp(0.,1.).max(drops()*0.72),
        17=>((0.11+corner*(0.30+0.48*diagonal)-t+grit)*2.2+0.28).clamp(0.,1.).max(drops()),
        18=>{
            let gap=if dy.abs()<dx.abs() {cut((along-0.44).abs()-0.08+0.08*mid+0.09*grit)} else {1.};
            let bristle=ink_noise(along*4.,t*size+along*6.)-0.5;
            let load=0.12+0.55*corner*corner+0.17*corner+0.12*coarse;
            gap*cut(load-t+if sx<0.5 {rough*0.32*bristle+0.15*grit}else{grit*0.69})
        }
        19=>{
            let weave=frame_noise((x+1024.) as u32,31)-0.5;
            let tape=cut(0.95-(dx.abs()+dy.abs())/size);
            tape.max(cut(0.51+0.36*corner-t+grit+weave*0.14))
        }
        20=>{
            let chips=ink_noise(u*3.1+v*2.,v*2.2-u*1.7);
            cut(0.33+0.22*corner-t+grit)*cut(chips+0.38*grit-0.14)
                .max(0.0)
        }
        _=>{
            let ray=ink_noise((u+v)*1.3,(v-u)*19.);
            let burst=cut(diagonal-0.58+0.24*mid)*cut(ray-0.68+0.17*grit);
            let line=cut(0.23+0.12*corner-t+0.25*grit);
            line.max(burst).max(drops()*cut(diagonal-0.36))
        }
    };
    let value=if kind==20 {ink.max(drops()*0.84)} else {ink};
    let rim=match kind {
        19=>cut(t-0.14+0.26*coarse+0.10*mid+0.16*corner+0.05*dust),
        20=>cut(t-0.075+0.23*coarse+0.11*mid+0.06*fine),
        21=>cut(t-0.066+0.06*coarse+0.055*mid+0.11*corner),
        _=>1.
    };
    let value=value*rim;
    value*cut(1.-t)
}

// Distinguish the outside of a printed stroke from its inward overspray.
// For centered frames the two halves meet on a solid spine.
fn print_frame(k:i32,x:f32,y:f32,w:f32,h:f32,t:f32,size:f32,rough:f32,outer:bool,samples:u32,frequency:f32,rounded:bool)->f32 {
    let a=x/w;
    let b=y/h;
    let dx=x.min(w-x);
    let dy=y.min(h-y);
    let v_edge=dx.abs()<dy.abs();
    let along=if v_edge {b}else{a};
    let u=x/size+k as f32*3.13;
    let v=y/size+17.1;
    let cut=|z:f32|(z*38.+0.5).clamp(0.,1.);
    let grain=(if rounded {round_grain(x,y,frequency)} else {frame_noise(((x+1024.)*samples as f32) as u32,((y+1024.)*samples as f32) as u32)})-0.5;
    let cloud=ink_noise(u*2.,v*2.)-0.5;
    let chip=ink_noise(7.*u+3.*v,7.*v-2.*u)-0.5;
    let grit=ink_noise(u*20.*frequency,v*20.*frequency)-0.5;
    let fleck=(0.44*cloud+0.38*chip+0.42*grit+0.56*grain)*(0.15+rough*0.8);
    let corner=(1.-dx.abs().max(dy.abs())/(size*1.65)).max(0.);
    let diag=(a-b).abs().min(1.);
    let dots=|scale:f32,skew:f32|{
        let (xx,yy)=((u+v*skew)*scale,v*scale);
        let (i,j)=(xx.floor() as i32 as u32,yy.floor() as i32 as u32);
        let r=frame_noise(i,j);
        let px=xx-xx.floor()-0.24-0.52*frame_noise(j,i);
        let py=yy-yy.floor()-0.24-0.52*frame_noise(i^75,j);
        let radius=0.04+0.21*frame_noise(j^819,i);
        cut(r-0.48-0.43*t)*cut(radius-(px*px+py*py).sqrt()+0.057*grain)
    };
    let mist=||dots(13.,0.3).max(dots(24.,0.));
    let ink=match k {
        23=>{
            let density=0.13+0.15*a+0.5*corner*(0.35+a);
            let soot=((density-t+fleck)*2.1+0.32).clamp(0.,1.);
            if outer {cut(0.13-t+0.4*fleck).max(dots(7.,-1.1)*0.82)}
            else {soot.max(mist()*0.66).max(dots(5.,-1.2)*0.7)}
        }
        24=>{
            let load=0.16+corner*(0.26+0.5*diag);
            if outer {cut(0.09-t+fleck*0.22)} else {
                ((load-t+fleck)*1.7+0.33).clamp(0.,1.)
                    .max(dots(4.,0.)).max(mist()).max(cut(0.076-t+0.08*grit))
            }
        }
        25=>{
            let gap=if v_edge {1.} else {cut((along-if b<0.5 {0.45}else{0.51}).abs()-0.09+0.065*chip+0.026*grain)};
            let stripe=ink_noise(along*4.,t*size+along*6.);
            let load=if v_edge && a<0.5 {0.105+0.63*corner+0.18*stripe+0.12*chip}
                else {0.21+0.8*corner+fleck*0.76};
            let trim=if outer {0.35}else{1.};
            let stroke=cut(load*trim-t)*gap;
            let drip=if b>0.5 && outer {
                let offset=(a-0.78+0.026*t)*w/size;
                cut(0.055+0.013*grain-offset.abs())*cut(0.64-t)
                    .max(cut(0.078-offset.hypot(t-0.62)))
            }else{0.};
            // Broken, angled brush fibres at the two ends of each stroke.
            let bristles=if !v_edge {
                let fibre=ink_noise(u*49.+t*2.,v*1.6);
                cut(fibre-0.62+0.14*grain)*cut(0.21+0.38*cloud+0.21*chip-t)*gap
            }else{0.};
            stroke.max(drip).max(bristles)
        }
        26=>{
            let weave=(frame_noise((x+512.) as u32,7)+frame_noise(37,(y+512.) as u32)-1.)*0.15;
            let tape=cut(0.53-((dx+dy)/size-0.11).abs()+0.08*grain)*cut(1.48-(dx-dy).abs()/size);
            let load=if outer {0.23+0.26*cloud+0.22*chip+0.19*corner}else{0.65+0.26*corner+weave};
            tape.max(cut(load-t+fleck*0.85)).max(mist()*0.7)
        }
        27=>{
            let tear=ink_noise(u*2.7+v*2.7,v*2.7-u*2.7);
            let load=if outer {0.035+0.37*tear+0.15*chip}else{0.32+0.32*corner};
            cut(load-t+fleck*(if outer {0.36}else{1.}))*cut(0.35+chip+0.36*grain+0.12*corner)
                +mist()*0.78
        }
        _=>{
            let base=cut((if outer {0.22}else{0.16})-t+0.29*fleck);
            let (rx,ry)=if a>b {(x-w+0.09*w,y-0.04*h)} else {(x-0.05*w,y-h+0.05*h)};
            let radius=rx.hypot(ry)/size;
            let angle=ry.atan2(rx);
            let ray=ink_noise(angle*14.+51.,radius*1.2);
            let jet=cut(0.22+0.9*ray.powi(4)+fleck*0.36-radius);
            let splash=dots(4.,0.22).max(dots(8.,0.35)).max(dots(6.,-1.65))*cut(diag+0.29*cloud-0.44);
            base.max(jet).max(splash).max(cut(0.3-t+fleck)*0.34)
        }
    };
    ink.clamp(0.,1.)*cut(1.-t)
}

fn render_frame(out:&mut RgbaImage,alpha:&GrayImage,c:&Map<String,Value>,pad:u32,scale:u32) {
    let (inner,outer)=frame_widths(c);
    let rough=int(c,"roughness",75,0,100) as f32/100.;
    let kind=int(c,"variant",0,0,28);
    let samples=int(c,"definition",1,1,8) as u32;
    let frequency=2f32.powf((int(c,"grain_detail",50,0,100) as f32-50.)/32.);
    let sides=["left","right","top","bottom"].map(|k|c.get(k).and_then(Value::as_bool).unwrap_or(true));
    if !sides.iter().any(|v|*v) {return;}
    let aged=c.get("aged").and_then(Value::as_bool)==Some(true);
    let rgb=color(c,"color",[0,0,0]);
    let strength=opacity(c);
    let w=alpha.width() as usize;
    let sw=(alpha.width()-2*pad) as f32;
    let sh=(alpha.height()-2*pad) as f32;
    if kind==22 {
        if !alpha.as_raw().iter().any(|v|*v!=0) {return;}
        for (x,y,pixel) in out.enumerate_pixels_mut(){
            let px=x as f32-pad as f32+0.5;
            let py=y as f32-pad as f32+0.5;
            let edges=paper_edges(px,py,sw,sh);
            let mut depth=f32::INFINITY;
            let mut outside=false;
            for k in 0..4 {
                let factor=if k==3 {3.} else {1.};
                let margin=if sides[k] {outer as f32*factor} else {0.};
                if edges[k] < -margin {outside=true;break;}
                if sides[k] {depth=depth.min((edges[k]+margin)/((inner+outer) as f32*factor));}
            }
            if outside || depth>=1. {continue;}
            let mut noise=0.;
            for j in 0..samples {for i in 0..samples {
                noise+=frame_noise(x*samples+i,y*samples+j);
            }}
            let noise=noise/(samples*samples) as f32;
            let wear=if aged {rough*(16.*noise+29.*ink_noise(px/24.,py/24.)+34.*(1.-depth*6.).max(0.))} else {rough*4.*noise};
            let shade=wear+if depth>0.94 {19.}else{0.};
            let paper=if aged {[255.,240.,203.]}else{[255.,254.,251.]};
            over_pixel(pixel,paper.map(|v|(v-shade) as u8),(strength*255.).round() as u8);
        }
        return;
    }
    // Coverage is independent of ink color, opacity and the source RGB.
    type RimCache=(GrayImage,Vec<u16>,Option<(i32,u32,u32,u32,u32,[bool;4],u32,u32)>,Vec<f32>);
    thread_local! { static FIELD: std::cell::RefCell<Option<RimCache>>=const {std::cell::RefCell::new(None)}; }
    FIELD.with_borrow_mut(|cache|{
        if !cache.as_ref().is_some_and(|(mask,..)|mask==alpha) {
            *cache=Some((alpha.clone(),frame_distances(alpha),None,Vec::new()));
        }
        let (_,field,previous,coverage)=cache.as_mut().unwrap();
        let field=field.as_slice();
        let smooth=c.get("smooth_grains").and_then(Value::as_bool).unwrap_or(false);
        let rounded=smooth || c.get("round_grains").and_then(Value::as_bool).unwrap_or(false);
        let key=(kind,inner,outer,rough.to_bits(),samples+if rounded {16}else{0},sides,pad,frequency.to_bits());
        if *previous!=Some(key) {
            coverage.resize(field.len(),0.);
            let quality=samples;
            let samples=if rounded {1}else{samples};
            let calculate=|base:usize,chunk:&mut [f32]| {
            for (j,slot) in chunk.iter_mut().enumerate() {
            *slot=0.;
            let i=base+j;
            let dist=field[i];
            let inside=dist & 0x8000 != 0;
            let mut dist=dist & 0x7fff;
            let size=if inside {inner} else {outer} as f32;
            if dist as f32>size*3. {continue;}
            let px=(i%w) as f32-pad as f32+0.5;
            let py=(i/w) as f32-pad as f32+0.5;
            if sides!=[true;4] {
                let edges=paper_edges(px,py,sw,sh);
                let mut side=(0..4).min_by(|&a,&b|edges[a].total_cmp(&edges[b])).unwrap();
                // For cut-outs classify by outward normal, not bounding box.
                let signed=|j:usize| {let v=field[j]; (v&0x7fff) as i32*if v&0x8000!=0 {1}else{-1}};
                if i%w>0 && i%w+1<w && i>=w && i+w<field.len() {
                    let gx=signed(i+1)-signed(i-1);
                    let gy=signed(i+w)-signed(i-w);
                    if gx.abs()>gy.abs() {side=usize::from(gx<0);}
                    else if gy.abs()>gx.abs() {side=2+usize::from(gy<0);}
                }
                if !sides[side] {
                    // Extend enabled sides to square ends on a rectangular edge.
                    if !inside || (edges[side]-((dist as f32-1.5)/3.)).abs()>0.51 {continue;}
                    let nearest=(0..4).filter(|k|sides[*k]).map(|k|edges[k]).fold(f32::INFINITY,f32::min);
                    if nearest>=size {continue;}
                    dist=(nearest*3.+1.5) as u16;
                }
            }
            let x=(i%w) as u32+512-pad;
            let y=(i/w) as u32+512-pad;
            let t=((dist as f32-1.5)/(size*3.)).max(0.);
            // Integrate ink coverage, never the underlying layer. Reuse the
            // distance field and estimate its local slope only on the rim.
            let slope=|j:usize| {
                let v=field[j];
                let d=(v&0x7fff) as f32-1.5;
                if (v&0x8000!=0)==inside {d}else{-d}
            };
            let gx=if samples>1 && i%w>0 && i%w+1<w {(slope(i+1)-slope(i-1))/6.}else{0.};
            let gy=if samples>1 && i>=w && i+w<field.len() {(slope(i+w)-slope(i-w))/6.}else{0.};
            let mut total=0.;
            for sy in 0..samples { for sx in 0..samples {
            let ox=(sx as f32+0.5)/samples as f32-0.5;
            let oy=(sy as f32+0.5)/samples as f32-0.5;
            let (px,py)=(px+ox,py+oy);
            let t=(t+(gx*ox+gy*oy)/size).clamp(0.,1.);
            let grain=frame_noise(x*samples+sx,y*samples+sy);
            let grain=if rounded {round_grain(px,py,frequency)} else if frequency==1. {grain} else {
                let (u,v)=(px*frequency,py*frequency);
                let fractal=0.54*ink_noise(u,v)+0.30*ink_noise(u*2.03,v*2.03)+0.16*ink_noise(u*4.07,v*4.07);
                grain+(fractal-grain)*(frequency.log2().abs()*2.).min(1.)
            };
            let scale=(size*0.25/frequency).max(2.) as u32;
            let patch=frame_noise(x/scale,y/scale);
            let streak=frame_noise((x+y)/(scale*3),dist as u32/3);
            let torn=patch*0.52+frame_noise(x/2,y/2)*0.32+grain*0.16;
            let solid=|v:bool| if v {1.0f32} else {0.0};
            let amount=match kind {
                23..=28=>print_frame(kind,px,py,sw,sh,t,size,rough,!inside,samples,frequency,rounded),
                16..=21=>paper_grunge(kind,px,py,sw,sh,t,size,rough,samples,frequency,rounded),
                10..=15=>{
                    let px=px-0.5;
                    let py=py-0.5;
                    let dx=px.abs().min((alpha.width() as f32-2.*pad as f32-1.-px).abs());
                    let dy=py.abs().min((alpha.height() as f32-2.*pad as f32-1.-py).abs());
                    let corner=(1.-dx.max(dy)/(size*2.7)).max(0.);
                    distressed_ink(kind,px+37.,py+71.,t,size,rough,corner,grain)
                }
                0=>solid(t<1.-rough*(0.68*streak+0.32*grain) && grain>rough*0.09),
                1=>solid(t<1.-rough*torn),
                2=>solid(t<1.-rough*t*patch && grain>rough*(0.12+0.42*patch)),
                3=>solid(t<0.16 || torn>0.48+t*0.42-rough*0.1),
                4=>solid(t<0.24 || (t>0.72 && t<1.-rough*grain*0.2)),
                5=>solid(frame_noise((x+2*y)/2,(y+x/2)/32)>rough*0.48 && t<1.-rough*0.28*grain),
                6=>(1.-t*0.65)*(1.-rough*grain)*solid(t<1.-rough*patch*0.35),
                7=>solid(grain>(t+rough*0.18).min(0.99)),
                8=>((1.-t)*(1.6-rough*torn)).min(1.).powi(2),
                _=>{
                    let step=scale as f32;
                    let dx=((x%scale) as f32+ox)/step-0.5;
                    let dy=((y%scale) as f32+oy)/step-0.5;
                    solid(dx*dx+dy*dy<0.26*(1.-rough*t))
                }
            };
            total+=amount;
            }}
            *slot=total/(samples*samples) as f32;
            }
            };
            let workers=std::thread::available_parallelism().map_or(1,|n|n.get().min(12));
            if workers==1 || field.len()<65536 {
                calculate(0,coverage);
            } else {
                // Dynamic allocation keeps the dense top and bottom edges balanced.
                let queue=std::sync::Mutex::new(coverage.chunks_mut(8192).enumerate());
                std::thread::scope(|scope| {
                    for _ in 0..workers {
                        scope.spawn(|| loop {
                            let next=queue.lock().unwrap().next();
                            let Some((index,chunk))=next else {break};
                            calculate(index*8192,chunk);
                        });
                    }
                });
            }
            if rounded {frame_edges::round_edges(coverage,field,w,quality.max(3));}
            *previous=Some(key);
        }
        let aa=if c.get("antialias").and_then(Value::as_bool).unwrap_or(false){int(c,"aa_amount",100,0,100) as f32/100.}else{0.};
        if smooth {
            // Recover continuous ink contours before sampling the output grid.
            // Filter only coverage. The photo and its silhouette remain untouched.
            let (width,height)=out.dimensions();
            let scale=scale.clamp(1,8);
            let density=GrayImage::from_fn(width,height,|x,y|Luma([(coverage[(y*width+x) as usize]*255.).round() as u8]));
            let sigma=int(c,"curve_radius",14,5,40) as f32/10.;
            let preserve=c.get("keep_tones").and_then(Value::as_bool)==Some(true);
            // Keep the continuous ink density. Small-radius reconstruction keeps
            // the same spots and does not quantize shadows into solid ink.
            let surface=if preserve {
                let mut filtered=imageops::blur(&density,0.54+0.28*sigma+0.10*aa);
                for (p,original) in filtered.pixels_mut().zip(density.pixels()){
                    let mix=(0.75+0.12*sigma).min(1.);
                    p[0]=(original[0] as f32*(1.-mix)+p[0] as f32*mix).round() as u8;
                }
                filtered
            } else {imageops::blur(&density,sigma)};
            let enlarged=if scale>1 {Some(imageops::resize(&surface,width*scale,height*scale,imageops::FilterType::CatmullRom))}else{None};
            let map=enlarged.as_ref().unwrap_or(&surface);
            if scale>1 {
                *out=imageops::resize(out,width*scale,height*scale,imageops::FilterType::Triangle);
            }
            let edge=(0.24+aa*0.16)/(sigma*scale as f32);
            for (x,y,pixel) in out.enumerate_pixels_mut(){
                let i=((y/scale)*width+x/scale) as usize;
                let inside=field[i]&0x8000!=0;
                let extent=if inside {inner}else{outer};
                if (field[i]&0x7fff) as u32>extent*3 {continue;}
                let density=map.get_pixel(x,y)[0] as f32/255.;
                let u=((density-0.42)/edge+0.5).clamp(0.,1.);
                let amount=if preserve {
                    // Tighten steep transitions only. A linear ramp stays unchanged.
                    let d=scale;
                    let at=|x,y| map.get_pixel(x,y)[0] as f32/255.;
                    let dx=at((x+d).min(map.width()-1),y)-at(x.saturating_sub(d),y);
                    let dy=at(x,(y+d).min(map.height()-1))-at(x,y.saturating_sub(d));
                    let weight=((dx*dx+dy*dy-0.09)*1.75).clamp(0.,0.85);
                    let z=((density-0.5)/(0.52+0.18*aa)+0.5).clamp(0.,1.);
                    (density+weight*(z*z*(3.-2.*z)-density))*strength
                } else {u*u*(3.-2.*u)*strength};
                if amount>0. {
                    if inside {tint_pixel(pixel,rgb,amount);}
                    else {over_pixel(pixel,rgb,(amount*255.).round() as u8);}
                }
            }
            if field.len()>8_388_608 {*cache=None;}
            return;
        }
        for (i,pixel) in out.pixels_mut().enumerate(){
            let inside=field[i]&0x8000!=0;
            let size=if inside {inner}else{outer};
            if (field[i]&0x7fff) as u32>size*3 {continue;}
            let mut amount=coverage[i];
            if aa>0. {
                // Compact tent filter on the ink only. Never mix across the silhouette.
                let mut sum=amount*16.;
                let mut weight=16.;
                for dy in -1isize..=1 {
                    for dx in -1isize..=1 {
                        if dx==0 && dy==0 {continue;}
                        if (i%w).wrapping_add_signed(dx)>=w {continue;}
                        let j=i.wrapping_add_signed(dy*w as isize+dx);
                        if j>=field.len() || (field[i]^field[j])&0x8000!=0 {continue;}
                        let k=if dx==0 || dy==0 {3.}else{1.};
                        sum+=coverage[j]*k;
                        weight+=k;
                    }
                }
                amount+=(sum/weight-amount)*aa;
            }
            if amount<=0. {continue;}
            if inside {
                tint_pixel(pixel,rgb,amount*strength);
            } else {
                over_pixel(pixel,rgb,(amount*strength*255.).round() as u8);
            }
        }
        if field.len()>8_388_608 {*cache=None;}
    });
}

#[test]
fn smooth_grain_keeps_tonal_range_and_ink_mass(){
    let src=RgbaImage::from_pixel(160,160,Rgba([255;4]));
    let mut cfg=serde_json::json!({"frame":{"variant":24,"round_grains":true,"size":45,"definition":3}});
    let metrics=|cfg:&Value|{
        let img=render_layer_styles(&src,cfg).unwrap().unwrap().0;
        (img.pixels().map(|p|255-p[0] as u32).sum::<u32>() as f32,
         img.pixels().filter(|p|(25..230).contains(&p[0])).count())
    };
    let original=metrics(&cfg);
    cfg["frame"]["smooth_grains"]=Value::Bool(true);
    let sharp=metrics(&cfg);
    cfg["frame"]["keep_tones"]=Value::Bool(true);
    let soft=metrics(&cfg);
    assert!(soft.1>sharp.1 && (soft.0/original.0-1.).abs()<0.03);
}

#[test]
fn smooth_grain_preview_preserves_margin_and_legacy(){
    let src=RgbaImage::from_pixel(100,100,Rgba([231,243,210,255]));
    let mut cfg=serde_json::json!({"frame":{"variant":7,"round_grains":true,"position":"center","size":20}});
    let legacy=render_layer_styles(&src,&cfg).unwrap().unwrap();
    cfg["frame"]["smooth_grains"]=Value::Bool(true);
    let native=render_layer_styles(&src,&cfg).unwrap().unwrap();
    let (zoom,pad)=render_styles_scaled(&src,&cfg,4).unwrap().unwrap();
    assert_eq!(native.1,pad);
    assert_eq!(native.0.dimensions(),legacy.0.dimensions());
    assert_ne!(native.0,legacy.0);
    assert_eq!(zoom.width(),native.0.width()*4);
    assert_eq!(zoom[(240,240)],src[(50,50)]);
    cfg["frame"]["smooth_grains"]=Value::Bool(false);
    assert_eq!(render_layer_styles(&src,&cfg).unwrap().unwrap(),legacy);
}

#[test]
fn roughness_keeps_distinct_ink_at_low_settings(){
    let src=RgbaImage::from_pixel(120,120,Rgba([255;4]));
    for k in (10..29).filter(|k|*k!=22) {
        let cfg=serde_json::json!({"frame":{"variant":k,"size":36,"roughness":0}});
        let out=render_layer_styles(&src,&cfg).unwrap().unwrap().0;
        assert!((0..36).any(|y|(1..120).any(|x|out[(x,y)]!=out[(0,y)])),"kind {k}");
    }
}

#[test]
fn frame_definition_preserves_legacy_and_antialiases_ink() {
    let source=RgbaImage::from_pixel(64,64,image::Rgba([255;4]));
    for kind in 0..29 {
        let mut cfg=serde_json::json!({"frame":{"variant":kind,"size":12,"color":"#000000"}});
        let render=|cfg:&Value|render_layer_styles(&source,cfg).unwrap().unwrap().0;
        let original=render(&cfg);
        if kind==7 {
            cfg["frame"]["antialias"]=Value::Bool(true);
            let filtered=render(&cfg);
            assert!(filtered.pixels().any(|p|p[0]>0 && p[0]<255));
            cfg["frame"]["antialias"]=Value::Bool(false);
        }
        cfg["frame"]["definition"]=Value::from(1);
        assert_eq!(render(&cfg),original);
        for n in [2,3] {
            cfg["frame"]["definition"]=Value::from(n);
            let out=render(&cfg);
            assert_eq!(out.dimensions(),original.dimensions());
            assert_eq!(out[(32,32)],original[(32,32)]);
            if kind==7 {assert!(out.pixels().any(|p|p[0]>0 && p[0]<255));}
        }
    }
}

#[test]
fn frame_variants_follow_shape_and_preserve_transparency() {
    let mut src=RgbaImage::new(96,96);
    for (x,y,p) in src.enumerate_pixels_mut() {
        if (x as i32-48).pow(2)+(y as i32-48).pow(2)<40*40 {*p=Rgba([255;4]);}
    }
    let mut results=std::collections::HashSet::new();
    for variant in (0..22).chain(23..29) {
        let cfg=serde_json::json!({"frame":{"variant":variant,"size":12,"color":"#000000"}});
        let (img,pad)=render_layer_styles(&src,&cfg).unwrap().unwrap();
        assert_eq!(pad,0);
        assert!(img.pixels().zip(src.pixels()).all(|(a,b)|a[3]==b[3]));
        assert_eq!(img.get_pixel(48,48),src.get_pixel(48,48));
        assert!(img.pixels().any(|p|p[3]==255 && p[0]<200));
        assert!(results.insert(img.into_raw()));
    }
}

#[test]
fn frame_sides_and_photo_paper() {
    let src=RgbaImage::from_pixel(48,48,Rgba([80,90,100,255]));
    for variant in 0..=28 {
        for mask in 0..16 {
            let cfg=serde_json::json!({"frame":{"variant":variant,"size":6,
                "left":mask&1!=0,"right":mask&2!=0,"top":mask&4!=0,"bottom":mask&8!=0}});
            let (out,_)=render_layer_styles(&src,&cfg).unwrap().unwrap();
            for side in 0..4 {
                let changed=(16..30).any(|p|(0..6).any(|d|{
                    let (x,y)=[(d,p),(47-d,p),(p,d),(p,47-d)][side];
                    out.get_pixel(x,y)!=src.get_pixel(x,y)
                }));
                assert_eq!(changed,mask&(1<<side)!=0,"variant {variant} mask {mask} side {side}");
            }
        }
    }
    for position in ["inside","center","outside"] {
        let photo=|aged:bool| render_layer_styles(&src,&serde_json::json!({"frame":{"variant":22,"size":6,"aged":aged,"position":position}})).unwrap().unwrap();
        let (new,pad)=photo(false);
        assert_ne!(new,photo(true).0);
        assert_eq!(new.get_pixel(24+pad,24+pad),src.get_pixel(24,24));
        assert_eq!(new.get_pixel(24+pad,new.height()-1)[3],255);
    }
}

#[test]
fn frame_positions_use_total_width_and_expand_opaque_photos() {
    let src=RgbaImage::from_pixel(32,32,Rgba([255;4]));
    for (position,inner,outer) in [("inside",6,0),("center",3,3),("outside",0,6)] {
        let cfg=serde_json::json!({"frame":{"variant":1,"position":position,"size":6,"roughness":0}});
        let (img,pad)=render_layer_styles(&src,&cfg).unwrap().unwrap();
        assert_eq!(pad,outer);
        assert_eq!(img.width(),32+outer*2);
        for x in 0..16 {
            assert_eq!(img.get_pixel(x,16+pad).0,if x<inner+outer {[0,0,0,255]} else {[255;4]});
        }
    }
    let empty=RgbaImage::new(8,8);
    let cfg=serde_json::json!({"frame":{"position":"outside"}});
    assert!(render_layer_styles(&empty,&cfg).unwrap().unwrap().0.pixels().all(|p|p[3]==0));
}

fn render_stroke(output: &mut RgbaImage, alpha: &GrayImage, config: &Map<String, Value>) {
    let size = int(config, "size", 3, 0, 100) as u32;
    if size == 0 {
        return;
    }
    let position = config.get("position").and_then(Value::as_str).unwrap_or("outside");
    let stroke_color = color(config, "color", [255, 255, 255]);
    let strength = opacity(config);
    struct Outline {
        alpha: GrayImage, size: u32, position: String,
        outer: Option<GrayImage>, inner: Option<GrayImage>,
    }
    thread_local! { static LAST: std::cell::RefCell<Option<Outline>> = const { std::cell::RefCell::new(None) }; }
    LAST.with_borrow_mut(|slot| {
        if !slot.as_ref().is_some_and(|c| c.size == size && c.position == position && c.alpha == *alpha) {
            let expanded = (position != "inside").then(|| morphology(alpha,size,true));
            let outer = expanded.as_ref().map(|m| subtract_masks(m,alpha));
            let inner = matches!(position,"inside"|"center").then(|| {
                subtract_masks(expanded.as_ref().unwrap_or(alpha), &morphology(alpha,size,false))
            });
            *slot = Some(Outline {alpha:alpha.clone(), size, position:position.to_owned(), outer, inner});
        }
        let c = slot.as_ref().unwrap();
        if let Some(mask) = &c.outer { paint_mask(output,mask,stroke_color,strength); }
        if let Some(mask) = &c.inner { tint_mask(output,mask,stroke_color,strength); }
        if alpha.as_raw().len() > 16_777_216 { *slot = None; }
    });
}

fn render_bevel(output: &mut RgbaImage, alpha: &GrayImage, config: &Map<String, Value>) {
    let size = int(config, "size", 3, 0, 100) as f32;
    if size <= 0.0 {
        return;
    }
    let angle = float(config, "angle", 45.0).to_radians();
    let depth = int(config, "depth", 60, 0, 100) as f32 / 100.0;
    let opacity = opacity(config);
    let light = color(config, "highlight_color", [255, 255, 255]);
    let shade = color(config, "shadow_color", [0, 0, 0]);
    let contour = config.get("contour").and_then(Value::as_bool)==Some(true);
    let texture = config.get("texture").and_then(Value::as_bool)==Some(true);
    let frequency = std::f32::consts::TAU / int(config,"texture_scale",12,2,100) as f32;
    let height_map = blur_mask(alpha, (size/3.0).max(0.5));
    for y in 0..alpha.height() {
        for x in 0..alpha.width() {
            let center = f32::from(alpha.get_pixel(x, y)[0]) / 255.0;
            if center <= 0.0 {
                continue;
            }
            let left = f32::from(height_map.get_pixel(x.saturating_sub(1), y)[0]) / 255.0;
            let right = f32::from(height_map.get_pixel((x + 1).min(alpha.width() - 1), y)[0]) / 255.0;
            let top = f32::from(height_map.get_pixel(x, y.saturating_sub(1))[0]) / 255.0;
            let bottom = f32::from(height_map.get_pixel(x, (y + 1).min(alpha.height() - 1))[0]) / 255.0;
            let gx = (right - left) * 0.5;
            let gy = (bottom - top) * 0.5;
            let (gx,gy) = if texture {
                let (u,v)=(frequency*x as f32,frequency*y as f32);
                (gx+0.07*u.cos()*v.sin(),gy+0.07*v.cos()*u.sin())
            } else {(gx,gy)};
            let magnitude = gx.hypot(gy);
            let edge = (magnitude * size * 2.0).clamp(0.0, 1.0) * center;
            let edge = if contour {(edge*std::f32::consts::PI).sin().abs()} else {edge};
            if edge <= 0.0 {
                continue;
            }
            let directional = -(gx * angle.cos() + gy * angle.sin()) / magnitude.max(1e-6);
            let high_amount = edge * directional.max(0.0) * depth * opacity;
            let low_amount = edge * (-directional).max(0.0) * depth * opacity;
            let pixel = output.get_pixel_mut(x, y);
            tint_pixel(pixel, light, high_amount);
            tint_pixel(pixel, shade, low_amount);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::render_layer_styles;
    use image::{Rgba, RgbaImage};
    use serde_json::json;

    #[test]
    fn color_overlay_changes_rgb_but_preserves_source_alpha() {
        let source = RgbaImage::from_fn(2, 1, |x, _| {
            if x == 0 {
                Rgba([40, 100, 180, 128])
            } else {
                Rgba([0, 0, 0, 0])
            }
        });
        let effects = json!({
            "color_overlay": {
                "enabled": true,
                "color": "#FF0000",
                "opacity": 100
            }
        });

        let (styled, padding) = render_layer_styles(&source, &effects).unwrap().unwrap();

        assert_eq!(padding, 0);
        assert_eq!(styled.get_pixel(0, 0), &Rgba([148, 50, 90, 128]));
        assert_eq!(styled.get_pixel(1, 0), &Rgba([0, 0, 0, 0]));
    }

    #[test]
    fn outside_stroke_expands_bounds_without_changing_original_pixels() {
        let source = RgbaImage::from_pixel(1, 1, Rgba([20, 40, 60, 255]));
        let effects = json!({
            "stroke": {
                "enabled": true,
                "color": "#00FF00",
                "opacity": 100,
                "size": 1,
                "position": "outside"
            }
        });

        let (styled, padding) = render_layer_styles(&source, &effects).unwrap().unwrap();

        assert_eq!(padding, 1);
        assert_eq!(styled.dimensions(), (3, 3));
        assert_eq!(styled.get_pixel(1, 1), &Rgba([20, 40, 60, 255]));
        assert_eq!(styled.get_pixel(0, 1), &Rgba([0, 255, 0, 255]));
    }

    #[test]
    fn disabled_or_unknown_effects_do_not_change_source_or_bounds() {
        let source = RgbaImage::from_pixel(2, 2, Rgba([30, 60, 90, 255]));
        let effects = json!({
            "color_overlay": { "enabled": false, "color": "#FF0000" },
            "not_a_real_effect": { "enabled": true }
        });

        assert!(render_layer_styles(&source, &effects).unwrap().is_none());
    }

    #[test]
    fn stroke_positions_preserve_inside_alpha_and_expand_only_outside_pixels() {
        let source = RgbaImage::from_fn(5, 5, |x, y| {
            if (1..=3).contains(&x) && (1..=3).contains(&y) {
                Rgba([20, 40, 60, 255])
            } else {
                Rgba([0, 0, 0, 0])
            }
        });

        let inside = json!({"stroke":{"enabled":true,"color":"#FF0000","opacity":100,"size":1,"position":"inside"}});
        let (inside, inside_padding) = render_layer_styles(&source, &inside).unwrap().unwrap();
        assert_eq!(inside_padding, 0);
        assert_eq!(inside.dimensions(), source.dimensions());
        assert_eq!(inside.get_pixel(1, 2)[3], source.get_pixel(1, 2)[3]);
        assert_eq!(inside.get_pixel(1, 2)[0], 255);
        assert_eq!(inside.get_pixel(0, 2)[3], 0);

        let center = json!({"stroke":{"enabled":true,"color":"#FF0000","opacity":100,"size":1,"position":"center"}});
        let (center, center_padding) = render_layer_styles(&source, &center).unwrap().unwrap();
        assert_eq!(center_padding, 1);
        assert_eq!(center.get_pixel(2, 3)[3], 255);
        assert_eq!(center.get_pixel(1, 3)[3], 255);
        assert_eq!(center.get_pixel(0, 3)[3], 0);

        let outside = json!({"stroke":{"enabled":true,"color":"#FF0000","opacity":100,"size":1,"position":"outside"}});
        let (outside, outside_padding) = render_layer_styles(&source, &outside).unwrap().unwrap();
        assert_eq!(outside_padding, 1);
        assert_eq!(outside.get_pixel(2, 3)[3], 255);
        assert_eq!(outside.get_pixel(1, 3)[3], 255);
        assert_eq!(outside.get_pixel(2, 3)[0], 20);
    }

    #[test]
    fn every_supported_effect_renders_on_a_transparent_layer() {
        let source = RgbaImage::from_fn(12, 12, |x, y| {
            if (3..9).contains(&x) && (3..9).contains(&y) {
                Rgba([40, 100, 180, 210])
            } else {
                Rgba([0, 0, 0, 0])
            }
        });
        let effects = json!({
            "drop_shadow": { "enabled": true, "color": "#100000", "size": 2, "distance": 2 },
            "inner_shadow": { "enabled": true, "color": "#000010", "size": 2, "distance": 1 },
            "outer_glow": { "enabled": true, "color": "#FFFF00", "size": 2 },
            "inner_glow": { "enabled": true, "color": "#00FFFF", "size": 2 },
            "bevel": { "enabled": true, "size": 2, "depth": 80 },
            "satin": { "enabled": true, "color": "#FFFFFF", "size": 4 },
            "color_overlay": { "enabled": true, "color": "#FF0000", "opacity": 50 },
            "gradient_overlay": { "enabled": true, "color": "#FF0000", "end_color": "#0000FF", "angle": 30 },
            "pattern_overlay": { "enabled": true, "color": "#000000", "end_color": "#FFFFFF", "pattern": "checker", "scale": 4 },
            "stroke": { "enabled": true, "color": "#00FF00", "size": 1, "position": "center" }
        });

        let (styled, padding) = render_layer_styles(&source, &effects).unwrap().unwrap();

        assert!(padding > 0);
        assert_eq!(styled.width(), source.width() + 2 * padding);
        assert_eq!(styled.height(), source.height() + 2 * padding);
        assert_ne!(styled, source);
        assert!(styled.pixels().any(|pixel| pixel[3] > 0));
    }
}

#[test]
fn style_radial_gradient_can_be_reversed() {
    let mask = GrayImage::from_pixel(9,9,Luma([255]));
    for reverse in [true,false] {
        let mut out = RgbaImage::from_pixel(9,9,Rgba([0,0,0,255]));
        let cfg = serde_json::json!({"gradient_mode":"Radial","reverse":reverse,"opacity":100});
        render_gradient(&mut out,&mask,cfg.as_object().unwrap());
        assert_eq!(out.get_pixel(4,4)[0], if reverse {0} else {255});
        assert_eq!(out.get_pixel(4,0)[0], if reverse {255} else {0});
    }
}

#[test]
fn stroke_recolor_matches_fresh_render_and_fill_is_independent() {
    let source=RgbaImage::from_fn(29,31,|x,y| Rgba([255,30,10,if x>6 && y>5 {255} else {0}]));
    let render=|size, color:&str| render_layer_styles(&source,&serde_json::json!({
        "stroke":{"size":size,"color":color,"opacity":100},"fill_opacity":0
    })).unwrap().unwrap().0;
    let a=render(4,"#00ff00");
    let b=render(4,"#ff0000");
    assert_eq!(a.get_pixel(10,12).0,[0,255,0,255]);
    assert_eq!(b.get_pixel(10,12).0,[255,0,0,255]);
    assert_eq!(b.get_pixel(15,15)[3],0);
    let _=render(7,"#ff0000");
    assert_eq!(b,render(4,"#ff0000"));
}

#[test]
#[ignore = "Opt-in performance measurement"]
fn measure_outline_updates() {
    let source=RgbaImage::from_fn(1920,1080,|x,y| Rgba([250,150,90,if x>y {255} else {0}]));
    for recolor in [false,true] {
        let mut ms=Vec::new();
        for n in 0..11 {
            let cfg=serde_json::json!({"stroke":{"size":if recolor {30} else {20+n},
                "color":if n%2==0 {"#ff0000"} else {"#00ff00"}}});
            let t=std::time::Instant::now();
            std::hint::black_box(render_layer_styles(&source,&cfg).unwrap());
            if n>0 {ms.push(t.elapsed().as_secs_f64()*1000.0);}
        }
        ms.sort_by(f64::total_cmp);
        eprintln!("outline 1920x1080 recolor={recolor} median_ms={:.2}",(ms[4]+ms[5])/2.0);
    }
}

#[test]
fn multiple_strokes_reserve_the_largest_margin() {
    let source=RgbaImage::from_pixel(3,3,Rgba([255,255,255,255]));
    let (render,pad)=render_layer_styles(&source,&serde_json::json!({"stroke":{
        "size":2,"color":"#ff0000","copies":[{"size":5,"color":"#00ff00","opacity":50}]
    }})).unwrap().unwrap();
    assert_eq!(pad,5);
    assert_eq!(render.get_pixel(0,5)[1],255);
    assert!(render.get_pixel(4,5)[0]>0);
}
