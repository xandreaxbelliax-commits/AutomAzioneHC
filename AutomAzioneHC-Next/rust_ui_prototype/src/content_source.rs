use super::{
    egui, localization::translate, Color32, Pos2, Rect, Sense, TextureHandle, TextureOptions, Vec2,
};
use image::{GrayImage, RgbaImage};

pub struct SourceEditor {
    mask: GrayImage,
    valid: GrayImage,
    initial: [u32; 4],
    preview: RgbaImage,
    texture: Option<TextureHandle>,
    diameter: f32,
    last: Option<(Vec2, bool)>,
    empty: bool,
}

impl SourceEditor {
    pub fn new(source: &RgbaImage, selection: &GrayImage, context: u32) -> Self {
        let (w, h) = source.dimensions();
        let mut bounds = [w, h, 0, 0];
        let valid = GrayImage::from_fn(w, h, |x, y| {
            let selected = selection.get_pixel(x, y)[0] > 0;
            if selected {
                bounds[0] = bounds[0].min(x);
                bounds[1] = bounds[1].min(y);
                bounds[2] = bounds[2].max(x + 1);
                bounds[3] = bounds[3].max(y + 1);
            }
            image::Luma([if selected {
                2
            } else {
                u8::from(source.get_pixel(x, y)[3] >= 250)
            }])
        });
        let bw = bounds[2].saturating_sub(bounds[0]);
        let bh = bounds[3].saturating_sub(bounds[1]);
        let side = ((4.0 * (bw.max(50) as f64 * bh.max(50) as f64).sqrt()).ceil() as u32)
            .max(bw.max(bh) + 2 * context);
        let x = ((bounds[0] + bounds[2]).saturating_sub(side) / 2).min(w.saturating_sub(side));
        let y = ((bounds[1] + bounds[3]).saturating_sub(side) / 2).min(h.saturating_sub(side));
        let scale = (760.0 / w as f32).min(520.0 / h as f32).min(1.0);
        let preview = image::imageops::thumbnail(
            source,
            (w as f32 * scale).round().max(1.0) as u32,
            (h as f32 * scale).round().max(1.0) as u32,
        );
        let mut editor = Self {
            valid,
            mask: GrayImage::new(w, h),
            initial: [x, y, x + side.min(w), y + side.min(h)],
            preview,
            texture: None,
            diameter: (36.0 / scale).clamp(8.0, 120.0),
            last: None,
            empty: false,
        };
        editor.reset();
        editor
    }

    fn reset(&mut self) {
        let [left, top, right, bottom] = self.initial;
        self.mask.as_mut().fill(0);
        for y in top..bottom {
            for x in left..right {
                if self.valid.get_pixel(x, y)[0] == 1 {
                    self.mask.get_pixel_mut(x, y)[0] = 255;
                }
            }
        }
        self.texture = None;
        self.empty = false;
    }

    fn paint(&mut self, point: Vec2, add: bool) {
        let start = self
            .last
            .filter(|(_, mode)| *mode == add)
            .map_or(point, |(p, _)| p);
        let delta = point - start;
        let radius = (self.diameter * 0.5).max(0.5);
        let lo = start.min(point) - Vec2::splat(radius);
        let hi = start.max(point) + Vec2::splat(radius);
        for y in lo.y as u32..=(hi.y as u32).min(self.mask.height() - 1) {
            for x in lo.x as u32..=(hi.x as u32).min(self.mask.width() - 1) {
                let v = Vec2::new(x as f32, y as f32) - start;
                let t = (v.dot(delta) / delta.length_sq().max(0.0001)).clamp(0.0, 1.0);
                if (v - delta * t).length_sq() <= radius * radius
                    && self.valid.get_pixel(x, y)[0] == 1
                {
                    self.mask.get_pixel_mut(x, y)[0] = if add { 255 } else { 0 };
                }
            }
        }
        self.last = Some((point, add));
        self.empty = false;
        self.texture = None;
    }

    fn preview_image(&self) -> egui::ColorImage {
        let mut shown = self.preview.clone();
        let (w, h) = shown.dimensions();
        for (x, y, pixel) in shown.enumerate_pixels_mut() {
            let sx = (x as u64 * self.mask.width() as u64 / w as u64) as u32;
            let sy = (y as u64 * self.mask.height() as u64 / h as u64) as u32;
            let (color, weight) = if self.valid.get_pixel(sx, sy)[0] == 2 {
                ([255, 135, 45], 45)
            } else if self.mask.get_pixel(sx, sy)[0] != 0 {
                ([50, 220, 115], 38)
            } else {
                continue;
            };
            for i in 0..3 {
                pixel[i] =
                    ((pixel[i] as u32 * (100 - weight) + color[i] * weight + 50) / 100) as u8;
            }
            pixel[3] = 255;
        }
        egui::ColorImage::from_rgba_unmultiplied([w as usize, h as usize], shown.as_raw())
    }

    pub fn show(&mut self, ctx: &egui::Context) -> Option<Result<GrayImage, ()>> {
        let mut action = None;
        let mut open = true;
        egui::Window::new(translate("Area sorgente del riempimento"))
            .id(egui::Id::new("content-source")).open(&mut open).resizable(true)
            .default_size([780.0, 660.0]).show(ctx, |ui| {
                ui.label(translate("Verde = pixel utilizzabili come sorgente · arancione = selezione da ricostruire"));
                ui.label(translate("Sinistro aggiunge sorgenti · destro le esclude · Annulla non modifica l’immagine."));
                ui.add(egui::Slider::new(&mut self.diameter, 1.0..=1000.0).logarithmic(true)
                    .text(translate("Diametro pennello sorgenti (px)")));
                ui.horizontal_wrapped(|ui| {
                    if ui.button(translate("Ripristina Auto")).clicked() { self.reset(); }
                    if ui.button(translate("Svuota")).clicked() { self.mask.as_mut().fill(0); self.texture = None; }
                    if ui.button(translate("Annulla")).clicked() { action = Some(Err(())); }
                    if ui.button(translate("Usa area e riempi")).clicked() {
                        self.empty = !self.mask.as_raw().iter().any(|v| *v != 0);
                        if !self.empty { action = Some(Ok(std::mem::take(&mut self.mask))); }
                    }
                });
                if action.is_some() { return; }
                if self.empty { ui.colored_label(Color32::LIGHT_RED,translate("Aggiungi almeno una zona sorgente opaca fuori dalla selezione.")); }
                let size = Vec2::new(self.mask.width() as f32, self.mask.height() as f32);
                let scale = (ui.available_width()/size.x).min(ui.available_height()/size.y).max(0.0001);
                let (rect, response) = ui.allocate_exact_size(size*scale, Sense::click_and_drag());
                let pointer = ctx.input(|i| (i.pointer.hover_pos(),i.pointer.primary_down(),i.pointer.secondary_down()));
                if let Some(pos) = pointer.0.filter(|pos| rect.contains(*pos) && (response.hovered() || response.is_pointer_button_down_on())) {
                    if (pointer.1 || pointer.2) && response.is_pointer_button_down_on() {
                        let point = ((pos-rect.min)/scale).floor().min(size-Vec2::splat(1.0));
                        if self.last != Some((point, pointer.1)) { self.paint(point,pointer.1); }
                    } else { self.last = None; }
                } else { self.last = None; }
                if self.texture.is_none() {
                    self.texture = Some(ctx.load_texture("fill-source", self.preview_image(), TextureOptions::LINEAR));
                }
                let painter = ui.painter_at(rect);
                painter.image(self.texture.as_ref().unwrap().id(), rect, Rect::from_min_max(Pos2::ZERO, Pos2::new(1.0,1.0)), Color32::WHITE);
                if let Some(pos) = pointer.0.filter(|p| rect.contains(*p)) {
                    painter.circle_stroke(pos, self.diameter*scale*0.5, (1.0,Color32::WHITE));
                }
            });
        if !open {
            return Some(Err(()));
        }
        action
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn source_paint_excludes_hole_and_transparency_and_joins_fast_strokes() {
        let mut source = RgbaImage::from_pixel(100, 40, image::Rgba([1, 2, 3, 255]));
        source.get_pixel_mut(25, 20)[3] = 0;
        let mut hole = GrayImage::new(100, 40);
        hole.get_pixel_mut(50, 20)[0] = 1;
        let mut editor = SourceEditor::new(&source, &hole, 16);
        let initial = editor.mask.clone();
        editor.mask.as_mut().fill(0);
        editor.diameter = 3.0;
        editor.paint(Vec2::new(2.0, 20.0), true);
        editor.paint(Vec2::new(95.0, 20.0), true);
        for x in 2..=95 {
            assert_eq!(editor.mask.get_pixel(x, 20)[0] > 0, x != 25 && x != 50);
        }
        editor.paint(Vec2::new(70.0, 20.0), false);
        assert_eq!(editor.mask.get_pixel(70, 20)[0], 0);
        assert_eq!(editor.mask.get_pixel(69, 23)[0], 0);
        assert_eq!(editor.mask.get_pixel(60, 20)[0], 255);
        editor.reset();
        assert_eq!(editor.mask, initial);
    }
}
