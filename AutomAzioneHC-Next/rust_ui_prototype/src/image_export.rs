use std::path::Path;

use image::{DynamicImage, ImageFormat, RgbImage, Rgba, RgbaImage};

const MAX_EXPORT_PIXELS: u64 = 100_000_000;

pub(crate) struct RasterLayer<'a> {
    pub(crate) pixels: &'a RgbaImage,
    pub(crate) offset: (f32, f32),
    pub(crate) visible: bool,
    pub(crate) opacity: f32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(crate) enum LayerBlendMode {
    #[default]
    Normal,
    Multiply,
    Screen,
    Overlay,
    Darken,
    Lighten,
    Difference,
    Add,
    Subtract,
    Divide,
    Exclusion,
    HardLight,
    SoftLight,
    Burn,
    Dodge,
    LinearBurn,
    LinearLight,
    PinLight,
    HardMix,
}

#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct LayerComposition {
    pub(crate) mode: LayerBlendMode,
    pub(crate) clipped: bool,
    pub(crate) advanced: AdvancedBlend,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
#[serde(default)]
pub(crate) struct AdvancedBlend {
    pub channels: [bool; 3],
    pub ranges: [[[u8;2];2];4],
    pub knockout: bool,
}

impl Default for AdvancedBlend {
    fn default() -> Self {
        Self { channels:[true;3], ranges:[[[0,255];2];4], knockout:false }
    }
}

impl LayerComposition {
    pub fn complex(self) -> bool { self.clipped || self.advanced != AdvancedBlend::default() }
    pub fn blend(self, mut below: Rgba<u8>, above: Rgba<u8>) -> Rgba<u8> {
        if self.advanced == AdvancedBlend::default() { return composite_blend(below,above,self.mode); }
        if above[3] == 0 || !self.advanced.channels.contains(&true) {return below;}
        for (i,pair) in self.advanced.ranges.iter().enumerate() {
            for (p,[lo,hi]) in [above,below].into_iter().zip(*pair) {
                if lo == 0 && hi == 255 { continue; }
                let value = if i==0 { ((77*p[0] as u32+150*p[1] as u32+29*p[2] as u32+128)>>8) as u8 } else {p[i-1]};
                if value < lo || value > hi {return below;}
            }
        }
        if self.advanced.knockout {
            below[3] = ((below[3] as u16 * (255-above[3] as u16)+127)/255) as u8;
            return below;
        }
        let mut out = composite_blend(below,above,self.mode);
        for c in 0..3 {
            if !self.advanced.channels[c] {out[c] = below[c];}
        }
        out
    }
}

#[test]
fn advanced_blend_limits_channels_and_ranges() {
    let a=Rgba([90,80,70,255]); let b=Rgba([190,180,170,255]);
    let mut op=LayerComposition::default();
    op.advanced.channels[1]=false;
    assert_eq!(op.blend(a,b),Rgba([190,80,170,255]));
    op.advanced.ranges[1][0]=[0,189];
    assert_eq!(op.blend(a,b),a);
    op.advanced.ranges[1][0]=[0,190];
    op.advanced.ranges[0][1]=[100,255];
    assert_eq!(op.blend(a,b),a);
    op.advanced.ranges[0][1]=[0,255];
    op.advanced.knockout=true;
    assert_eq!(op.blend(a,b)[3],0);
}

impl LayerBlendMode {
    pub(crate) const ALL: [Self; 19] = [
        Self::Normal, Self::Multiply, Self::Screen, Self::Overlay,
        Self::Darken, Self::Lighten, Self::Difference, Self::Add,
        Self::Subtract,
        Self::Divide,
        Self::Exclusion,
        Self::HardLight,
        Self::SoftLight,
        Self::Burn,
        Self::Dodge,
        Self::LinearBurn,
        Self::LinearLight,
        Self::PinLight,
        Self::HardMix,
    ];

    pub(crate) fn from_name(name: &str) -> Self {
        Self::ALL.into_iter().find(|mode| mode.name() == name).unwrap_or_default()
    }

    pub(crate) fn name(self) -> &'static str {
        match self {
            Self::Normal => "normal",
            Self::Multiply => "multiply",
            Self::Screen => "screen",
            Self::Overlay => "overlay",
            Self::Darken => "darken",
            Self::Lighten => "lighten",
            Self::Difference => "difference",
            Self::Add => "add",
            Self::Subtract => "subtract",
            Self::Divide => "divide",
            Self::Exclusion => "exclusion",
            Self::HardLight => "hard_light",
            Self::SoftLight => "soft_light",
            Self::Burn => "color_burn",
            Self::Dodge => "color_dodge",
            Self::LinearBurn => "linear_burn",
            Self::LinearLight => "linear_light",
            Self::PinLight => "pin_light",
            Self::HardMix => "hard_mix",
        }
    }
}

pub(crate) fn composite_blend(
    below: Rgba<u8>, above: Rgba<u8>, mode: LayerBlendMode,
) -> Rgba<u8> {
    if mode == LayerBlendMode::Normal {
        return super::composite_pixel(below, above);
    }
    let ab = f32::from(below[3]) / 255.0;
    let a_s = f32::from(above[3]) / 255.0;
    let alpha = a_s + ab * (1.0 - a_s);
    if alpha <= f32::EPSILON {
        return Rgba([0, 0, 0, 0]);
    }
    let mut result = [0; 4];
    for channel in 0..3 {
        let cb = f32::from(below[channel]) / 255.0;
        let cs = f32::from(above[channel]) / 255.0;
        let blend = match mode {
            LayerBlendMode::Normal => cs,
            LayerBlendMode::Multiply => cb * cs,
            LayerBlendMode::Screen => 1.0 - (1.0 - cb) * (1.0 - cs),
            LayerBlendMode::Overlay if cb <= 0.5 => 2.0 * cb * cs,
            LayerBlendMode::Overlay => 1.0 - 2.0 * (1.0 - cb) * (1.0 - cs),
            LayerBlendMode::Darken => cb.min(cs),
            LayerBlendMode::Lighten => cb.max(cs),
            LayerBlendMode::Difference => (cb - cs).abs(),
            LayerBlendMode::Add => (cb + cs).min(1.0),
            LayerBlendMode::Subtract => (cb-cs).max(0.0),
            LayerBlendMode::Divide => if cs == 0.0 {1.0} else {(cb/cs).min(1.0)},
            LayerBlendMode::Exclusion => cb+cs-2.0*cb*cs,
            LayerBlendMode::HardLight => if cs<=0.5 {2.0*cb*cs} else {1.0-2.0*(1.0-cb)*(1.0-cs)},
            LayerBlendMode::SoftLight => if cs<=0.5 {cb-(1.0-2.0*cs)*cb*(1.0-cb)} else {let d=if cb<=0.25 {((16.0*cb-12.0)*cb+4.0)*cb} else {cb.sqrt()}; cb+(2.0*cs-1.0)*(d-cb)},
            LayerBlendMode::Burn => if cb==1.0 {1.0} else if cs==0.0 {0.0} else {1.0-((1.0-cb)/cs).min(1.0)},
            LayerBlendMode::Dodge => if cb==0.0 {0.0} else if cs==1.0 {1.0} else {(cb/(1.0-cs)).min(1.0)},
            LayerBlendMode::LinearBurn => (cb+cs-1.0).max(0.0),
            LayerBlendMode::LinearLight => (cb+2.0*cs-1.0).clamp(0.0,1.0),
            LayerBlendMode::PinLight => if cs<0.5 {cb.min(2.0*cs)} else {cb.max(2.0*cs-1.0)},
            LayerBlendMode::HardMix => if cb+cs<1.0 {0.0} else {1.0},
        };
        let value = ((1.0 - a_s) * ab * cb + (1.0 - ab) * a_s * cs
            + ab * a_s * blend) / alpha;
        result[channel] = (value * 255.0).round_ties_even().clamp(0.0, 255.0) as u8;
    }
    result[3] = (alpha * 255.0).round_ties_even().clamp(0.0, 255.0) as u8;
    Rgba(result)
}

pub(crate) fn composite_rgba(
    canvas_size: (u32, u32),
    layers: &[RasterLayer<'_>],
) -> Result<RgbaImage, String> {
    // A single integer-positioned layer over transparency needs no per-pixel
    // interpolation or general-purpose blending.
    if let [layer] = layers {
        let (width, height) = canvas_size;
        let (dx, dy) = layer.offset;
        let limit = 8_388_608.0_f32;
        if width > 0 && height > 0
            && width as f32 <= limit && height as f32 <= limit
            && u64::from(width) * u64::from(height) <= MAX_EXPORT_PIXELS
            && dx.is_finite() && dy.is_finite() && layer.opacity.is_finite()
            && dx.fract() == 0.0 && dy.fract() == 0.0
            && dx.abs() <= limit && dy.abs() <= limit
        {
            let count = u64::from(width) * u64::from(height) * 4;
            let mut bytes = Vec::new();
            bytes.try_reserve_exact(count as usize)
                .map_err(|_| "Memoria insufficiente per preparare l’immagine esportata.".to_owned())?;
            bytes.resize(count as usize, 0);
            let mut output = RgbaImage::from_raw(width, height, bytes)
                .ok_or_else(|| "Impossibile creare l’immagine esportata.".to_owned())?;
            if !layer.visible || layer.opacity <= 0.0 { return Ok(output); }
            let (dx, dy) = (dx as i64, dy as i64);
            let x0 = dx.clamp(0, i64::from(width));
            let y0 = dy.clamp(0, i64::from(height));
            let x1 = dx.saturating_add(i64::from(layer.pixels.width())).clamp(0, i64::from(width));
            let y1 = dy.saturating_add(i64::from(layer.pixels.height())).clamp(0, i64::from(height));
            let opacity = layer.opacity.clamp(0.0, 1.0);
            for y in y0..y1 {
                for x in x0..x1 {
                    let mut pixel = *layer.pixels.get_pixel((x - dx) as u32, (y - dy) as u32);
                    pixel[3] = (f32::from(pixel[3]) * opacity).round() as u8;
                    if pixel[3] != 0 {
                        *output.get_pixel_mut(x as u32, y as u32) = pixel;
                    }
                }
            }
            return Ok(output);
        }
    }
    composite_rgba_with_modes(canvas_size, layers, &[])
}

pub(crate) fn composite_rgba_with_modes(
    canvas_size: (u32, u32),
    layers: &[RasterLayer<'_>],
    modes: &[LayerBlendMode],
) -> Result<RgbaImage, String> {
    let options = modes.iter().map(|&mode| LayerComposition { mode, clipped: false, ..Default::default() }).collect::<Vec<_>>();
    composite_rgba_with_options(canvas_size, layers, &options)
}

pub(crate) fn composite_rgba_with_options(
    canvas_size: (u32, u32),
    layers: &[RasterLayer<'_>],
    options: &[LayerComposition],
) -> Result<RgbaImage, String> {
    let workers = if u64::from(canvas_size.0) * u64::from(canvas_size.1) >= 262_144 {
        std::thread::available_parallelism().map_or(1, |n| n.get()).min(8)
    } else { 1 };
    composite_rgba_with_workers(canvas_size, layers, options, workers)
}

pub(crate) fn composite_rgba_with_workers(
    canvas_size: (u32, u32),
    layers: &[RasterLayer<'_>],
    options: &[LayerComposition],
    workers: usize,
) -> Result<RgbaImage, String> {
    composite_rgba_with_workers_cancellable(canvas_size, layers, options, workers, None)
}

pub(crate) fn composite_rgba_cancellable(
    canvas_size: (u32, u32),
    layers: &[RasterLayer<'_>],
    options: &[LayerComposition],
    cancel: Option<&std::sync::atomic::AtomicBool>,
) -> Result<RgbaImage, String> {
    let workers = if u64::from(canvas_size.0) * u64::from(canvas_size.1) >= 262_144 {
        std::thread::available_parallelism().map_or(1, |n| n.get()).min(8)
    } else { 1 };
    composite_rgba_with_workers_cancellable(canvas_size, layers, options, workers, cancel)
}

fn composite_rgba_with_workers_cancellable(
    canvas_size: (u32, u32),
    layers: &[RasterLayer<'_>],
    options: &[LayerComposition],
    workers: usize,
    cancel: Option<&std::sync::atomic::AtomicBool>,
) -> Result<RgbaImage, String> {
    let cancelled = || cancel.is_some_and(|flag| flag.load(std::sync::atomic::Ordering::Relaxed));
    if cancelled() { return Err("Composizione annullata.".to_owned()); }
    let (width, height) = canvas_size;
    if width == 0 || height == 0 {
        return Err("Le dimensioni del documento non sono valide.".to_owned());
    }
    let pixel_count = u64::from(width)
        .checked_mul(u64::from(height))
        .filter(|count| *count <= MAX_EXPORT_PIXELS)
        .ok_or_else(|| "Il documento supera il limite sicuro di esportazione.".to_owned())?;
    let byte_count = usize::try_from(pixel_count.saturating_mul(4))
        .map_err(|_| "La memoria necessaria per l’esportazione è eccessiva.".to_owned())?;
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(byte_count)
        .map_err(|_| "Memoria insufficiente per preparare l’immagine esportata.".to_owned())?;
    bytes.resize(byte_count, 0);
    let mut output = RgbaImage::from_raw(width, height, bytes)
        .ok_or_else(|| "Impossibile creare l’immagine esportata.".to_owned())?;

    for layer in layers {
        if !layer.offset.0.is_finite() || !layer.offset.1.is_finite() {
            return Err("La posizione di un livello non è valida.".to_owned());
        }
        if !layer.opacity.is_finite() {
            return Err("L’opacità di un livello non è valida.".to_owned());
        }
    }

    let mut clip_base = if layers.iter().enumerate().any(|(index, layer)|
        layer.visible && layer.opacity > 0.0 && options.get(index).is_some_and(|option| option.clipped)) {
        let mut mask = Vec::new();
        mask.try_reserve_exact(pixel_count as usize)
            .map_err(|_| "Memoria insufficiente per il ritaglio dei livelli.".to_owned())?;
        mask.resize(pixel_count as usize, 0_u8);
        Some(mask)
    } else { None };
    // Each output row and its clipping mask are independent. Splitting them
    // keeps layer order and the exact per-pixel blend arithmetic unchanged.
    let render_rows = |first_y: usize, bytes: &mut [u8], mut mask: Option<&mut [u8]>| {
        let stride = width as usize * 4;
        let last_y = first_y + bytes.len() / stride;
        let mut has_clip_base = false;
        for (index, layer) in layers.iter().enumerate() {
            if cancelled() { return; }
            let option = options.get(index).copied().unwrap_or_default();
            if !option.clipped {
                has_clip_base = layer.visible && layer.opacity > 0.0;
                if has_clip_base {
                    if let Some(mask) = mask.as_deref_mut() { mask.fill(0); }
                }
            }
            if !layer.visible || layer.opacity <= 0.0 || (option.clipped && !has_clip_base) { continue; }
            let x0 = (layer.offset.0.floor() as i64).saturating_sub(1).clamp(0, i64::from(width)) as u32;
            let y0 = (layer.offset.1.floor() as i64).saturating_sub(1).clamp(0, i64::from(height)) as usize;
            let x1 = ((layer.offset.0 + layer.pixels.width() as f32).ceil() as i64).saturating_add(1)
                .clamp(0, i64::from(width)) as u32;
            let y1 = ((layer.offset.1 + layer.pixels.height() as f32).ceil() as i64).saturating_add(1)
                .clamp(0, i64::from(height)) as usize;
            for y in y0.max(first_y)..y1.min(last_y) {
                if cancelled() { return; }
                for x in x0..x1 {
                    let mut above = sample_bilinear(layer, x as f32 - layer.offset.0, y as f32 - layer.offset.1);
                    let mask_index = (y - first_y) * width as usize + x as usize;
                    if let Some(mask) = mask.as_deref_mut() {
                        if option.clipped {
                            above[3] = ((u16::from(above[3]) * u16::from(mask[mask_index]) + 127) / 255) as u8;
                        } else {
                            mask[mask_index] = above[3];
                        }
                    }
                    if above[3] == 0 { continue; }
                    let pixel = &mut bytes[mask_index * 4..mask_index * 4 + 4];
                    let below = Rgba([pixel[0], pixel[1], pixel[2], pixel[3]]);
                    pixel.copy_from_slice(&option.blend(below, above).0);
                }
            }
        }
    };
    let workers = workers.max(1).min(height as usize);
    if workers == 1 {
        render_rows(0, output.as_mut(), clip_base.as_deref_mut());
    } else {
        let rows_per_worker = (height as usize).div_ceil(workers);
        let stride = width as usize * 4;
        std::thread::scope(|scope| {
            let mut remaining_pixels = output.as_mut();
            let mut remaining_mask = clip_base.as_deref_mut();
            let mut first_y = 0;
            while first_y < height as usize {
                let rows = rows_per_worker.min(height as usize - first_y);
                let (pixels, rest) = remaining_pixels.split_at_mut(rows * stride);
                remaining_pixels = rest;
                let mask = remaining_mask.take().map(|remaining| {
                    let (part, rest) = remaining.split_at_mut(rows * width as usize);
                    remaining_mask = Some(rest);
                    part
                });
                let start = first_y;
                scope.spawn(move || render_rows(start, pixels, mask));
                first_y += rows;
            }
        });
    }
    if cancelled() { return Err("Composizione annullata.".to_owned()); }
    Ok(output)
}

fn sample_bilinear(layer: &RasterLayer<'_>, x: f32, y: f32) -> Rgba<u8> {
    if x.fract() == 0.0 && y.fract() == 0.0 {
        if x < 0.0 || y < 0.0 || x >= layer.pixels.width() as f32 || y >= layer.pixels.height() as f32 {
            return Rgba([0, 0, 0, 0]);
        }
        let mut pixel = *layer.pixels.get_pixel(x as u32, y as u32);
        pixel[3] = (f32::from(pixel[3]) * layer.opacity.clamp(0.0, 1.0)).round() as u8;
        return pixel;
    }
    let x0 = x.floor() as i64;
    let y0 = y.floor() as i64;
    let fraction_x = x - x.floor();
    let fraction_y = y - y.floor();
    let mut alpha = 0.0_f32;
    let mut premultiplied = [0.0_f32; 3];

    for (sample_x, weight_x) in [(x0, 1.0 - fraction_x), (x0 + 1, fraction_x)] {
        for (sample_y, weight_y) in [(y0, 1.0 - fraction_y), (y0 + 1, fraction_y)] {
            if sample_x < 0
                || sample_y < 0
                || sample_x >= i64::from(layer.pixels.width())
                || sample_y >= i64::from(layer.pixels.height())
            {
                continue;
            }
            let weight = weight_x * weight_y;
            let pixel = layer.pixels.get_pixel(sample_x as u32, sample_y as u32);
            let sample_alpha = f32::from(pixel.0[3]) / 255.0;
            alpha += sample_alpha * weight;
            for channel in 0..3 {
                premultiplied[channel] += f32::from(pixel.0[channel]) * sample_alpha * weight;
            }
        }
    }

    let source_alpha = alpha;
    alpha *= layer.opacity.clamp(0.0, 1.0);
    if source_alpha <= f32::EPSILON || alpha <= f32::EPSILON {
        return Rgba([0, 0, 0, 0]);
    }
    Rgba([
        (premultiplied[0] / source_alpha).round().clamp(0.0, 255.0) as u8,
        (premultiplied[1] / source_alpha).round().clamp(0.0, 255.0) as u8,
        (premultiplied[2] / source_alpha).round().clamp(0.0, 255.0) as u8,
        (alpha * 255.0).round().clamp(0.0, 255.0) as u8,
    ])
}

pub(crate) fn format_from_path(path: &Path) -> Result<ImageFormat, String> {
    match path
        .extension()
        .and_then(|extension| extension.to_str())
        .map(str::to_ascii_lowercase)
        .as_deref()
    {
        Some("png") => Ok(ImageFormat::Png),
        Some("jpg" | "jpeg") => Ok(ImageFormat::Jpeg),
        Some("bmp") => Ok(ImageFormat::Bmp),
        Some("gif") => Ok(ImageFormat::Gif),
        Some("webp") => Ok(ImageFormat::WebP),
        Some("tif" | "tiff") => Ok(ImageFormat::Tiff),
        Some("tga") => Ok(ImageFormat::Tga),
        _ => Err("Scegli un formato supportato: PNG, JPEG, BMP, GIF, WebP, TIFF o TGA.".to_owned()),
    }
}

pub(crate) fn apply_filter_extension(path: &Path, filter_index: u32) -> std::path::PathBuf {
    let mut path = path.to_path_buf();
    let formats: &[&str] = match filter_index {
        1 => &["png"], 2 => &["jpg", "jpeg"], 3 => &["bmp"], 4 => &["webp"],
        5 => &["pdf"], 6 => &["tiff", "tif"], 7 => &["tga"], 8 => &["gif"],
        _ => &[],
    };
    let current = path.extension().and_then(|ext| ext.to_str()).unwrap_or("");
    if let Some(extension) = formats.first() {
        if !formats.iter().any(|format| current.eq_ignore_ascii_case(format)) {
            path.set_extension(extension);
        }
    } else if current.is_empty() {
        path.set_extension("png");
    }
    path
}

pub(crate) fn save_raster(path: &Path, pixels: &RgbaImage) -> Result<(), String> {
    let format = format_from_path(path)?;
    let result = if format == ImageFormat::Jpeg {
        let rgb = flatten_white(pixels);
        DynamicImage::ImageRgb8(rgb).save_with_format(path, format)
    } else {
        DynamicImage::ImageRgba8(pixels.clone()).save_with_format(path, format)
    };
    result.map_err(|error| format!("Esportazione non riuscita: {error}"))
}

pub(crate) fn save_image(path: &Path, pixels: &RgbaImage) -> Result<(), String> {
    let is_pdf = path
        .extension()
        .and_then(|extension| extension.to_str())
        .is_some_and(|extension| extension.eq_ignore_ascii_case("pdf"));
    if is_pdf {
        save_pdf(path, pixels)
    } else {
        save_raster(path, pixels)
    }
}

fn flatten_white(pixels: &RgbaImage) -> RgbImage {
    RgbImage::from_fn(pixels.width(), pixels.height(), |x, y| {
        let pixel = pixels.get_pixel(x, y);
        let alpha = f32::from(pixel.0[3]) / 255.0;
        image::Rgb(std::array::from_fn(|channel| {
            (f32::from(pixel.0[channel]) * alpha + 255.0 * (1.0 - alpha))
                .round()
                .clamp(0.0, 255.0) as u8
        }))
    })
}

fn save_pdf(path: &Path, pixels: &RgbaImage) -> Result<(), String> {
    let (width, height) = pixels.dimensions();
    let _pixel_count = u64::from(width)
        .checked_mul(u64::from(height))
        .filter(|count| width > 0 && height > 0 && *count <= MAX_EXPORT_PIXELS)
        .ok_or_else(|| {
            "Le dimensioni superano il limite sicuro per l’esportazione PDF.".to_owned()
        })?;

    let rgb = flatten_white(pixels);
    let mut jpeg = std::io::Cursor::new(Vec::new());
    image::codecs::jpeg::JpegEncoder::new_with_quality(&mut jpeg, 92)
        .encode_image(&rgb)
        .map_err(|error| format!("Preparazione dell’immagine PDF non riuscita: {error}"))?;
    let jpeg = jpeg.into_inner();
    let page_contents = format!("q\n{width} 0 0 {height} 0 0 cm\n/Im0 Do\nQ\n");

    let mut pdf = Vec::with_capacity(jpeg.len().saturating_add(1024));
    pdf.extend_from_slice(b"%PDF-1.4\n%\xE2\xE3\xCF\xD3\n");
    let mut offsets = vec![0usize; 6];
    append_pdf_object(
        &mut pdf,
        &mut offsets,
        1,
        b"<< /Type /Catalog /Pages 2 0 R >>",
    );
    append_pdf_object(
        &mut pdf,
        &mut offsets,
        2,
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    );
    append_pdf_object(
        &mut pdf,
        &mut offsets,
        3,
        format!(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>"
        )
        .as_bytes(),
    );

    offsets[4] = pdf.len();
    pdf.extend_from_slice(
        format!(
            "4 0 obj\n<< /Type /XObject /Subtype /Image /Width {width} /Height {height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {} >>\nstream\n",
            jpeg.len()
        )
        .as_bytes(),
    );
    pdf.extend_from_slice(&jpeg);
    pdf.extend_from_slice(b"\nendstream\nendobj\n");

    append_pdf_object(
        &mut pdf,
        &mut offsets,
        5,
        format!(
            "<< /Length {} >>\nstream\n{}endstream",
            page_contents.len(),
            page_contents
        )
        .as_bytes(),
    );

    let xref_offset = pdf.len();
    pdf.extend_from_slice(format!("xref\n0 {}\n", offsets.len()).as_bytes());
    pdf.extend_from_slice(b"0000000000 65535 f \n");
    for offset in offsets.iter().skip(1) {
        pdf.extend_from_slice(format!("{offset:010} 00000 n \n").as_bytes());
    }
    pdf.extend_from_slice(
        format!(
            "trailer\n<< /Size {} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n",
            offsets.len()
        )
        .as_bytes(),
    );
    std::fs::write(path, pdf).map_err(|error| format!("Esportazione PDF non riuscita: {error}"))
}

fn append_pdf_object(output: &mut Vec<u8>, offsets: &mut [usize], object_id: usize, body: &[u8]) {
    offsets[object_id] = output.len();
    output.extend_from_slice(format!("{object_id} 0 obj\n").as_bytes());
    output.extend_from_slice(body);
    output.extend_from_slice(b"\nendobj\n");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cancellable_composition_matches_normal_output_and_rejects_cancelled_work() {
        use std::sync::atomic::{AtomicBool, Ordering};
        let pixels = RgbaImage::from_fn(64, 48, |x, y| {
            Rgba([(x * 3) as u8, (y * 5) as u8, 120, 180])
        });
        let layers = [RasterLayer { pixels: &pixels, offset: (1.5, 2.0), visible: true, opacity: 0.8 }];
        let cancel = AtomicBool::new(false);
        let expected = composite_rgba_with_workers((70, 55), &layers, &[], 1).unwrap();
        let actual = composite_rgba_with_workers_cancellable((70, 55), &layers, &[], 4, Some(&cancel)).unwrap();
        assert_eq!(actual, expected);
        cancel.store(true, Ordering::Relaxed);
        assert!(composite_rgba_with_workers_cancellable((70, 55), &layers, &[], 4, Some(&cancel)).is_err());
    }

    #[test]
    fn single_integer_layer_matches_general_compositor() {
        let pixels = RgbaImage::from_fn(256, 256, |x, y| {
            Rgba([x as u8, y as u8, (x ^ y) as u8, y as u8])
        });
        for offset in [(0.0, 0.0), (-17.0, 9.0), (15.0, -21.0), (300.0, 300.0)] {
            for opacity in [0.0, 0.01, 0.1, 0.5, 0.7, 1.0, 1.5] {
                for visible in [false, true] {
                    let layer = RasterLayer { pixels: &pixels, offset, visible, opacity };
                    let fast = composite_rgba((240, 250), std::slice::from_ref(&layer)).unwrap();
                    let reference = composite_rgba_with_workers((240, 250), &[layer], &[], 1).unwrap();
                    assert_eq!(fast, reference, "offset {offset:?}, opacity {opacity}, visible {visible}");
                }
            }
        }
        let layer = RasterLayer { pixels: &pixels, offset: (0.25, -0.5), visible: true, opacity: 0.7 };
        let fallback = composite_rgba((240, 250), std::slice::from_ref(&layer)).unwrap();
        let reference = composite_rgba_with_workers((240, 250), &[layer], &[], 1).unwrap();
        assert_eq!(fallback, reference);
    }

    #[test]
    #[ignore = "opt-in single layer compositor benchmark"]
    fn benchmark_single_integer_layer_compositor() {
        use std::{hint::black_box, time::Instant};
        let pixels = RgbaImage::from_fn(1920, 1080, |x, y|
            Rgba([x as u8, y as u8, (x ^ y) as u8, (x + y) as u8]));
        let make_layer = || RasterLayer { pixels: &pixels, offset: (0.0, 0.0), visible: true, opacity: 0.8 };
        let expected = composite_rgba_with_workers((1920, 1080), &[make_layer()], &[], 1).unwrap();
        assert_eq!(composite_rgba((1920, 1080), &[make_layer()]).unwrap(), expected);
        for fast in [false, true] {
            let mut times = Vec::new();
            for _ in 0..5 {
                let start = Instant::now();
                let result = if fast {
                    composite_rgba((1920, 1080), &[make_layer()])
                } else {
                    composite_rgba_with_workers((1920, 1080), &[make_layer()], &[], 1)
                }.unwrap();
                black_box(result);
                times.push(start.elapsed());
            }
            times.sort_unstable();
            println!("single layer fast={fast}: {:.3} ms", times[2].as_secs_f64() * 1000.0);
        }
    }


    #[test]
    fn parallel_composite_preserves_fractional_offsets_clipping_and_blends() {
        let base = RgbaImage::from_fn(29, 21, |x, y|
            Rgba([(x * 7) as u8, (y * 11) as u8, 120, ((x + y) * 5) as u8]));
        let top = RgbaImage::from_fn(17, 15, |x, y|
            Rgba([200, (x * 9) as u8, (y * 13) as u8, ((x * 3 + y * 7) % 256) as u8]));
        let layers = [
            RasterLayer { pixels: &base, offset: (-2.0, 1.0), visible: true, opacity: 0.9 },
            RasterLayer { pixels: &top, offset: (3.5, -1.25), visible: true, opacity: 0.7 },
            RasterLayer { pixels: &top, offset: (7.0, 4.0), visible: false, opacity: 1.0 },
            RasterLayer { pixels: &top, offset: (4.25, 2.5), visible: true, opacity: 0.6 },
        ];
        for mode in LayerBlendMode::ALL {
            let options = [
                LayerComposition::default(),
                LayerComposition { mode, clipped: true, ..Default::default() },
                LayerComposition::default(),
                LayerComposition { mode, clipped: true, ..Default::default() },
            ];
            let sequential = composite_rgba_with_workers((31, 24), &layers, &options, 1).unwrap();
            for workers in [2, 3, 8] {
                assert_eq!(sequential, composite_rgba_with_workers((31, 24), &layers, &options, workers).unwrap(),
                    "mode {mode:?}, workers {workers}");
            }
        }
    }

    #[test]
    #[ignore = "opt-in compositor benchmark"]
    fn benchmark_parallel_composite() {
        use std::{hint::black_box, time::Instant};
        let size = (1920, 1080);
        let base = RgbaImage::from_pixel(size.0, size.1, Rgba([80, 140, 210, 255]));
        let top = RgbaImage::from_pixel(size.0, size.1, Rgba([210, 80, 35, 180]));
        let layers = [
            RasterLayer { pixels: &base, offset: (0.0, 0.0), visible: true, opacity: 1.0 },
            RasterLayer { pixels: &top, offset: (12.0, 6.0), visible: true, opacity: 0.8 },
        ];
        let options = [LayerComposition::default(), LayerComposition { mode: LayerBlendMode::Multiply, clipped: false, ..Default::default() }];
        assert_eq!(composite_rgba_with_workers(size, &layers, &options, 1).unwrap(),
            composite_rgba_with_workers(size, &layers, &options, 8).unwrap());
        let mut serial = Vec::new();
        let mut parallel = Vec::new();
        for i in 0..5 {
            for workers in if i % 2 == 0 { [1, 8] } else { [8, 1] } {
                let t = Instant::now();
                black_box(composite_rgba_with_workers(size, &layers, &options, workers).unwrap());
                if workers == 1 { serial.push(t.elapsed()); } else { parallel.push(t.elapsed()); }
            }
        }
        serial.sort_unstable(); parallel.sort_unstable();
        println!("compositor 1920x1080 multiply: serial {:.3} ms, 8 workers {:.3} ms, exact pixels",
            serial[2].as_secs_f64()*1000.0, parallel[2].as_secs_f64()*1000.0);
    }

    #[test]
    fn blend_modes_match_stable_python_reference() {
        // Values from editor._composite_blend for opaque and translucent inputs.
        let expected = [
            ([200, 80, 30, 255], [163, 98, 76, 188]),
            ([31, 50, 27, 255], [112, 89, 75, 188]),
            ([209, 190, 233, 255], [166, 132, 137, 188]),
            ([63, 125, 211, 255], [122, 112, 131, 188]),
            ([40, 80, 30, 255], [115, 98, 76, 188]),
            ([200, 160, 230, 255], [163, 123, 136, 188]),
            ([160, 80, 200, 255], [151, 98, 127, 188]),
            ([240, 240, 255, 255], [175, 147, 144, 188]),
        ];
        for (mode, (opaque, translucent)) in LayerBlendMode::ALL.into_iter().zip(expected) {
            assert_eq!(composite_blend(Rgba([40, 160, 230, 255]), Rgba([200, 80, 30, 255]), mode), Rgba(opaque), "{mode:?}");
            assert_eq!(composite_blend(Rgba([40, 160, 230, 100]), Rgba([200, 80, 30, 145]), mode), Rgba(translucent), "{mode:?}");
            assert_eq!(composite_blend(Rgba([0, 0, 0, 0]), Rgba([200, 80, 30, 145]), mode), Rgba([200, 80, 30, 145]), "{mode:?}");
            assert_eq!(LayerBlendMode::from_name(mode.name()), mode);
        }
    }

    #[test]
    fn blend_modes_follow_layer_order_and_visibility() {
        let base = RgbaImage::from_pixel(1, 1, Rgba([40, 160, 230, 255]));
        let top = RgbaImage::from_pixel(1, 1, Rgba([200, 80, 30, 255]));
        let layers = [
            RasterLayer { pixels: &base, offset: (0.0, 0.0), visible: true, opacity: 1.0 },
            RasterLayer { pixels: &top, offset: (0.0, 0.0), visible: true, opacity: 1.0 },
        ];
        let result = composite_rgba_with_modes((1, 1), &layers, &[LayerBlendMode::Normal, LayerBlendMode::Multiply]).unwrap();
        assert_eq!(*result.get_pixel(0, 0), Rgba([31, 50, 27, 255]));
    }

    #[test]
    fn clipping_uses_the_last_unclipped_layer_alpha() {
        let base = RgbaImage::from_fn(3, 1, |x, _| Rgba([0, 0, 255, [0, 128, 255][x as usize]]));
        let top = RgbaImage::from_pixel(3, 1, Rgba([255, 0, 0, 255]));
        let layers = [
            RasterLayer { pixels: &base, offset: (0.0, 0.0), visible: true, opacity: 1.0 },
            RasterLayer { pixels: &top, offset: (0.0, 0.0), visible: true, opacity: 1.0 },
        ];
        let clipped = LayerComposition { clipped: true, ..Default::default() };
        let result = composite_rgba_with_options((3, 1), &layers, &[Default::default(), clipped]).unwrap();
        assert_eq!(*result.get_pixel(0, 0), Rgba([0, 0, 0, 0]));
        assert_eq!(*result.get_pixel(1, 0), Rgba([170, 0, 85, 192]));
        assert_eq!(*result.get_pixel(2, 0), Rgba([255, 0, 0, 255]));
        let hidden = [
            RasterLayer { pixels: &base, offset: (0.0, 0.0), visible: true, opacity: 1.0 },
            RasterLayer { pixels: &base, offset: (0.0, 0.0), visible: false, opacity: 1.0 },
            RasterLayer { pixels: &top, offset: (0.0, 0.0), visible: true, opacity: 1.0 },
        ];
        let result = composite_rgba_with_options((3, 1), &hidden, &[Default::default(), Default::default(), clipped]).unwrap();
        assert_eq!(*result.get_pixel(0, 0), Rgba([0, 0, 0, 0]));
        assert_eq!(*result.get_pixel(1, 0), Rgba([0, 0, 255, 128]));
        assert_eq!(*result.get_pixel(2, 0), Rgba([0, 0, 255, 255]), "a hidden unclipped layer resets the clipping base");
    }

    #[test]
    fn hidden_video_layers_do_not_leak_or_reset_visible_clipping_masks() {
        let blue = RgbaImage::from_pixel(3, 1, Rgba([0, 0, 255, 255]));
        let red = RgbaImage::from_pixel(3, 1, Rgba([255, 0, 0, 255]));
        let base = RgbaImage::from_pixel(1, 1, Rgba([30, 30, 30, 255]));
        let green = RgbaImage::from_pixel(3, 1, Rgba([0, 255, 0, 255]));
        let layers = [
            RasterLayer { pixels: &blue, offset: (0.0, 0.0), visible: true, opacity: 1.0 },
            RasterLayer { pixels: &red, offset: (0.0, 0.0), visible: false, opacity: 1.0 },
            RasterLayer { pixels: &red, offset: (0.0, 0.0), visible: true, opacity: 1.0 },
            RasterLayer { pixels: &base, offset: (1.0, 0.0), visible: true, opacity: 1.0 },
            RasterLayer { pixels: &green, offset: (0.0, 0.0), visible: true, opacity: 1.0 },
        ];
        let clipped = LayerComposition { clipped: true, ..Default::default() };
        let result = composite_rgba_with_options((3, 1), &layers,
            &[Default::default(), Default::default(), clipped, Default::default(), clipped]).unwrap();
        assert_eq!(*result.get_pixel(0, 0), Rgba([0, 0, 255, 255]));
        assert_eq!(*result.get_pixel(1, 0), Rgba([0, 255, 0, 255]));
        assert_eq!(*result.get_pixel(2, 0), Rgba([0, 0, 255, 255]));
    }

    fn temporary_path(extension: &str) -> std::path::PathBuf {
        static NEXT_ID: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(1);
        std::env::temp_dir().join(format!(
            "automazionehc-export-{}-{}.{}",
            std::process::id(),
            NEXT_ID.fetch_add(1, std::sync::atomic::Ordering::Relaxed),
            extension
        ))
    }

    #[test]
    fn composite_honors_visibility_opacity_offsets_and_source_over_alpha() {
        let base = RgbaImage::from_pixel(2, 1, Rgba([255, 0, 0, 255]));
        let overlay = RgbaImage::from_pixel(1, 1, Rgba([0, 0, 255, 255]));
        let hidden = RgbaImage::from_pixel(2, 1, Rgba([0, 255, 0, 255]));
        let result = composite_rgba(
            (2, 1),
            &[
                RasterLayer {
                    pixels: &base,
                    offset: (0.0, 0.0),
                    visible: true,
                    opacity: 1.0,
                },
                RasterLayer {
                    pixels: &overlay,
                    offset: (1.0, 0.0),
                    visible: true,
                    opacity: 0.5,
                },
                RasterLayer {
                    pixels: &hidden,
                    offset: (0.0, 0.0),
                    visible: false,
                    opacity: 1.0,
                },
            ],
        )
        .unwrap();

        assert_eq!(*result.get_pixel(0, 0), Rgba([255, 0, 0, 255]));
        assert_eq!(*result.get_pixel(1, 0), Rgba([127, 0, 128, 255]));
    }

    #[test]
    fn composite_uses_subpixel_offsets_without_changing_canvas_size() {
        let layer = RgbaImage::from_pixel(1, 1, Rgba([20, 200, 80, 255]));
        let result = composite_rgba(
            (2, 1),
            &[RasterLayer {
                pixels: &layer,
                offset: (0.5, 0.0),
                visible: true,
                opacity: 1.0,
            }],
        )
        .unwrap();

        assert_eq!(*result.get_pixel(0, 0), Rgba([20, 200, 80, 128]));
        assert_eq!(*result.get_pixel(1, 0), Rgba([20, 200, 80, 128]));
    }

    #[test]
    fn png_export_preserves_transparency_and_pixel_values() {
        let path = temporary_path("png");
        let original = RgbaImage::from_pixel(2, 1, Rgba([10, 30, 200, 90]));
        save_raster(&path, &original).unwrap();
        let reopened = image::open(&path).unwrap().to_rgba8();
        std::fs::remove_file(path).unwrap();
        assert_eq!(reopened, original);
    }

    #[test]
    fn bmp_and_webp_exports_roundtrip_rgba_pixels() {
        let original = RgbaImage::from_pixel(2, 1, Rgba([40, 100, 220, 127]));
        for extension in ["bmp", "webp"] {
            let path = temporary_path(extension);
            save_raster(&path, &original).unwrap();
            let reopened = image::open(&path).unwrap().to_rgba8();
            std::fs::remove_file(path).unwrap();
            assert_eq!(
                reopened, original,
                "{extension} should preserve RGBA pixels"
            );
        }
    }

    #[test]
    fn gif_export_preserves_binary_transparency_and_color() {
        let path = temporary_path("gif");
        let original = RgbaImage::from_raw(2, 1, vec![255, 0, 0, 255, 0, 0, 255, 0]).unwrap();
        save_raster(&path, &original).unwrap();
        let reopened = image::open(&path).unwrap().to_rgba8();
        std::fs::remove_file(path).unwrap();

        assert_eq!(reopened.dimensions(), (2, 1));
        assert_eq!(*reopened.get_pixel(0, 0), Rgba([255, 0, 0, 255]));
        assert_eq!(reopened.get_pixel(1, 0).0[3], 0);
    }

    #[test]
    fn tiff_export_roundtrips_rgba_pixels() {
        let path = temporary_path("tiff");
        let original = RgbaImage::from_pixel(2, 1, Rgba([40, 100, 220, 127]));
        save_raster(&path, &original).unwrap();
        let reopened = image::open(&path).unwrap().to_rgba8();
        std::fs::remove_file(path).unwrap();
        assert_eq!(reopened, original);
    }

    #[test]
    fn tga_export_roundtrips_rgba_pixels() {
        let path = temporary_path("tga");
        let original = RgbaImage::from_pixel(2, 1, Rgba([40, 100, 220, 127]));
        save_raster(&path, &original).unwrap();
        let reopened = image::open(&path).unwrap().to_rgba8();
        std::fs::remove_file(path).unwrap();
        assert_eq!(reopened, original);
    }

    #[test]
    fn jpeg_export_flattens_transparency_over_white() {
        let path = temporary_path("jpg");
        let original = RgbaImage::from_pixel(1, 1, Rgba([0, 0, 0, 0]));
        save_raster(&path, &original).unwrap();
        let reopened = image::open(&path).unwrap().to_rgb8();
        std::fs::remove_file(path).unwrap();
        assert_eq!(*reopened.get_pixel(0, 0), image::Rgb([255, 255, 255]));
    }

    #[test]
    fn export_format_is_selected_from_the_extension() {
        assert_eq!(
            format_from_path(Path::new("image.PNG")).unwrap(),
            ImageFormat::Png
        );
        assert_eq!(
            format_from_path(Path::new("image.jpeg")).unwrap(),
            ImageFormat::Jpeg
        );
        assert_eq!(
            format_from_path(Path::new("image.bmp")).unwrap(),
            ImageFormat::Bmp
        );
        assert_eq!(
            format_from_path(Path::new("image.gif")).unwrap(),
            ImageFormat::Gif
        );
        assert_eq!(
            format_from_path(Path::new("image.webp")).unwrap(),
            ImageFormat::WebP
        );
        assert_eq!(
            format_from_path(Path::new("image.tif")).unwrap(),
            ImageFormat::Tiff
        );
        assert_eq!(
            format_from_path(Path::new("image.tga")).unwrap(),
            ImageFormat::Tga
        );
        assert!(format_from_path(Path::new("image.psd")).is_err());
    }

    #[test]
    fn selected_filter_matches_the_written_format() {
        assert_eq!(
            apply_filter_extension(Path::new("image"), 2),
            Path::new("image.jpg")
        );
        assert_eq!(
            apply_filter_extension(Path::new("image"), 4),
            Path::new("image.webp")
        );
        assert_eq!(
            apply_filter_extension(Path::new("image"), 5),
            Path::new("image.pdf")
        );
        assert_eq!(
            apply_filter_extension(Path::new("image"), 6),
            Path::new("image.tiff")
        );
        assert_eq!(
            apply_filter_extension(Path::new("image"), 7),
            Path::new("image.tga")
        );
        assert_eq!(
            apply_filter_extension(Path::new("image"), 8),
            Path::new("image.gif")
        );
        assert_eq!(
            apply_filter_extension(Path::new("image.png"), 2),
            Path::new("image.jpg")
        );
        assert_eq!(apply_filter_extension(Path::new("image.png"), 8), Path::new("image.gif"));
        assert_eq!(apply_filter_extension(Path::new("image.jpeg"), 2), Path::new("image.jpeg"));
        assert_eq!(apply_filter_extension(Path::new("image.custom"), 9), Path::new("image.custom"));
    }

    #[test]
    fn selecting_gif_from_a_png_name_writes_gif_bytes() {
        let initial = temporary_path("png");
        let path = apply_filter_extension(&initial, 8);
        let pixels = RgbaImage::from_pixel(2, 2, Rgba([30, 80, 120, 255]));
        save_image(&path, &pixels).unwrap();
        let bytes = std::fs::read(&path).unwrap();
        std::fs::remove_file(path).unwrap();
        assert!(bytes.starts_with(b"GIF87a") || bytes.starts_with(b"GIF89a"));
    }

    #[test]
    fn pdf_export_writes_a_one_page_document_with_image_dimensions() {
        let path = temporary_path("pdf");
        let pixels = RgbaImage::from_pixel(2, 1, Rgba([20, 100, 220, 127]));

        save_image(&path, &pixels).unwrap();
        let bytes = std::fs::read(&path).unwrap();
        if std::env::var_os("AAHC_KEEP_EXPORT_FIXTURES").is_some() {
            eprintln!("PDF_FIXTURE={}", path.display());
        } else {
            std::fs::remove_file(&path).unwrap();
        }

        assert!(bytes.starts_with(b"%PDF-1.4\n"));
        let text = String::from_utf8_lossy(&bytes);
        assert!(text.contains("/MediaBox [0 0 2 1]"));
        assert!(text.contains("/Count 1"));
        let startxref = text
            .split("startxref\n")
            .nth(1)
            .unwrap()
            .split_whitespace()
            .next()
            .unwrap()
            .parse::<usize>()
            .unwrap();
        assert!(bytes[startxref..].starts_with(b"xref\n"));
    }
}
