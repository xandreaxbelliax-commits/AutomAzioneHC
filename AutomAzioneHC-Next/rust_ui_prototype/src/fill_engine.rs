use image::{GrayImage, Rgba, RgbaImage};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
#[derive(serde::Serialize,serde::Deserialize)]
pub enum GradientMode {
    #[default]
    Linear,
    Radial,
    Reflected,
    Diamond,
    Angular,
}

impl GradientMode {
    pub(crate) fn key(self) -> &'static str {
        match self {
            Self::Linear => "linear",
            Self::Radial => "radial",
            Self::Reflected => "reflected",
            Self::Diamond => "diamond",
            Self::Angular => "angular",
        }
    }

    pub(crate) fn from_key(key: &str) -> Option<Self> {
        match key {
            "linear" => Some(Self::Linear),
            "radial" => Some(Self::Radial),
            "reflected" => Some(Self::Reflected),
            "diamond" => Some(Self::Diamond),
            "angular" => Some(Self::Angular),
            _ => None,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
#[derive(serde::Serialize,serde::Deserialize)]
pub struct FillStop {
    pub position: f32,
    pub color: [u8; 4],
}

#[derive(Clone, Copy, Debug, PartialEq)]
#[derive(serde::Serialize,serde::Deserialize)]
pub struct GradientOpacityStop {
    pub position: f32,
    /// Opacity from 0 to 1, independent of color-stop positions.
    pub opacity: f32,
}

pub(crate) fn gradient_opacity(stops: &[GradientOpacityStop], position: f32) -> Option<f32> {
    let first = stops.first()?;
    if position <= first.position {
        return Some(first.opacity);
    }
    for pair in stops.windows(2) {
        if position <= pair[1].position {
            let t = ((position - pair[0].position)
                / (pair[1].position - pair[0].position).max(f32::EPSILON))
                .clamp(0.0, 1.0);
            return Some((pair[0].opacity + (pair[1].opacity - pair[0].opacity) * t).clamp(0.0, 1.0));
        }
    }
    stops.last().map(|stop| stop.opacity.clamp(0.0, 1.0))
}

#[derive(Clone, Debug, PartialEq)]
pub enum FillPaint {
    Solid([u8; 4]),
    Gradient {
        stops: Vec<FillStop>,
        opacity_stops: Vec<GradientOpacityStop>,
        mode: GradientMode,
        angle_degrees: f32,
    },
}

/// Finds pixels similar to the seed. Transparent seeds match transparent pixels;
/// opaque or partially transparent seeds match nontransparent pixels by RGB.
pub fn flood_mask(
    source: &RgbaImage,
    seed: (u32, u32),
    tolerance: u8,
    contiguous: bool,
) -> Option<GrayImage> {
    let (width, height) = source.dimensions();
    if seed.0 >= width || seed.1 >= height {
        return None;
    }
    let seed_color = source.get_pixel(seed.0, seed.1).0;
    let mut mask = GrayImage::new(width, height);
    let rgba = source.as_raw();
    let matches_seed = |index: usize| {
        let pixel = &rgba[index * 4..index * 4 + 4];
        if seed_color[3] == 0 {
            pixel[3] == 0
        } else {
            pixel[3] != 0 && (0..3).all(|channel| pixel[channel].abs_diff(seed_color[channel]) <= tolerance)
        }
    };
    if !contiguous {
        for (index, value) in mask.as_mut().iter_mut().enumerate() {
            if matches_seed(index) { *value = 255; }
        }
        return Some(mask);
    }

    // Visit horizontal runs instead of queuing every pixel of a large region.
    let width = width as usize;
    let height = height as usize;
    let values = mask.as_mut();
    let fill_run = |values: &mut [u8], x: usize, y: usize| -> Option<(usize, usize)> {
        let row = y * width;
        if values[row + x] != 0 || !matches_seed(row + x) { return None; }
        let mut left = x;
        while left > 0 && values[row + left - 1] == 0 && matches_seed(row + left - 1) { left -= 1; }
        let mut right = x + 1;
        while right < width && values[row + right] == 0 && matches_seed(row + right) { right += 1; }
        values[row + left..row + right].fill(255);
        Some((left, right))
    };
    let (left, right) = fill_run(values, seed.0 as usize, seed.1 as usize)?;
    let mut pending = vec![(seed.1 as usize, left, right)];
    while let Some((y, left, right)) = pending.pop() {
        for next_y in [y.checked_sub(1), (y + 1 < height).then_some(y + 1)].into_iter().flatten() {
            let mut x = left;
            while x < right {
                if let Some((run_left, run_right)) = fill_run(values, x, next_y) {
                    pending.push((next_y, run_left, run_right));
                    x = run_right;
                } else {
                    x += 1;
                }
            }
        }
    }
    Some(mask)
}

pub fn paint_mask(
    source: &RgbaImage,
    area: &GrayImage,
    clip: Option<&GrayImage>,
    paint: &FillPaint,
) -> Result<RgbaImage, &'static str> {
    paint_mask_with_options(source, area, clip, paint, 1.0, false)
}

pub fn paint_mask_with_options(
    source: &RgbaImage,
    area: &GrayImage,
    clip: Option<&GrayImage>,
    paint: &FillPaint,
    opacity: f32,
    lock_alpha: bool,
) -> Result<RgbaImage, &'static str> {
    paint_directed(source, area, clip, paint, opacity, lock_alpha, None)
}

pub(crate) fn paint_directed(
    source: &RgbaImage, area: &GrayImage, clip: Option<&GrayImage>,
    paint: &FillPaint, opacity: f32, lock_alpha: bool,
    drag: Option<([f32;2],[f32;2])>,
) -> Result<RgbaImage, &'static str> {
    if source.dimensions() != area.dimensions()
        || clip.is_some_and(|mask| mask.dimensions() != source.dimensions())
    {
        return Err("La maschera del riempimento non corrisponde al livello.");
    }
    let mut bounds: Option<(u32, u32, u32, u32)> = None;
    for (x, y, pixel) in area.enumerate_pixels() {
        if pixel[0] > 0 && clip.is_none_or(|m| m.get_pixel(x,y)[0] > 0) {
            bounds = Some(
                bounds.map_or((x, y, x + 1, y + 1), |(left, top, right, bottom)| {
                    (left.min(x), top.min(y), right.max(x + 1), bottom.max(y + 1))
                }),
            );
        }
    }
    let Some(bounds) = bounds else {
        return Ok(source.clone());
    };
    let sorted_stops = match paint {
        FillPaint::Solid(_) => None,
        FillPaint::Gradient { stops, .. } => {
            let mut sorted = stops.clone();
            sorted.sort_by(|left, right| left.position.total_cmp(&right.position));
            Some(sorted)
        }
    };
    let geometry = match paint {
        FillPaint::Gradient { mode, angle_degrees, .. } => Some(GradientGeometry::new(*mode, *angle_degrees)),
        FillPaint::Solid(_) => None,
    };
    let axis = drag.and_then(|([x,y],[ex,ey])| {
        let dx=ex-x;
        let dy=ey-y;
        let len2=dx*dx+dy*dy;
        (len2>1e-8).then(|| (x,y,dx/len2,dy/len2))
    });
    let mut output = source.clone();
    for y in bounds.1..bounds.3 {
        for x in bounds.0..bounds.2 {
            let area_coverage = area.get_pixel(x, y)[0];
            let clip_coverage = clip.map_or(255, |mask| mask.get_pixel(x, y)[0]);
            let coverage = ((u16::from(area_coverage) * u16::from(clip_coverage) + 127) / 255) as u8;
            let coverage = (f32::from(coverage) * opacity.clamp(0.0, 1.0)).round() as u8;
            if coverage == 0 {
                continue;
            }
            let color = match paint {
                FillPaint::Solid(color) => *color,
                FillPaint::Gradient { .. } => {
                    let Some(stops) = sorted_stops.as_deref() else {
                        continue;
                    };
                    if stops.is_empty() {
                        continue;
                    }
                    let g = geometry.expect("gradient geometry");
                    let t = if let Some((cx,cy,dx,dy)) = axis {
                        let u=x as f32-cx;
                        let v=y as f32-cy;
                        g.project(u*dx+v*dy, v*dx-u*dy, 0.0)
                    } else { gradient_position(x,y,bounds,g) };
                    let mut color = sample_stops(stops, t);
                    if let FillPaint::Gradient { opacity_stops, .. } = paint {
                        if let Some(opacity) = gradient_opacity(opacity_stops, t) {
                            color[3] = (opacity * 255.0).round() as u8;
                        }
                    }
                    color
                }
            };
            let destination = output.get_pixel_mut(x, y);
            if lock_alpha {
                if destination[3] != 0 {
                    let amount = f32::from(coverage) / 255.0 * f32::from(color[3]) / 255.0;
                    for channel in 0..3 {
                        destination[channel] = (f32::from(destination[channel]) * (1.0 - amount)
                            + f32::from(color[channel]) * amount).round() as u8;
                    }
                }
            } else {
                *destination = source_over(*destination, color, coverage);
            }
        }
    }
    Ok(output)
}

fn gradient_position(
    x: u32,
    y: u32,
    bounds: (u32, u32, u32, u32),
    geometry: GradientGeometry,
) -> f32 {
    let (left, top, right, bottom) = bounds;
    geometry.position_in_bounds(
        (x - left) as f32,
        (y - top) as f32,
        right - left,
        bottom - top,
    )
}

/// Precompute direction once per fill or stroke, not once per pixel.
#[derive(Clone, Copy)]
pub(crate) struct GradientGeometry {
    mode: GradientMode,
    dx: f32,
    dy: f32,
}

impl GradientGeometry {
    pub(crate) fn new(mode: GradientMode, angle_degrees: f32) -> Self {
        let radians = if angle_degrees.is_finite() { angle_degrees.to_radians() } else { 0.0 };
        let (dy, dx) = radians.sin_cos();
        Self { mode, dx, dy }
    }

    /// Sample in pixel coordinates, matching the stable renderer's bounds.
    pub(crate) fn position_in_bounds(self, x: f32, y: f32, width: u32, height: u32) -> f32 {
        let Self { mode, dx, dy } = self;
        let w = width.saturating_sub(1) as f32;
        let h = height.saturating_sub(1) as f32;
        let span = (w * dx.abs() + h * dy.abs()).max(1.0);
        let length = match mode {
            GradientMode::Linear => span,
            GradientMode::Radial | GradientMode::Diamond => (w.max(h) * 0.5).max(1.0),
            _ => span * 0.5,
        };
        let u = (x - w * 0.5) / length;
        let v = (y - h * 0.5) / length;
        let along = u * dx + v * dy;
        let across = v * dx - u * dy;
        self.project(along, across, 0.5)
    }

    fn project(self, along:f32, across:f32, offset:f32) -> f32 {
        let position = match self.mode {
            GradientMode::Linear => along + offset,
            GradientMode::Reflected => along.abs(),
            GradientMode::Radial => along.hypot(across),
            GradientMode::Diamond => along.abs() + across.abs(),
            GradientMode::Angular => {
                let angle = if along == 0.0 && across == 0.0 { 0.0 } else { across.atan2(along) };
                (angle / std::f32::consts::TAU).rem_euclid(1.0)
            }
        };
        position.clamp(0.0, 1.0)
    }
}

pub(crate) fn sample_stops(stops: &[FillStop], t: f32) -> [u8; 4] {
    if stops.len() == 1 {
        return stops[0].color;
    }
    let first = stops[0];
    let last = *stops.last().expect("at least one stop");
    if t <= first.position {
        return first.color;
    }
    if t >= last.position {
        return last.color;
    }
    let pair = stops
        .windows(2)
        .find(|pair| t >= pair[0].position && t <= pair[1].position)
        .expect("t lies between gradient stops");
    let span = (pair[1].position - pair[0].position).max(f32::EPSILON);
    let weight = ((t - pair[0].position) / span).clamp(0.0, 1.0);
    std::array::from_fn(|channel| {
        (pair[0].color[channel] as f32
            + (pair[1].color[channel] as f32 - pair[0].color[channel] as f32) * weight)
            .round() as u8
    })
}

fn source_over(destination: Rgba<u8>, source: [u8; 4], coverage: u8) -> Rgba<u8> {
    if source[3] == 0 || coverage == 0 { return destination; }
    if source[3] == 255 && coverage == 255 { return Rgba(source); }
    let source_alpha = source[3] as f32 / 255.0 * coverage as f32 / 255.0;
    if source_alpha <= 0.0 {
        return destination;
    }
    let destination_alpha = destination[3] as f32 / 255.0;
    let output_alpha = source_alpha + destination_alpha * (1.0 - source_alpha);
    if output_alpha <= f32::EPSILON {
        return Rgba([0, 0, 0, 0]);
    }
    let mut output = [0; 4];
    for channel in 0..3 {
        let premultiplied = source[channel] as f32 * source_alpha
            + destination[channel] as f32 * destination_alpha * (1.0 - source_alpha);
        output[channel] = (premultiplied / output_alpha).round().clamp(0.0, 255.0) as u8;
    }
    output[3] = (output_alpha * 255.0).round().clamp(0.0, 255.0) as u8;
    Rgba(output)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn gradient_geometry_matches_stable_renderer_on_rectangular_bounds() {
        // Values sampled from fill_gradient.render with black/white stops.
        let points = [(0.0, 0.0), (6.0, 2.0), (11.0, 1.0), (6.0, 0.0), (0.0, 2.0), (12.0, 4.0)];
        let references = [
            (GradientMode::Linear, [0, 128, 200, 102, 26, 255]),
            (GradientMode::Radial, [255, 0, 217, 85, 255, 255]),
            (GradientMode::Reflected, [255, 0, 144, 51, 204, 255]),
            (GradientMode::Diamond, [255, 0, 255, 119, 255, 255]),
            (GradientMode::Angular, [114, 0, 221, 165, 101, 242]),
        ];
        for (mode, expected) in references {
            let geometry = GradientGeometry::new(mode, 37.0);
            for ((x, y), expected) in points.into_iter().zip(expected) {
                let actual = (geometry.position_in_bounds(x, y, 13, 5) * 255.0).round() as u8;
                assert!(actual.abs_diff(expected) <= 1, "{mode:?} at {x},{y}: {actual} != {expected}");
            }
        }
    }

    fn image() -> RgbaImage {
        let mut pixels = RgbaImage::new(4, 2);
        for y in 0..2 {
            for x in 0..4 {
                let color = if x < 2 {
                    [240, 240, 240, 255]
                } else {
                    [20, 20, 20, 255]
                };
                pixels.put_pixel(x, y, Rgba(color));
            }
        }
        pixels
    }

    #[test]
    #[ignore = "Opt-in benchmark; set AUTOMAZIONEHC_FILL_BENCH_DIR to export reference masks"]
    fn benchmark_fill_masks() {
        use std::{path::PathBuf, time::Instant};
        let folder = PathBuf::from(std::env::var_os("AUTOMAZIONEHC_FILL_BENCH_DIR").expect("benchmark folder"));
        std::fs::create_dir_all(&folder).unwrap();
        let mut source = RgbaImage::new(1024, 768);
        for (x, y, pixel) in source.enumerate_pixels_mut() {
            *pixel = if x < 64 || y < 48 || x >= 960 || y >= 720 {
                Rgba([17, 24, 31, 0])
            } else if (320..704).contains(&x) && (240..528).contains(&y) {
                Rgba([130, 110, 120, 255])
            } else {
                Rgba([100, 110, 120, 255])
            };
        }
        source.save(folder.join("source.png")).unwrap();
        for (name, seed) in [("transparent", (0, 0)), ("outer", (100, 100)), ("inner", (512, 384))] {
            for contiguous in [false, true] {
                let mut times = Vec::new();
                for _ in 0..5 {
                    let start = Instant::now();
                    let mask = std::hint::black_box(flood_mask(&source, seed, 10, contiguous).unwrap());
                    times.push(start.elapsed().as_secs_f64() * 1000.0);
                    std::hint::black_box(mask);
                }
                times.sort_by(f64::total_cmp);
                let mask = flood_mask(&source, seed, 10, contiguous).unwrap();
                mask.save(folder.join(format!("{name}-{contiguous}.png"))).unwrap();
                eprintln!("FILL_MASK_BENCH {name} contiguous={contiguous} median_ms={:.3}", times[2]);
            }
        }
    }

    #[test]
    fn contiguous_fill_stays_inside_connected_color_region() {
        let mask = flood_mask(&image(), (0, 0), 0, true).unwrap();
        assert_eq!(mask.get_pixel(0, 0)[0], 255);
        assert_eq!(mask.get_pixel(1, 1)[0], 255);
        assert_eq!(mask.get_pixel(2, 0)[0], 0);
    }

    #[test]
    fn global_fill_selects_matching_regions_separated_by_other_colors() {
        let mut pixels = image();
        pixels.put_pixel(3, 0, Rgba([240, 240, 240, 255]));
        let mask = flood_mask(&pixels, (0, 0), 0, false).unwrap();
        assert_eq!(mask.get_pixel(3, 0)[0], 255);
        assert_eq!(mask.get_pixel(2, 0)[0], 0);
    }

    #[test]
    fn tolerance_is_per_rgb_channel_and_respects_transparency() {
        let mut pixels = RgbaImage::new(2, 1);
        pixels.put_pixel(0, 0, Rgba([100, 100, 100, 0]));
        pixels.put_pixel(1, 0, Rgba([110, 108, 99, 255]));
        let mask = flood_mask(&pixels, (0, 0), 10, true).unwrap();
        assert_eq!(mask.get_pixel(1, 0)[0], 0);
        pixels.put_pixel(0, 0, Rgba([100, 100, 100, 1]));
        let mask = flood_mask(&pixels, (0, 0), 10, true).unwrap();
        assert_eq!(mask.get_pixel(1, 0)[0], 255);
        pixels.put_pixel(1, 0, Rgba([111, 108, 99, 255]));
        assert_eq!(flood_mask(&pixels, (0, 0), 10, true).unwrap().get_pixel(1, 0)[0], 0);
    }

    #[test]
    fn span_fills_match_four_neighbor_reference_on_varied_alpha_and_regions() {
        use std::collections::VecDeque;
        let mut random = 17_u32;
        for _ in 0..80 {
            let mut source = RgbaImage::new(13, 9);
            for pixel in source.pixels_mut() {
                random = random.wrapping_mul(1664525).wrapping_add(1013904223);
                let value = ((random >> 24) % 4) as u8 * 40;
                *pixel = Rgba([value, value / 2, value, if random & 8 == 0 { 0 } else { 255 }]);
            }
            for seed in [(0, 0), (6, 4), (12, 8)] {
                for contiguous in [false, true] {
                    let color = source.get_pixel(seed.0, seed.1).0;
                    let matches = |x, y| {
                        let p = source.get_pixel(x, y).0;
                        if color[3] == 0 { p[3] == 0 } else {
                            p[3] != 0 && (0..3).all(|c| p[c].abs_diff(color[c]) <= 40)
                        }
                    };
                    let mut expected = GrayImage::new(13, 9);
                    if contiguous {
                        let mut queue = VecDeque::from([seed]);
                        expected.put_pixel(seed.0, seed.1, image::Luma([255]));
                        while let Some((x, y)) = queue.pop_front() {
                            for (nx, ny) in [(x.wrapping_sub(1), y), (x + 1, y), (x, y.wrapping_sub(1)), (x, y + 1)] {
                                if nx < 13 && ny < 9 && expected.get_pixel(nx, ny)[0] == 0 && matches(nx, ny) {
                                    expected.put_pixel(nx, ny, image::Luma([255]));
                                    queue.push_back((nx, ny));
                                }
                            }
                        }
                    } else {
                        for y in 0..9 { for x in 0..13 {
                            if matches(x, y) { expected.put_pixel(x, y, image::Luma([255])); }
                        }}
                    }
                    assert_eq!(flood_mask(&source, seed, 40, contiguous).unwrap(), expected);
                }
            }
        }
    }

    #[test]
    fn solid_fill_obeys_soft_selection_and_preserves_unselected_pixels() {
        let source = RgbaImage::from_pixel(2, 1, Rgba([0, 0, 0, 255]));
        let area = GrayImage::from_pixel(2, 1, image::Luma([255]));
        let mut clip = GrayImage::new(2, 1);
        clip.put_pixel(0, 0, image::Luma([128]));
        let painted = paint_mask(
            &source,
            &area,
            Some(&clip),
            &FillPaint::Solid([255, 0, 0, 255]),
        )
        .unwrap();
        assert!(painted.get_pixel(0, 0)[0] >= 127 && painted.get_pixel(0, 0)[0] <= 128);
        assert_eq!(*painted.get_pixel(1, 0), Rgba([0, 0, 0, 255]));
    }

    #[test]
    fn fill_opacity_and_alpha_lock_preserve_transparency() {
        let mut source = RgbaImage::from_pixel(3, 1, Rgba([20, 40, 60, 128]));
        source.put_pixel(1, 0, Rgba([9, 8, 7, 0]));
        let area = GrayImage::from_pixel(3, 1, image::Luma([255]));
        let paint = FillPaint::Solid([220, 100, 20, 255]);
        let locked = paint_mask_with_options(&source, &area, None, &paint, 0.5, true).unwrap();
        assert_eq!(locked.get_pixel(0, 0)[3], 128);
        assert_eq!(*locked.get_pixel(1, 0), *source.get_pixel(1, 0));
        assert!((locked.get_pixel(0, 0)[0] as i16 - 120).abs() <= 1);
        let unlocked = paint_mask_with_options(&source, &area, None, &paint, 0.5, false).unwrap();
        assert!((unlocked.get_pixel(1, 0)[3] as i16 - 128).abs() <= 1);
        assert_eq!(paint_mask_with_options(&source, &area, None, &paint, 0.0, false).unwrap(), source);
    }

    #[test]
    fn gradient_interpolates_multiple_colors_inside_filled_region() {
        let source = RgbaImage::from_pixel(3, 1, Rgba([0, 0, 0, 255]));
        let area = GrayImage::from_pixel(3, 1, image::Luma([255]));
        let painted = paint_mask(
            &source,
            &area,
            None,
            &FillPaint::Gradient {
                opacity_stops: Vec::new(),
                stops: vec![
                    FillStop {
                        position: 0.0,
                        color: [255, 0, 0, 255],
                    },
                    FillStop {
                        position: 0.5,
                        color: [0, 255, 0, 255],
                    },
                    FillStop {
                        position: 1.0,
                        color: [0, 0, 255, 255],
                    },
                ],
                mode: GradientMode::Linear,
                angle_degrees: 0.0,
            },
        )
        .unwrap();
        assert_eq!(painted.get_pixel(0, 0)[0], 255);
        assert!(painted.get_pixel(1, 0)[1] > 200);
        assert_eq!(painted.get_pixel(2, 0)[2], 255);
    }

    #[test]
    fn independent_opacity_stops_do_not_change_color_positions() {
        let source = RgbaImage::from_pixel(5, 1, Rgba([0, 0, 0, 0]));
        let area = GrayImage::from_pixel(5, 1, image::Luma([255]));
        let paint = FillPaint::Gradient {
            stops: vec![
                FillStop { position: 0.0, color: [255, 0, 0, 255] },
                FillStop { position: 1.0, color: [0, 0, 255, 255] },
            ],
            opacity_stops: vec![
                GradientOpacityStop { position: 0.0, opacity: 1.0 },
                GradientOpacityStop { position: 0.25, opacity: 0.0 },
                GradientOpacityStop { position: 1.0, opacity: 1.0 },
            ],
            mode: GradientMode::Linear,
            angle_degrees: 0.0,
        };
        let output = paint_mask(&source, &area, None, &paint).unwrap();
        assert_eq!(output.get_pixel(1, 0)[3], 0);
        assert_eq!(output.get_pixel(0, 0).0, [255, 0, 0, 255]);
        assert_eq!(output.get_pixel(4, 0).0, [0, 0, 255, 255]);
        assert_eq!(output.get_pixel(2, 0)[3], 85);
    }

    #[test]
    fn gradient_fill_handles_invalid_mask_size() {
        let source = RgbaImage::new(2, 2);
        let area = GrayImage::new(1, 2);
        assert!(paint_mask(&source, &area, None, &FillPaint::Solid([0, 0, 0, 255])).is_err());
    }
}
