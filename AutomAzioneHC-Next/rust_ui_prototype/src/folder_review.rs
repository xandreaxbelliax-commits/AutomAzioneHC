use std::{
    collections::BTreeMap,
    fs,
    io::{self, Cursor, Write},
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};

use eframe::egui::{self, ColorImage, Context, TextureHandle, TextureOptions};
use image::{GrayImage, ImageFormat, ImageReader, Rgba, RgbaImage};

static NEXT_TEMP_FILE: AtomicU64 = AtomicU64::new(1);
const MAX_REVIEW_PIXELS: u64 = 100_000_000;
const MAX_PREVIEW_SIDE: u32 = 1600;

pub struct FolderReviewItem {
    pub mask_path: PathBuf,
    pub source: RgbaImage,
    pub mask: GrayImage,
    pub texture: TextureHandle,
    last_point: Option<(f32, f32)>,
    dirty: bool,
}

pub struct FolderBatchReview {
    pub folder: PathBuf,
    pub files: Vec<PathBuf>,
    pub failed: BTreeMap<usize, String>,
    pub selected_index: usize,
    pub brush_size: u32,
    pub add_coverage: bool,
    pub message: String,
    pub item: Option<FolderReviewItem>,
    pub original_masks: BTreeMap<String, (std::sync::Weak<GrayImage>, egui::Vec2)>,
}

impl FolderBatchReview {
    pub fn from_result(
        ctx: &Context,
        folder: PathBuf,
        files: Vec<PathBuf>,
        failed: BTreeMap<usize, String>,
    ) -> Result<Self, String> {
        if files.is_empty() {
            return Err("Il checkpoint non contiene immagini da rivedere.".to_owned());
        }
        let mut review = Self {
            folder,
            files,
            failed,
            selected_index: 0,
            brush_size: 24,
            add_coverage: true,
            message:
                "Pennella sul soggetto per aggiungere selezione; passa a Rimuovi per correggerla."
                    .to_owned(),
            item: None,
            original_masks: BTreeMap::new(),
        };
        review.load_selected(ctx)?;
        Ok(review)
    }

    pub fn load_selected(&mut self, ctx: &Context) -> Result<(), String> {
        self.end_stroke()?;
        self.item = None;
        let source_path = self
            .folder
            .join("ingrandite")
            .join(format!("{:08}.png", self.selected_index));
        let source_path = if source_path.is_file() {
            source_path
        } else {
            self.files
                .get(self.selected_index)
                .cloned()
                .ok_or_else(|| "Indice immagine fuori intervallo.".to_owned())?
        };
        let mask_path = self
            .folder
            .join("selezioni")
            .join(format!("{:08}.png", self.selected_index));
        if !mask_path.is_file() {
            let detail = self
                .failed
                .get(&self.selected_index)
                .map(|error| format!(" Riconoscimento fallito: {error}"))
                .unwrap_or_default();
            self.item = None;
            self.message = format!("Questa immagine non ha una maschera da correggere.{detail}");
            return Ok(());
        }

        let source = read_rgba_limited(&source_path)?;
        let mask = ImageReader::open(&mask_path)
            .map_err(|error| format!("Maschera non leggibile: {error}"))?
            .with_guessed_format()
            .map_err(|error| format!("Formato maschera non riconosciuto: {error}"))?
            .decode()
            .map_err(|error| format!("Maschera non decodificabile: {error}"))?
            .to_luma8();
        if source.dimensions() != mask.dimensions() {
            self.item = None;
            self.message = format!(
                "Dimensioni immagine e selezione diverse: {}×{} contro {}×{}.",
                source.width(),
                source.height(),
                mask.width(),
                mask.height()
            );
            return Ok(());
        }
        let texture = ctx.load_texture(
            format!("folder-review-{}", self.selected_index),
            preview_image(&source, &mask),
            TextureOptions::LINEAR,
        );
        self.item = Some(FolderReviewItem {
            mask_path,
            source,
            mask,
            texture,
            last_point: None,
            dirty: false,
        });
        self.message = "Maschera caricata. Le modifiche vengono salvate nel checkpoint.".to_owned();
        Ok(())
    }

    pub fn select_index(&mut self, ctx: &Context, index: usize) -> Result<(), String> {
        if index >= self.files.len() {
            return Err("Indice immagine fuori intervallo.".to_owned());
        }
        if index == self.selected_index {
            return Ok(());
        }
        self.end_stroke()?;
        self.selected_index = index;
        self.load_selected(ctx)
    }

    pub fn paint_pointer(&mut self, image_point: (f32, f32)) -> Result<bool, String> {
        let Some(item) = self.item.as_mut() else {
            return Ok(false);
        };
        let next = image_point;
        let previous = item.last_point.unwrap_or(next);
        let distance = (next.0 - previous.0).hypot(next.1 - previous.1);
        let spacing = (self.brush_size as f32 * 0.3).max(1.0);
        let steps = (distance / spacing).ceil().max(1.0) as usize;
        let mut changed = false;
        for step in 0..=steps {
            let t = step as f32 / steps as f32;
            changed |= paint_disk(
                &mut item.mask,
                previous.0 + (next.0 - previous.0) * t,
                previous.1 + (next.1 - previous.1) * t,
                self.brush_size as f32 / 2.0,
                self.add_coverage,
            );
        }
        item.last_point = Some(next);
        item.dirty |= changed;
        if changed {
            item.texture.set(
                preview_image(&item.source, &item.mask),
                TextureOptions::LINEAR,
            );
        }
        Ok(changed)
    }

    pub fn end_stroke(&mut self) -> Result<(), String> {
        let Some(item) = self.item.as_mut() else {
            return Ok(());
        };
        item.last_point = None;
        if item.dirty {
            save_mask(&item.mask_path, &item.mask)?;
            item.dirty = false;
            self.message = format!(
                "Selezione salvata per {}.",
                self.files[self.selected_index]
                    .file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
            );
        }
        Ok(())
    }

    pub fn ui(&mut self, ui: &mut egui::Ui) -> Option<egui::Rect> {
        let mut preview_rect = None;
        use crate::localization::translate;
        ui.heading(translate("CONTROLLO SELEZIONI"));
        ui.label(format!("{}/{} · {}", self.selected_index + 1, self.files.len(),
            translate("Le pennellate si salvano nel checkpoint.")));
        ui.horizontal_wrapped(|ui| {
            ui.add_enabled_ui(self.selected_index > 0, |ui| {
                if ui.button(translate("← Precedente")).clicked() {
                    let index = self.selected_index.saturating_sub(1);
                    if let Err(error) = self.select_index(ui.ctx(), index) {
                        self.message = error;
                    }
                }
            });
            ui.add_enabled_ui(self.selected_index + 1 < self.files.len(), |ui| {
                if ui.button(translate("Successiva →")).clicked() {
                    let index = self.selected_index + 1;
                    if let Err(error) = self.select_index(ui.ctx(), index) {
                        self.message = error;
                    }
                }
            });
            ui.label(
                self.files[self.selected_index]
                    .file_name()
                    .unwrap_or_default()
                    .to_string_lossy(),
            );
        });
        ui.horizontal_wrapped(|ui| {
            ui.selectable_value(&mut self.add_coverage, true, translate("＋ Aggiungi"));
            ui.selectable_value(&mut self.add_coverage, false, translate("− Rimuovi"));
            ui.add(egui::Slider::new(&mut self.brush_size, 1..=256).text(translate("Pennello (px)")));
        });
        if let Some(item) = self.item.as_ref() {
            ui.label(
                translate("Trascina sulla maschera: rosa = selezionato, aggiungi/rimuovi con i pulsanti."),
            );
            let source_size = (item.source.width(), item.source.height());
            let texture_id = item.texture.id();
            let available = ui.available_width().max(80.0);
            let scale = (available / source_size.0 as f32)
                .min(300.0 / source_size.1 as f32)
                .clamp(0.1, 3.0);
            let preview_size =
                egui::Vec2::new(source_size.0 as f32 * scale, source_size.1 as f32 * scale);
            let (rect, response) =
                ui.allocate_exact_size(preview_size, egui::Sense::click_and_drag());
            preview_rect = Some(rect);
            ui.painter().image(
                texture_id,
                rect,
                egui::Rect::from_min_max(egui::Pos2::ZERO, egui::Pos2::new(1.0, 1.0)),
                egui::Color32::WHITE,
            );
            let pointer = response
                .interact_pointer_pos()
                .and_then(|pointer| map_pointer_to_image(rect, pointer, source_size));
            let should_paint = response.drag_started() || response.dragged() || response.clicked();
            if should_paint {
                if let Some(pointer) = pointer {
                    if let Err(error) = self.paint_pointer(pointer) {
                        self.message = error;
                    }
                }
            }
            if response.drag_stopped() || response.clicked() {
                if let Err(error) = self.end_stroke() {
                    self.message = error;
                }
            }
        } else {
            ui.label(translate("Non c’è una maschera da correggere per questa immagine."));
        }
        ui.small(translate(&self.message));
        preview_rect
    }
}

pub fn map_pointer_to_image(
    image_rect: egui::Rect,
    pointer: egui::Pos2,
    image_size: (u32, u32),
) -> Option<(f32, f32)> {
    if !image_rect.contains(pointer) || image_rect.width() <= 0.0 || image_rect.height() <= 0.0 {
        return None;
    }
    Some((
        ((pointer.x - image_rect.left()) / image_rect.width() * image_size.0 as f32)
            .clamp(0.0, image_size.0.saturating_sub(1) as f32),
        ((pointer.y - image_rect.top()) / image_rect.height() * image_size.1 as f32)
            .clamp(0.0, image_size.1.saturating_sub(1) as f32),
    ))
}

fn paint_disk(mask: &mut GrayImage, center_x: f32, center_y: f32, radius: f32, add: bool) -> bool {
    let target = if add { 255.0 } else { 0.0 };
    let left = (center_x - radius - 1.0).floor().max(0.0) as u32;
    let top = (center_y - radius - 1.0).floor().max(0.0) as u32;
    let right = (center_x + radius + 1.0).ceil().min(mask.width() as f32) as u32;
    let bottom = (center_y + radius + 1.0).ceil().min(mask.height() as f32) as u32;
    let mut changed = false;
    for y in top..bottom {
        for x in left..right {
            let distance =
                ((x as f32 + 0.5 - center_x).powi(2) + (y as f32 + 0.5 - center_y).powi(2)).sqrt();
            let coverage = (radius + 0.5 - distance).clamp(0.0, 1.0);
            if coverage == 0.0 {
                continue;
            }
            let pixel = mask.get_pixel_mut(x, y);
            let next = (pixel[0] as f32 + (target - pixel[0] as f32) * coverage).round() as u8;
            changed |= pixel[0] != next;
            pixel[0] = next;
        }
    }
    changed
}

fn read_rgba_limited(path: &Path) -> Result<RgbaImage, String> {
    let dimensions = ImageReader::open(path)
        .map_err(|error| format!("Immagine non leggibile: {error}"))?
        .with_guessed_format()
        .map_err(|error| format!("Formato immagine non riconosciuto: {error}"))?
        .into_dimensions()
        .map_err(|error| format!("Dimensioni immagine non leggibili: {error}"))?;
    let pixels = u64::from(dimensions.0) * u64::from(dimensions.1);
    if dimensions.0 == 0 || dimensions.1 == 0 || pixels > MAX_REVIEW_PIXELS {
        return Err(format!(
            "L’anteprima di controllo supporta fino a {MAX_REVIEW_PIXELS} pixel."
        ));
    }
    image::open(path)
        .map(|image| image.to_rgba8())
        .map_err(|error| format!("Immagine non decodificabile: {error}"))
}

fn preview_image(source: &RgbaImage, mask: &GrayImage) -> ColorImage {
    let scale = (MAX_PREVIEW_SIDE as f32 / source.width().max(source.height()) as f32).min(1.0);
    let width = ((source.width() as f32 * scale).round() as u32).max(1);
    let height = ((source.height() as f32 * scale).round() as u32).max(1);
    let source = if (width, height) == source.dimensions() {
        source.clone()
    } else {
        image::imageops::resize(source, width, height, image::imageops::FilterType::Triangle)
    };
    let mask = if (width, height) == mask.dimensions() {
        mask.clone()
    } else {
        image::imageops::resize(mask, width, height, image::imageops::FilterType::Triangle)
    };
    let mut overlay = RgbaImage::new(width, height);
    for ((pixel, selection), output) in source.pixels().zip(mask.pixels()).zip(overlay.pixels_mut())
    {
        let alpha = selection[0] as f32 / 255.0 * 0.48;
        let foreground = [255.0, 35.0, 120.0];
        *output = Rgba([
            (pixel[0] as f32 * (1.0 - alpha) + foreground[0] * alpha).round() as u8,
            (pixel[1] as f32 * (1.0 - alpha) + foreground[1] * alpha).round() as u8,
            (pixel[2] as f32 * (1.0 - alpha) + foreground[2] * alpha).round() as u8,
            pixel[3],
        ]);
    }
    ColorImage::from_rgba_unmultiplied([width as usize, height as usize], overlay.as_raw())
}

pub(crate) fn save_mask(path: &Path, mask: &GrayImage) -> Result<(), String> {
    let parent = path
        .parent()
        .ok_or_else(|| "Percorso maschera non valido.".to_owned())?;
    fs::create_dir_all(parent)
        .map_err(|error| format!("Cartella maschere non disponibile: {error}"))?;
    let mut encoded = Cursor::new(Vec::new());
    image::DynamicImage::ImageLuma8(mask.clone())
        .write_to(&mut encoded, ImageFormat::Png)
        .map_err(|error| format!("Codifica maschera non riuscita: {error}"))?;
    let nonce = NEXT_TEMP_FILE.fetch_add(1, Ordering::Relaxed);
    let temp = path.with_file_name(format!(
        ".folder-mask.{}.{}.tmp.png",
        std::process::id(),
        nonce
    ));
    let result = (|| -> io::Result<()> {
        let mut file = fs::File::create(&temp)?;
        file.write_all(encoded.get_ref())?;
        file.sync_all()?;
        crate::automation_config::replace_file(&temp, path)
    })();
    if result.is_err() {
        let _ = fs::remove_file(&temp);
    }
    result.map_err(|error| format!("Salvataggio maschera non riuscito: {error}"))
}

#[cfg(test)]
mod tests {
    use crate::TestUi;
    use super::*;
    use std::{
        fs,
        sync::atomic::{AtomicU64, Ordering},
        time::{SystemTime, UNIX_EPOCH},
    };

    static NEXT_TEST_DIR: AtomicU64 = AtomicU64::new(1);

    fn temp_dir() -> PathBuf {
        let unique = NEXT_TEST_DIR.fetch_add(1, Ordering::Relaxed);
        let timestamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_nanos();
        let path = std::env::temp_dir().join(format!(
            "aahc-folder-review-{}-{timestamp}-{unique}",
            std::process::id()
        ));
        fs::create_dir_all(&path).unwrap();
        path
    }

    #[test]
    fn pointer_mapping_stays_inside_preview_and_rejects_outside() {
        let rect =
            egui::Rect::from_min_max(egui::Pos2::new(10.0, 20.0), egui::Pos2::new(110.0, 70.0));
        assert_eq!(
            map_pointer_to_image(rect, egui::Pos2::new(10.0, 20.0), (200, 100)),
            Some((0.0, 0.0))
        );
        assert_eq!(
            map_pointer_to_image(rect, egui::Pos2::new(110.1, 70.1), (200, 100)),
            None
        );
        assert_eq!(
            map_pointer_to_image(rect, egui::Pos2::new(110.0, 70.0), (200, 100)),
            Some((199.0, 99.0))
        );
        assert_eq!(
            map_pointer_to_image(rect, egui::Pos2::new(60.0, 45.0), (200, 100)),
            Some((100.0, 50.0))
        );
    }

    #[test]
    fn painting_adds_and_removes_mask_coverage_and_saves_checkpoint() {
        let folder = temp_dir();
        let masks = folder.join("selezioni");
        fs::create_dir_all(&masks).unwrap();
        let source_path = folder.join("subject.png");
        RgbaImage::from_pixel(16, 16, Rgba([80, 100, 120, 255]))
            .save(&source_path)
            .unwrap();
        GrayImage::from_pixel(16, 16, image::Luma([0]))
            .save(masks.join("00000000.png"))
            .unwrap();
        let ctx = Context::default();
        let mut review = FolderBatchReview::from_result(
            &ctx,
            folder.clone(),
            vec![source_path.clone()],
            BTreeMap::new(),
        )
        .unwrap();

        review.brush_size = 6;
        assert!(review.paint_pointer((8.0, 8.0)).unwrap());
        assert!(review.item.as_ref().unwrap().mask.get_pixel(8, 8)[0] > 0);
        review.end_stroke().unwrap();
        review.add_coverage = false;
        assert!(review.paint_pointer((8.0, 8.0)).unwrap());
        review.end_stroke().unwrap();
        let reopened = image::open(masks.join("00000000.png")).unwrap().to_luma8();
        assert_eq!(reopened.get_pixel(8, 8)[0], 0);
        let _ = fs::remove_dir_all(folder);
    }

    #[test]
    fn mismatched_source_and_mask_are_reported_without_painting() {
        let folder = temp_dir();
        let masks = folder.join("selezioni");
        fs::create_dir_all(&masks).unwrap();
        let source_path = folder.join("subject.png");
        RgbaImage::from_pixel(8, 8, Rgba([80, 100, 120, 255]))
            .save(&source_path)
            .unwrap();
        GrayImage::from_pixel(4, 4, image::Luma([0]))
            .save(masks.join("00000000.png"))
            .unwrap();
        let review = FolderBatchReview::from_result(
            &Context::default(),
            folder.clone(),
            vec![source_path],
            BTreeMap::new(),
        )
        .unwrap();
        assert!(review.item.is_none());
        assert!(
            review
                .message
                .contains("Dimensioni immagine e selezione diverse")
        );
        let _ = fs::remove_dir_all(folder);
    }

    #[test]
    fn review_panel_renders_and_pointer_click_paints_the_displayed_preview() {
        let folder = temp_dir();
        let masks = folder.join("selezioni");
        fs::create_dir_all(&masks).unwrap();
        let source_path = folder.join("subject.png");
        RgbaImage::from_pixel(16, 16, Rgba([80, 100, 120, 255]))
            .save(&source_path)
            .unwrap();
        GrayImage::from_pixel(16, 16, image::Luma([0]))
            .save(masks.join("00000000.png"))
            .unwrap();
        let ctx = Context::default();
        let mut review = FolderBatchReview::from_result(
            &ctx,
            folder.clone(),
            vec![source_path],
            BTreeMap::new(),
        )
        .unwrap();
        let mut input = egui::RawInput::default();
        input.screen_rect = Some(egui::Rect::from_min_size(
            egui::Pos2::ZERO,
            egui::Vec2::new(800.0, 600.0),
        ));
        let mut preview_rect = None;
        let mut output = ctx.run_ui_test(input, |ui| {
            preview_rect = review.ui(ui);
        });
        assert!(!output.shapes.is_empty());
        assert!(review.item.is_some());
        output.textures_delta.clear();
        let preview_rect_for_click = preview_rect.expect("review UI should draw the image preview");
        let pointer = preview_rect_for_click.center();
        let mut click_input = egui::RawInput::default();
        click_input.screen_rect = Some(egui::Rect::from_min_size(
            egui::Pos2::ZERO,
            egui::Vec2::new(800.0, 600.0),
        ));
        click_input.events = vec![
            egui::Event::PointerMoved(pointer),
            egui::Event::PointerButton {
                pos: pointer,
                button: egui::PointerButton::Primary,
                pressed: true,
                modifiers: egui::Modifiers::NONE,
            },
            egui::Event::PointerButton {
                pos: pointer,
                button: egui::PointerButton::Primary,
                pressed: false,
                modifiers: egui::Modifiers::NONE,
            },
        ];
        let mut output = ctx.run_ui_test(click_input, |ui| {
            review.ui(ui);
        });
        assert!(review.item.as_ref().unwrap().mask.get_pixel(8, 8)[0] > 0);
        let saved = image::open(masks.join("00000000.png")).unwrap().to_luma8();
        assert!(saved.get_pixel(8, 8)[0] > 0);
        output.textures_delta.clear();
        let _ = fs::remove_dir_all(folder);
    }

    #[test]
    fn selecting_next_item_saves_the_active_mask_before_loading_it() {
        let folder = temp_dir();
        let masks = folder.join("selezioni");
        fs::create_dir_all(&masks).unwrap();
        let first = folder.join("first.png");
        let second = folder.join("second.png");
        RgbaImage::from_pixel(16, 16, Rgba([80, 100, 120, 255]))
            .save(&first)
            .unwrap();
        RgbaImage::from_pixel(16, 16, Rgba([120, 100, 80, 255]))
            .save(&second)
            .unwrap();
        GrayImage::from_pixel(16, 16, image::Luma([0]))
            .save(masks.join("00000000.png"))
            .unwrap();
        GrayImage::from_pixel(16, 16, image::Luma([255]))
            .save(masks.join("00000001.png"))
            .unwrap();
        let ctx = Context::default();
        let mut review = FolderBatchReview::from_result(
            &ctx,
            folder.clone(),
            vec![first, second],
            BTreeMap::new(),
        )
        .unwrap();
        review.brush_size = 6;
        assert!(review.paint_pointer((8.0, 8.0)).unwrap());
        review.select_index(&ctx, 1).unwrap();
        let saved_first = image::open(masks.join("00000000.png")).unwrap().to_luma8();
        assert!(saved_first.get_pixel(8, 8)[0] > 0);
        assert_eq!(review.item.as_ref().unwrap().mask.get_pixel(8, 8)[0], 255);
        let _ = fs::remove_dir_all(folder);
    }
}
