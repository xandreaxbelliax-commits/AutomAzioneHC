//! CPU clone-stamp raster core. Samples from a fixed source displacement,
//! applies the active selection and emits only dirty preview regions.

use crate::brush_engine::SelectionView;
use image::{Rgba, RgbaImage};
use std::sync::Arc;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum CloneBlendMode {
    Normal,
    Darken,
    Lighten,
    Multiply,
    Screen,
    Overlay,
    Difference,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum CloneTip {
    #[default]
    Round,
    Square,
    Diamond,
    Calligraphic,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CloneSettings {
    pub lock_alpha: bool,
    pub size: f32,
    pub hardness: f32,
    pub opacity: f32,
    pub flow: f32,
    pub spacing: f32,
    pub scale_x: f32,
    pub scale_y: f32,
    pub rotation_degrees: f32,
    pub flip_horizontal: bool,
    pub flip_vertical: bool,
    pub blend_mode: CloneBlendMode,
    pub invert_sample: bool,
    pub tip: CloneTip,
}

impl Default for CloneSettings {
    fn default() -> Self {
        Self {
            lock_alpha: false,
            size: 32.0,
            hardness: 1.0,
            opacity: 1.0,
            flow: 1.0,
            spacing: 0.2,
            scale_x: 1.0,
            scale_y: 1.0,
            rotation_degrees: 0.0,
            flip_horizontal: false,
            flip_vertical: false,
            blend_mode: CloneBlendMode::Normal,
            invert_sample: false,
            tip: CloneTip::Round,
        }
    }
}

pub struct CloneStroke {
    source: Arc<RgbaImage>,
    rendered: RgbaImage,
    settings: CloneSettings,
    source_delta: (f32, f32),
    last_point: Option<(f32, f32)>,
    spacing_remainder: f32,
    dirty_bounds: Option<(u32, u32, u32, u32)>,
}

impl CloneStroke {
    pub fn new(
        source: Arc<RgbaImage>,
        destination: Arc<RgbaImage>,
        settings: CloneSettings,
        source_delta: (f32, f32),
    ) -> Self {
        let settings = CloneSettings {
            lock_alpha: settings.lock_alpha,
            size: finite_clamp(settings.size, 1.0, 4096.0, 32.0),
            hardness: finite_clamp(settings.hardness, 0.0, 1.0, 1.0),
            opacity: finite_clamp(settings.opacity, 0.0, 1.0, 1.0),
            flow: finite_clamp(settings.flow, 0.0, 1.0, 1.0),
            spacing: finite_clamp(settings.spacing, 0.01, 10.0, 0.2),
            scale_x: finite_clamp(settings.scale_x, 0.05, 20.0, 1.0),
            scale_y: finite_clamp(settings.scale_y, 0.05, 20.0, 1.0),
            rotation_degrees: finite_clamp(settings.rotation_degrees, -360.0, 360.0, 0.0),
            flip_horizontal: settings.flip_horizontal,
            flip_vertical: settings.flip_vertical,
            blend_mode: settings.blend_mode,
            invert_sample: settings.invert_sample,
            tip: settings.tip,
        };
        Self {
            source,
            rendered: destination.as_ref().clone(),
            settings,
            source_delta,
            last_point: None,
            spacing_remainder: 0.0,
            dirty_bounds: None,
        }
    }

    pub fn rendered(&self) -> &RgbaImage {
        &self.rendered
    }

    pub fn into_rendered(self) -> RgbaImage {
        self.rendered
    }

    pub fn take_dirty_region(&mut self) -> Option<((usize, usize), RgbaImage)> {
        let (left, top, right, bottom) = self.dirty_bounds.take()?;
        let patch = image::imageops::crop_imm(
            &self.rendered,
            left,
            top,
            right.saturating_sub(left),
            bottom.saturating_sub(top),
        )
        .to_image();
        Some(((left as usize, top as usize), patch))
    }

    pub fn clear_dirty_region(&mut self) {
        self.dirty_bounds = None;
    }

    pub fn add_point(
        &mut self,
        point: (f32, f32),
        layer_offset: (i32, i32),
        selection: Option<SelectionView<'_>>,
    ) {
        let Some(previous) = self.last_point.replace(point) else {
            self.dab(point, layer_offset, selection);
            return;
        };
        let dx = point.0 - previous.0;
        let dy = point.1 - previous.1;
        let distance = dx.hypot(dy);
        if distance <= f32::EPSILON {
            return;
        }
        let pitch = (self.settings.size * self.settings.spacing).max(0.75);
        let mut next = if self.spacing_remainder > f32::EPSILON {
            pitch - self.spacing_remainder
        } else {
            pitch
        };
        while next <= distance + f32::EPSILON {
            let t = (next / distance).clamp(0.0, 1.0);
            self.dab(
                (previous.0 + dx * t, previous.1 + dy * t),
                layer_offset,
                selection,
            );
            next += pitch;
        }
        self.spacing_remainder = (self.spacing_remainder + distance) % pitch;
    }

    fn dab(
        &mut self,
        center: (f32, f32),
        layer_offset: (i32, i32),
        selection: Option<SelectionView<'_>>,
    ) {
        let radius = (self.settings.size * 0.5).max(0.5);
        let left = (center.0 - radius - 1.0).floor().max(0.0) as u32;
        let top = (center.1 - radius - 1.0).floor().max(0.0) as u32;
        let right = (center.0 + radius + 1.0)
            .ceil()
            .min(self.rendered.width() as f32) as u32;
        let bottom = (center.1 + radius + 1.0)
            .ceil()
            .min(self.rendered.height() as f32) as u32;
        let angle = self.settings.rotation_degrees.to_radians();
        let (sin, cos) = angle.sin_cos();
        let flip_x = if self.settings.flip_horizontal {
            -1.0
        } else {
            1.0
        };
        let flip_y = if self.settings.flip_vertical {
            -1.0
        } else {
            1.0
        };
        // Inverse mapping: positive angles rotate sampled content clockwise on canvas.
        let a = cos * flip_x * self.settings.scale_x;
        let b = sin * flip_x * self.settings.scale_x;
        let d = -sin * flip_y * self.settings.scale_y;
        let e = cos * flip_y * self.settings.scale_y;
        let transformed_sample = self.settings.rotation_degrees.rem_euclid(360.0).abs() > 0.0001
            || self.settings.flip_horizontal || self.settings.flip_vertical
            || self.settings.scale_x != 1.0 || self.settings.scale_y != 1.0;

        for y in top..bottom {
            for x in left..right {
                let dx = x as f32 + 0.5 - center.0;
                let dy = y as f32 + 0.5 - center.1;
                let brush_coverage = match self.settings.tip {
                    CloneTip::Round => brush_coverage(dx.hypot(dy), radius, self.settings.hardness),
                    CloneTip::Square => {
                        brush_coverage(dx.abs().max(dy.abs()), radius, self.settings.hardness)
                    }
                    CloneTip::Diamond => {
                        brush_coverage(dx.abs() + dy.abs(), radius, self.settings.hardness)
                    }
                    CloneTip::Calligraphic => {
                        let diagonal = std::f32::consts::FRAC_1_SQRT_2;
                        let major = (dx + dy) * diagonal;
                        let minor = (-dx + dy) * diagonal;
                        let minor_radius = radius * 0.35;
                        let radial = (major / radius).hypot(minor / minor_radius);
                        let physical_radius = major.hypot(minor);
                        let local_radius = if radial > f32::EPSILON {
                            physical_radius / radial
                        } else {
                            radius
                        };
                        let inner_radius = (local_radius * self.settings.hardness - 0.5).max(0.0);
                        ((local_radius + 0.5 - radial * local_radius)
                            / (local_radius + 0.5 - inner_radius).max(0.001))
                        .clamp(0.0, 1.0)
                    }
                };
                if brush_coverage <= 0.0 {
                    continue;
                }
                let selection_coverage = selection.map_or(1.0, |selected| {
                    let sx =
                        i64::from(x) + i64::from(layer_offset.0) - i64::from(selected.offset.0);
                    let sy =
                        i64::from(y) + i64::from(layer_offset.1) - i64::from(selected.offset.1);
                    if sx < 0
                        || sy < 0
                        || sx >= i64::from(selected.mask.width())
                        || sy >= i64::from(selected.mask.height())
                    {
                        0.0
                    } else {
                        selected.mask.get_pixel(sx as u32, sy as u32)[0] as f32 / 255.0
                    }
                });
                let contribution = brush_coverage * selection_coverage;
                if contribution <= 0.0 {
                    continue;
                }
                mark_dirty(&mut self.dirty_bounds, x, y);
                let dx = x as f32 + 0.5 - center.0;
                let dy = y as f32 + 0.5 - center.1;
                let sample_x = center.0 + self.source_delta.0 + a * dx + b * dy;
                let sample_y = center.1 + self.source_delta.1 + d * dx + e * dy;
                let source = if transformed_sample {
                    // The shared bicubic sampler uses pixel indices, while
                    // clone coordinates refer to pixel centers.
                    crate::sample_bicubic_rgba(&self.source, sample_x - 0.5, sample_y - 0.5).0
                } else {
                    sample_bilinear(&self.source, sample_x, sample_y)
                };
                // Each dab composites onto the previous result, including its
                // own opacity and flow, as in the stable clone tool.
                let base = self.rendered.get_pixel(x, y).0;
                let mut source = blend_sample(
                    source,
                    base,
                    self.settings.blend_mode,
                    self.settings.invert_sample,
                );
                source[3] = (f32::from(source[3]) * contribution * self.settings.opacity * self.settings.flow)
                    .round_ties_even().clamp(0.0, 255.0) as u8;
                let output = if self.settings.lock_alpha {
                    if base[3] == 0 { base } else {
                        let amount = source[3] as f32 / 255.0;
                        let mut pixel = base;
                        for c in 0..3 {
                            pixel[c] = (base[c] as f32 * (1.0 - amount) + source[c] as f32 * amount).round() as u8;
                        }
                        pixel
                    }
                } else { source_over(base, source, 1.0) };
                self.rendered.put_pixel(x, y, Rgba(output));
            }
        }
    }
}

fn finite_clamp(value: f32, min: f32, max: f32, fallback: f32) -> f32 {
    if value.is_finite() {
        value.clamp(min, max)
    } else {
        fallback
    }
}

fn brush_coverage(distance: f32, radius: f32, hardness: f32) -> f32 {
    let inner = (radius * hardness - 0.5).max(0.0);
    ((radius + 0.5 - distance) / (radius + 0.5 - inner).max(0.001)).clamp(0.0, 1.0)
}

fn mark_dirty(bounds: &mut Option<(u32, u32, u32, u32)>, x: u32, y: u32) {
    *bounds = Some(match *bounds {
        Some((left, top, right, bottom)) => {
            (left.min(x), top.min(y), right.max(x + 1), bottom.max(y + 1))
        }
        None => (x, y, x + 1, y + 1),
    });
}

fn sample_bilinear(image: &RgbaImage, center_x: f32, center_y: f32) -> [u8; 4] {
    let x = center_x - 0.5;
    let y = center_y - 0.5;
    if !x.is_finite()
        || !y.is_finite()
        || x < -0.5
        || y < -0.5
        || x > image.width() as f32 - 0.5
        || y > image.height() as f32 - 0.5
    {
        return [0; 4];
    }
    // Untransformed, pixel-aligned clone strokes are the common case.
    // Avoid four bilinear taps when the sample falls on a pixel center.
    if x >= 0.0 && y >= 0.0 && x.fract() == 0.0 && y.fract() == 0.0
        && x < image.width() as f32 && y < image.height() as f32
    {
        let pixel = image.get_pixel(x as u32, y as u32).0;
        return if pixel[3] == 0 { [0; 4] } else { pixel };
    }
    let x0 = x.floor() as i32;
    let y0 = y.floor() as i32;
    let tx = x - x.floor();
    let ty = y - y.floor();
    let mut alpha = 0.0;
    let mut premultiplied = [0.0; 3];
    for (dy, wy) in [(0, 1.0 - ty), (1, ty)] {
        for (dx, wx) in [(0, 1.0 - tx), (1, tx)] {
            let sx = x0 + dx;
            let sy = y0 + dy;
            if sx < 0 || sy < 0 || sx >= image.width() as i32 || sy >= image.height() as i32 {
                continue;
            }
            let weight = wx * wy;
            let pixel = image.get_pixel(sx as u32, sy as u32).0;
            let a = pixel[3] as f32 / 255.0;
            alpha += a * weight;
            for channel in 0..3 {
                premultiplied[channel] += pixel[channel] as f32 * a * weight;
            }
        }
    }
    if alpha <= f32::EPSILON {
        return [0; 4];
    }
    [
        (premultiplied[0] / alpha).round().clamp(0.0, 255.0) as u8,
        (premultiplied[1] / alpha).round().clamp(0.0, 255.0) as u8,
        (premultiplied[2] / alpha).round().clamp(0.0, 255.0) as u8,
        (alpha * 255.0).round().clamp(0.0, 255.0) as u8,
    ]
}

fn source_over(destination: [u8; 4], source: [u8; 4], opacity: f32) -> [u8; 4] {
    let source_alpha = source[3] as f32 / 255.0 * opacity.clamp(0.0, 1.0);
    if source_alpha <= f32::EPSILON {
        return destination;
    }
    let destination_alpha = destination[3] as f32 / 255.0;
    let output_alpha = source_alpha + destination_alpha * (1.0 - source_alpha);
    let mut output = [0; 4];
    for channel in 0..3 {
        let value = source[channel] as f32 * source_alpha
            + destination[channel] as f32 * destination_alpha * (1.0 - source_alpha);
        output[channel] = if output_alpha > f32::EPSILON {
            (value / output_alpha).round().clamp(0.0, 255.0) as u8
        } else {
            0
        };
    }
    output[3] = (output_alpha * 255.0).round().clamp(0.0, 255.0) as u8;
    output
}

fn blend_sample(
    mut source: [u8; 4],
    destination: [u8; 4],
    mode: CloneBlendMode,
    invert: bool,
) -> [u8; 4] {
    if mode != CloneBlendMode::Normal {
        for channel in 0..3 {
            let source_channel = u16::from(source[channel]);
            let destination_channel = u16::from(destination[channel]);
            let value = match mode {
                CloneBlendMode::Normal => source_channel,
                CloneBlendMode::Darken => source_channel.min(destination_channel),
                CloneBlendMode::Lighten => source_channel.max(destination_channel),
                CloneBlendMode::Multiply => (source_channel * destination_channel + 127) / 255,
                CloneBlendMode::Screen => {
                    255 - ((255 - source_channel) * (255 - destination_channel) + 127) / 255
                }
                CloneBlendMode::Overlay => {
                    if source_channel < 128 {
                        (2 * source_channel * destination_channel + 127) / 255
                    } else {
                        255 - (2 * (255 - source_channel) * (255 - destination_channel) + 127) / 255
                    }
                }
                CloneBlendMode::Difference => source_channel.abs_diff(destination_channel),
            };
            source[channel] = value.min(255) as u8;
        }
    }
    if invert {
        for channel in &mut source[..3] {
            *channel = 255 - *channel;
        }
    }
    source
}

#[cfg(test)]
mod tests {
    use super::*;
    use image::{GrayImage, Luma};

    #[test]
    #[ignore = "Opt-in comparison with stable clone_dab; set AUTOMAZIONEHC_CLONE_BENCH_DIR"]
    fn benchmark_clone_dabs_python_comparison() {
        use std::{path::PathBuf, time::Instant};
        let folder = PathBuf::from(std::env::var_os("AUTOMAZIONEHC_CLONE_BENCH_DIR").expect("benchmark folder"));
        std::fs::create_dir_all(&folder).unwrap();
        let source = Arc::new(RgbaImage::from_fn(1024, 768, |x, y| Rgba([
            ((x * 17 + y * 31) % 256) as u8, ((x * 7 + y * 13 + 29) % 256) as u8,
            ((x * 3 + y * 11 + 91) % 256) as u8, 255,
        ])));
        let target = Arc::new(RgbaImage::from_fn(1024, 768, |x, y| Rgba([
            ((x * 5 + y * 3) % 256) as u8, ((x * 11 + y * 7) % 256) as u8,
            ((x * 13 + y * 19) % 256) as u8, 255,
        ])));
        let settings = CloneSettings { size: 128.0, hardness: 0.6, opacity: 0.75, flow: 0.8, spacing: 0.25, ..Default::default() };
        let mut times = Vec::new();
        for _ in 0..5 {
            let mut stroke = CloneStroke::new(Arc::clone(&source), Arc::clone(&target), settings, (-128.0, 60.0));
            let start = Instant::now();
            stroke.add_point((400.5, 300.5), (0, 0), None);
            stroke.add_point((432.5, 300.5), (0, 0), None);
            times.push(start.elapsed().as_secs_f64() * 1000.0);
            stroke.rendered().save(folder.join("rust.png")).unwrap();
        }
        source.save(folder.join("source.png")).unwrap();
        target.save(folder.join("target.png")).unwrap();
        let mut transformed = CloneStroke::new(Arc::clone(&source), Arc::clone(&target), CloneSettings {
            size: 128.0, rotation_degrees: 37.0, scale_x: 1.3, scale_y: 0.8,
            flip_horizontal: true, ..Default::default()
        }, (-128.0, 60.0));
        transformed.add_point((400.5, 300.5), (0, 0), None);
        transformed.rendered().save(folder.join("rust-transformed.png")).unwrap();
        times.sort_by(f64::total_cmp);
        println!("CLONE_BENCH rust_median_ms={:.3}", times[2]);
    }

    #[test]
    fn overlapping_clone_dabs_composite_each_opacity_and_blend_on_the_previous_result() {
        let source = Arc::new(RgbaImage::from_pixel(12, 12, Rgba([200, 80, 40, 255])));
        let mut stroke = CloneStroke::new(
            Arc::clone(&source), Arc::new(RgbaImage::new(12, 12)),
            CloneSettings { size: 4.0, opacity: 0.5, spacing: 0.25, ..Default::default() }, (0.0, 0.0),
        );
        stroke.add_point((4.5, 4.5), (0, 0), None);
        assert_eq!(stroke.rendered().get_pixel(4, 4)[3], 128);
        stroke.add_point((5.5, 4.5), (0, 0), None);
        assert_eq!(stroke.rendered().get_pixel(4, 4)[3], 192);

        let destination = Arc::new(RgbaImage::from_pixel(12, 12, Rgba([200, 200, 200, 255])));
        let source = Arc::new(RgbaImage::from_pixel(12, 12, Rgba([128, 128, 128, 255])));
        let mut stroke = CloneStroke::new(source, destination,
            CloneSettings { size: 4.0, spacing: 0.25, blend_mode: CloneBlendMode::Multiply, ..Default::default() }, (0.0, 0.0));
        stroke.add_point((4.5, 4.5), (0, 0), None);
        stroke.add_point((5.5, 4.5), (0, 0), None);
        assert_eq!(stroke.rendered().get_pixel(4, 4).0, [50, 50, 50, 255]);
    }

    #[test]
    fn clone_stroke_samples_from_the_fixed_source_displacement() {
        let source = Arc::new(RgbaImage::from_fn(8, 4, |x, y| {
            Rgba([(x * 20) as u8, (y * 30) as u8, 180, 255])
        }));
        let mut destination = RgbaImage::new(8, 4);
        let mut stroke = CloneStroke::new(
            Arc::clone(&source),
            Arc::new(destination),
            CloneSettings {
                size: 2.0,
                ..Default::default()
            },
            (-4.0, 0.0),
        );
        stroke.add_point((6.5, 1.5), (0, 0), None);
        destination = stroke.rendered().clone();
        assert_eq!(destination.get_pixel(6, 1).0, source.get_pixel(2, 1).0);
        assert_eq!(destination.get_pixel(0, 1)[3], 0);
    }

    #[test]
    fn clone_stroke_respects_partial_selection_coverage() {
        let source = RgbaImage::from_pixel(8, 8, Rgba([180, 60, 30, 255]));
        let destination = RgbaImage::new(8, 8);
        let mut mask = GrayImage::new(8, 8);
        mask.put_pixel(4, 4, Luma([128]));
        let mut stroke = CloneStroke::new(
            Arc::new(source),
            Arc::new(destination),
            CloneSettings {
                size: 2.0,
                spacing: 1.0,
                ..Default::default()
            },
            (0.0, 0.0),
        );
        stroke.add_point(
            (4.5, 4.5),
            (0, 0),
            Some(SelectionView {
                mask: &mask,
                offset: (0, 0),
            }),
        );
        assert_eq!(stroke.rendered().get_pixel(4, 4)[3], 128);
        assert_eq!(stroke.rendered().get_pixel(3, 4)[3], 0);
    }

    #[test]
    fn transparent_clone_source_does_not_change_destination_pixels() {
        let source = RgbaImage::new(8, 8);
        let destination = Arc::new(RgbaImage::from_pixel(8, 8, Rgba([20, 40, 60, 255])));
        let mut stroke = CloneStroke::new(
            Arc::new(source),
            Arc::clone(&destination),
            CloneSettings {
                size: 4.0,
                ..Default::default()
            },
            (0.0, 0.0),
        );
        stroke.add_point((4.5, 4.5), (0, 0), None);
        assert_eq!(stroke.rendered(), destination.as_ref());
        assert!(stroke.take_dirty_region().is_some());
    }

    #[test]
    fn clone_transform_scales_samples_around_the_source_anchor() {
        let source = Arc::new(RgbaImage::from_fn(12, 9, |x, y| {
            Rgba([(x * 16) as u8, (y * 16) as u8, 0, 255])
        }));
        let mut stroke = CloneStroke::new(
            Arc::clone(&source),
            Arc::new(RgbaImage::new(12, 9)),
            CloneSettings {
                size: 6.0,
                scale_x: 2.0,
                ..Default::default()
            },
            (-4.0, 0.0),
        );
        stroke.add_point((6.5, 4.5), (0, 0), None);

        assert_eq!(
            stroke.rendered().get_pixel(7, 4).0,
            source.get_pixel(4, 4).0
        );
    }

    #[test]
    fn clone_transform_reflects_and_rotates_sample_coordinates() {
        let source = Arc::new(RgbaImage::from_fn(12, 9, |x, y| {
            Rgba([(x * 16) as u8, (y * 16) as u8, 0, 255])
        }));
        let mut reflected = CloneStroke::new(
            Arc::clone(&source),
            Arc::new(RgbaImage::new(12, 9)),
            CloneSettings {
                size: 6.0,
                flip_horizontal: true,
                ..Default::default()
            },
            (-4.0, 0.0),
        );
        reflected.add_point((6.5, 4.5), (0, 0), None);
        assert_eq!(
            reflected.rendered().get_pixel(7, 4).0,
            source.get_pixel(1, 4).0
        );

        let mut rotated = CloneStroke::new(
            Arc::clone(&source),
            Arc::new(RgbaImage::new(12, 9)),
            CloneSettings {
                size: 6.0,
                rotation_degrees: 90.0,
                ..Default::default()
            },
            (-4.0, 0.0),
        );
        rotated.add_point((6.5, 4.5), (0, 0), None);
        assert_eq!(
            rotated.rendered().get_pixel(7, 4).0,
            source.get_pixel(2, 3).0
        );
    }

    #[test]
    fn clone_blend_modes_and_inversion_match_the_configured_sample() {
        let source = [200, 50, 100, 128];
        let destination = [100, 100, 200, 255];
        assert_eq!(
            blend_sample(source, destination, CloneBlendMode::Normal, false),
            source
        );
        assert_eq!(
            blend_sample(source, destination, CloneBlendMode::Darken, false),
            [100, 50, 100, 128]
        );
        assert_eq!(
            blend_sample(source, destination, CloneBlendMode::Lighten, false),
            [200, 100, 200, 128]
        );
        assert_eq!(
            blend_sample(source, destination, CloneBlendMode::Multiply, false),
            [78, 20, 78, 128]
        );
        assert_eq!(
            blend_sample(source, destination, CloneBlendMode::Screen, false),
            [222, 130, 222, 128]
        );
        assert_eq!(
            blend_sample(source, destination, CloneBlendMode::Overlay, false),
            [188, 39, 157, 128]
        );
        assert_eq!(
            blend_sample(source, destination, CloneBlendMode::Difference, false),
            [100, 50, 100, 128]
        );
        assert_eq!(
            blend_sample(source, destination, CloneBlendMode::Normal, true),
            [55, 205, 155, 128]
        );
    }

    #[test]
    fn clone_brush_tips_have_distinct_antialiased_footprints() {
        let source = Arc::new(RgbaImage::from_pixel(12, 12, Rgba([180, 90, 30, 255])));
        let sample = |tip| {
            let mut stroke = CloneStroke::new(
                Arc::clone(&source),
                Arc::new(RgbaImage::new(12, 12)),
                CloneSettings {
                    size: 6.0,
                    hardness: 1.0,
                    tip,
                    ..Default::default()
                },
                (0.0, 0.0),
            );
            stroke.add_point((5.5, 5.5), (0, 0), None);
            stroke.rendered().get_pixel(7, 7)[3]
        };

        let round = sample(CloneTip::Round);
        let square = sample(CloneTip::Square);
        let diamond = sample(CloneTip::Diamond);
        let calligraphic = sample(CloneTip::Calligraphic);
        assert!(square > round);
        assert!(round > diamond);
        assert!(calligraphic > 0);
    }
}
