use std::{

    sync::atomic::{AtomicBool, Ordering},
};

#[cfg(test)] use std::collections::VecDeque;
use image::{GrayImage, RgbaImage};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct MaskAdjustments {
    pub background_threshold: u8,
    pub subject_threshold: u8,
    pub edge: i8,
    /// Tenths of a pixel, so the UI can match the stable application's 0.1 px step.
    pub feather_tenths: u8,
    pub border_width: u8,
    pub border_transparency: u8,
}

impl Default for MaskAdjustments {
    fn default() -> Self {
        Self {
            background_threshold: 0,
            subject_threshold: 255,
            edge: 0,
            feather_tenths: 0,
            border_width: 0,
            border_transparency: 0,
        }
    }
}

impl MaskAdjustments {
    pub const fn is_default(self) -> bool {
        self.background_threshold == 0
            && self.subject_threshold == 255
            && self.edge == 0
            && self.feather_tenths == 0
            && self.border_width == 0
            && self.border_transparency == 0
    }

    pub const fn is_valid(self) -> bool {
        self.background_threshold < self.subject_threshold
            && self.background_threshold <= 100
            && self.subject_threshold >= 155
            && self.edge >= -5
            && self.edge <= 5
            && self.feather_tenths <= 30
            && self.border_width <= 20
            && self.border_transparency <= 100
    }
}

/// Apply the same threshold remap, edge morphology, feather and transparent
/// border band used by the stable Python implementation.
pub fn adjust_mask(source: &GrayImage, adjustments: MaskAdjustments) -> Result<GrayImage, String> {
    adjust_mask_cancellable(source, adjustments, &AtomicBool::new(false))?
        .ok_or_else(|| "La regolazione della maschera è stata interrotta.".to_owned())
}

/// Adjust an AI mask while allowing a newer slider result to cancel stale work.
/// Returns `Ok(None)` when cancellation is requested.
pub fn adjust_mask_cancellable(
    source: &GrayImage,
    adjustments: MaskAdjustments,
    cancel: &AtomicBool,
) -> Result<Option<GrayImage>, String> {
    if source.width() == 0 || source.height() == 0 {
        return Err("La maschera IA è vuota.".to_owned());
    }
    if !adjustments.is_valid() {
        return Err("I parametri della maschera IA non sono validi.".to_owned());
    }

    if cancel.load(Ordering::Relaxed) {
        return Ok(None);
    }
    if adjustments.is_default() {
        return Ok(Some(source.clone()));
    }

    let low = u32::from(adjustments.background_threshold);
    let high = u32::from(adjustments.subject_threshold);
    let range = high - low;
    let width = source.width() as usize;
    let height = source.height() as usize;
    let mut result = GrayImage::new(source.width(), source.height());
    for y in 0..height {
        if cancel.load(Ordering::Relaxed) {
            return Ok(None);
        }
        let row_start = y * width;
        for x in 0..width {
            let value = u32::from(source.as_raw()[row_start + x]);
            result.as_mut()[row_start + x] = if value <= low {
                0
            } else if value >= high {
                255
            } else {
                round_ratio_half_even((value - low) * 255, range) as u8
            };
        }
    }

    if adjustments.edge != 0 {
        let Some(morphed) = morph_2d_cancellable(
            &result,
            adjustments.edge.unsigned_abs() as usize,
            adjustments.edge > 0,
            cancel,
        ) else {
            return Ok(None);
        };
        result = morphed;
    }

    if adjustments.feather_tenths > 0 {
        let sigma = f32::from(adjustments.feather_tenths) / 10.0;
        let Some(blurred) = pillow_gaussian_blur_cancellable(&result, sigma, cancel) else {
            return Ok(None);
        };
        result = blurred;
    }

    if adjustments.border_width > 0 && adjustments.border_transparency > 0 {
        let mut hard = GrayImage::new(result.width(), result.height());
        for y in 0..height {
            if cancel.load(Ordering::Relaxed) {
                return Ok(None);
            }
            let start = y * width;
            for x in 0..width {
                hard.as_mut()[start + x] = if result.as_raw()[start + x] >= 128 { 255 } else { 0 };
            }
        }
        let radius = usize::from(adjustments.border_width);
        let Some(dilated) = morph_2d_cancellable(&hard, radius, true, cancel) else {
            return Ok(None);
        };
        let Some(eroded) = morph_2d_cancellable(&hard, radius, false, cancel) else {
            return Ok(None);
        };
        let retain = 100 - u32::from(adjustments.border_transparency);
        for y in 0..height {
            if cancel.load(Ordering::Relaxed) {
                return Ok(None);
            }
            let start = y * width;
            for x in 0..width {
                let index = start + x;
                if dilated.as_raw()[index] > eroded.as_raw()[index] {
                    result.as_mut()[index] =
                        round_ratio_half_even(u32::from(result.as_raw()[index]) * retain, 100) as u8;
                }
            }
        }
    }

    Ok(Some(result))
}

/// Match Pillow's GaussianBlur: three extended box passes horizontally,
/// followed by three vertically. Each pass uses the same fixed-point weights
/// and rounding as Pillow's 8-bit implementation.
fn pillow_gaussian_blur_cancellable(
    source: &GrayImage,
    sigma: f32,
    cancel: &AtomicBool,
) -> Option<GrayImage> {
    let pass_radius = pillow_gaussian_box_radius(sigma, 3);
    let mut horizontal = source.clone();
    let mut row = vec![0; source.width() as usize];
    let mut row_blurred = vec![0; source.width() as usize];
    for _ in 0..3 {
        let mut next = GrayImage::new(source.width(), source.height());
        for y in 0..source.height() {
            if cancel.load(Ordering::Relaxed) {
                return None;
            }
            let start = y as usize * source.width() as usize;
            let end = start + source.width() as usize;
            row.copy_from_slice(&horizontal.as_raw()[start..end]);
            pillow_box_blur_line_into(&row, pass_radius, &mut row_blurred);
            next.as_mut()[start..end].copy_from_slice(&row_blurred);
        }
        horizontal = next;
    }

    let mut result = horizontal;
    let mut column = vec![0; source.height() as usize];
    let mut column_blurred = vec![0; source.height() as usize];
    for _ in 0..3 {
        let mut next = GrayImage::new(source.width(), source.height());
        for x in 0..source.width() {
            if cancel.load(Ordering::Relaxed) {
                return None;
            }
            for (y, value) in column.iter_mut().enumerate() {
                *value = result.as_raw()[y * source.width() as usize + x as usize];
            }
            pillow_box_blur_line_into(&column, pass_radius, &mut column_blurred);
            for (y, value) in column_blurred.iter().copied().enumerate() {
                next.as_mut()[y * source.width() as usize + x as usize] = value;
            }
        }
        result = next;
    }
    Some(result)
}

fn pillow_gaussian_box_radius(sigma: f32, passes: u32) -> f32 {
    // Pillow stores sigma2 in a C `float` before evaluating the remaining
    // radius formula in double precision.
    let sigma2 = f64::from(sigma * sigma / passes as f32);
    let length = (12.0 * sigma2 + 1.0).sqrt();
    let integer_radius = ((length - 1.0) / 2.0).floor();
    let fractional = (2.0 * integer_radius + 1.0)
        * (integer_radius * (integer_radius + 1.0) - 3.0 * sigma2)
        / (6.0 * (sigma2 - (integer_radius + 1.0).powi(2)));
    integer_radius as f32 + fractional as f32
}

fn pillow_box_blur_line_into(source: &[u8], radius: f32, output: &mut [u8]) {
    if source.is_empty() || radius <= 0.0 {
        output.copy_from_slice(source);
        return;
    }

    const FIXED_ONE: u64 = 1 << 24;
    let integer_radius = radius.floor() as i64;
    // Pillow evaluates this division in C `float` before truncating to u32.
    let denominator = radius * 2.0 + 1.0;
    let whole_weight = ((FIXED_ONE as f32) / denominator) as u64;
    let fractional_weight = (FIXED_ONE - (2 * integer_radius as u64 + 1) * whole_weight) / 2;
    let last = source.len() as i64 - 1;
    let sample = |position: i64| u64::from(source[position.clamp(0, last) as usize]);

    for (x, result) in output.iter_mut().enumerate() {
        let x = x as i64;
        let whole_sum: u64 = (-integer_radius..=integer_radius)
            .map(|offset| sample(x + offset) * whole_weight)
            .sum();
        let fractional_sum =
            (sample(x - integer_radius - 1) + sample(x + integer_radius + 1)) * fractional_weight;
        *result = ((whole_sum + fractional_sum + (1 << 23)) >> 24) as u8;
    }
}

fn round_ratio_half_even(numerator: u32, denominator: u32) -> u32 {
    let quotient = numerator / denominator;
    let remainder = numerator % denominator;
    match (remainder * 2).cmp(&denominator) {
        std::cmp::Ordering::Less => quotient,
        std::cmp::Ordering::Greater => quotient + 1,
        std::cmp::Ordering::Equal if quotient % 2 == 0 => quotient,
        std::cmp::Ordering::Equal => quotient + 1,
    }
}

fn morph_2d_cancellable(
    source: &GrayImage,
    radius: usize,
    maximum: bool,
    cancel: &AtomicBool,
) -> Option<GrayImage> {
    if radius == 0 {
        return Some(source.clone());
    }
    // Extend the current square by at most its diameter so no samples are skipped.
    let width = source.width() as usize;
    let height = source.height() as usize;
    let mut output = source.clone();
    let mut horizontal = GrayImage::new(source.width(), source.height());
    let mut covered = 0;
    while covered < radius {
        let step = (radius - covered).min(2 * covered + 1);
        let dx = step.min(width - 1);
        for (src, dst) in output.as_raw().chunks_exact(width).zip(horizontal.as_mut().chunks_exact_mut(width)) {
            if cancel.load(Ordering::Relaxed) { return None; }
            dst.copy_from_slice(src);
            merge_extrema(&mut dst[dx..], &src[..width-dx], maximum);
            merge_extrema(&mut dst[..width-dx], &src[dx..], maximum);
            for x in 0..dx {
                dst[x] = extreme(dst[x], src[0], maximum);
                dst[width-1-x] = extreme(dst[width-1-x], src[width-1], maximum);
            }
        }
        let rows = horizontal.as_raw();
        for (y, dst) in output.as_mut().chunks_exact_mut(width).enumerate() {
            if cancel.load(Ordering::Relaxed) { return None; }
            let row = |i: usize| &rows[i*width..(i+1)*width];
            dst.copy_from_slice(row(y));
            merge_extrema(dst, row(y.saturating_sub(step)), maximum);
            merge_extrema(dst, row((y+step).min(height-1)), maximum);
        }
        covered += step;
    }
    Some(output)
}

fn extreme(a: u8, b: u8, maximum: bool) -> u8 {
    if maximum { a.max(b) } else { a.min(b) }
}

fn merge_extrema(dst: &mut [u8], src: &[u8], maximum: bool) {
    for (a, &b) in dst.iter_mut().zip(src) { *a = extreme(*a, b, maximum); }
}

#[test]
fn verify_edge_extrema() {
    for (w,h) in [(1,1),(2,7),(33,29),(61,48)] {
        let input = GrayImage::from_fn(w,h,|x,y| image::Luma([((x*79+y*17+x*y)%256) as u8]));
        for maximum in [true,false] {
            for radius in 1..=20 {
                let actual = morph_2d_cancellable(&input,radius,maximum,&AtomicBool::new(false)).unwrap();
                let rows: Vec<_> = input.as_raw().chunks(w as usize).map(|r| morph_line(r,radius,maximum)).collect();
                for x in 0..w {
                    let col: Vec<_> = rows.iter().map(|r| r[x as usize]).collect();
                    let expected = morph_line(&col,radius,maximum);
                    for y in 0..h { assert_eq!(actual[(x,y)][0],expected[y as usize]); }
                }
            }
        }
    }
}

#[cfg(test)]
fn morph_line(source: &[u8], radius: usize, maximum: bool) -> Vec<u8> {
    if source.is_empty() {
        return Vec::new();
    }
    let last = source.len() as isize - 1;
    let value_at = |position: isize| source[position.clamp(0, last) as usize];
    let mut candidates = VecDeque::<isize>::new();
    let mut output = Vec::with_capacity(source.len());
    let radius = radius.min(isize::MAX as usize / 2) as isize;
    let add = |position: isize, candidates: &mut VecDeque<isize>| {
        let value = value_at(position);
        while candidates.back().is_some_and(|&old| {
            if maximum {
                value_at(old) <= value
            } else {
                value_at(old) >= value
            }
        }) {
            candidates.pop_back();
        }
        candidates.push_back(position);
    };

    for position in -radius..=radius {
        add(position, &mut candidates);
    }
    for x in 0..source.len() as isize {
        if x > 0 {
            let left = x - radius;
            while candidates.front().is_some_and(|&position| position < left) {
                candidates.pop_front();
            }
            add(x + radius, &mut candidates);
        }
        output.push(value_at(
            *candidates.front().expect("morphology window is nonempty"),
        ));
    }
    output
}

/// Apply a document-space subject mask to one raster layer without resizing it.
/// Fractional layer offsets sample the mask bilinearly; pixels outside the
/// document receive zero coverage.
pub fn apply_mask(
    source: &RgbaImage,
    mask: &GrayImage,
    offset: (f32, f32),
) -> Result<Option<RgbaImage>, String> {
    if source.width() == 0 || source.height() == 0 || mask.width() == 0 || mask.height() == 0 {
        return Err("Immagine o maschera IA vuota.".to_owned());
    }
    if !offset.0.is_finite() || !offset.1.is_finite() {
        return Err("La posizione del livello non è valida.".to_owned());
    }

    // At integer offsets every destination pixel maps to exactly one mask byte.
    // Keep the interpolated path for fractional positions and for coordinates
    // beyond the range in which f32 represents every integer exactly.
    let exact_integer_offset = offset.0.fract() == 0.0 && offset.1.fract() == 0.0
        && offset.0.abs() + source.width() as f32 <= 16_000_000.0
        && offset.1.abs() + source.height() as f32 <= 16_000_000.0;
    if exact_integer_offset {
        return Ok(apply_integer_mask(source, mask, (offset.0 as i64, offset.1 as i64)));
    }

    let mut output = source.clone();
    let mut changed = false;
    for (x, y, pixel) in output.enumerate_pixels_mut() {
        let coverage = sample_mask(mask, offset.0 + x as f32, offset.1 + y as f32);
        let alpha =
            ((u32::from(source.get_pixel(x, y)[3]) * u32::from(coverage) + 127) / 255) as u8;
        if alpha != pixel[3] {
            changed = true;
            pixel[3] = alpha;
            if alpha == 0 {
                pixel[0] = 0;
                pixel[1] = 0;
                pixel[2] = 0;
            }
        }
    }
    Ok(changed.then_some(output))
}

fn apply_integer_mask(source: &RgbaImage, mask: &GrayImage, offset: (i64, i64)) -> Option<RgbaImage> {
    let mut output = source.clone();
    let width = source.width() as usize;
    let mask_width = i64::from(mask.width());
    let mask_height = i64::from(mask.height());
    let start = (-offset.0).clamp(0, width as i64) as usize;
    let end = (mask_width - offset.0).clamp(0, width as i64) as usize;
    let mask_bytes = mask.as_raw();
    let mut changed = false;
    for (y, row) in output.as_mut().chunks_exact_mut(width * 4).enumerate() {
        let mask_y = offset.1 + y as i64;
        let (start, end) = if mask_y >= 0 && mask_y < mask_height && start < end {
            (start, end)
        } else {
            (0, 0)
        };
        let mask_row = if start < end {
            let first = (mask_y * mask_width + offset.0 + start as i64) as usize;
            &mask_bytes[first..first + end - start]
        } else {
            &[]
        };
        let (before, remainder) = row.split_at_mut(start * 4);
        let (inside, after) = remainder.split_at_mut((end - start) * 4);
        for pixel in before.chunks_exact_mut(4).chain(after.chunks_exact_mut(4)) {
            if pixel[3] != 0 {
                pixel.fill(0);
                changed = true;
            }
        }
        for (pixel, &coverage) in inside.chunks_exact_mut(4).zip(mask_row) {
            let alpha = pixel[3];
            if alpha == 0 || coverage == 255 {
                continue;
            }
            let next_alpha = ((u32::from(alpha) * u32::from(coverage) + 127) / 255) as u8;
            if next_alpha != alpha {
                changed = true;
                pixel[3] = next_alpha;
                if next_alpha == 0 {
                    pixel.fill(0);
                }
            }
        }
    }
    changed.then_some(output)
}

fn sample_mask(mask: &GrayImage, x: f32, y: f32) -> u8 {
    let left = x.floor() as i64;
    let top = y.floor() as i64;
    let horizontal = x - left as f32;
    let vertical = y - top as f32;
    let sample = |sample_x: i64, sample_y: i64| -> f32 {
        if sample_x < 0
            || sample_y < 0
            || sample_x >= i64::from(mask.width())
            || sample_y >= i64::from(mask.height())
        {
            0.0
        } else {
            f32::from(mask.get_pixel(sample_x as u32, sample_y as u32)[0])
        }
    };
    let right = left.saturating_add(1);
    let bottom = top.saturating_add(1);
    let upper = sample(left, top) * (1.0 - horizontal) + sample(right, top) * horizontal;
    let lower = sample(left, bottom) * (1.0 - horizontal) + sample(right, bottom) * horizontal;
    (upper * (1.0 - vertical) + lower * vertical)
        .round()
        .clamp(0.0, 255.0) as u8
}

#[cfg(test)]
mod tests {
    use super::{MaskAdjustments, adjust_mask, adjust_mask_cancellable, apply_mask, sample_mask};
    use image::{GrayImage, Luma, Rgba, RgbaImage};
    use std::sync::atomic::AtomicBool;

    fn reference_mask(source: &RgbaImage, mask: &GrayImage, offset: (f32, f32)) -> Option<RgbaImage> {
        let mut output = source.clone();
        for (x, y, pixel) in output.enumerate_pixels_mut() {
            let coverage = sample_mask(mask, offset.0 + x as f32, offset.1 + y as f32);
            let alpha = ((u32::from(pixel[3]) * u32::from(coverage) + 127) / 255) as u8;
            if alpha != pixel[3] {
                pixel[3] = alpha;
                if alpha == 0 { pixel.0.fill(0); }
            }
        }
        (output != *source).then_some(output)
    }

    #[test]
    fn integer_mask_matches_interpolated_reference_for_offsets_and_partial_alpha() {
        let source = RgbaImage::from_fn(29, 19, |x, y| {
            Rgba([(x * 17) as u8, (y * 31) as u8, 77, ((x * 13 + y * 7) % 256) as u8])
        });
        let mask = GrayImage::from_fn(21, 24, |x, y| Luma([((x * 19 + y * 11) % 256) as u8]));
        for x in [-40.0, -21.0, -5.0, 0.0, 7.0, 21.0, 40.0] {
            for y in [-30.0, -7.0, 0.0, 9.0, 24.0, 40.0] {
                assert_eq!(apply_mask(&source, &mask, (x, y)).unwrap(), reference_mask(&source, &mask, (x, y)));
            }
        }
        for offset in [(-0.5, 1.25), (2.5, -3.75), (0.0, 0.5)] {
            assert_eq!(apply_mask(&source, &mask, offset).unwrap(), reference_mask(&source, &mask, offset));
        }
    }

    #[test]
    #[ignore = "Opt-in CPU benchmark for cutout mask application"]
    fn benchmark_integer_mask_application() {
        use std::{hint::black_box, time::Instant};
        let source = RgbaImage::from_fn(1920, 1080, |x, y| Rgba([90, 120, 150, ((x + y) % 256) as u8]));
        let mask = GrayImage::from_fn(1920, 1080, |x, y| Luma([((x * 3 + y * 7) % 256) as u8]));
        let mut previous = Vec::new();
        let mut current = Vec::new();
        for _ in 0..5 {
            let started = Instant::now();
            let reference = black_box(reference_mask(black_box(&source), black_box(&mask), (0.0, 0.0)));
            previous.push(started.elapsed().as_secs_f64() * 1000.0);
            let started = Instant::now();
            let result = black_box(apply_mask(black_box(&source), black_box(&mask), (0.0, 0.0)).unwrap());
            current.push(started.elapsed().as_secs_f64() * 1000.0);
            assert_eq!(result, reference);
        }
        previous.sort_by(f64::total_cmp);
        current.sort_by(f64::total_cmp);
        eprintln!("CUTOUT_MASK_BENCH previous_ms={:.3} current_ms={:.3} samples=5", previous[2], current[2]);
    }

    #[test]
    fn mask_scales_existing_alpha_and_clears_fully_removed_rgb() {
        let source = RgbaImage::from_fn(3, 1, |x, _| match x {
            0 => Rgba([90, 120, 150, 200]),
            1 => Rgba([40, 50, 60, 255]),
            _ => Rgba([1, 2, 3, 0]),
        });
        let mask = GrayImage::from_fn(3, 1, |x, _| {
            Luma([match x {
                0 => 128,
                1 => 0,
                _ => 255,
            }])
        });

        let result = apply_mask(&source, &mask, (0.0, 0.0)).unwrap().unwrap();

        assert_eq!(result.get_pixel(0, 0), &Rgba([90, 120, 150, 100]));
        assert_eq!(result.get_pixel(1, 0), &Rgba([0, 0, 0, 0]));
        assert_eq!(result.get_pixel(2, 0), &Rgba([1, 2, 3, 0]));
    }

    #[test]
    fn mask_coordinates_follow_the_document_offset() {
        let source = RgbaImage::from_pixel(2, 1, Rgba([200, 80, 20, 255]));
        let mask = GrayImage::from_fn(4, 1, |x, _| {
            Luma([match x {
                1 => 255,
                2 => 128,
                _ => 0,
            }])
        });

        let result = apply_mask(&source, &mask, (1.0, 0.0)).unwrap().unwrap();

        assert_eq!(result.get_pixel(0, 0)[3], 255);
        assert_eq!(result.get_pixel(1, 0)[3], 128);
    }

    #[test]
    fn fractional_layer_offsets_interpolate_the_mask_edge() {
        let source = RgbaImage::from_pixel(1, 1, Rgba([100, 120, 140, 255]));
        let mask = GrayImage::from_fn(2, 1, |x, _| Luma([if x == 0 { 255 } else { 0 }]));

        let result = apply_mask(&source, &mask, (0.5, 0.0)).unwrap().unwrap();

        assert!((127..=128).contains(&result.get_pixel(0, 0)[3]));
    }

    #[test]
    fn fully_white_mask_is_a_noop_and_invalid_inputs_are_rejected() {
        let source = RgbaImage::from_pixel(1, 1, Rgba([1, 2, 3, 255]));
        assert!(
            apply_mask(
                &source,
                &GrayImage::from_pixel(1, 1, Luma([255])),
                (0.0, 0.0)
            )
            .unwrap()
            .is_none()
        );
        assert!(apply_mask(&source, &GrayImage::new(0, 1), (0.0, 0.0)).is_err());
        assert!(
            apply_mask(
                &source,
                &GrayImage::from_pixel(1, 1, Luma([0])),
                (f32::NAN, 0.0)
            )
            .is_err()
        );
    }

    #[test]
    fn mask_adjustment_defaults_preserve_the_ai_result() {
        let source = GrayImage::from_raw(5, 1, vec![0, 40, 128, 220, 255]).unwrap();
        assert_eq!(
            adjust_mask(&source, MaskAdjustments::default()).unwrap(),
            source
        );
    }

    #[test]
    fn threshold_remap_matches_round_to_even_and_clamps_the_endpoints() {
        let source = GrayImage::from_raw(5, 1, vec![0, 64, 128, 192, 255]).unwrap();
        let result = adjust_mask(
            &source,
            MaskAdjustments {
                background_threshold: 32,
                subject_threshold: 224,
                ..MaskAdjustments::default()
            },
        )
        .unwrap();

        assert_eq!(result.as_raw(), &[0, 42, 128, 212, 255]);
    }

    #[test]
    fn positive_and_negative_edge_values_expand_and_contract_the_mask() {
        let source = GrayImage::from_raw(5, 1, vec![0, 0, 255, 0, 0]).unwrap();
        let expanded = adjust_mask(
            &source,
            MaskAdjustments {
                edge: 1,
                ..MaskAdjustments::default()
            },
        )
        .unwrap();
        let contracted = adjust_mask(
            &source,
            MaskAdjustments {
                edge: -1,
                ..MaskAdjustments::default()
            },
        )
        .unwrap();

        assert_eq!(expanded.as_raw(), &[0, 255, 255, 255, 0]);
        assert_eq!(contracted.as_raw(), &[0, 0, 0, 0, 0]);
    }

    #[test]
    fn feather_softens_a_binary_edge_without_changing_the_far_interior() {
        let source = GrayImage::from_fn(17, 3, |x, _| Luma([if x < 8 { 0 } else { 255 }]));
        let result = adjust_mask(
            &source,
            MaskAdjustments {
                feather_tenths: 10,
                ..MaskAdjustments::default()
            },
        )
        .unwrap();

        assert!(result.get_pixel(7, 1)[0] > 0);
        assert!(result.get_pixel(8, 1)[0] < 255);
        assert_eq!(result.get_pixel(0, 1)[0], 0);
        assert_eq!(result.get_pixel(16, 1)[0], 255);
    }

    #[test]
    fn feather_matches_pillow_gaussian_blur_reference() {
        // Reference produced by Pillow ImageFilter.GaussianBlur(radius=1.0).
        let source = GrayImage::from_raw(9, 1, vec![0, 0, 0, 0, 255, 255, 255, 0, 0]).unwrap();
        let result = adjust_mask(
            &source,
            MaskAdjustments {
                feather_tenths: 10,
                ..MaskAdjustments::default()
            },
        )
        .unwrap();

        assert_eq!(result.as_raw(), &[0, 1, 15, 75, 178, 224, 178, 75, 16]);
    }

    #[test]
    fn feather_matches_pillow_at_fractional_and_maximum_radii() {
        let source =
            GrayImage::from_raw(11, 1, vec![0, 17, 50, 180, 255, 255, 40, 90, 220, 15, 0]).unwrap();
        for (feather_tenths, expected) in [
            (1, &[0, 17, 50, 180, 255, 255, 40, 90, 217, 15, 0][..]),
            (7, &[3, 22, 69, 169, 235, 214, 93, 106, 156, 49, 6][..]),
            (30, &[67, 79, 93, 107, 117, 121, 118, 108, 95, 83, 73][..]),
        ] {
            let result = adjust_mask(
                &source,
                MaskAdjustments {
                    feather_tenths,
                    ..MaskAdjustments::default()
                },
            )
            .unwrap();
            assert_eq!(result.as_raw(), expected);
        }
    }

    #[test]
    fn border_transparency_reduces_only_the_inner_and_outer_edge_band() {
        let source = GrayImage::from_fn(7, 7, |x, y| {
            Luma([if (2..=4).contains(&x) && (2..=4).contains(&y) {
                255
            } else {
                0
            }])
        });
        let result = adjust_mask(
            &source,
            MaskAdjustments {
                border_width: 1,
                border_transparency: 50,
                ..MaskAdjustments::default()
            },
        )
        .unwrap();

        assert_eq!(result.get_pixel(3, 3)[0], 255);
        assert_eq!(result.get_pixel(2, 3)[0], 128);
        assert_eq!(result.get_pixel(1, 3)[0], 0);
    }

    #[test]
    fn invalid_threshold_ranges_are_rejected() {
        let source = GrayImage::from_pixel(1, 1, Luma([100]));
        let invalid = MaskAdjustments {
            background_threshold: 155,
            subject_threshold: 155,
            ..MaskAdjustments::default()
        };
        assert!(adjust_mask(&source, invalid).is_err());
    }

    #[test]
    fn cancellable_adjustment_matches_the_regular_result() {
        let source = GrayImage::from_fn(29, 17, |x, y| {
            Luma([((x * 9 + y * 13) % 256) as u8])
        });
        let settings = MaskAdjustments {
            background_threshold: 12,
            subject_threshold: 230,
            edge: 1,
            feather_tenths: 7,
            border_width: 2,
            border_transparency: 35,
        };
        let cancel = AtomicBool::new(false);

        assert_eq!(
            adjust_mask_cancellable(&source, settings, &cancel).unwrap(),
            Some(adjust_mask(&source, settings).unwrap()),
        );
    }

    #[test]
    fn cancellable_adjustment_stops_before_processing_a_stale_request() {
        let source = GrayImage::from_pixel(4, 4, Luma([128]));
        let cancel = AtomicBool::new(true);

        assert!(adjust_mask_cancellable(
            &source,
            MaskAdjustments {
                background_threshold: 10,
                subject_threshold: 220,
                ..MaskAdjustments::default()
            },
            &cancel,
        )
        .unwrap()
        .is_none());
    }
}
