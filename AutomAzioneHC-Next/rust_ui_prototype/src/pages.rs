use super::*;

const RATIOS: &[(&str, &str, u32, u32)] = &[
    ("Libera", "", 0, 0),
    ("Paesaggio", "1.91:1", 191, 100),
    ("Quadrato", "1:1", 1, 1),
    ("Ritratto", "4:5", 4, 5),
    ("Ritratto", "3:4", 3, 4),
    ("Storia", "9:16", 9, 16),
    ("Video", "16:9", 16, 9),
    ("Foto", "3:2", 3, 2),
    ("Foto", "2:3", 2, 3),
    ("Classico", "4:3", 4, 3),
    ("Panorama", "2:1", 2, 1),
    ("Cinema", "21:9", 21, 9),
];

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(super) struct Pages {
    pub enabled: bool,
    pub count: u32,
    pub ratio: usize,
}
impl Default for Pages {
    fn default() -> Self {
        Self {
            enabled: false,
            count: 1,
            ratio: 0,
        }
    }
}
impl Pages {
    pub fn read(value: &Value, width: u32) -> Self {
        let count = value["count"]
            .as_u64()
            .and_then(|v| u32::try_from(v).ok())
            .unwrap_or(1);
        if count == 0 || count > width || width % count != 0 {
            return Self::default();
        }
        let ratio = RATIOS
            .iter()
            .position(|r| Some(r.1) == value["ratio"].as_str())
            .unwrap_or(0);
        Self {
            enabled: value["enabled"].as_bool().unwrap_or(false),
            count,
            ratio,
        }
    }
    pub fn json(self) -> Value {
        json!({"enabled":self.enabled,"count":self.count,"ratio":RATIOS[self.ratio].1})
    }
    pub fn title(self) -> String {
        if self.ratio == 0 {
            localization::translate("Libera")
        } else {
            RATIOS[self.ratio].1.to_string()
        }
    }
}

fn linked(input: &str, ratio: usize, from_width: bool, out: &mut String) {
    if ratio == 0 {
        return;
    }
    let (_, _, x, y) = RATIOS[ratio];
    if let Ok(v) = input.trim().parse::<u32>() {
        let (a, b) = if from_width { (y, x) } else { (x, y) };
        *out = ((v as f64 * a as f64 / b as f64).round() as u32)
            .max(1)
            .to_string();
    } else {
        out.clear()
    }
}

impl NewDocumentDialog {
    pub fn dimensions_ui(&mut self, ui: &mut egui::Ui) {
        localization::label(ui, "Rapporto");
        egui::Grid::new("page.ratios")
            .num_columns(4)
            .spacing(Vec2::splat(4.0))
            .show(ui, |ui| {
                for (i, &(name, ratio, x, y)) in RATIOS.iter().enumerate() {
                    let (r, response) = ui.allocate_exact_size(Vec2::new(88., 70.), Sense::click());
                    if response.clicked() {
                        self.pages.ratio = i;
                        linked(&self.width, i, true, &mut self.height);
                    }
                    let paint = ui.painter();
                    let bg = if i == self.pages.ratio {
                        Color32::from_rgb(130, 35, 169)
                    } else if response.hovered() {
                        Color32::from_gray(74)
                    } else {
                        Color32::from_gray(48)
                    };
                    paint.rect_filled(r, 6., bg);
                    let center = r.center_top() + Vec2::new(0., 16.);
                    let size = if i == 0 {
                        Vec2::new(27., 20.)
                    } else {
                        Vec2::new(x as f32, y as f32) * (24. / x.max(y) as f32)
                    };
                    paint.rect_stroke(
                        Rect::from_center_size(center, size),
                        2.,
                        egui::Stroke::new(1.5, Color32::WHITE),
                        egui::StrokeKind::Inside,
                    );
                    for (offset, label) in [
                        (38., ratio.to_string()),
                        (56., if name == "Storia" && localization::current_language() != "it" {
                            localization::translate("Formato storia")
                        } else { localization::translate(name) }),
                    ] {
                        paint.text(
                            r.center_top() + Vec2::new(0., offset),
                            egui::Align2::CENTER_CENTER,
                            label,
                            egui::FontId::proportional(12.),
                            Color32::WHITE,
                        );
                    }
                    if i % 4 == 3 {
                        ui.end_row();
                    }
                }
            });
        ui.horizontal_wrapped(|ui| {
            localization::label(ui, "Larghezza");
            if ui
                .add(egui::TextEdit::singleline(&mut self.width).desired_width(76.))
                .changed()
            {
                linked(&self.width, self.pages.ratio, true, &mut self.height);
            }
            localization::label(ui, "Altezza");
            if ui
                .add(egui::TextEdit::singleline(&mut self.height).desired_width(76.))
                .changed()
            {
                linked(&self.height, self.pages.ratio, false, &mut self.width);
            }
        });
    }
}

impl ImageView {
    pub fn resize_pages(
        &mut self,
        ctx: &egui::Context,
        visible: bool,
        mut pages: Pages,
        w: u32,
        h: u32,
    ) -> Result<(), String> {
        let width = w.checked_mul(pages.count).unwrap_or(0);
        if width == 0
            || h == 0
            || width.max(h) as usize > ctx.input(|i| i.max_texture_side)
            || u64::from(width) * u64::from(h) > MAX_NEW_DOCUMENT_PIXELS
        {
            return Err("Dimensioni non supportate. Riduci la dimensione delle pagine.".into());
        }
        let size = Vec2::new(width as f32, h as f32);
        if size == self.canvas_size {
            if self.pages != pages {
                let before = self.layer_snapshot(visible);
                self.pages = pages;
                self.commit_layer_edit_named(before, visible, "Rapporto e carosello");
            }
            return Ok(());
        }
        if pages.count > 1 && !pages.enabled {
            pages.enabled = true;
        }
        self.crop_with_pages(
            ctx,
            visible,
            Rect::from_min_size(Pos2::ZERO, size),
            Some(pages),
        )?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn carousel_pages_resize_and_restore() {
        let ctx = egui::Context::default();
        let mut v = ImageView::blank("test", 8, 6, &ctx).unwrap();
        let mut visible = true;
        let mut pages = Pages {
            count: 2,
            enabled: true,
            ratio: 9,
        };
        v.resize_pages(&ctx, visible, pages, 8, 6).unwrap();
        assert_eq!(v.canvas_size, Vec2::new(16., 6.));
        assert_eq!(v.asset.as_ref().unwrap().pixels.dimensions(), (16, 6));
        assert_eq!(Pages::read(&pages.json(), 16), pages);
        pages.count = 1;
        v.resize_pages(&ctx, visible, pages, 8, 6).unwrap();
        assert!(v.undo_layer_edit(&mut visible));
        assert_eq!(v.pages.count, 2);
        assert!(v.redo_layer_edit(&mut visible));
        assert_eq!(v.pages.count, 1);
        assert_eq!(v.canvas_size.x, 8.);
        let mut val = String::new();
        linked("1080", 3, true, &mut val);
        assert_eq!(val, "1350");
        linked("1920", 5, false, &mut val);
        assert_eq!(val, "1080");
    }
}
