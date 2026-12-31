//! Deterministic raster core for the basic brush and eraser.
//!
//! Each stroke accumulates antialiased coverage and composites against its
//! original pixels. This makes the result independent of pointer event rate
//! and prevents soft edges from darkening when the same pixel is visited many
//! times during one drag.

use image::{GrayImage, Rgba, RgbaImage};
use crate::fill_engine::{GradientGeometry, GradientMode, GradientOpacityStop, gradient_opacity};
use std::sync::Arc;
use std::collections::HashMap;
use std::sync::atomic::{AtomicU64, Ordering};

static NEXT_BRUSH_STROKE_SEED: AtomicU64 = AtomicU64::new(0xA4C1_9E37_79B9_7F4A);

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BrushSettings {
    pub lock_alpha: bool,
    /// Brush diameter in document pixels.
    pub size: f32,
    /// Edge hardness, 0 (soft) to 1 (hard).
    pub hardness: f32,
    /// Gaussian edge softness as a fraction of the tip radius (0 to 1).
    pub feather: f32,
    /// Stroke opacity and flow, each 0 to 1.
    pub opacity: f32,
    pub flow: f32,
    /// Distance between dabs as a fraction of brush diameter.
    pub spacing: f32,
    /// Scatter radius as a fraction of brush diameter (0 to 2).
    pub scatter: f32,
    /// Scatter across the stroke direction only when false; use both axes when true.
    /// The default keeps the circular two-axis scatter used before this option existed.
    pub scatter_both_axes: bool,
    /// Number of stamps at each spacing interval (1 to 16).
    pub count: u8,
    /// Randomly reduce stamp count from its configured maximum (0 to 1).
    pub count_jitter: f32,
    /// Random reduction from the configured size (0 to 1).
    pub size_jitter: f32,
    /// Maximum random rotation in degrees (0 to 180).
    pub rotation_jitter: f32,
    /// Nib angle in degrees (-180 to 180).
    pub angle_degrees: f32,
    /// Ellipse height as a fraction of its width (0.05 to 1).
    pub roundness: f32,
    pub flip_x: bool,
    pub flip_y: bool,
    /// Rotate the nib with the path direction.
    pub follow_direction: bool,
    /// Per-pixel random coverage reduction (0 to 1).
    pub grain: f32,
    /// Woven texture strength (0 to 1).
    pub weave: f32,
    /// Woven texture period in document pixels (2 to 32).
    pub weave_period: f32,
    /// Per-imprint random opacity reduction (0 to 1).
    pub opacity_jitter: f32,
    /// Fade to zero over this many imprints; zero disables fading.
    pub fade_imprints: u16,
    /// Color gradient geometry in the local coordinates of a PNG tip.
    pub gradient_mode: GradientMode,
    pub gradient_angle_degrees: f32,
}

impl Default for BrushSettings {
    fn default() -> Self {
        Self {
            lock_alpha: false,
            size: 24.0,
            hardness: 1.0,
            feather: 0.0,
            opacity: 1.0,
            flow: 1.0,
            spacing: 0.1,
            scatter: 0.0,
            scatter_both_axes: true,
            count: 1,
            count_jitter: 0.0,
            size_jitter: 0.0,
            rotation_jitter: 0.0,
            angle_degrees: 0.0,
            roundness: 1.0,
            flip_x: false,
            flip_y: false,
            follow_direction: false,
            grain: 0.0,
            weave: 0.0,
            weave_period: 8.0,
            opacity_jitter: 0.0,
            fade_imprints: 0,
            gradient_mode: GradientMode::Linear,
            gradient_angle_degrees: 0.0,
        }
    }
}

#[derive(Clone, Copy)]
pub struct SelectionView<'a> {
    pub mask: &'a GrayImage,
    pub offset: (i32, i32),
}

/// A raster brush tip. Transparent pixels remain transparent; callers can
/// either preserve the imported RGB colors or tint the alpha mask with the
/// active foreground color.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BrushColorStop {
    /// Position along the source tip's horizontal axis, from 0 to 1.
    pub position: f32,
    pub color: [u8; 4],
}

#[derive(Clone, Debug, PartialEq)]
pub struct BrushGradient {
    pub colors: Vec<BrushColorStop>,
    pub opacity: Vec<GradientOpacityStop>,
}

/// A foreground color and its share of the random per-imprint brush palette.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct BrushPaletteColor {
    pub color: [u8; 4],
    pub weight: u8,
}

#[derive(Clone, Debug)]
pub struct BrushStamp {
    pub pixels: Arc<RgbaImage>,
    pub preserve_color: bool,
    pub align_to_path: bool,
    pub use_gradient: bool,
    pub gradient_stops: Vec<BrushColorStop>,
    pub gradient_opacity_stops: Vec<GradientOpacityStop>,
    pub palette: Vec<BrushPaletteColor>,
    pub segments: Option<BrushSegments>,
}

/// Optional head/body/tail images for a continuous stamp brush.
#[derive(Clone, Debug, Default)]
pub struct BrushSegments {
    pub head: Option<Arc<RgbaImage>>,
    pub body: Option<Arc<RgbaImage>>,
    pub tail: Option<Arc<RgbaImage>>,
}

impl BrushSegments {
    pub fn is_complete(&self) -> bool {
        self.head.is_some() && self.body.is_some() && self.tail.is_some()
    }

    fn image_for(&self, part: StampPart) -> Option<&Arc<RgbaImage>> {
        match part {
            StampPart::Head => self.head.as_ref(),
            StampPart::Body => self.body.as_ref(),
            StampPart::Tail => self.tail.as_ref(),
        }
    }
}

#[derive(Clone, Copy)]
enum StampPart {
    Head,
    Body,
    Tail,
}

const COVERAGE_TILE_SIDE: usize = 32;
const COVERAGE_TILE_PIXELS: usize = COVERAGE_TILE_SIDE * COVERAGE_TILE_SIDE;

/// Allocate coverage only for tiles touched by the current stroke.
pub(crate) struct StrokeCoverage {
    columns: usize,
    tiles: Vec<Option<Box<[f32; COVERAGE_TILE_PIXELS]>>>,
}

impl StrokeCoverage {
    pub(crate) fn new(width: u32, height: u32) -> Self {
        let columns = (width as usize).div_ceil(COVERAGE_TILE_SIDE);
        let rows = (height as usize).div_ceil(COVERAGE_TILE_SIDE);
        Self { columns, tiles: (0..columns * rows).map(|_| None).collect() }
    }

    fn pixel_mut(&mut self, x: u32, y: u32) -> &mut f32 {
        let x = x as usize;
        let y = y as usize;
        let tile_index = (y / COVERAGE_TILE_SIDE) * self.columns + x / COVERAGE_TILE_SIDE;
        let pixel_index = (y % COVERAGE_TILE_SIDE) * COVERAGE_TILE_SIDE + x % COVERAGE_TILE_SIDE;
        let tile = self.tiles[tile_index].get_or_insert_with(|| Box::new([0.0; COVERAGE_TILE_PIXELS]));
        &mut tile[pixel_index]
    }

    pub(crate) fn accumulate(&mut self, x: u32, y: u32, contribution: f32) -> f32 {
        let coverage = self.pixel_mut(x, y);
        *coverage = 1.0 - (1.0 - *coverage) * (1.0 - contribution);
        *coverage
    }

    fn maximum(&mut self, x: u32, y: u32, contribution: f32) -> f32 {
        let coverage = self.pixel_mut(x, y);
        *coverage = coverage.max(contribution);
        *coverage
    }
}

// Color varies between PNG samples and between palette imprints. Keep their
// premultiplied contribution until the stroke is composited over the layer.
struct ColoredStrokeCoverage {
    columns: usize,
    tiles: Vec<Option<Box<[[f32; 4]; COVERAGE_TILE_PIXELS]>>>,
}

impl ColoredStrokeCoverage {
    fn new(width: u32, height: u32) -> Self {
        let columns = (width as usize).div_ceil(COVERAGE_TILE_SIDE);
        let rows = (height as usize).div_ceil(COVERAGE_TILE_SIDE);
        Self { columns, tiles: (0..columns * rows).map(|_| None).collect() }
    }

    fn accumulate(&mut self, x: u32, y: u32, color: [u8; 3], alpha: f32) -> ([u8; 3], f32) {
        let tile_index = (y as usize / COVERAGE_TILE_SIDE) * self.columns + x as usize / COVERAGE_TILE_SIDE;
        let pixel_index = (y as usize % COVERAGE_TILE_SIDE) * COVERAGE_TILE_SIDE + x as usize % COVERAGE_TILE_SIDE;
        let tile = self.tiles[tile_index].get_or_insert_with(|| Box::new([[0.0; 4]; COVERAGE_TILE_PIXELS]));
        let pixel = &mut tile[pixel_index];
        let alpha = alpha.clamp(0.0, 1.0);
        for channel in 0..3 {
            pixel[channel] = f32::from(color[channel]) * alpha + pixel[channel] * (1.0 - alpha);
        }
        pixel[3] = alpha + pixel[3] * (1.0 - alpha);
        let rgb = std::array::from_fn(|channel| (pixel[channel] / pixel[3].max(f32::EPSILON)).round().clamp(0.0, 255.0) as u8);
        (rgb, pixel[3])
    }
}

// For a soft selection, each input segment first combines its dabs, then
// applies the selection before merging with previous segments, as in Python.
#[derive(Clone, Copy, Default)]
struct EventCoverageCell {
    event: u64,
    base: f32,
    coverage: f32,
}

struct EventCoverage {
    columns: usize,
    tiles: Vec<Option<Box<[EventCoverageCell; COVERAGE_TILE_PIXELS]>>>,
}

impl EventCoverage {
    fn new(width: u32, height: u32) -> Self {
        let columns = (width as usize).div_ceil(COVERAGE_TILE_SIDE);
        let rows = (height as usize).div_ceil(COVERAGE_TILE_SIDE);
        Self { columns, tiles: (0..columns * rows).map(|_| None).collect() }
    }

    fn merge(&mut self, event: u64, x: u32, y: u32, base: f32, dab: f32, selection: f32) -> f32 {
        let index = (y as usize / COVERAGE_TILE_SIDE) * self.columns + x as usize / COVERAGE_TILE_SIDE;
        let local = (y as usize % COVERAGE_TILE_SIDE) * COVERAGE_TILE_SIDE + x as usize % COVERAGE_TILE_SIDE;
        let tile = self.tiles[index].get_or_insert_with(|| Box::new([EventCoverageCell::default(); COVERAGE_TILE_PIXELS]));
        let cell = &mut tile[local];
        if cell.event != event {
            *cell = EventCoverageCell { event, base, coverage: 0.0 };
        }
        cell.coverage = 1.0 - (1.0 - cell.coverage) * (1.0 - dab.clamp(0.0, 1.0));
        1.0 - (1.0 - cell.base) * (1.0 - cell.coverage * selection)
    }
}

pub struct BrushStroke {
    original: Arc<RgbaImage>,
    rendered: RgbaImage,
    coverage: StrokeCoverage,
    event_coverage: Option<EventCoverage>,
    event_serial: u64,
    color_coverage: Option<ColoredStrokeCoverage>,
    settings: BrushSettings,
    gradient_geometry: GradientGeometry,
    procedural_gradient: Option<BrushGradient>,
    weave_cos_x: Vec<f32>,
    weave_cos_y: Vec<f32>,
    stamp: Option<BrushStamp>,
    feathered_tips: Option<Arc<FeatheredTips>>,
    prepared_tips: Option<Arc<PreparedTips>>,
    dirty_bounds: Option<(u32, u32, u32, u32)>,
    effect_source: Option<BrushEffectSource>,
    last_point: Option<(f32, f32)>,
    spacing_remainder: f32,
    rng_state: u64,
    start_point: Option<(f32, f32)>,
    last_angle: f32,
    segment_head_emitted: bool,
    segment_tail_emitted: bool,
    dab_index: u32,
}

// Resize imported tips once per diameter, as the stable editor does. Sampling
// the original image with a bilinear filter at a much smaller diameter aliases
// fine texture and loses thin features.
struct PreparedTips {
    base: Option<RgbaImage>,
    segments: Option<[Option<RgbaImage>; 3]>,
}

type PreparedTipEntry = ((u32, [usize; 4]), BrushStamp, Arc<PreparedTips>);
static PREPARED_TIP_CACHE: std::sync::OnceLock<std::sync::Mutex<std::collections::VecDeque<PreparedTipEntry>>> =
    std::sync::OnceLock::new();

/// Prepare large imported tips after selection, before the first stroke.
pub fn warm_brush_stamp(stamp: BrushStamp, diameter: f32) {
    if stamp.pixels.width().max(stamp.pixels.height()) as f32 <= diameter * 2.0 {
        return;
    }
    let _ = std::thread::Builder::new().name("brush-tip-preparation".into())
        .spawn(move || { PreparedTips::cached(&stamp, diameter); });
}

impl PreparedTips {
    fn resize(source: &RgbaImage, side: u32) -> RgbaImage {
        let ratio = side as f64 / source.width().max(source.height()).max(1) as f64;
        let width = ((source.width() as f64 * ratio).round_ties_even() as u32).max(1);
        let height = ((source.height() as f64 * ratio).round_ties_even() as u32).max(1);
        let resized = if (width, height) == source.dimensions() {
            source.clone()
        } else {
            // Filter premultiplied channels to prevent dark fringes around alpha.
            let mut premultiplied = source.clone();
            for pixel in premultiplied.pixels_mut() {
                let alpha = u16::from(pixel[3]);
                for channel in 0..3 {
                    pixel[channel] = ((u16::from(pixel[channel]) * alpha + 127) / 255) as u8;
                }
            }
            let mut resized = image::imageops::resize(
                &premultiplied, width, height, image::imageops::FilterType::Lanczos3,
            );
            for pixel in resized.pixels_mut() {
                let alpha = u32::from(pixel[3]);
                for channel in 0..3 {
                    pixel[channel] = if alpha == 0 { 0 } else {
                        ((u32::from(pixel[channel]) * 255 + alpha / 2) / alpha).min(255) as u8
                    };
                }
            }
            resized
        };
        let mut padded = RgbaImage::new(side, side);
        let x = ((side - width) as f64 * 0.5).round_ties_even() as i64;
        let y = ((side - height) as f64 * 0.5).round_ties_even() as i64;
        image::imageops::replace(&mut padded, &resized, x, y);
        padded
    }

    fn cached(stamp: &BrushStamp, diameter: f32) -> Arc<Self> {
        let address = |image: Option<&Arc<RgbaImage>>| image.map_or(0, |image| Arc::as_ptr(image) as usize);
        let segments = stamp.segments.as_ref().filter(|segments| segments.is_complete());
        let key = (diameter.to_bits(), [address(Some(&stamp.pixels)),
            address(segments.and_then(|s| s.head.as_ref())),
            address(segments.and_then(|s| s.body.as_ref())),
            address(segments.and_then(|s| s.tail.as_ref()))]);
        let cache = PREPARED_TIP_CACHE.get_or_init(Default::default);
        if let Ok(mut entries) = cache.lock() {
            if let Some(index) = entries.iter().position(|(previous, _, _)| *previous == key) {
                let entry = entries.remove(index).unwrap();
                let tips = Arc::clone(&entry.2);
                entries.push_front(entry);
                return tips;
            }
        }
        let side = diameter.round_ties_even().clamp(1.0, 2048.0) as u32;
        // Resize outside the lock so a background preparation never blocks other tips.
        let prepare = |source: &RgbaImage| (source.width().max(source.height()) > side)
            .then(|| Self::resize(source, side));
        let tips = Arc::new(Self {
            base: prepare(&stamp.pixels),
            segments: segments.map(|s| [
                prepare(s.head.as_deref().unwrap()),
                prepare(s.body.as_deref().unwrap()),
                prepare(s.tail.as_deref().unwrap()),
            ]),
        });
        if let Ok(mut entries) = cache.lock() {
            // Another thread may have prepared the same tip concurrently.
            if let Some((_, _, existing)) = entries.iter().find(|(previous, _, _)| *previous == key) {
                return Arc::clone(existing);
            }
            entries.push_front((key, stamp.clone(), Arc::clone(&tips)));
            entries.truncate(3);
        }
        tips
    }

    fn for_part(&self, part: StampPart) -> Option<&RgbaImage> {
        match (&self.segments, part) {
            (Some(tips), StampPart::Head) => tips[0].as_ref(),
            (Some(tips), StampPart::Body) => tips[1].as_ref(),
            (Some(tips), StampPart::Tail) => tips[2].as_ref(),
            _ => self.base.as_ref(),
        }
    }

    fn sample(&self, part: StampPart, x: f32, y: f32, diameter: f32, rotated: bool) -> Option<[f32; 4]> {
        self.sample_mode(part, x, y, diameter, rotated, false)
    }

    fn sample_alpha(&self, part: StampPart, x: f32, y: f32, diameter: f32, rotated: bool) -> Option<f32> {
        self.sample_mode(part, x, y, diameter, rotated, true).map(|pixel| pixel[3])
    }

    fn sample_mode(&self, part: StampPart, x: f32, y: f32, diameter: f32, rotated: bool, alpha_only: bool) -> Option<[f32; 4]> {
        let pixels = self.for_part(part)?;
        let side = pixels.width() as f32;
        let px = x * side / diameter + side * 0.5;
        let py = y * side / diameter + side * 0.5;
        // Exact pixel centers can use a direct read. Fractional centers and
        // resized imprints need interpolation even when the tip is unrotated.
        // Match the stable editor's integer anchor for unrotated even tips.
        // Fractional motion still interpolates around that anchor.
        let center_offset = if rotated || (side as u32) % 2 != 0 { 0.5 } else { 0.0 };
        let sx = px - center_offset;
        let sy = py - center_offset;
        if !rotated && (sx - sx.round()).abs() < 0.00001
            && (sy - sy.round()).abs() < 0.00001
        {
            let ix = sx.round() as i32;
            let iy = sy.round() as i32;
            if ix < 0 || iy < 0 || ix >= side as i32 || iy >= side as i32 {
                return Some([0.0; 4]);
            }
            let pixel = pixels.get_pixel(ix as u32, iy as u32);
            return Some(if alpha_only { [0.0, 0.0, 0.0, f32::from(pixel[3])] }
                else { pixel.0.map(f32::from) });
        }
        Some(if alpha_only { [0.0, 0.0, 0.0, sample_stamp_alpha(pixels, sx, sy)] }
            else { sample_stamp_pixel(pixels, sx, sy) })
    }
}

// Prepared once per stroke, and sampled in tip coordinates. Padding preserves
// the soft edge outside the original tip. RGB is blurred in premultiplied form.
struct FeatheredTip {
    pixels: RgbaImage,
    scale: f32,
    padding: f32,
}

impl FeatheredTip {
    fn new(source: &RgbaImage, strength: f32) -> Self {
        let scale = (512.0 / source.width().max(source.height()).max(1) as f32).min(1.0);
        let width = (source.width() as f32 * scale).round().max(1.0) as u32;
        let height = (source.height() as f32 * scale).round().max(1.0) as u32;
        let sigma = (width.max(height) as f32 * strength * 0.1).max(0.2);
        let padding = (sigma * 3.0).ceil() as u32;
        let mut premultiplied = source.clone();
        for pixel in premultiplied.pixels_mut() {
            let alpha = u16::from(pixel[3]);
            for channel in 0..3 {
                pixel[channel] = ((u16::from(pixel[channel]) * alpha + 127) / 255) as u8;
            }
        }
        let small = image::imageops::resize(&premultiplied, width, height, image::imageops::FilterType::Triangle);
        let mut pixels = RgbaImage::new(width + padding * 2, height + padding * 2);
        image::imageops::replace(&mut pixels, &small, i64::from(padding), i64::from(padding));
        // Three separable box passes approximate a Gaussian in linear time.
        let radius = sigma.round() as u32;
        if radius > 0 {
            for _ in 0..3 {
                pixels = feather_box_pass(&pixels, radius, true);
                pixels = feather_box_pass(&pixels, radius, false);
            }
        }
        for pixel in pixels.pixels_mut() {
            let alpha = u32::from(pixel[3]);
            if alpha > 0 {
                for channel in 0..3 {
                    pixel[channel] = ((u32::from(pixel[channel]) * 255 + alpha / 2) / alpha).min(255) as u8;
                }
            }
        }
        Self { pixels, scale, padding: padding as f32 }
    }

    fn sample(&self, x: f32, y: f32) -> [f32; 4] {
        sample_stamp_pixel(&self.pixels, (x + 0.5) * self.scale - 0.5 + self.padding,
            (y + 0.5) * self.scale - 0.5 + self.padding)
    }

    fn sample_alpha(&self, x: f32, y: f32) -> f32 {
        sample_stamp_alpha(&self.pixels, (x + 0.5) * self.scale - 0.5 + self.padding,
            (y + 0.5) * self.scale - 0.5 + self.padding)
    }

    fn original_padding(&self) -> f32 {
        self.padding / self.scale
    }
}

fn feather_box_pass(source: &RgbaImage, radius: u32, horizontal: bool) -> RgbaImage {
    let (width, height) = source.dimensions();
    let mut output = RgbaImage::new(width, height);
    let (lines, length) = if horizontal { (height, width) } else { (width, height) };
    let divisor = 2 * radius + 1;
    for line in 0..lines {
        let mut sum = [0u32; 4];
        let coordinates = |position| if horizontal { (position, line) } else { (line, position) };
        for position in 0..=radius.min(length.saturating_sub(1)) {
            let (x, y) = coordinates(position);
            let pixel = source.get_pixel(x, y);
            for channel in 0..4 { sum[channel] += u32::from(pixel[channel]); }
        }
        for position in 0..length {
            let (x, y) = coordinates(position);
            output.put_pixel(x, y, Rgba(std::array::from_fn(|c| ((sum[c] + divisor / 2) / divisor) as u8)));
            if position >= radius {
                let (x, y) = coordinates(position - radius);
                let pixel = source.get_pixel(x, y);
                for channel in 0..4 { sum[channel] -= u32::from(pixel[channel]); }
            }
            if let Some(next) = position.checked_add(radius + 1).filter(|next| *next < length) {
                let (x, y) = coordinates(next);
                let pixel = source.get_pixel(x, y);
                for channel in 0..4 { sum[channel] += u32::from(pixel[channel]); }
            }
        }
    }
    output
}

struct FeatheredTips {
    base: FeatheredTip,
    segments: Option<[FeatheredTip; 3]>,
}

thread_local! {
    // Keep the most recent prepared tip per drawing thread. Retaining the
    // source prevents pointer reuse from matching a different imported PNG.
    static FEATHER_CACHE: std::cell::RefCell<Option<((u32, u32, [usize; 4]), Option<BrushStamp>, Arc<FeatheredTips>)>> =
        const { std::cell::RefCell::new(None) };
}

impl FeatheredTips {
    fn cached(stamp: Option<&BrushStamp>, settings: BrushSettings) -> Arc<Self> {
        let address = |image: Option<&Arc<RgbaImage>>| image.map_or(0, |image| Arc::as_ptr(image) as usize);
        let segments = stamp.and_then(|stamp| stamp.segments.as_ref());
        let key = (settings.hardness.to_bits(), settings.feather.to_bits(), [
            address(stamp.map(|stamp| &stamp.pixels)),
            address(segments.and_then(|segments| segments.head.as_ref())),
            address(segments.and_then(|segments| segments.body.as_ref())),
            address(segments.and_then(|segments| segments.tail.as_ref())),
        ]);
        FEATHER_CACHE.with(|cache| {
            if let Some((previous, _, tips)) = cache.borrow().as_ref() {
                if *previous == key { return Arc::clone(tips); }
            }
            let tips = Arc::new(Self::new(stamp, settings));
            *cache.borrow_mut() = Some((key, stamp.cloned(), Arc::clone(&tips)));
            tips
        })
    }

    fn new(stamp: Option<&BrushStamp>, settings: BrushSettings) -> Self {
        let base = if let Some(stamp) = stamp {
            FeatheredTip::new(&stamp.pixels, settings.feather)
        } else {
            let source = RgbaImage::from_fn(256, 256, |x, y| {
                let distance = (x as f32 - 127.5).hypot(y as f32 - 127.5);
                let inner = (128.0 * settings.hardness - 0.5).max(0.0);
                let alpha = ((128.5 - distance) / (128.5 - inner)).clamp(0.0, 1.0);
                Rgba([255, 255, 255, (alpha * 255.0).round() as u8])
            });
            FeatheredTip::new(&source, settings.feather)
        };
        let segments = stamp.and_then(|stamp| stamp.segments.as_ref())
            .filter(|segments| segments.is_complete())
            .map(|segments| [
                FeatheredTip::new(segments.head.as_deref().expect("complete head"), settings.feather),
                FeatheredTip::new(segments.body.as_deref().expect("complete body"), settings.feather),
                FeatheredTip::new(segments.tail.as_deref().expect("complete tail"), settings.feather),
            ]);
        Self { base, segments }
    }

    fn for_part(&self, part: StampPart) -> &FeatheredTip {
        match (&self.segments, part) {
            (Some(tips), StampPart::Head) => &tips[0],
            (Some(tips), StampPart::Body) => &tips[1],
            (Some(tips), StampPart::Tail) => &tips[2],
            _ => &self.base,
        }
    }
}

// Store only painted tiles when a brush has styles enabled. The source must
// remain separate from the layer so shadows also work over opaque pixels.
#[derive(Default)]
struct BrushEffectSource {
    tiles: HashMap<(u32, u32), Box<[u8; COVERAGE_TILE_PIXELS * 4]>>,
    bounds: Option<(u32, u32, u32, u32)>,
}

impl BrushEffectSource {
    fn set(&mut self, x: u32, y: u32, pixel: [u8; 4]) {
        let side = COVERAGE_TILE_SIDE as u32;
        let tile = self.tiles.entry((x / side, y / side))
            .or_insert_with(|| Box::new([0; COVERAGE_TILE_PIXELS * 4]));
        let offset = ((y % side * side + x % side) * 4) as usize;
        tile[offset..offset + 4].copy_from_slice(&pixel);
        mark_dirty_bounds(&mut self.bounds, x, y);
    }

    fn patch(&self) -> Option<((u32, u32), RgbaImage)> {
        let (left, top, right, bottom) = self.bounds?;
        let mut patch = RgbaImage::new(right - left, bottom - top);
        let side = COVERAGE_TILE_SIDE as u32;
        for y in top..bottom {
            for x in left..right {
                if let Some(tile) = self.tiles.get(&(x / side, y / side)) {
                    let offset = ((y % side * side + x % side) * 4) as usize;
                    patch.put_pixel(x - left, y - top, Rgba(tile[offset..offset + 4].try_into().unwrap()));
                }
            }
        }
        Some(((left, top), patch))
    }
}

impl BrushStroke {
    /// Configure a gradient for an analytic tip without replacing its shape.
    pub fn set_procedural_gradient(&mut self, gradient: Option<BrushGradient>) {
        self.procedural_gradient = gradient.filter(|gradient| {
            self.stamp.is_none() && gradient.colors.len() >= 2
        });
        if self.procedural_gradient.is_some() && self.color_coverage.is_none() {
            self.color_coverage = Some(ColoredStrokeCoverage::new(
                self.original.width(), self.original.height(),
            ));
        }
    }

    pub fn new(image: &RgbaImage, settings: BrushSettings) -> Self {
        Self::new_with_stamp(image, settings, None)
    }

    pub fn new_with_stamp(
        image: &RgbaImage,
        settings: BrushSettings,
        stamp: Option<BrushStamp>,
    ) -> Self {
        let seed = NEXT_BRUSH_STROKE_SEED.fetch_add(0x9E37_79B9_7F4A_7C15, Ordering::Relaxed);
        Self::new_with_stamp_seeded(image, settings, stamp, seed)
    }

    /// Starts a stroke using an existing immutable image allocation as its baseline.
    /// The document can keep sharing those pixels while the stroke owns its mutable preview.
    pub fn new_with_shared_stamp(
        image: Arc<RgbaImage>,
        settings: BrushSettings,
        stamp: Option<BrushStamp>,
    ) -> Self {
        let seed = NEXT_BRUSH_STROKE_SEED.fetch_add(0x9E37_79B9_7F4A_7C15, Ordering::Relaxed);
        Self::new_with_shared_stamp_seeded(image, settings, stamp, seed)
    }

    fn new_with_stamp_seeded(
        image: &RgbaImage,
        settings: BrushSettings,
        stamp: Option<BrushStamp>,
        seed: u64,
    ) -> Self {
        Self::new_with_shared_stamp_seeded(Arc::new(image.clone()), settings, stamp, seed)
    }

    fn new_with_shared_stamp_seeded(
        image: Arc<RgbaImage>,
        settings: BrushSettings,
        stamp: Option<BrushStamp>,
        seed: u64,
    ) -> Self {
        let settings = normalized_settings(settings);
        let stamp = stamp.filter(|stamp| stamp.pixels.width() > 0 && stamp.pixels.height() > 0);
        let feathered_tips = (settings.feather > 0.0)
            .then(|| FeatheredTips::cached(stamp.as_ref(), settings));
        let prepared_tips = stamp.as_ref().filter(|_| feathered_tips.is_none())
            .map(|stamp| PreparedTips::cached(stamp, settings.size));
        let color_coverage = stamp.as_ref().filter(|stamp| stamp.preserve_color
            || stamp.use_gradient || !stamp.palette.is_empty())
            .map(|_| ColoredStrokeCoverage::new(image.width(), image.height()));
        let weave_phase = std::f32::consts::TAU / settings.weave_period;
        let weave_cos_x = if settings.weave > 0.0 {
            (0..image.width())
                .map(|x| (x as f32 * weave_phase).cos())
                .collect()
        } else {
            Vec::new()
        };
        let weave_cos_y = if settings.weave > 0.0 {
            (0..image.height())
                .map(|y| (y as f32 * weave_phase).cos())
                .collect()
        } else {
            Vec::new()
        };
        let width = image.width();
        let height = image.height();
        Self {
            original: image.clone(),
            rendered: image.as_ref().clone(),
            coverage: StrokeCoverage::new(width, height),
            event_coverage: None,
            event_serial: 1,
            color_coverage,
            settings,
            gradient_geometry: GradientGeometry::new(settings.gradient_mode, settings.gradient_angle_degrees),
            procedural_gradient: None,
            weave_cos_x,
            weave_cos_y,
            stamp,
            feathered_tips,
            prepared_tips,
            dirty_bounds: None,
            effect_source: None,
            last_point: None,
            spacing_remainder: 0.0,
            rng_state: seed.max(1),
            start_point: None,
            last_angle: 0.0,
            segment_head_emitted: false,
            segment_tail_emitted: false,
            dab_index: 0,
        }
    }

    pub fn rendered(&self) -> &RgbaImage {
        &self.rendered
    }

    pub fn enable_effect_source(&mut self) {
        self.effect_source.get_or_insert_with(BrushEffectSource::default);
    }

    pub fn effect_source_patch(&self) -> Option<((u32, u32), RgbaImage)> {
        self.effect_source.as_ref()?.patch()
    }

    pub fn into_rendered(self) -> RgbaImage {
        self.rendered
    }

    /// Clears and returns the changed bounds without copying their pixels.
    pub fn take_dirty_bounds(&mut self) -> Option<(u32, u32, u32, u32)> {
        self.dirty_bounds.take()
    }

    /// Returns only the changed image area and clears the pending dirty bounds.
    pub fn take_dirty_region(&mut self) -> Option<((usize, usize), RgbaImage)> {
        let (left, top, right, bottom) = self.take_dirty_bounds()?;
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
        color: [u8; 4],
        eraser: bool,
        selection: Option<SelectionView<'_>>,
    ) {
        self.event_serial = self.event_serial.wrapping_add(1);
        self.start_point.get_or_insert(point);
        let Some(previous) = self.last_point.replace(point) else {
            self.dab(point, 0.0, layer_offset, color, eraser, selection);
            return;
        };

        let dx = point.0 - previous.0;
        let dy = point.1 - previous.1;
        let distance = dx.hypot(dy);
        if distance <= f32::EPSILON {
            if self.settings.flow < 1.0 {
                self.dab(point, self.last_angle, layer_offset, color, eraser, selection);
            }
            return;
        }
        let angle = dy.atan2(dx);
        self.last_angle = angle;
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
                angle,
                layer_offset,
                color,
                eraser,
                selection,
            );
            next += pitch;
        }
        self.spacing_remainder = (self.spacing_remainder + distance) % pitch;
    }

    fn dab(
        &mut self,
        center: (f32, f32),
        path_angle: f32,
        layer_offset: (i32, i32),
        color: [u8; 4],
        eraser: bool,
        selection: Option<SelectionView<'_>>,
    ) {
        let maximum_count = self.settings.count.clamp(1, 16);
        let count = if self.settings.count_jitter > 0.0 {
            randomized_stamp_count(
                maximum_count,
                self.settings.count_jitter,
                self.next_random_unit(),
            )
        } else {
            maximum_count
        };
        let composed = self
            .stamp
            .as_ref()
            .and_then(|stamp| stamp.segments.as_ref())
            .is_some_and(BrushSegments::is_complete);
        for _ in 0..count {
            let part = if composed && !self.segment_head_emitted {
                self.segment_head_emitted = true;
                StampPart::Head
            } else {
                StampPart::Body
            };
            let randomize = !composed || matches!(part, StampPart::Body);
            let (offset_x, offset_y) = if randomize && self.settings.scatter > 0.0 {
                let maximum_offset = self.settings.scatter * self.settings.size;
                if self.settings.scatter_both_axes {
                    let angle = self.next_random_unit() * std::f32::consts::TAU;
                    let distance = self.next_random_unit().sqrt() * maximum_offset;
                    (angle.cos() * distance, angle.sin() * distance)
                } else {
                    let across = (self.next_random_unit() * 2.0 - 1.0) * maximum_offset;
                    (-path_angle.sin() * across, path_angle.cos() * across)
                }
            } else {
                (0.0, 0.0)
            };
            let size_scale = 1.0
                - if randomize {
                    self.next_random_unit() * self.settings.size_jitter
                } else {
                    0.0
                };
            let rotation = if randomize {
                (self.next_random_unit() * 2.0 - 1.0) * self.settings.rotation_jitter.to_radians()
            } else {
                0.0
            };
            let opacity_factor = self.next_transfer_factor();
            self.dab_instance(
                (center.0 + offset_x, center.1 + offset_y),
                path_angle,
                size_scale,
                rotation,
                opacity_factor,
                part,
                layer_offset,
                color,
                eraser,
                selection,
            );
        }
    }

    /// Completes a composed stroke with its tail image at the last point.
    pub fn finish(
        &mut self,
        layer_offset: (i32, i32),
        color: [u8; 4],
        eraser: bool,
        selection: Option<SelectionView<'_>>,
    ) {
        if self.segment_tail_emitted {
            return;
        }
        let composed = self
            .stamp
            .as_ref()
            .and_then(|stamp| stamp.segments.as_ref())
            .is_some_and(BrushSegments::is_complete);
        if !composed {
            return;
        }
        if !self
            .start_point
            .zip(self.last_point)
            .is_some_and(|(start, end)| (end.0 - start.0).hypot(end.1 - start.1) >= 0.5)
        {
            return;
        }
        let Some(end) = self.last_point else {
            return;
        };
        self.event_serial = self.event_serial.wrapping_add(1);
        let opacity_factor = self.next_transfer_factor();
        self.dab_instance(
            end,
            self.last_angle,
            1.0,
            0.0,
            opacity_factor,
            StampPart::Tail,
            layer_offset,
            color,
            eraser,
            selection,
        );
        self.segment_tail_emitted = true;
    }

    fn next_random_unit(&mut self) -> f32 {
        let mut state = self.rng_state;
        state ^= state >> 12;
        state ^= state << 25;
        state ^= state >> 27;
        self.rng_state = state;
        let value = state.wrapping_mul(0x2545_F491_4F6C_DD1D);
        (value >> 40) as f32 / ((1_u32 << 24) as f32)
    }

    fn grain_noise(seed: u64, dab_index: u32, x: u32, y: u32) -> f32 {
        let mut value = seed
            ^ u64::from(dab_index).wrapping_mul(0x9E37_79B9_7F4A_7C15)
            ^ u64::from(x).wrapping_mul(0xBF58_476D_1CE4_E5B9)
            ^ u64::from(y).wrapping_mul(0x94D0_49BB_1331_11EB);
        value = (value ^ (value >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        value = (value ^ (value >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        value ^= value >> 31;
        (value >> 40) as f32 / ((1_u32 << 24) as f32)
    }

    fn next_transfer_factor(&mut self) -> f32 {
        let index = self.dab_index;
        self.dab_index = self.dab_index.saturating_add(1);
        let jitter = if self.settings.opacity_jitter > 0.0 {
            1.0 - self.next_random_unit() * self.settings.opacity_jitter
        } else {
            1.0
        };
        let fade = if self.settings.fade_imprints > 0 {
            (1.0 - index as f32 / f32::from(self.settings.fade_imprints)).max(0.0)
        } else {
            1.0
        };
        jitter * fade
    }

    #[allow(clippy::too_many_arguments)]
    fn dab_instance(
        &mut self,
        center: (f32, f32),
        path_angle: f32,
        size_scale: f32,
        rotation_jitter: f32,
        opacity_factor: f32,
        part: StampPart,
        layer_offset: (i32, i32),
        color: [u8; 4],
        eraser: bool,
        selection: Option<SelectionView<'_>>,
    ) {
        let color = if self
            .stamp
            .as_ref()
            .is_some_and(|stamp| !stamp.use_gradient && !stamp.palette.is_empty())
        {
            let random = self.next_random_unit();
            self.stamp
                .as_ref()
                .and_then(|stamp| choose_palette_color(&stamp.palette, random))
                .unwrap_or(color)
        } else {
            color
        };
        let diameter = (self.settings.size * size_scale).max(1.0);
        let radius = (diameter * 0.5).max(0.5);
        let width = self.original.width();
        let height = self.original.height();
        let grain_seed = self.rng_state;
        let dab_index = self.dab_index.saturating_sub(1);
        let stamp = self.stamp.as_ref();
        // Tint, gradient and palette brushes need only coverage from the tip.
        let needs_stamp_rgb = !eraser && stamp.is_some_and(|stamp|
            stamp.preserve_color && stamp.palette.is_empty()
                && !(stamp.use_gradient && stamp.gradient_stops.len() >= 2));
        let sample_source = |pixels: &RgbaImage, x: f32, y: f32| {
            if needs_stamp_rgb { sample_stamp_pixel(pixels, x, y) }
            else { [0.0, 0.0, 0.0, sample_stamp_alpha(pixels, x, y)] }
        };
        let feathered_tip = self.feathered_tips.as_ref().map(|tips| tips.for_part(part));
        let stamp_pixels = stamp.map(|stamp| {
            stamp
                .segments
                .as_ref()
                .filter(|segments| segments.is_complete())
                .and_then(|segments| segments.image_for(part))
                .unwrap_or(&stamp.pixels)
        });
        let nib_angle = self.settings.angle_degrees.to_radians()
            + if self.settings.follow_direction {
                path_angle
            } else {
                0.0
            }
            + rotation_jitter;
        let stamp_angle = self.settings.angle_degrees.to_radians()
            + if stamp.is_some_and(|stamp| stamp.align_to_path) {
                path_angle
            } else if self.settings.follow_direction {
                path_angle
            } else {
                0.0
            }
            + rotation_jitter;
        let (sin, cos) = stamp_angle.sin_cos();
        let (nib_sin, nib_cos) = nib_angle.sin_cos();
        let stamp_scale = stamp_pixels.map_or(1.0, |pixels| {
            diameter / pixels.width().max(pixels.height()).max(1) as f32
        });
        let (extent_x, extent_y) = stamp_pixels.map_or_else(|| {
            if feathered_tip.is_none() && self.settings.roundness < 1.0 {
                elliptical_tip_extent(radius, self.settings.roundness, nib_sin, nib_cos)
            } else {
                let extent = radius * (1.0 + feathered_tip.map_or(0.0, |tip| tip.original_padding() / 128.0)) + 1.0;
                (extent, extent)
            }
        }, |pixels| {
            let padding = feathered_tip.map_or(0.0, FeatheredTip::original_padding);
            let half_width = (pixels.width() as f32 * 0.5 + padding) * stamp_scale;
            let half_height = (pixels.height() as f32 * 0.5 + padding) * stamp_scale * self.settings.roundness;
            (
                cos.abs() * half_width + sin.abs() * half_height + 1.0,
                sin.abs() * half_width + cos.abs() * half_height + 1.0,
            )
        });
        let left = (center.0 - extent_x).floor().max(0.0) as u32;
        let top = (center.1 - extent_y).floor().max(0.0) as u32;
        let right = (center.0 + extent_x).ceil().min(width as f32) as u32;
        let bottom = (center.1 + extent_y).ceil().min(height as f32) as u32;

        for y in top..bottom {
            for x in left..right {
                let local_x = x as f32 + 0.5 - center.0;
                let local_y = y as f32 + 0.5 - center.1;
                let (dab_coverage, stamp_color) =
                    if let (Some(stamp), Some(pixels)) = (stamp, stamp_pixels) {
                        let source_x = (local_x * cos + local_y * sin)
                            * if self.settings.flip_x { -1.0 } else { 1.0 }
                            / stamp_scale
                            + (pixels.width() as f32 - 1.0) * 0.5;
                        let source_y = (-local_x * sin + local_y * cos)
                            * if self.settings.flip_y { -1.0 } else { 1.0 }
                            / (stamp_scale * self.settings.roundness)
                            + (pixels.height() as f32 - 1.0) * 0.5;
                        let sampled = if let Some(tip) = feathered_tip {
                            if needs_stamp_rgb { tip.sample(source_x, source_y) }
                            else { [0.0, 0.0, 0.0, tip.sample_alpha(source_x, source_y)] }
                        } else if let Some(tips) = self.prepared_tips.as_ref() {
                            let x = (source_x - (pixels.width() as f32 - 1.0) * 0.5) * stamp_scale;
                            let y = (source_y - (pixels.height() as f32 - 1.0) * 0.5) * stamp_scale;
                            let rotated = sin.abs() > 0.0001;
                            let sample = if needs_stamp_rgb { tips.sample(part, x, y, diameter, rotated) }
                                else { tips.sample_alpha(part, x, y, diameter, rotated).map(|a| [0.0, 0.0, 0.0, a]) };
                            sample.unwrap_or_else(|| sample_source(pixels, source_x, source_y))
                        } else {
                            sample_source(pixels, source_x, source_y)
                        };
                        let (source_color, gradient_alpha) =
                            if !eraser && stamp.use_gradient && stamp.gradient_stops.len() >= 2 {
                                // The stable brush renders gradients on a square,
                                // aspect-preserving padded tip.
                                let side = pixels.width().max(pixels.height()).max(1);
                                let x = source_x + (side - pixels.width()) as f32 * 0.5;
                                let y = source_y + (side - pixels.height()) as f32 * 0.5;
                                let position = self.gradient_geometry.position_in_bounds(x, y, side, side);
                                let gradient = gradient_color(position, &stamp.gradient_stops);
                                (
                                    [gradient[0], gradient[1], gradient[2]],
                                    gradient_opacity(&stamp.gradient_opacity_stops, position)
                                        .unwrap_or(gradient[3] as f32 / 255.0),
                                )
                            } else if stamp.preserve_color && stamp.palette.is_empty() {
                                (
                                    [
                                        sampled[0].round() as u8,
                                        sampled[1].round() as u8,
                                        sampled[2].round() as u8,
                                    ],
                                    1.0,
                                )
                            } else {
                                ([color[0], color[1], color[2]], 1.0)
                            };
                        (sampled[3] / 255.0 * gradient_alpha, source_color)
                    } else {
                        let (rotated_x, rotated_y) = (
                            (local_x * nib_cos + local_y * nib_sin)
                                * if self.settings.flip_x { -1.0 } else { 1.0 },
                            (-local_x * nib_sin + local_y * nib_cos)
                                * if self.settings.flip_y { -1.0 } else { 1.0 },
                        );
                        let coverage = feathered_tip.map_or_else(
                            || elliptical_tip_coverage(rotated_x, rotated_y, radius,
                                self.settings.hardness, self.settings.roundness),
                            |tip| tip.sample(rotated_x / diameter * 256.0 + 127.5,
                                rotated_y / (diameter * self.settings.roundness) * 256.0 + 127.5)[3] / 255.0,
                        );
                        if let Some(gradient) = self.procedural_gradient.as_ref().filter(|_| !eraser) {
                            // Coordinates follow the same rotated, reflected nib as coverage.
                            let side = 256;
                            let gx = (rotated_x / diameter + 0.5) * (side - 1) as f32;
                            let gy = (rotated_y / (diameter * self.settings.roundness) + 0.5)
                                * (side - 1) as f32;
                            let position = self.gradient_geometry.position_in_bounds(gx, gy, side, side);
                            let ink = gradient_color(position, &gradient.colors);
                            let alpha = gradient_opacity(&gradient.opacity, position)
                                .unwrap_or(ink[3] as f32 / 255.0);
                            (coverage * alpha, [ink[0], ink[1], ink[2]])
                        } else {
                            (coverage, [color[0], color[1], color[2]])
                        }
                    };
                let mut dab_coverage = dab_coverage * opacity_factor;
                if self.settings.grain > 0.0 && dab_coverage > 0.0 {
                    dab_coverage *=
                        1.0 - Self::grain_noise(grain_seed, dab_index, x, y) * self.settings.grain;
                }
                if self.settings.weave > 0.0 && dab_coverage > 0.0 {
                    let texture = 2.0 + self.weave_cos_x[x as usize] + self.weave_cos_y[y as usize];
                    dab_coverage *= 1.0 - texture * self.settings.weave / 400.0;
                }
                if dab_coverage <= 0.0 {
                    continue;
                }
                let selection_coverage = selection.map_or(1.0, |selected| {
                    let sx = x as i64 + i64::from(layer_offset.0) - i64::from(selected.offset.0);
                    let sy = y as i64 + i64::from(layer_offset.1) - i64::from(selected.offset.1);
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
                // Accumulate the stroke first, then apply the selection once.
                // Applying it per dab lets overlaps exceed a partial selection.
                if selection_coverage <= 0.0 {
                    continue;
                }
                let contribution = dab_coverage;
                mark_dirty_bounds(&mut self.dirty_bounds, x, y);
                let flow = self.settings.flow * if eraser { 1.0 } else { color[3] as f32 / 255.0 };
                let merge_coverage = |coverage: &mut StrokeCoverage| {
                    if flow >= 1.0 {
                        coverage.maximum(x, y, contribution)
                    } else {
                        coverage.accumulate(x, y, contribution * flow)
                    }
                };
                let selected_event = flow < 1.0 && selection.is_some()
                    && (eraser || self.color_coverage.is_none());
                let (stroke_color, coverage) = if selected_event {
                    let stored = self.coverage.pixel_mut(x, y);
                    let events = self.event_coverage.get_or_insert_with(|| EventCoverage::new(width, height));
                    *stored = events.merge(self.event_serial, x, y, *stored, contribution * flow, selection_coverage);
                    (stamp_color, *stored)
                } else if !eraser {
                    if let Some(colors) = self.color_coverage.as_mut() {
                        colors.accumulate(x, y, stamp_color, contribution * flow)
                    } else {
                        (stamp_color, merge_coverage(&mut self.coverage))
                    }
                } else {
                    (stamp_color, merge_coverage(&mut self.coverage))
                };
                let amount = coverage * self.settings.opacity
                    * if selected_event { 1.0 } else { selection_coverage };
                if !eraser {
                    if let Some(source) = self.effect_source.as_mut() {
                        let pixel = source_over([0; 4], [stroke_color[0], stroke_color[1], stroke_color[2], 255], amount);
                        if pixel[3] != 0 {
                            source.set(x, y, pixel);
                        }
                    }
                }
                let base = self.original.get_pixel(x, y).0;
                let output = if self.settings.lock_alpha {
                    if eraser || base[3] == 0 { base } else {
                        let mut pixel = base;
                        for c in 0..3 {
                            pixel[c] = (base[c] as f32 * (1.0 - amount) + stroke_color[c] as f32 * amount)
                                .round().clamp(0.0, 255.0) as u8;
                        }
                        pixel
                    }
                } else if eraser {
                    let mut pixel = base;
                    pixel[3] = (base[3] as f32 * (1.0 - amount)).round() as u8;
                    if pixel[3] == 0 { [0; 4] } else { pixel }
                } else {
                    source_over(
                        base,
                        [stroke_color[0], stroke_color[1], stroke_color[2], 255],
                        amount,
                    )
                };
                self.rendered.put_pixel(x, y, Rgba(output));
            }
        }
    }
}

// The rotated ellipse's axis-aligned bounds, expanded for the antialias band.
fn elliptical_tip_extent(radius: f32, roundness: f32, sin: f32, cos: f32) -> (f32, f32) {
    let minor = radius * roundness;
    (((radius * cos).powi(2) + (minor * sin).powi(2)).sqrt() + 1.0,
     ((radius * sin).powi(2) + (minor * cos).powi(2)).sqrt() + 1.0)
}

// Use the physical radius along the local ray for the antialias band.
// The minor axis of an ellipse otherwise gets a subpixel-wide edge.
fn elliptical_tip_coverage(x: f32, y: f32, radius: f32, hardness: f32, roundness: f32) -> f32 {
    let radial = ((x / radius).powi(2) + (y / (radius * roundness)).powi(2)).sqrt();
    if roundness == 1.0 {
        let inner = (radius * hardness - 0.5).max(0.0);
        let edge_end = radius + 0.5;
        return ((edge_end - radial * radius) / (edge_end - inner).max(0.001)).clamp(0.0, 1.0);
    }
    if radial <= 1e-8 { return 1.0; }
    if radial > 1.0 + 0.5 / (radius * roundness) { return 0.0; }
    let local_radius = (x * x + y * y).sqrt() / radial;
    let inner = (local_radius * hardness - 0.5).max(0.0);
    let edge_end = local_radius + 0.5;
    ((edge_end - radial * local_radius) / (edge_end - inner).max(0.001)).clamp(0.0, 1.0)
}

pub(crate) fn gradient_color(position: f32, stops: &[BrushColorStop]) -> [u8; 4] {
    let Some(first) = stops.first() else {
        return [255; 4];
    };
    if position <= first.position {
        return first.color;
    }
    for pair in stops.windows(2) {
        let [left, right] = pair else { unreachable!() };
        if position <= right.position {
            let span = (right.position - left.position).max(f32::EPSILON);
            let t = ((position - left.position) / span).clamp(0.0, 1.0);
            return std::array::from_fn(|channel| {
                (left.color[channel] as f32
                    + (right.color[channel] as f32 - left.color[channel] as f32) * t)
                    .round()
                    .clamp(0.0, 255.0) as u8
            });
        }
    }
    stops.last().map_or(first.color, |stop| stop.color)
}

fn choose_palette_color(palette: &[BrushPaletteColor], random_unit: f32) -> Option<[u8; 4]> {
    let total: u16 = palette.iter().map(|entry| u16::from(entry.weight)).sum();
    if total == 0 {
        return None;
    }
    let mut target = (random_unit.clamp(0.0, 0.999_999_94) * f32::from(total)) as u16;
    for entry in palette {
        if target < u16::from(entry.weight) {
            return Some(entry.color);
        }
        target -= u16::from(entry.weight);
    }
    palette
        .iter()
        .rev()
        .find(|entry| entry.weight > 0)
        .map(|entry| entry.color)
}

fn mark_dirty_bounds(bounds: &mut Option<(u32, u32, u32, u32)>, x: u32, y: u32) {
    *bounds = Some(match *bounds {
        Some((left, top, right, bottom)) => {
            (left.min(x), top.min(y), right.max(x + 1), bottom.max(y + 1))
        }
        None => (x, y, x + 1, y + 1),
    });
}

// Coverage-only sampling avoids interpolating RGB for monochrome and palette tips.
fn sample_stamp_alpha(image: &RgbaImage, x: f32, y: f32) -> f32 {
    if x < -1.0 || y < -1.0 || x > image.width() as f32 || y > image.height() as f32 {
        return 0.0;
    }
    let x0 = x.floor() as i32;
    let y0 = y.floor() as i32;
    let tx = x - x0 as f32;
    let ty = y - y0 as f32;
    let samples = [
        (x0, y0, (1.0 - tx) * (1.0 - ty)),
        (x0 + 1, y0, tx * (1.0 - ty)),
        (x0, y0 + 1, (1.0 - tx) * ty),
        (x0 + 1, y0 + 1, tx * ty),
    ];
    let mut alpha = 0.0;
    for (x, y, weight) in samples {
        if x >= 0 && y >= 0 && x < image.width() as i32 && y < image.height() as i32 {
            alpha += f32::from(image.get_pixel(x as u32, y as u32)[3]) * weight;
        }
    }
    alpha
}

/// Bilinear sample in premultiplied-alpha space to avoid dark fringes around
/// transparent pixels in imported PNG brush tips.
fn sample_stamp_pixel(image: &RgbaImage, x: f32, y: f32) -> [f32; 4] {
    if x < -1.0 || y < -1.0 || x > image.width() as f32 || y > image.height() as f32 {
        return [0.0; 4];
    }
    let x0 = x.floor() as i32;
    let y0 = y.floor() as i32;
    let tx = x - x0 as f32;
    let ty = y - y0 as f32;
    let samples = [
        (x0, y0, (1.0 - tx) * (1.0 - ty)),
        (x0 + 1, y0, tx * (1.0 - ty)),
        (x0, y0 + 1, (1.0 - tx) * ty),
        (x0 + 1, y0 + 1, tx * ty),
    ];
    let mut alpha = 0.0;
    let mut premultiplied = [0.0; 3];
    for (x, y, weight) in samples {
        if x < 0 || y < 0 || x >= image.width() as i32 || y >= image.height() as i32 {
            continue;
        }
        let pixel = image.get_pixel(x as u32, y as u32);
        let weighted_alpha = pixel[3] as f32 * weight;
        alpha += weighted_alpha;
        for channel in 0..3 {
            premultiplied[channel] += pixel[channel] as f32 * weighted_alpha;
        }
    }
    if alpha <= f32::EPSILON {
        return [0.0; 4];
    }
    [
        premultiplied[0] / alpha,
        premultiplied[1] / alpha,
        premultiplied[2] / alpha,
        alpha,
    ]
}

fn normalized_settings(mut settings: BrushSettings) -> BrushSettings {
    settings.size = settings.size.clamp(1.0, 4096.0);
    settings.hardness = settings.hardness.clamp(0.0, 1.0);
    settings.feather = if settings.feather.is_finite() { settings.feather.clamp(0.0, 1.0) } else { 0.0 };
    settings.opacity = settings.opacity.clamp(0.0, 1.0);
    settings.flow = settings.flow.clamp(0.0, 1.0);
    settings.spacing = settings.spacing.clamp(0.0, 10.0);
    settings.scatter = settings.scatter.clamp(0.0, 2.0);
    settings.count = settings.count.clamp(1, 16);
    settings.count_jitter = settings.count_jitter.clamp(0.0, 1.0);
    settings.size_jitter = settings.size_jitter.clamp(0.0, 1.0);
    settings.rotation_jitter = settings.rotation_jitter.clamp(0.0, 180.0);
    settings.angle_degrees = settings.angle_degrees.clamp(-180.0, 180.0);
    settings.roundness = settings.roundness.clamp(0.05, 1.0);
    settings.grain = settings.grain.clamp(0.0, 1.0);
    settings.weave = settings.weave.clamp(0.0, 1.0);
    settings.weave_period = settings.weave_period.clamp(2.0, 32.0);
    settings.opacity_jitter = settings.opacity_jitter.clamp(0.0, 1.0);
    settings.fade_imprints = settings.fade_imprints.min(500);
    settings.gradient_angle_degrees = if settings.gradient_angle_degrees.is_finite() {
        settings.gradient_angle_degrees.rem_euclid(360.0)
    } else {
        0.0
    };
    settings
}

fn randomized_stamp_count(maximum_count: u8, jitter: f32, random_unit: f32) -> u8 {
    let maximum_count = maximum_count.clamp(1, 16);
    let jitter = jitter.clamp(0.0, 1.0);
    let jitter_steps = ((maximum_count.saturating_sub(1)) as f32 * jitter).round() as u8;
    let minimum_count = maximum_count.saturating_sub(jitter_steps).max(1);
    if minimum_count >= maximum_count {
        return maximum_count;
    }
    let range = u32::from(maximum_count - minimum_count + 1);
    let random_unit = random_unit.clamp(0.0, f32::from_bits(1.0_f32.to_bits() - 1));
    minimum_count + (random_unit * range as f32).floor() as u8
}

fn source_over(destination: [u8; 4], source: [u8; 4], coverage: f32) -> [u8; 4] {
    let source_alpha = coverage.clamp(0.0, 1.0);
    let destination_alpha = destination[3] as f32 / 255.0;
    let out_alpha = source_alpha + destination_alpha * (1.0 - source_alpha);
    if out_alpha <= f32::EPSILON {
        return [0, 0, 0, 0];
    }
    let mut output = [0; 4];
    for channel in 0..3 {
        let value = source[channel] as f32 * source_alpha
            + destination[channel] as f32 * destination_alpha * (1.0 - source_alpha);
        output[channel] = (value / out_alpha).round().clamp(0.0, 255.0) as u8;
    }
    output[3] = (out_alpha * 255.0).round().clamp(0.0, 255.0) as u8;
    output
}

/// Brush stabilization follows the stable editor's fixed response curve.
pub fn stabilize_brush_point(previous: (f32, f32), raw: (f32, f32), amount: f32) -> (f32, f32) {
    if amount <= 0.0 { return raw; }
    let response = 1.0 - 0.75 * amount.clamp(0.0, 100.0) / 100.0;
    (
        previous.0 + (raw.0 - previous.0) * response,
        previous.1 + (raw.1 - previous.1) * response,
    )
}

/// Distance-weighted low-pass filter for the separate curve smoothing control.
pub fn stabilize_point(previous: (f32, f32), raw: (f32, f32), amount: f32) -> (f32, f32) {
    let amount = amount.clamp(0.0, 100.0);
    if amount == 0.0 {
        return raw;
    }
    let distance = (raw.0 - previous.0).hypot(raw.1 - previous.1);
    if distance <= 0.01 {
        return raw;
    }
    let lag = amount * 0.16;
    let response = distance / (distance + lag);
    (
        previous.0 + (raw.0 - previous.0) * response,
        previous.1 + (raw.1 - previous.1) * response,
    )
}

/// Pulls a path toward its end-to-end chord; 100 is neutral, 500 is straight.
pub fn straighten_path(points: &[(f32, f32)], amount: f32) -> Vec<(f32, f32)> {
    if points.len() < 3 || amount <= 100.0 {
        return points.to_vec();
    }
    let mut distances = Vec::with_capacity(points.len());
    distances.push(0.0);
    for pair in points.windows(2) {
        distances.push(
            distances.last().copied().unwrap_or_default()
                + (pair[1].0 - pair[0].0).hypot(pair[1].1 - pair[0].1),
        );
    }
    let total = *distances.last().unwrap_or(&0.0);
    if total <= 1e-6 {
        return points.to_vec();
    }
    let strength = ((amount.clamp(100.0, 500.0) - 100.0) / 400.0).clamp(0.0, 1.0);
    let remainder = 0.01 + 0.99 * (1.0 - strength).powi(2);
    let first = points[0];
    let last = *points.last().expect("at least three points");
    points
        .iter()
        .zip(distances)
        .enumerate()
        .map(|(index, (point, distance))| {
            if index == 0 || index + 1 == points.len() {
                return *point;
            }
            let t = distance / total;
            let chord = (
                first.0 + (last.0 - first.0) * t,
                first.1 + (last.1 - first.1) * t,
            );
            (
                chord.0 + (point.0 - chord.0) * remainder,
                chord.1 + (point.1 - chord.1) * remainder,
            )
        })
        .collect()
}

/// Constrain the pointer to the nearest multiple of `step_degrees`.
pub fn constrain_line(anchor: (f32, f32), pointer: (f32, f32), step_degrees: f32) -> (f32, f32) {
    let dx = pointer.0 - anchor.0;
    let dy = pointer.1 - anchor.1;
    let distance = dx.hypot(dy);
    let step = step_degrees.clamp(1.0, 90.0).to_radians();
    if distance <= f32::EPSILON {
        return pointer;
    }
    let angle = (dy.atan2(dx) / step).round() * step;
    (
        anchor.0 + distance * angle.cos(),
        anchor.1 + distance * angle.sin(),
    )
}

#[cfg(test)]
mod tests {
    #[test]
    fn alpha_lock_preserves_transparency_for_brush_and_eraser() {
        let mut base = RgbaImage::from_pixel(5, 5, Rgba([20, 40, 60, 128]));
        base.put_pixel(2, 2, Rgba([0, 0, 0, 0]));
        let settings = BrushSettings { size: 5.0, lock_alpha: true, ..Default::default() };
        let mut brush = BrushStroke::new(&base, settings);
        brush.add_point((2.5, 2.5), (0, 0), [255, 0, 0, 255], false, None);
        assert_eq!(brush.rendered().get_pixel(2, 2)[3], 0);
        assert_eq!(brush.rendered().get_pixel(2, 1)[3], 128);
        assert_ne!(brush.rendered().get_pixel(2, 1)[0], 20);
        let mut eraser = BrushStroke::new(&base, settings);
        eraser.add_point((2.5, 2.5), (0, 0), [255; 4], true, None);
        assert_eq!(eraser.rendered(), &base);
    }
    #[test]
    fn prepared_png_tip_interpolates_fractional_and_shrunken_imprints() {
        let pixels = RgbaImage::from_fn(2, 2, |x, y| {
            if x == 0 && y == 0 { Rgba([0, 200, 40, 255]) }
            else { Rgba([255, 0, 0, 0]) }
        });
        let tips = PreparedTips { base: Some(pixels), segments: None };
        let center = tips.sample(StampPart::Body, -1.0, -1.0, 2.0, false).unwrap();
        assert_eq!(center, [0.0, 200.0, 40.0, 255.0]);
        let fractional = tips.sample(StampPart::Body, -1.25, -1.0, 2.0, false).unwrap();
        assert_eq!(&fractional[..3], &[0.0, 200.0, 40.0]);
        assert!((fractional[3] - 191.25).abs() < 0.001);
        let reduced = tips.sample(StampPart::Body, -0.25, -0.25, 1.0, false).unwrap();
        assert_eq!(&reduced[..3], &[0.0, 200.0, 40.0]);
        assert!((reduced[3] - 63.75).abs() < 0.001);
    }

    #[test]
    fn coverage_only_sampling_matches_full_color_at_edges_and_fractional_positions() {
        let image = RgbaImage::from_fn(11, 7, |x, y|
            Rgba([(x * 23) as u8, (y * 31) as u8, 177, ((x * 37 + y * 19) % 256) as u8]));
        for y in -12..100 {
            for x in -12..145 {
                let (x, y) = (x as f32 / 12.0, y as f32 / 12.0);
                assert!((sample_stamp_alpha(&image, x, y) - sample_stamp_pixel(&image, x, y)[3]).abs() < 0.0001);
            }
        }
    }

    #[test]
    fn downsampled_png_tips_are_cached_and_keep_transparent_colors_out_of_edges() {
        let pixels = RgbaImage::from_fn(16, 8, |x, y| {
            if (4..12).contains(&x) && (2..6).contains(&y) {
                Rgba([0, 220, 30, 255])
            } else {
                Rgba([255, 0, 0, 0])
            }
        });
        let stamp = BrushStamp {
            pixels: Arc::new(pixels), preserve_color: true, align_to_path: false,
            use_gradient: false, gradient_stops: Vec::new(), gradient_opacity_stops: Vec::new(),
            palette: Vec::new(), segments: None,
        };
        let first = PreparedTips::cached(&stamp, 4.0);
        let second = PreparedTips::cached(&stamp, 4.0);
        assert!(Arc::ptr_eq(&first, &second));
        let tip = first.for_part(StampPart::Body).unwrap();
        assert_eq!(tip.dimensions(), (4, 4));
        assert!(tip.pixels().any(|pixel| pixel[3] > 0));
        assert!(tip.pixels().all(|pixel| pixel[0] == 0));
        assert_eq!(first.sample(StampPart::Body, 10.0, 0.0, 4.0, false).unwrap(), [0.0; 4]);
    }

    #[test]
    #[ignore = "Opt-in comparison with stable paint; set AUTOMAZIONEHC_BRUSH_BENCH_DIR"]
    fn benchmark_round_brush_python_comparison() {
        use std::{path::PathBuf, time::Instant};
        let folder = PathBuf::from(std::env::var_os("AUTOMAZIONEHC_BRUSH_BENCH_DIR").expect("benchmark folder"));
        std::fs::create_dir_all(&folder).unwrap();
        let target = Arc::new(RgbaImage::from_fn(1024, 768, |x, y| Rgba([
            ((x * 5 + y * 3) % 256) as u8, ((x * 11 + y * 7) % 256) as u8,
            ((x * 13 + y * 19) % 256) as u8, 255,
        ])));
        for (name, hardness, flow) in [("hard", 1.0, 1.0), ("soft", 0.0, 1.0), ("flow", 0.35, 0.8)] {
            let settings = BrushSettings { size: 64.0, hardness, flow, opacity: 0.75,
                spacing: 0.25, ..Default::default() };
            let mut times = Vec::new();
            for _ in 0..5 {
                let mut stroke = BrushStroke::new_with_shared_stamp(Arc::clone(&target), settings, None);
                let start = Instant::now();
                for x in [400.5, 432.5, 464.5] {
                    stroke.add_point((x, 300.5), (0, 0), [200, 80, 40, 255], false, None);
                }
                times.push(start.elapsed().as_secs_f64() * 1000.0);
                stroke.rendered().save(folder.join(format!("rust-{name}.png"))).unwrap();
            }
            times.sort_by(f64::total_cmp);
            println!("BRUSH_BENCH {name} rust_median_ms={:.3}", times[2]);
        }
        target.save(folder.join("target.png")).unwrap();
        let tip = Arc::new(RgbaImage::from_fn(257, 129, |x, y| {
            let checker = if (x / 3 + y / 3) % 2 == 0 { 255 } else { 40 };
            let alpha = if x < 5 || y < 5 || x >= 252 || y >= 124 { 0 } else { 210 };
            Rgba([checker, ((x * 7 + y * 3) % 256) as u8, 255 - checker, alpha])
        }));
        let stamp = BrushStamp {
            pixels: Arc::clone(&tip), preserve_color: true, align_to_path: false,
            use_gradient: false, gradient_stops: Vec::new(), gradient_opacity_stops: Vec::new(),
            palette: Vec::new(), segments: None,
        };
        let mut times = Vec::new();
        let mut setup = Vec::new();
        for _ in 0..5 {
            let start = Instant::now();
            let mut stroke = BrushStroke::new_with_shared_stamp(Arc::clone(&target),
                BrushSettings { size: 64.0, spacing: 0.25, opacity: 0.75, ..Default::default() },
                Some(stamp.clone()));
            setup.push(start.elapsed().as_secs_f64() * 1000.0);
            let start = Instant::now();
            for x in [400.5, 432.5, 464.5] {
                stroke.add_point((x, 300.5), (0, 0), [200, 80, 40, 255], false, None);
            }
            times.push(start.elapsed().as_secs_f64() * 1000.0);
            stroke.rendered().save(folder.join("rust-png.png")).unwrap();
        }
        times.sort_by(f64::total_cmp);
        println!("BRUSH_BENCH png rust_median_ms={:.3} cold_setup_ms={:.3}", times[2], setup[0]);
        tip.save(folder.join("tip.png")).unwrap();
    }
    #[test]
    fn full_flow_does_not_build_up_the_soft_edge_of_a_single_color_stroke() {
        let canvas = RgbaImage::new(32, 32);
        let mut stroke = BrushStroke::new_with_stamp_seeded(
            &canvas, BrushSettings { size: 16.0, hardness: 0.0, ..Default::default() }, None, 7,
        );
        stroke.dab_instance((16.5, 16.5), 0.0, 1.0, 0.0, 1.0, StampPart::Body,
            (0, 0), [255, 0, 0, 255], false, None);
        let first = *stroke.rendered().get_pixel(21, 16);
        assert!(first[3] > 0 && first[3] < 255);
        stroke.dab_instance((16.5, 16.5), 0.0, 1.0, 0.0, 1.0, StampPart::Body,
            (0, 0), [255, 0, 0, 255], false, None);
        assert_eq!(*stroke.rendered().get_pixel(21, 16), first);
    }
    #[test]
    fn colored_dabs_blend_in_order_with_flow_and_stroke_opacity() {
        let canvas = RgbaImage::new(24, 24);
        let stamp = BrushStamp {
            pixels: Arc::new(RgbaImage::from_pixel(1, 1, Rgba([255, 0, 0, 255]))),
            preserve_color: true, align_to_path: false, use_gradient: false,
            gradient_opacity_stops: Vec::new(),
            gradient_stops: Vec::new(), palette: Vec::new(), segments: None,
        };
        let mut stroke = BrushStroke::new_with_stamp_seeded(
            &canvas, BrushSettings { size: 8.0, flow: 0.5, opacity: 0.5, ..Default::default() },
            Some(stamp), 7,
        );
        stroke.dab_instance((12.5, 12.5), 0.0, 1.0, 0.0, 1.0, StampPart::Body,
            (0, 0), [255; 4], false, None);
        stroke.stamp.as_mut().unwrap().pixels =
            Arc::new(RgbaImage::from_pixel(1, 1, Rgba([0, 0, 255, 255])));
        stroke.dab_instance((12.5, 12.5), 0.0, 1.0, 0.0, 1.0, StampPart::Body,
            (0, 0), [255; 4], false, None);
        assert_eq!(stroke.rendered().get_pixel(12, 12).0, [85, 0, 170, 96]);
    }
    #[test]
    fn brush_stabilization_matches_the_stable_editors_fixed_response() {
        assert_eq!(stabilize_brush_point((2.0, 4.0), (10.0, 12.0), 0.0), (10.0, 12.0));
        assert_eq!(stabilize_brush_point((2.0, 4.0), (10.0, 12.0), 50.0), (7.0, 9.0));
        assert_eq!(stabilize_brush_point((2.0, 4.0), (10.0, 12.0), 100.0), (4.0, 6.0));
        assert_eq!(stabilize_brush_point((2.0, 4.0), (10.0, 12.0), 500.0), (4.0, 6.0));
    }
    #[test]
    fn feather_softens_procedural_and_png_tips_without_dark_fringes() {
        let canvas = RgbaImage::new(80, 80);
        let render = |feather, stamp| {
            let mut stroke = BrushStroke::new_with_stamp_seeded(
                &canvas,
                BrushSettings { size: 20.0, feather, ..Default::default() },
                stamp, 17,
            );
            stroke.add_point((40.0, 40.0), (0, 0), [255, 0, 0, 255], false, None);
            stroke.into_rendered()
        };
        let sharp = render(0.0, None);
        let soft = render(1.0, None);
        assert_eq!(sharp.get_pixel(51, 40)[3], 0);
        assert!(soft.get_pixel(51, 40)[3] > 0);
        assert!(soft.get_pixel(49, 40)[3] < sharp.get_pixel(49, 40)[3]);

        let stamp = BrushStamp {
            pixels: Arc::new(RgbaImage::from_pixel(9, 9, Rgba([255, 0, 0, 255]))),
            preserve_color: true, align_to_path: false, use_gradient: false,
            gradient_opacity_stops: Vec::new(),
            gradient_stops: Vec::new(), palette: Vec::new(), segments: None,
        };
        let soft_png = render(1.0, Some(stamp));
        let edge = soft_png.get_pixel(51, 40);
        assert!(edge[3] > 0);
        assert_eq!(&edge.0[..3], &[255, 0, 0]);
    }

    #[test]
    fn feather_preparation_is_reused_for_consecutive_strokes() {
        let settings = BrushSettings { feather: 0.6, ..Default::default() };
        let first = FeatheredTips::cached(None, settings);
        let second = FeatheredTips::cached(None, settings);
        assert!(Arc::ptr_eq(&first, &second));
    }
    use super::*;

    #[test]
    fn committing_a_brush_stroke_moves_the_pixel_buffer() {
        let canvas = RgbaImage::new(32, 32);
        let mut stroke = BrushStroke::new(&canvas, BrushSettings::default());
        stroke.add_point((16.0, 16.0), (0, 0), [255, 0, 0, 255], false, None);
        let allocation = stroke.rendered().as_raw().as_ptr();
        let result = stroke.into_rendered();
        assert_eq!(allocation, result.as_raw().as_ptr());
        assert_eq!(result.get_pixel(16, 16).0, [255, 0, 0, 255]);
    }

    #[test]
    fn stroke_coverage_allocates_only_touched_tiles_and_accumulates_across_boundaries() {
        let mut coverage = StrokeCoverage::new(4096, 4096);
        assert_eq!(coverage.tiles.iter().filter(|tile| tile.is_some()).count(), 0);
        assert_eq!(coverage.accumulate(31, 31, 0.5), 0.5);
        assert_eq!(coverage.accumulate(31, 31, 0.5), 0.75);
        assert_eq!(coverage.accumulate(32, 32, 0.25), 0.25);
        assert_eq!(coverage.tiles.iter().filter(|tile| tile.is_some()).count(), 2);
    }

    #[test]
    fn count_jitter_reduces_the_stamp_count_within_the_configured_range() {
        assert_eq!(randomized_stamp_count(1, 1.0, 0.75), 1);
        assert_eq!(randomized_stamp_count(4, 0.0, 0.0), 4);
        assert_eq!(randomized_stamp_count(4, 1.0, 0.0), 1);
        assert_eq!(randomized_stamp_count(4, 1.0, 0.999_999_9), 4);
        assert_eq!(randomized_stamp_count(4, 0.5, 0.0), 2);
    }

    #[test]
    fn shared_image_stroke_reuses_its_baseline_without_changing_raster_output() {
        let canvas = Arc::new(RgbaImage::from_pixel(32, 32, Rgba([40, 50, 60, 255])));
        let mut shared = BrushStroke::new_with_shared_stamp_seeded(
            Arc::clone(&canvas),
            BrushSettings {
                size: 9.0,
                hardness: 0.45,
                opacity: 0.7,
                ..Default::default()
            },
            None,
            0xA123,
        );
        let mut copied = BrushStroke::new_with_stamp_seeded(
            canvas.as_ref(),
            BrushSettings {
                size: 9.0,
                hardness: 0.45,
                opacity: 0.7,
                ..Default::default()
            },
            None,
            0xA123,
        );

        assert!(Arc::ptr_eq(&shared.original, &canvas));
        shared.add_point((16.0, 16.0), (0, 0), [200, 80, 20, 255], false, None);
        copied.add_point((16.0, 16.0), (0, 0), [200, 80, 20, 255], false, None);
        assert_eq!(shared.rendered(), copied.rendered());
    }

    #[test]
    fn one_axis_scatter_stays_perpendicular_to_a_horizontal_stroke() {
        fn painted_bounds(scatter_both_axes: bool) -> (u32, u32, u32, u32) {
            let canvas = RgbaImage::new(64, 64);
            let mut stroke = BrushStroke::new_with_stamp_seeded(
                &canvas,
                BrushSettings {
                    size: 3.0,
                    hardness: 1.0,
                    scatter: 1.5,
                    scatter_both_axes,
                    count: 16,
                    ..Default::default()
                },
                None,
                0x1234_5678,
            );
            stroke.add_point((32.0, 32.0), (0, 0), [0, 0, 0, 255], false, None);
            let mut bounds = (u32::MAX, u32::MAX, 0, 0);
            for (x, y, pixel) in stroke.rendered().enumerate_pixels() {
                if pixel[3] > 0 {
                    bounds.0 = bounds.0.min(x);
                    bounds.1 = bounds.1.min(y);
                    bounds.2 = bounds.2.max(x);
                    bounds.3 = bounds.3.max(y);
                }
            }
            bounds
        }

        let perpendicular_only = painted_bounds(false);
        let both_axes = painted_bounds(true);
        assert!(perpendicular_only.2 - perpendicular_only.0 <= 3);
        assert!(perpendicular_only.3 - perpendicular_only.1 > 6);
        assert!(both_axes.2 - both_axes.0 > perpendicular_only.2 - perpendicular_only.0);
    }

    #[test]
    fn soft_brush_accumulates_coverage_without_event_density_darkening() {
        fn paint(events: &[f32]) -> RgbaImage {
            let mut image = RgbaImage::from_pixel(32, 16, Rgba([255, 255, 255, 255]));
            let mut stroke = BrushStroke::new(
                &image,
                BrushSettings {
                    size: 10.0,
                    hardness: 0.0,
                    spacing: 0.05,
                    ..Default::default()
                },
            );
            for x in events {
                stroke.add_point((*x, 8.0), (0, 0), [0, 0, 0, 255], false, None);
            }
            image.clone_from(stroke.rendered());
            image
        }
        assert_eq!(
            paint(&[4.0, 28.0]),
            paint(&[4.0, 8.0, 12.0, 16.0, 20.0, 24.0, 28.0])
        );
    }

    #[test]
    fn randomized_brush_dynamics_are_stable_across_pointer_event_density() {
        fn paint(events: &[f32]) -> RgbaImage {
            let canvas = RgbaImage::new(64, 24);
            let mut stroke = BrushStroke::new_with_stamp_seeded(
                &canvas,
                BrushSettings {
                    size: 7.0,
                    hardness: 0.75,
                    spacing: 0.2,
                    scatter: 0.7,
                    count: 4,
                    size_jitter: 0.35,
                    rotation_jitter: 65.0,
                    angle_degrees: 0.0,
                    roundness: 1.0,
                    flip_x: false,
                    flip_y: false,
                    follow_direction: false,
                    grain: 0.0,
                    weave: 0.0,
                    weave_period: 8.0,
                    opacity_jitter: 0.0,
                    fade_imprints: 0,
                    ..Default::default()
                },
                None,
                0x1234_5678,
            );
            for x in events {
                stroke.add_point((*x, 12.0), (0, 0), [20, 120, 230, 255], false, None);
            }
            stroke.rendered().clone()
        }

        assert_eq!(
            paint(&[5.0, 59.0]),
            paint(&[5.0, 14.0, 23.0, 32.0, 41.0, 50.0, 59.0])
        );
    }

    #[test]
    fn default_brush_dynamics_remain_neutral_and_scatter_uses_the_configured_seed() {
        let canvas = RgbaImage::new(32, 24);
        let mut baseline =
            BrushStroke::new_with_stamp_seeded(&canvas, BrushSettings::default(), None, 7);
        let mut neutral = BrushStroke::new_with_stamp_seeded(
            &canvas,
            BrushSettings {
                scatter: 0.0,
                count: 1,
                size_jitter: 0.0,
                rotation_jitter: 0.0,
                angle_degrees: 0.0,
                roundness: 1.0,
                flip_x: false,
                flip_y: false,
                follow_direction: false,
                grain: 0.0,
                weave: 0.0,
                weave_period: 8.0,
                opacity_jitter: 0.0,
                fade_imprints: 0,
                ..Default::default()
            },
            None,
            987654,
        );
        baseline.add_point((16.0, 12.0), (0, 0), [0, 0, 0, 255], false, None);
        neutral.add_point((16.0, 12.0), (0, 0), [0, 0, 0, 255], false, None);
        assert_eq!(baseline.rendered(), neutral.rendered());

        let mut scattered = BrushStroke::new_with_stamp_seeded(
            &canvas,
            BrushSettings {
                size: 4.0,
                scatter: 1.0,
                count: 8,
                ..Default::default()
            },
            None,
            7,
        );
        scattered.add_point((16.0, 12.0), (0, 0), [0, 0, 0, 255], false, None);
        assert_ne!(baseline.rendered(), scattered.rendered());
        let mut repeat = BrushStroke::new_with_stamp_seeded(
            &canvas,
            BrushSettings {
                size: 4.0,
                scatter: 1.0,
                count: 8,
                ..Default::default()
            },
            None,
            7,
        );
        repeat.add_point((16.0, 12.0), (0, 0), [0, 0, 0, 255], false, None);
        assert_eq!(scattered.rendered(), repeat.rendered());
    }

    #[test]
    fn count_jitter_changes_the_stamped_result_but_is_repeatable_for_a_seed() {
        fn paint(count_jitter: f32, seed: u64) -> RgbaImage {
            let canvas = RgbaImage::new(48, 48);
            let mut stroke = BrushStroke::new_with_stamp_seeded(
                &canvas,
                BrushSettings {
                    size: 5.0,
                    scatter: 1.0,
                    count: 8,
                    count_jitter,
                    ..Default::default()
                },
                None,
                seed,
            );
            stroke.add_point((24.0, 24.0), (0, 0), [30, 180, 90, 255], false, None);
            stroke.rendered().clone()
        }

        let unchanged = paint(0.0, 71);
        let varied = paint(1.0, 71);
        assert_ne!(unchanged, varied);
        assert_eq!(varied, paint(1.0, 71));
    }

    #[test]
    fn overlapping_dabs_respect_the_final_selection_for_brush_and_eraser() {
        let mask = GrayImage::from_pixel(9, 9, image::Luma([128]));
        let selection = Some(SelectionView { mask: &mask, offset: (0, 0) });
        let transparent = RgbaImage::new(9, 9);
        let opaque = RgbaImage::from_pixel(9, 9, Rgba([20, 40, 60, 255]));
        let settings = BrushSettings { size: 4.0, flow: 0.5, ..Default::default() };
        for colored in [false, true] {
            let stamp = colored.then(|| BrushStamp {
                pixels: Arc::new(RgbaImage::from_pixel(3, 3, Rgba([255, 0, 0, 255]))),
                preserve_color: true, align_to_path: false, use_gradient: false,
                gradient_stops: Vec::new(), gradient_opacity_stops: Vec::new(),
                palette: Vec::new(), segments: None,
            });
            let mut paint = BrushStroke::new_with_stamp_seeded(&transparent, settings, stamp.clone(), 7);
            let mut erase = BrushStroke::new_with_stamp_seeded(&opaque, settings, stamp, 7);
            for _ in 0..2 {
                paint.dab_instance((4.5, 4.5), 0.0, 1.0, 0.0, 1.0, StampPart::Body,
                    (0, 0), [255, 0, 0, 255], false, selection);
                erase.dab_instance((4.5, 4.5), 0.0, 1.0, 0.0, 1.0, StampPart::Body,
                    (0, 0), [0, 0, 0, 0], true, selection);
            }
            assert_eq!(paint.rendered().get_pixel(4, 4)[3], 96);
            assert_eq!(erase.rendered().get_pixel(4, 4).0, [20, 40, 60, 159]);
        }
        let mut erase = BrushStroke::new(&opaque, BrushSettings { size: 4.0, ..Default::default() });
        erase.add_point((4.5, 4.5), (0, 0), [0; 4], true, None);
        assert_eq!(erase.rendered().get_pixel(4, 4).0, [0; 4]);
    }

    #[test]
    fn low_flow_selection_matches_stable_across_input_events() {
        let mask = GrayImage::from_pixel(9, 9, image::Luma([128]));
        let selected = Some(SelectionView { mask: &mask, offset: (0, 0) });
        let transparent = RgbaImage::new(9, 9);
        let opaque = RgbaImage::from_pixel(9, 9, Rgba([20, 40, 60, 255]));
        let settings = BrushSettings { size: 4.0, flow: 0.5, ..Default::default() };
        let mut paint = BrushStroke::new(&transparent, settings);
        let mut erase = BrushStroke::new(&opaque, settings);
        for _ in 0..2 {
            paint.add_point((4.5, 4.5), (0, 0), [255, 0, 0, 255], false, selected);
            erase.add_point((4.5, 4.5), (0, 0), [0; 4], true, selected);
        }
        // Document.paint applies the partial mask to each input segment.
        assert!((i32::from(paint.rendered().get_pixel(4, 4)[3]) - 112).abs() <= 1);
        assert!((i32::from(erase.rendered().get_pixel(4, 4)[3]) - 143).abs() <= 1);
    }

    #[test]
    fn eraser_respects_partial_selection_and_preserves_rgb() {
        let mut image = RgbaImage::from_pixel(9, 9, Rgba([21, 44, 99, 255]));
        let mut mask = GrayImage::from_pixel(9, 9, image::Luma([0]));
        mask.put_pixel(4, 4, image::Luma([128]));
        let mut stroke = BrushStroke::new(
            &image,
            BrushSettings {
                size: 1.0,
                ..Default::default()
            },
        );
        stroke.add_point(
            (4.0, 4.0),
            (0, 0),
            [0, 0, 0, 255],
            true,
            Some(SelectionView {
                mask: &mask,
                offset: (0, 0),
            }),
        );
        image.clone_from(stroke.rendered());
        assert!(image.get_pixel(4, 4)[3] < 255);
        assert_eq!(&image.get_pixel(4, 4).0[..3], &[21, 44, 99]);
        assert_eq!(image.get_pixel(3, 4)[3], 255);
    }

    #[test]
    fn constrained_line_snaps_to_configured_angle_and_keeps_length() {
        let point = constrain_line((0.0, 0.0), (12.0, 7.0), 15.0);
        assert!((point.0.hypot(point.1) - 12.0_f32.hypot(7.0)).abs() < 1e-4);
        assert!((point.1.atan2(point.0).to_degrees() - 30.0).abs() < 1e-3);
    }

    #[test]
    fn strong_stabilization_keeps_endpoints_and_moves_interior_to_chord() {
        let path = [(0.0, 0.0), (5.0, 4.0), (10.0, -3.0), (20.0, 0.0)];
        let straight = straighten_path(&path, 500.0);
        assert_eq!(straight[0], path[0]);
        assert_eq!(straight[3], path[3]);
        assert!(straight[1].1.abs() < 0.1);
        assert!(straight[2].1.abs() < 0.1);
    }

    #[test]
    fn image_stamp_preserves_png_alpha_and_original_colors() {
        let mut stamp = RgbaImage::new(5, 5);
        stamp.put_pixel(2, 2, Rgba([30, 210, 80, 255]));
        let canvas = RgbaImage::new(15, 15);
        let mut stroke = BrushStroke::new_with_stamp(
            &canvas,
            BrushSettings {
                size: 10.0,
                ..Default::default()
            },
            Some(BrushStamp {
                pixels: Arc::new(stamp),
                preserve_color: true,
                align_to_path: false,
                use_gradient: false,
                gradient_opacity_stops: Vec::new(),
                gradient_stops: Vec::new(),
                palette: Vec::new(),
                segments: None,
            }),
        );
        stroke.add_point((7.5, 7.5), (0, 0), [0, 0, 0, 255], false, None);

        assert_eq!(stroke.rendered().get_pixel(7, 7).0, [30, 210, 80, 255]);
        assert_eq!(stroke.rendered().get_pixel(2, 2)[3], 0);
        assert_eq!(stroke.rendered().get_pixel(7, 2)[3], 0);
    }

    #[test]
    fn image_stamp_can_use_foreground_color_without_filling_transparency_black() {
        let mut stamp = RgbaImage::new(3, 3);
        stamp.put_pixel(1, 1, Rgba([255, 255, 255, 255]));
        let canvas = RgbaImage::new(9, 9);
        let mut stroke = BrushStroke::new_with_stamp(
            &canvas,
            BrushSettings {
                size: 6.0,
                ..Default::default()
            },
            Some(BrushStamp {
                pixels: Arc::new(stamp),
                preserve_color: false,
                align_to_path: false,
                use_gradient: false,
                gradient_opacity_stops: Vec::new(),
                gradient_stops: Vec::new(),
                palette: Vec::new(),
                segments: None,
            }),
        );
        stroke.add_point((4.5, 4.5), (0, 0), [20, 80, 240, 255], false, None);

        assert_eq!(stroke.rendered().get_pixel(4, 4).0, [20, 80, 240, 255]);
        assert_eq!(stroke.rendered().get_pixel(0, 0)[3], 0);
        assert_eq!(stroke.rendered().get_pixel(4, 0)[3], 0);
    }

    #[test]
    fn image_stamp_gradient_interpolates_multiple_colors_and_opacity() {
        let tip = RgbaImage::from_pixel(3, 1, Rgba([255, 255, 255, 255]));
        let mut stroke = BrushStroke::new_with_stamp_seeded(
            &RgbaImage::new(12, 8),
            BrushSettings {
                size: 3.0,
                ..Default::default()
            },
            Some(BrushStamp {
                pixels: Arc::new(tip),
                preserve_color: false,
                align_to_path: false,
                use_gradient: true,
                gradient_opacity_stops: Vec::new(),
                gradient_stops: vec![
                    BrushColorStop {
                        position: 0.0,
                        color: [255, 0, 0, 255],
                    },
                    BrushColorStop {
                        position: 0.5,
                        color: [0, 255, 0, 128],
                    },
                    BrushColorStop {
                        position: 1.0,
                        color: [0, 0, 255, 255],
                    },
                ],
                palette: Vec::new(),
                segments: None,
            }),
            9,
        );
        stroke.add_point((5.5, 4.5), (0, 0), [0, 0, 0, 255], false, None);

        assert_eq!(stroke.rendered().get_pixel(4, 4).0, [255, 0, 0, 255]);
        assert_eq!(stroke.rendered().get_pixel(5, 4).0, [0, 255, 0, 128]);
        assert_eq!(stroke.rendered().get_pixel(6, 4).0, [0, 0, 255, 255]);
    }

    #[test]
    fn image_stamp_gradient_has_independent_opacity_stops() {
        let mut stroke = BrushStroke::new_with_stamp_seeded(
            &RgbaImage::new(12, 8),
            BrushSettings { size: 3.0, ..Default::default() },
            Some(BrushStamp {
                pixels: Arc::new(RgbaImage::from_pixel(3, 1, Rgba([255; 4]))),
                preserve_color: false,
                align_to_path: false,
                use_gradient: true,
                gradient_stops: vec![
                    BrushColorStop { position: 0.0, color: [255, 0, 0, 255] },
                    BrushColorStop { position: 1.0, color: [0, 0, 255, 255] },
                ],
                gradient_opacity_stops: vec![
                    GradientOpacityStop { position: 0.0, opacity: 1.0 },
                    GradientOpacityStop { position: 0.5, opacity: 0.0 },
                    GradientOpacityStop { position: 1.0, opacity: 1.0 },
                ],
                palette: Vec::new(),
                segments: None,
            }),
            9,
        );
        stroke.add_point((5.5, 4.5), (0, 0), [0, 0, 0, 255], false, None);
        assert_eq!(stroke.rendered().get_pixel(4, 4).0, [255, 0, 0, 255]);
        assert_eq!(stroke.rendered().get_pixel(5, 4)[3], 0);
        assert_eq!(stroke.rendered().get_pixel(6, 4).0, [0, 0, 255, 255]);
    }

    #[test]
    fn analytic_tip_gradient_respects_geometry_opacity_and_eraser() {
        let gradient = BrushGradient {
            colors: vec![
                BrushColorStop { position: 0.0, color: [255, 0, 0, 255] },
                BrushColorStop { position: 1.0, color: [0, 0, 255, 255] },
            ],
            opacity: vec![
                GradientOpacityStop { position: 0.0, opacity: 1.0 },
                GradientOpacityStop { position: 0.5, opacity: 0.0 },
                GradientOpacityStop { position: 1.0, opacity: 1.0 },
            ],
        };
        let settings = BrushSettings { size: 12.0, ..Default::default() };
        let mut stroke = BrushStroke::new_with_stamp_seeded(
            &RgbaImage::new(21, 21), settings, None, 7,
        );
        stroke.set_procedural_gradient(Some(gradient.clone()));
        stroke.add_point((10.5, 10.5), (0, 0), [0, 255, 0, 255], false, None);
        assert_eq!(stroke.rendered().get_pixel(10, 10)[3], 0);
        assert!(stroke.rendered().get_pixel(6, 10)[0] > stroke.rendered().get_pixel(6, 10)[2]);
        assert!(stroke.rendered().get_pixel(14, 10)[2] > stroke.rendered().get_pixel(14, 10)[0]);
        assert_eq!(stroke.rendered().get_pixel(0, 0)[3], 0);

        let base = RgbaImage::from_pixel(21, 21, Rgba([10, 20, 30, 255]));
        let mut eraser = BrushStroke::new_with_stamp_seeded(&base, settings, None, 7);
        eraser.set_procedural_gradient(Some(gradient));
        eraser.add_point((10.5, 10.5), (0, 0), [0, 255, 0, 255], true, None);
        assert_eq!(eraser.rendered().get_pixel(10, 10)[3], 0);
    }

    #[test]
    fn image_stamp_gradient_modes_and_angles_change_the_painted_pixels() {
        fn paint(mode: GradientMode, angle: f32) -> RgbaImage {
            let mut stroke = BrushStroke::new_with_stamp_seeded(
                &RgbaImage::new(17, 17),
                BrushSettings { size: 9.0, gradient_mode: mode, gradient_angle_degrees: angle, ..Default::default() },
                Some(BrushStamp {
                    pixels: Arc::new(RgbaImage::from_pixel(9, 9, Rgba([255; 4]))),
                    preserve_color: false, align_to_path: false, use_gradient: true,
                    gradient_opacity_stops: Vec::new(),
                    gradient_stops: vec![
                        BrushColorStop { position: 0.0, color: [255, 0, 0, 255] },
                        BrushColorStop { position: 1.0, color: [0, 0, 255, 128] },
                    ],
                    palette: Vec::new(), segments: None,
                }),
                7,
            );
            stroke.add_point((8.5, 8.5), (0, 0), [255; 4], false, None);
            stroke.into_rendered()
        }
        let linear = paint(GradientMode::Linear, 0.0);
        let radial = paint(GradientMode::Radial, 0.0);
        let rotated = paint(GradientMode::Linear, 90.0);
        assert_eq!(radial.get_pixel(8, 8).0, [255, 0, 0, 255]);
        assert_ne!(linear.get_pixel(8, 8), radial.get_pixel(8, 8));
        assert_ne!(linear.get_pixel(5, 8), rotated.get_pixel(5, 8));
        assert!(radial.get_pixel(8, 5)[3] < 255);
    }

    #[test]
    fn weighted_palette_uses_cumulative_percent_ranges() {
        let palette = [
            BrushPaletteColor {
                color: [255, 0, 0, 255],
                weight: 25,
            },
            BrushPaletteColor {
                color: [0, 0, 255, 255],
                weight: 75,
            },
        ];
        assert_eq!(choose_palette_color(&palette, 0.0), Some([255, 0, 0, 255]));
        assert_eq!(
            choose_palette_color(&palette, 0.249),
            Some([255, 0, 0, 255])
        );
        assert_eq!(choose_palette_color(&palette, 0.25), Some([0, 0, 255, 255]));
        assert_eq!(
            choose_palette_color(&palette, 0.999),
            Some([0, 0, 255, 255])
        );
        assert_eq!(choose_palette_color(&[], 0.5), None);
    }

    #[test]
    fn image_stamp_rotates_with_the_pointer_path_when_enabled() {
        fn paint(align_to_path: bool) -> RgbaImage {
            let mut stamp = RgbaImage::new(5, 3);
            stamp.put_pixel(1, 1, Rgba([255, 40, 20, 255]));
            stamp.put_pixel(2, 1, Rgba([20, 220, 60, 255]));
            stamp.put_pixel(3, 1, Rgba([20, 40, 255, 255]));
            let canvas = RgbaImage::new(24, 24);
            let mut stroke = BrushStroke::new_with_stamp(
                &canvas,
                BrushSettings {
                    size: 8.0,
                    spacing: 0.2,
                    ..Default::default()
                },
                Some(BrushStamp {
                    pixels: Arc::new(stamp),
                    preserve_color: true,
                    align_to_path,
                    use_gradient: false,
                    gradient_opacity_stops: Vec::new(),
                    gradient_stops: Vec::new(),
                    palette: Vec::new(),
                    segments: None,
                }),
            );
            stroke.add_point((12.5, 5.5), (0, 0), [255, 255, 255, 255], false, None);
            stroke.add_point((12.5, 18.5), (0, 0), [255, 255, 255, 255], false, None);
            stroke.rendered().clone()
        }

        assert_ne!(paint(true), paint(false));
    }

    #[test]
    fn image_stamp_respects_partial_selection_coverage() {
        let stamp = RgbaImage::from_pixel(5, 5, Rgba([255, 255, 255, 255]));
        let canvas = RgbaImage::new(15, 15);
        let mut selection = GrayImage::new(15, 15);
        selection.put_pixel(7, 7, image::Luma([128]));
        let mut stroke = BrushStroke::new_with_stamp(
            &canvas,
            BrushSettings {
                size: 10.0,
                ..Default::default()
            },
            Some(BrushStamp {
                pixels: Arc::new(stamp),
                preserve_color: false,
                align_to_path: false,
                use_gradient: false,
                gradient_opacity_stops: Vec::new(),
                gradient_stops: Vec::new(),
                palette: Vec::new(),
                segments: None,
            }),
        );
        stroke.add_point(
            (7.5, 7.5),
            (0, 0),
            [240, 32, 96, 255],
            false,
            Some(SelectionView {
                mask: &selection,
                offset: (0, 0),
            }),
        );

        assert_eq!(stroke.rendered().get_pixel(7, 7).0, [240, 32, 96, 128]);
        assert_eq!(stroke.rendered().get_pixel(6, 7)[3], 0);
    }

    #[test]
    fn composed_stamp_draws_head_body_and_tail_in_stroke_order() {
        let segment = |color| Arc::new(RgbaImage::from_pixel(3, 3, Rgba(color)));
        let canvas = RgbaImage::new(26, 9);
        let mut stroke = BrushStroke::new_with_stamp_seeded(
            &canvas,
            BrushSettings {
                size: 4.0,
                spacing: 1.0,
                ..Default::default()
            },
            Some(BrushStamp {
                pixels: segment([255, 255, 255, 255]),
                preserve_color: true,
                align_to_path: false,
                use_gradient: false,
                gradient_opacity_stops: Vec::new(),
                gradient_stops: Vec::new(),
                palette: Vec::new(),
                segments: Some(BrushSegments {
                    head: Some(segment([240, 20, 30, 255])),
                    body: Some(segment([20, 220, 40, 255])),
                    tail: Some(segment([30, 60, 240, 255])),
                }),
            }),
            1,
        );

        stroke.add_point((4.5, 4.5), (0, 0), [255, 255, 255, 255], false, None);
        stroke.add_point((20.5, 4.5), (0, 0), [255, 255, 255, 255], false, None);
        assert_eq!(stroke.rendered().get_pixel(4, 4).0, [240, 20, 30, 255]);
        assert_eq!(stroke.rendered().get_pixel(8, 4).0, [20, 220, 40, 255]);
        assert_eq!(stroke.rendered().get_pixel(20, 4).0, [20, 220, 40, 255]);

        stroke.finish((0, 0), [255, 255, 255, 255], false, None);
        assert_eq!(stroke.rendered().get_pixel(20, 4).0, [30, 60, 240, 255]);
        let finished = stroke.rendered().clone();
        stroke.finish((0, 0), [255, 255, 255, 255], false, None);
        assert_eq!(stroke.rendered(), &finished);
    }

    #[test]
    fn composed_stamp_does_not_add_tail_for_a_single_click() {
        let red = Arc::new(RgbaImage::from_pixel(1, 1, Rgba([255, 0, 0, 255])));
        let blue = Arc::new(RgbaImage::from_pixel(1, 1, Rgba([0, 0, 255, 255])));
        let mut stroke = BrushStroke::new_with_stamp(
            &RgbaImage::new(8, 8),
            BrushSettings {
                size: 4.0,
                ..Default::default()
            },
            Some(BrushStamp {
                pixels: Arc::clone(&red),
                preserve_color: true,
                align_to_path: false,
                use_gradient: false,
                gradient_opacity_stops: Vec::new(),
                gradient_stops: Vec::new(),
                palette: Vec::new(),
                segments: Some(BrushSegments {
                    head: Some(red),
                    body: Some(Arc::new(RgbaImage::from_pixel(
                        1,
                        1,
                        Rgba([0, 255, 0, 255]),
                    ))),
                    tail: Some(blue),
                }),
            }),
        );
        stroke.add_point((3.5, 3.5), (0, 0), [255, 255, 255, 255], false, None);
        stroke.finish((0, 0), [255, 255, 255, 255], false, None);
        assert_eq!(stroke.rendered().get_pixel(3, 3).0, [255, 0, 0, 255]);
    }

    #[test]
    fn dirty_region_is_a_small_patch_that_reconstructs_the_full_brush_result() {
        let canvas = RgbaImage::new(64, 64);
        let mut stroke = BrushStroke::new(
            &canvas,
            BrushSettings {
                size: 6.0,
                ..Default::default()
            },
        );
        stroke.add_point((12.5, 24.5), (0, 0), [200, 30, 80, 255], false, None);

        let ((left, top), patch) = stroke.take_dirty_region().unwrap();
        assert!(patch.width() < 16 && patch.height() < 16);
        assert_eq!(stroke.take_dirty_region(), None);

        let mut reconstructed = canvas;
        for y in 0..patch.height() {
            for x in 0..patch.width() {
                reconstructed.put_pixel(left as u32 + x, top as u32 + y, *patch.get_pixel(x, y));
            }
        }
        assert_eq!(reconstructed, *stroke.rendered());
    }

    #[test]
    fn rotated_ellipse_bounds_keep_all_antialiased_pixels() {
        for angle in 0..36 {
            let (sin, cos) = (angle as f32 * std::f32::consts::TAU / 36.0).sin_cos();
            for ratio in [0.05, 0.2, 0.35, 0.8] {
                let (ex, ey) = elliptical_tip_extent(20.0, ratio, sin, cos);
                for y in -23..=23 {
                    for x in -23..=23 {
                        let (x,y) = (x as f32 + 0.25, y as f32 - 0.25);
                        let u = x * cos + y * sin;
                        let v = -x * sin + y * cos;
                        if elliptical_tip_coverage(u,v,20.0,1.0,ratio) > 0.0 {
                            assert!(x.abs() <= ex && y.abs() <= ey, "clipped at {angle} {ratio} {x} {y}");
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn elliptical_edges_match_stable_calligraphic_coverage() {
        let points = [(0.0,0.0),(5.0,0.0),(9.5,0.0),(0.0,2.5),(0.0,3.5),
            (3.0,2.0),(7.0,1.5),(9.0,1.5),(10.0,0.0),(0.0,4.0)];
        // Values from editor.calligraphic_tip_coverage in the stable version.
        let cases = [
            (0.0, [1.0,0.52380955,0.09523810,0.375,0.125,0.4076255,0.22372426,0.05480073,0.04761905,0.0]),
            (0.5, [1.0,0.91666669,0.16666667,0.54545456,0.18181819,0.65406215,0.38485152,0.09486103,0.08333334,0.0]),
            (1.0, [1.0,1.0,1.0,1.0,0.5,1.0,1.0,0.52899933,0.5,0.0]),
        ];
        for (hardness, expected) in cases {
            for ((x,y), expected) in points.into_iter().zip(expected) {
                let actual = elliptical_tip_coverage(x,y,10.0,hardness,0.35);
                assert!((actual-expected).abs() < 0.00002,
                    "point ({x},{y}), hardness {hardness}: {actual} != {expected}");
                assert!((elliptical_tip_coverage(-x,-y,10.0,hardness,0.35)-actual).abs() < 0.00002);
            }
        }
    }

    #[test]
    fn nib_roundness_and_angle_change_the_elliptical_tip_shape() {
        let canvas = RgbaImage::new(48, 48);
        let mut horizontal = BrushStroke::new_with_stamp_seeded(
            &canvas,
            BrushSettings {
                size: 20.0,
                hardness: 1.0,
                roundness: 0.25,
                ..Default::default()
            },
            None,
            11,
        );
        let mut vertical = BrushStroke::new_with_stamp_seeded(
            &canvas,
            BrushSettings {
                size: 20.0,
                hardness: 1.0,
                roundness: 0.25,
                angle_degrees: 90.0,
                ..Default::default()
            },
            None,
            11,
        );
        horizontal.add_point((24.5, 24.5), (0, 0), [255, 255, 255, 255], false, None);
        vertical.add_point((24.5, 24.5), (0, 0), [255, 255, 255, 255], false, None);

        assert_eq!(horizontal.rendered().get_pixel(24, 24)[3], 255);
        assert_eq!(horizontal.rendered().get_pixel(24, 29)[3], 0);
        assert_eq!(horizontal.rendered().get_pixel(29, 24)[3], 255);
        assert_eq!(vertical.rendered().get_pixel(29, 24)[3], 0);
        assert_eq!(vertical.rendered().get_pixel(24, 29)[3], 255);
    }

    #[test]
    fn grain_weave_and_opacity_transfer_are_applied_deterministically() {
        fn paint(settings: BrushSettings, seed: u64) -> RgbaImage {
            let canvas = RgbaImage::new(48, 40);
            let mut stroke = BrushStroke::new_with_stamp_seeded(&canvas, settings, None, seed);
            stroke.add_point((8.5, 20.5), (0, 0), [80, 190, 240, 255], false, None);
            stroke.add_point((40.5, 20.5), (0, 0), [80, 190, 240, 255], false, None);
            stroke.rendered().clone()
        }

        let base = paint(BrushSettings::default(), 99);
        let textured = paint(
            BrushSettings {
                grain: 0.65,
                weave: 0.55,
                weave_period: 7.0,
                opacity_jitter: 0.4,
                ..Default::default()
            },
            99,
        );
        assert_ne!(base, textured);
        assert_eq!(
            textured,
            paint(
                BrushSettings {
                    grain: 0.65,
                    weave: 0.55,
                    weave_period: 7.0,
                    opacity_jitter: 0.4,
                    ..Default::default()
                },
                99,
            )
        );
    }

    #[test]
    fn fade_imprints_reaches_zero_after_the_requested_number_of_stamps() {
        let canvas = RgbaImage::new(40, 16);
        let mut stroke = BrushStroke::new_with_stamp_seeded(
            &canvas,
            BrushSettings {
                size: 4.0,
                spacing: 1.0,
                fade_imprints: 1,
                ..Default::default()
            },
            None,
            4,
        );
        stroke.add_point((4.5, 8.5), (0, 0), [255, 255, 255, 255], false, None);
        stroke.add_point((24.5, 8.5), (0, 0), [255, 255, 255, 255], false, None);

        assert!(stroke.rendered().get_pixel(4, 8)[3] > 0);
        assert_eq!(stroke.rendered().get_pixel(12, 8)[3], 0);
        assert_eq!(stroke.rendered().get_pixel(24, 8)[3], 0);
    }

    #[test]
    #[ignore = "opt-in CPU microbenchmark; run with --release --ignored --nocapture"]
    fn benchmark_realistic_grass_brush_against_stable_path_fixture() {
        use std::hint::black_box;
        use std::time::{Duration, Instant};

        const SIZE: u32 = 1024;
        const RUNS: usize = 7;
        let canvas = RgbaImage::new(SIZE, SIZE);
        let path: Vec<(f32, f32)> = (0..80)
            .map(|index| {
                (
                    96.0 + index as f32 * 10.0,
                    512.0 + (38.0 * (index as f32 / 8.0).sin()).round(),
                )
            })
            .collect();
        let stamp = BrushStamp {
            pixels: Arc::new(
                crate::brush_library::render_tip("Grass").expect("the built-in Grass tip renders"),
            ),
            preserve_color: false,
            align_to_path: false,
            use_gradient: false,
            gradient_opacity_stops: Vec::new(),
            gradient_stops: Vec::new(),
            palette: vec![
                BrushPaletteColor {
                    color: [36, 95, 47, 255],
                    weight: 50,
                },
                BrushPaletteColor {
                    color: [84, 163, 65, 255],
                    weight: 35,
                },
                BrushPaletteColor {
                    color: [162, 195, 99, 255],
                    weight: 15,
                },
            ],
            segments: None,
        };
        let settings = BrushSettings {
            size: 36.0,
            hardness: 0.9,
            spacing: 0.1,
            ..Default::default()
        };

        let mut warm =
            BrushStroke::new_with_stamp_seeded(&canvas, settings, Some(stamp.clone()), 0x1234_5678);
        for &point in &path {
            warm.add_point(point, (0, 0), [61, 121, 59, 255], false, None);
        }
        assert!(warm.rendered().pixels().any(|pixel| pixel[3] > 0));
        black_box(warm.rendered());

        let mut samples = Vec::<Duration>::with_capacity(RUNS);
        for run in 0..RUNS {
            let mut stroke = BrushStroke::new_with_stamp_seeded(
                &canvas,
                settings,
                Some(stamp.clone()),
                0x1234_5678 + run as u64,
            );
            let started = Instant::now();
            for &point in &path {
                stroke.add_point(point, (0, 0), [61, 121, 59, 255], false, None);
            }
            black_box(stroke.rendered());
            samples.push(started.elapsed());
        }
        samples.sort_unstable();
        println!(
            "realistic Grass brush stable fixture: Next CPU median {:.2} ms, {RUNS} warm runs; 80 events on {SIZE}x{SIZE}, diameter 36, spacing 10%, palette 50/35/15",
            samples[RUNS / 2].as_secs_f64() * 1000.0,
        );
    }
}
