use image::{Rgba, RgbaImage, imageops};

const MAX_DISPLACEMENT_NODES: u64 = 4_200_000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LiquifyMode {
    Push,
    Reconstruct,
    Smooth,
    TwirlClockwise,
    TwirlCounterclockwise,
    Pucker,
    Bloat,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SamplingQuality {
    Preview,
    Final,
}

pub fn blend_selection(
    original: &RgbaImage,
    warped: &RgbaImage,
    selection: Option<&image::GrayImage>,
) -> Result<RgbaImage, String> {
    if original.dimensions() != warped.dimensions() {
        return Err("Il risultato Liquify deve avere le dimensioni del livello.".to_owned());
    }
    let Some(selection) = selection else {
        return Ok(warped.clone());
    };
    if selection.dimensions() != original.dimensions() {
        return Err("La selezione deve avere le stesse dimensioni del livello.".to_owned());
    }
    let mut output = RgbaImage::new(original.width(), original.height());
    for y in 0..original.height() {
        for x in 0..original.width() {
            let amount = selection.get_pixel(x, y)[0] as f32 / 255.0;
            let original = premultiplied(original.get_pixel(x, y));
            let warped = premultiplied(warped.get_pixel(x, y));
            let mut mixed = [0.0; 4];
            for channel in 0..4 {
                mixed[channel] = original[channel] + (warped[channel] - original[channel]) * amount;
            }
            output.put_pixel(x, y, unpremultiplied(mixed));
        }
    }
    Ok(output)
}

#[derive(Clone, Debug)]
struct LiquifyStroke {
    points: Vec<[f32; 2]>,
    radius: f32,
    strength: f32,
    mode: LiquifyMode,
    rate: f32,
}

/// Sparse, replayable displacement field for local image warps.
///
/// The field stores inverse-map offsets on a coarse grid. History contains only
/// stroke paths and settings, so Undo does not keep a full image/field snapshot
/// for every stroke.
pub struct LiquifyField {
    width: u32,
    height: u32,
    step: u32,
    grid_width: u32,
    grid_height: u32,
    field: Vec<[f32; 2]>,
    strokes: Vec<LiquifyStroke>,
    redo_strokes: Vec<LiquifyStroke>,
    identity: bool,
}

impl LiquifyField {
    pub fn new(width: u32, height: u32) -> Result<Self, String> {
        if width == 0 || height == 0 {
            return Err("Le dimensioni del livello devono essere positive.".to_owned());
        }
        let mut step = 2_u32;
        while grid_node_count(width, height, step) > MAX_DISPLACEMENT_NODES {
            step = step.saturating_add(1);
            if step == u32::MAX {
                return Err("La griglia Liquify supera i limiti supportati.".to_owned());
            }
        }
        let grid_width = width.saturating_sub(1).div_ceil(step).saturating_add(1);
        let grid_height = height.saturating_sub(1).div_ceil(step).saturating_add(1);
        let node_count = grid_width
            .checked_mul(grid_height)
            .ok_or_else(|| "La griglia Liquify è troppo grande.".to_owned())?
            as usize;
        Ok(Self {
            width,
            height,
            step,
            grid_width,
            grid_height,
            field: vec![[0.0, 0.0]; node_count],
            strokes: Vec::new(),
            redo_strokes: Vec::new(),
            identity: true,
        })
    }

    pub fn is_identity(&self) -> bool {
        self.identity
    }

    pub fn grid_size(&self) -> (u32, u32, u32) {
        (self.grid_width, self.grid_height, self.step)
    }

    pub fn add_stroke(
        &mut self,
        points: &[[f32; 2]],
        radius: f32,
        strength: f32,
        mode: LiquifyMode,
        rate: f32,
    ) -> Result<bool, String> {
        if !radius.is_finite() || !strength.is_finite() || !rate.is_finite() {
            return Err("I parametri Liquify devono essere numeri finiti.".to_owned());
        }
        if points.iter().flatten().any(|point| !point.is_finite()) {
            return Err("Il percorso Liquify contiene coordinate non valide.".to_owned());
        }
        let radius = radius.max(1.0);
        let strength = strength.clamp(0.0, 2.0);
        let rate = rate.clamp(1.0, 100.0);
        if points.is_empty() || (mode == LiquifyMode::Push && points.len() < 2) || strength == 0.0 {
            return Ok(false);
        }
        let stroke = LiquifyStroke {
            points: points.to_vec(),
            radius,
            strength,
            mode,
            rate,
        };
        self.strokes.push(stroke.clone());
        self.redo_strokes.clear();
        self.apply_stroke(&stroke);
        Ok(true)
    }

    pub fn undo(&mut self) -> bool {
        let Some(stroke) = self.strokes.pop() else {
            return false;
        };
        self.redo_strokes.push(stroke);
        self.rebuild();
        true
    }

    pub fn redo(&mut self) -> bool {
        let Some(stroke) = self.redo_strokes.pop() else {
            return false;
        };
        self.strokes.push(stroke.clone());
        self.apply_stroke(&stroke);
        true
    }

    pub fn reset(&mut self) {
        self.strokes.clear();
        self.redo_strokes.clear();
        self.field.fill([0.0, 0.0]);
        self.identity = true;
    }

    pub fn render(&self, image: &RgbaImage, quality: SamplingQuality) -> Result<RgbaImage, String> {
        if image.width() == 0 || image.height() == 0 {
            return Err("L’immagine Liquify non contiene pixel.".to_owned());
        }
        if self.identity {
            return Ok(image.clone());
        }
        let scale_x = image.width() as f32 / self.width as f32;
        let scale_y = image.height() as f32 / self.height as f32;
        let mut output = RgbaImage::new(image.width(), image.height());
        for y in 0..image.height() {
            let document_y = y as f32 / scale_y;
            for x in 0..image.width() {
                let document_x = x as f32 / scale_x;
                let displacement =
                    self.sample_field(document_x / self.step as f32, document_y / self.step as f32);
                if displacement == [0.0, 0.0] {
                    output.put_pixel(x, y, *image.get_pixel(x, y));
                    continue;
                }
                let source_x = x as f32 + displacement[0] * scale_x;
                let source_y = y as f32 + displacement[1] * scale_y;
                let pixel = match quality {
                    SamplingQuality::Preview => sample_bilinear(image, source_x, source_y),
                    SamplingQuality::Final => sample_bicubic(image, source_x, source_y),
                };
                output.put_pixel(x, y, pixel);
            }
        }
        Ok(output)
    }

    pub fn render_preview(&self, image: &RgbaImage, max_side: u32) -> Result<RgbaImage, String> {
        let max_side = max_side.max(1);
        let scale = (max_side as f64 / image.width().max(image.height()).max(1) as f64).min(1.0);
        let width = ((image.width() as f64 * scale).round() as u32).max(1);
        let height = ((image.height() as f64 * scale).round() as u32).max(1);
        if (width, height) == image.dimensions() {
            return self.render(image, SamplingQuality::Preview);
        }
        let preview = imageops::resize(image, width, height, imageops::FilterType::Triangle);
        self.render(&preview, SamplingQuality::Preview)
    }

    pub fn preview_stroke(
        &mut self,
        image: &RgbaImage,
        points: &[[f32; 2]],
        radius: f32,
        strength: f32,
        mode: LiquifyMode,
        rate: f32,
        max_side: u32,
    ) -> Result<RgbaImage, String> {
        if !radius.is_finite() || !strength.is_finite() || !rate.is_finite() {
            return Err("I parametri Liquify devono essere numeri finiti.".to_owned());
        }
        if points.iter().flatten().any(|point| !point.is_finite()) {
            return Err("Il percorso Liquify contiene coordinate non valide.".to_owned());
        }
        let stroke = LiquifyStroke {
            points: points.to_vec(),
            radius: radius.max(1.0),
            strength: strength.clamp(0.0, 2.0),
            mode,
            rate: rate.clamp(1.0, 100.0),
        };
        if stroke.points.is_empty()
            || (mode == LiquifyMode::Push && stroke.points.len() < 2)
            || stroke.strength == 0.0
        {
            return self.render_preview(image, max_side);
        }
        let rect = stroke_bounds(&stroke, self.step, self.grid_width, self.grid_height);
        let snapshot = self.snapshot_rect(rect);
        let previous_identity = self.identity;
        self.apply_stroke(&stroke);
        let preview = self.render_preview(image, max_side);
        self.restore_rect(snapshot);
        self.identity = previous_identity;
        preview
    }

    fn rebuild(&mut self) {
        self.field.fill([0.0, 0.0]);
        self.identity = true;
        let strokes = self.strokes.clone();
        for stroke in &strokes {
            self.apply_stroke(stroke);
        }
    }

    fn apply_stroke(&mut self, stroke: &LiquifyStroke) {
        let spacing = (stroke.radius * 0.2).max(1.0);
        if stroke.points.len() == 1 && stroke.mode != LiquifyMode::Push {
            self.apply_dab(
                stroke.points[0],
                [0.0, 0.0],
                stroke.radius,
                stroke.strength,
                stroke.mode,
                stroke.rate,
            );
            return;
        }
        for segment in stroke.points.windows(2) {
            let start = segment[0];
            let end = segment[1];
            let dx = end[0] - start[0];
            let dy = end[1] - start[1];
            let length = dx.hypot(dy);
            if length < 1.0e-6 {
                if stroke.mode != LiquifyMode::Push {
                    self.apply_dab(
                        end,
                        [0.0, 0.0],
                        stroke.radius,
                        stroke.strength,
                        stroke.mode,
                        stroke.rate,
                    );
                }
                continue;
            }
            let steps = (length / spacing).ceil().max(1.0) as u32;
            let step_delta = [dx / steps as f32, dy / steps as f32];
            for index in 1..=steps {
                let t = index as f32 / steps as f32;
                self.apply_dab(
                    [start[0] + dx * t, start[1] + dy * t],
                    step_delta,
                    stroke.radius,
                    stroke.strength,
                    stroke.mode,
                    stroke.rate,
                );
            }
        }
    }

    fn apply_dab(
        &mut self,
        center: [f32; 2],
        delta: [f32; 2],
        radius: f32,
        strength: f32,
        mode: LiquifyMode,
        rate: f32,
    ) {
        let step = self.step as f32;
        let gx0 = (((center[0] - radius) / step).floor() as i64).clamp(0, self.grid_width as i64);
        let gy0 = (((center[1] - radius) / step).floor() as i64).clamp(0, self.grid_height as i64);
        let gx1 =
            (((center[0] + radius) / step).ceil() as i64 + 1).clamp(0, self.grid_width as i64);
        let gy1 =
            (((center[1] + radius) / step).ceil() as i64 + 1).clamp(0, self.grid_height as i64);
        if gx1 <= gx0 || gy1 <= gy0 {
            return;
        }
        let rect = (gx0 as u32, gy0 as u32, gx1 as u32, gy1 as u32);
        let snapshot = match mode {
            LiquifyMode::Smooth => {
                Some(self.snapshot_rect(expand_rect(rect, self.grid_width, self.grid_height, 1)))
            }
            LiquifyMode::TwirlClockwise
            | LiquifyMode::TwirlCounterclockwise
            | LiquifyMode::Pucker
            | LiquifyMode::Bloat => {
                let pad = ((radius * 0.2 / step).ceil() as u32)
                    .saturating_add(2)
                    .max(2);
                Some(self.snapshot_rect(expand_rect(rect, self.grid_width, self.grid_height, pad)))
            }
            _ => None,
        };
        let (sx0, sy0, sx1, sy1, patch) = snapshot.unwrap_or_else(|| (0, 0, 0, 0, Vec::new()));
        let amount_scale = 0.1 + 0.4 * rate / 100.0;
        for gy in gy0 as u32..gy1 as u32 {
            let y = gy as f32 * step;
            for gx in gx0 as u32..gx1 as u32 {
                let x = gx as f32 * step;
                let rx = x - center[0];
                let ry = y - center[1];
                let distance = rx.hypot(ry);
                let normalized = (1.0 - distance / radius).clamp(0.0, 1.0);
                let weight = normalized * normalized * strength;
                if weight <= 0.0 {
                    continue;
                }
                let index = self.index(gx, gy);
                match mode {
                    LiquifyMode::Push => {
                        self.field[index][0] -= delta[0] * weight;
                        self.field[index][1] -= delta[1] * weight;
                        self.identity = true;
                    }
                    LiquifyMode::Reconstruct => {
                        let amount = (weight * amount_scale).clamp(0.0, 1.0);
                        self.field[index][0] *= 1.0 - amount;
                        self.field[index][1] *= 1.0 - amount;
                    }
                    LiquifyMode::Smooth => {
                        let average =
                            sample_neighbor_mean(&patch, sx1 - sx0, sy1 - sy0, gx - sx0, gy - sy0);
                        let amount = (weight * amount_scale).clamp(0.0, 1.0);
                        self.field[index][0] += (average[0] - self.field[index][0]) * amount;
                        self.field[index][1] += (average[1] - self.field[index][1]) * amount;
                    }
                    LiquifyMode::TwirlClockwise
                    | LiquifyMode::TwirlCounterclockwise
                    | LiquifyMode::Pucker
                    | LiquifyMode::Bloat => {
                        let (qx, qy) = geometric_target(center, rx, ry, weight, mode, rate);
                        let old = sample_patch(
                            &patch,
                            sx1 - sx0,
                            sy1 - sy0,
                            self.grid_width,
                            self.grid_height,
                            qx / step - sx0 as f32,
                            qy / step - sy0 as f32,
                            sx0,
                            sy0,
                        );
                        self.field[index] = [qx - x + old[0], qy - y + old[1]];
                        self.identity = true;
                    }
                }
            }
        }
        if matches!(
            mode,
            LiquifyMode::Push
                | LiquifyMode::TwirlClockwise
                | LiquifyMode::TwirlCounterclockwise
                | LiquifyMode::Pucker
                | LiquifyMode::Bloat
        ) {
            self.identity = false;
        }
        let _ = (sx1, sy1);
    }

    fn index(&self, x: u32, y: u32) -> usize {
        (y * self.grid_width + x) as usize
    }

    fn sample_field(&self, x: f32, y: f32) -> [f32; 2] {
        sample_full_grid(&self.field, self.grid_width, self.grid_height, x, y)
    }

    fn snapshot_rect(&self, rect: (u32, u32, u32, u32)) -> (u32, u32, u32, u32, Vec<[f32; 2]>) {
        let (x0, y0, x1, y1) = rect;
        let mut patch = Vec::with_capacity(((x1 - x0) * (y1 - y0)) as usize);
        for y in y0..y1 {
            let start = self.index(x0, y);
            let end = self.index(x1, y);
            patch.extend_from_slice(&self.field[start..end]);
        }
        (x0, y0, x1, y1, patch)
    }

    fn restore_rect(&mut self, snapshot: (u32, u32, u32, u32, Vec<[f32; 2]>)) {
        let (x0, y0, x1, y1, patch) = snapshot;
        let patch_width = x1 - x0;
        for y in y0..y1 {
            let source_start = ((y - y0) * patch_width) as usize;
            let source_end = source_start + patch_width as usize;
            let target_start = self.index(x0, y);
            let target_end = self.index(x1, y);
            self.field[target_start..target_end].copy_from_slice(&patch[source_start..source_end]);
        }
    }
}

fn grid_node_count(width: u32, height: u32, step: u32) -> u64 {
    let columns = width.saturating_sub(1).div_ceil(step).saturating_add(1) as u64;
    let rows = height.saturating_sub(1).div_ceil(step).saturating_add(1) as u64;
    columns.saturating_mul(rows)
}

fn expand_rect(
    rect: (u32, u32, u32, u32),
    width: u32,
    height: u32,
    pad: u32,
) -> (u32, u32, u32, u32) {
    (
        rect.0.saturating_sub(pad),
        rect.1.saturating_sub(pad),
        rect.2.saturating_add(pad).min(width),
        rect.3.saturating_add(pad).min(height),
    )
}

fn stroke_bounds(
    stroke: &LiquifyStroke,
    step: u32,
    grid_width: u32,
    grid_height: u32,
) -> (u32, u32, u32, u32) {
    let min_x = stroke
        .points
        .iter()
        .map(|point| point[0])
        .fold(f32::INFINITY, f32::min)
        - stroke.radius;
    let min_y = stroke
        .points
        .iter()
        .map(|point| point[1])
        .fold(f32::INFINITY, f32::min)
        - stroke.radius;
    let max_x = stroke
        .points
        .iter()
        .map(|point| point[0])
        .fold(f32::NEG_INFINITY, f32::max)
        + stroke.radius;
    let max_y = stroke
        .points
        .iter()
        .map(|point| point[1])
        .fold(f32::NEG_INFINITY, f32::max)
        + stroke.radius;
    let step = step as f32;
    let x0 = (min_x / step).floor().max(0.0) as u32;
    let y0 = (min_y / step).floor().max(0.0) as u32;
    let x1 = ((max_x / step).ceil() as u32)
        .saturating_add(1)
        .min(grid_width);
    let y1 = ((max_y / step).ceil() as u32)
        .saturating_add(1)
        .min(grid_height);
    (x0, y0, x1.max(x0), y1.max(y0))
}

fn sample_neighbor_mean(
    patch: &[[f32; 2]],
    patch_width: u32,
    patch_height: u32,
    x: u32,
    y: u32,
) -> [f32; 2] {
    let mut sum = [0.0_f32; 2];
    let mut count = 0.0;
    for dy in -1_i32..=1 {
        for dx in -1_i32..=1 {
            if dx == 0 && dy == 0 {
                continue;
            }
            let px = (x as i32 + dx).clamp(0, patch_width.saturating_sub(1) as i32) as u32;
            let py = (y as i32 + dy).clamp(0, patch_height.saturating_sub(1) as i32) as u32;
            let value = patch[(py * patch_width + px) as usize];
            sum[0] += value[0];
            sum[1] += value[1];
            count += 1.0;
        }
    }
    [sum[0] / count, sum[1] / count]
}

fn geometric_target(
    center: [f32; 2],
    rx: f32,
    ry: f32,
    weight: f32,
    mode: LiquifyMode,
    rate: f32,
) -> (f32, f32) {
    match mode {
        LiquifyMode::TwirlClockwise | LiquifyMode::TwirlCounterclockwise => {
            let sign = if mode == LiquifyMode::TwirlClockwise {
                1.0
            } else {
                -1.0
            };
            let angle = weight * (0.12 * rate / 100.0) * sign;
            let (sin, cos) = angle.sin_cos();
            (
                center[0] + rx * cos + ry * sin,
                center[1] - rx * sin + ry * cos,
            )
        }
        LiquifyMode::Pucker | LiquifyMode::Bloat => {
            let factor = if mode == LiquifyMode::Pucker {
                1.0 + weight * (0.06 * rate / 100.0)
            } else {
                1.0 - weight * (0.06 * rate / 100.0)
            };
            (center[0] + rx * factor, center[1] + ry * factor)
        }
        _ => (center[0] + rx, center[1] + ry),
    }
}

fn sample_full_grid(field: &[[f32; 2]], width: u32, height: u32, x: f32, y: f32) -> [f32; 2] {
    if x < 0.0 || y < 0.0 || x >= width as f32 || y >= height as f32 {
        return [0.0, 0.0];
    }
    bilinear_vec2(field, width, height, x, y)
}

fn sample_patch(
    patch: &[[f32; 2]],
    patch_width: u32,
    patch_height: u32,
    global_width: u32,
    global_height: u32,
    x: f32,
    y: f32,
    origin_x: u32,
    origin_y: u32,
) -> [f32; 2] {
    let global_x = x + origin_x as f32;
    let global_y = y + origin_y as f32;
    if global_x <= -1.0
        || global_y <= -1.0
        || global_x >= global_width as f32
        || global_y >= global_height as f32
    {
        return [0.0, 0.0];
    }
    bilinear_vec2(patch, patch_width, patch_height, x, y)
}

fn bilinear_vec2(values: &[[f32; 2]], width: u32, height: u32, x: f32, y: f32) -> [f32; 2] {
    let x = x.clamp(0.0, width.saturating_sub(1) as f32);
    let y = y.clamp(0.0, height.saturating_sub(1) as f32);
    let x0 = x.floor() as u32;
    let y0 = y.floor() as u32;
    let x1 = (x0 + 1).min(width - 1);
    let y1 = (y0 + 1).min(height - 1);
    let tx = x - x0 as f32;
    let ty = y - y0 as f32;
    let a = values[(y0 * width + x0) as usize];
    let b = values[(y0 * width + x1) as usize];
    let c = values[(y1 * width + x0) as usize];
    let d = values[(y1 * width + x1) as usize];
    [
        (a[0] + (b[0] - a[0]) * tx) * (1.0 - ty) + (c[0] + (d[0] - c[0]) * tx) * ty,
        (a[1] + (b[1] - a[1]) * tx) * (1.0 - ty) + (c[1] + (d[1] - c[1]) * tx) * ty,
    ]
}

fn sample_bilinear(image: &RgbaImage, x: f32, y: f32) -> Rgba<u8> {
    sample_rgba(image, x, y, false)
}

fn sample_bicubic(image: &RgbaImage, x: f32, y: f32) -> Rgba<u8> {
    sample_rgba(image, x, y, true)
}

fn sample_rgba(image: &RgbaImage, x: f32, y: f32, cubic: bool) -> Rgba<u8> {
    let x = x.clamp(0.0, image.width().saturating_sub(1) as f32);
    let y = y.clamp(0.0, image.height().saturating_sub(1) as f32);
    if !cubic {
        let x0 = x.floor() as u32;
        let y0 = y.floor() as u32;
        let x1 = (x0 + 1).min(image.width() - 1);
        let y1 = (y0 + 1).min(image.height() - 1);
        let tx = x - x0 as f32;
        let ty = y - y0 as f32;
        let a = premultiplied(image.get_pixel(x0, y0));
        let b = premultiplied(image.get_pixel(x1, y0));
        let c = premultiplied(image.get_pixel(x0, y1));
        let d = premultiplied(image.get_pixel(x1, y1));
        let mut value = [0.0; 4];
        for channel in 0..4 {
            let top = a[channel] + (b[channel] - a[channel]) * tx;
            let bottom = c[channel] + (d[channel] - c[channel]) * tx;
            value[channel] = top + (bottom - top) * ty;
        }
        return unpremultiplied(value);
    }
    let x_base = x.floor() as i32;
    let y_base = y.floor() as i32;
    let mut value = [0.0; 4];
    let mut total_weight = 0.0;
    for offset_y in -1..=2 {
        let sy = (y_base + offset_y).clamp(0, image.height() as i32 - 1) as u32;
        let weight_y = cubic_weight(y - (y_base + offset_y) as f32);
        for offset_x in -1..=2 {
            let sx = (x_base + offset_x).clamp(0, image.width() as i32 - 1) as u32;
            let weight = weight_y * cubic_weight(x - (x_base + offset_x) as f32);
            let pixel = premultiplied(image.get_pixel(sx, sy));
            for channel in 0..4 {
                value[channel] += pixel[channel] * weight;
            }
            total_weight += weight;
        }
    }
    if total_weight.abs() > f32::EPSILON {
        for channel in &mut value {
            *channel /= total_weight;
        }
    }
    unpremultiplied(value)
}

fn premultiplied(pixel: &Rgba<u8>) -> [f32; 4] {
    let alpha = pixel[3] as f32 / 255.0;
    [
        pixel[0] as f32 * alpha,
        pixel[1] as f32 * alpha,
        pixel[2] as f32 * alpha,
        pixel[3] as f32,
    ]
}

fn unpremultiplied(value: [f32; 4]) -> Rgba<u8> {
    let alpha = value[3].clamp(0.0, 255.0);
    if alpha <= 0.0 {
        return Rgba([0, 0, 0, 0]);
    }
    let scale = 255.0 / alpha;
    Rgba([
        (value[0] * scale).clamp(0.0, 255.0).round() as u8,
        (value[1] * scale).clamp(0.0, 255.0).round() as u8,
        (value[2] * scale).clamp(0.0, 255.0).round() as u8,
        alpha.round() as u8,
    ])
}

fn cubic_weight(value: f32) -> f32 {
    let x = value.abs();
    if x <= 1.0 {
        1.5 * x * x * x - 2.5 * x * x + 1.0
    } else if x < 2.0 {
        -0.5 * x * x * x + 2.5 * x * x - 4.0 * x + 2.0
    } else {
        0.0
    }
}

#[cfg(test)]
mod tests {
    use super::{LiquifyField, LiquifyMode, SamplingQuality, blend_selection};
    use image::{GrayImage, Luma, Rgba, RgbaImage};

    fn test_layer() -> RgbaImage {
        let mut image = RgbaImage::new(48, 32);
        for y in 11..21 {
            for x in 8..18 {
                image.put_pixel(x, y, Rgba([245, 35, 90, 255]));
            }
        }
        image
    }

    fn alpha_centroid_x(image: &RgbaImage) -> f32 {
        let mut weighted_x = 0.0;
        let mut alpha_sum = 0.0;
        for (x, _, pixel) in image.enumerate_pixels() {
            let alpha = pixel[3] as f32;
            weighted_x += x as f32 * alpha;
            alpha_sum += alpha;
        }
        weighted_x / alpha_sum.max(1.0)
    }

    #[test]
    fn push_warps_pixels_in_the_drag_direction_and_keeps_far_pixels_fixed() {
        let source = test_layer();
        let mut field = LiquifyField::new(source.width(), source.height()).unwrap();
        field
            .add_stroke(
                &[[11.0, 16.0], [24.0, 16.0]],
                9.0,
                1.0,
                LiquifyMode::Push,
                80.0,
            )
            .unwrap();

        let warped = field.render(&source, SamplingQuality::Final).unwrap();

        assert!(alpha_centroid_x(&warped) > alpha_centroid_x(&source) + 1.5);
        assert_eq!(warped.get_pixel(45, 28), source.get_pixel(45, 28));
    }

    #[test]
    fn undo_redo_and_reset_replay_strokes_without_full_image_snapshots() {
        let source = test_layer();
        let mut field = LiquifyField::new(source.width(), source.height()).unwrap();
        field
            .add_stroke(
                &[[10.0, 16.0], [22.0, 16.0]],
                8.0,
                0.9,
                LiquifyMode::Push,
                80.0,
            )
            .unwrap();
        let warped = field.render(&source, SamplingQuality::Preview).unwrap();

        assert!(field.undo());
        assert!(field.is_identity());
        assert_eq!(
            field.render(&source, SamplingQuality::Preview).unwrap(),
            source
        );
        assert!(field.redo());
        assert_eq!(
            field.render(&source, SamplingQuality::Preview).unwrap(),
            warped
        );
        field.reset();
        assert!(field.is_identity());
        assert_eq!(
            field.render(&source, SamplingQuality::Preview).unwrap(),
            source
        );
    }

    #[test]
    fn preview_stroke_is_visible_but_does_not_commit_to_the_field() {
        let source = test_layer();
        let mut field = LiquifyField::new(source.width(), source.height()).unwrap();
        let preview = field
            .preview_stroke(
                &source,
                &[[11.0, 16.0], [24.0, 16.0]],
                9.0,
                1.0,
                LiquifyMode::Push,
                80.0,
                48,
            )
            .unwrap();

        assert_ne!(preview, source);
        assert!(field.is_identity());
        assert_eq!(
            field.render(&source, SamplingQuality::Preview).unwrap(),
            source
        );
    }

    #[test]
    fn selection_coverage_blends_the_warp_and_rejects_mismatched_masks() {
        let source = RgbaImage::from_pixel(1, 1, Rgba([255, 0, 0, 255]));
        let warped = RgbaImage::from_pixel(1, 1, Rgba([0, 0, 255, 255]));
        let selection = GrayImage::from_pixel(1, 1, Luma([128]));

        let blended = blend_selection(&source, &warped, Some(&selection)).unwrap();

        assert_eq!(blended.get_pixel(0, 0), &Rgba([127, 0, 128, 255]));
        assert_eq!(blend_selection(&source, &warped, None).unwrap(), warped);
        assert!(blend_selection(&source, &warped, Some(&GrayImage::new(2, 1))).is_err());
    }

    #[test]
    fn geometric_tools_can_apply_with_a_single_dab_and_zero_strength_is_a_noop() {
        let source = test_layer();
        let mut field = LiquifyField::new(source.width(), source.height()).unwrap();
        assert!(
            !field
                .add_stroke(&[[13.0, 16.0]], 11.0, 0.0, LiquifyMode::Bloat, 100.0,)
                .unwrap()
        );
        assert!(
            field
                .add_stroke(&[[13.0, 16.0]], 11.0, 1.0, LiquifyMode::Bloat, 100.0,)
                .unwrap()
        );

        let warped = field.render(&source, SamplingQuality::Final).unwrap();

        assert_ne!(warped, source);
        assert!(field.undo());
        assert_eq!(
            field.render(&source, SamplingQuality::Final).unwrap(),
            source
        );
    }

    #[test]
    fn transparent_pixels_do_not_grow_dark_or_colored_halos() {
        let mut source = RgbaImage::new(20, 20);
        source.put_pixel(9, 10, Rgba([255, 0, 0, 255]));
        source.put_pixel(10, 10, Rgba([0, 0, 255, 0]));
        let mut field = LiquifyField::new(source.width(), source.height()).unwrap();
        field
            .add_stroke(
                &[[8.0, 10.0], [13.0, 10.0]],
                6.0,
                0.8,
                LiquifyMode::Push,
                80.0,
            )
            .unwrap();

        let warped = field.render(&source, SamplingQuality::Final).unwrap();

        for pixel in warped.pixels() {
            if pixel[3] == 0 {
                assert_eq!(&pixel.0[..3], &[0, 0, 0]);
            } else {
                assert_eq!(pixel[1], 0);
                assert_eq!(pixel[2], 0);
            }
        }
    }
}
