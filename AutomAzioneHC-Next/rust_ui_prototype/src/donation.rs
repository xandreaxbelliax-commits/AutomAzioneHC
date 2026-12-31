use eframe::egui::{self, Align, Color32, Id, Layout, Rect, TextureHandle, TextureOptions, Vec2};

const PAYPAL_URL: &str = "https://paypal.me/6Sh6in6";
const DONATION_COPY: &str = concat!(
    "Se AutomAzioneHC ti evita qualche clic o il mouse in sciopero, ",
    "puoi sostenere sviluppo e manutenzione.\n\n",
    "Anche 2 spicci fanno la differenza.\n\n",
    "È facoltativo: puoi continuare senza donare.\n",
    "Niente paywall, niente ricatto cyberpunk."
);

fn donation_content(ui: &mut egui::Ui, qr: Option<&TextureHandle>, visit: &mut bool) -> (Rect, Rect) {
    let tr = crate::localization::translate;
    let width = ui.available_width();
    let qr_size = width.min(180.0).max(1.0);
    let gap = ui.spacing().item_spacing.x + 8.0;
    let draw_qr = |ui: &mut egui::Ui, visit: &mut bool| {
        ui.vertical_centered(|ui| {
            if let Some(qr) = qr {
                ui.add(egui::Image::new((qr.id(), Vec2::splat(qr_size))));
            }
            if ui.link("paypal.me/6Sh6in6").clicked() {
                *visit = true;
            }
        }).response.rect
    };
    if width >= 480.0 {
        let text_width = width - qr_size - gap;
        ui.horizontal_top(|ui| {
            let text = ui.allocate_ui_with_layout(Vec2::new(text_width, 0.0), Layout::top_down(Align::Min), |ui| {
                ui.set_width(text_width);
                ui.add(egui::Label::new(tr(DONATION_COPY)).wrap());
            }).response.rect;
            ui.add_space(8.0);
            let image = ui.allocate_ui_with_layout(Vec2::new(qr_size, 0.0), Layout::top_down(Align::Center), |ui| {
                ui.set_width(qr_size);
                draw_qr(ui, visit);
            }).response.rect;
            (text, image)
        }).inner
    } else {
        let text = ui.add(egui::Label::new(tr(DONATION_COPY)).wrap()).rect;
        ui.add_space(10.0);
        let image = draw_qr(ui, visit);
        (text, image)
    }
}

#[derive(Default)]
pub struct DonationDialog {
    open: bool,
    qr: Option<TextureHandle>,
    error: Option<String>,
}

impl DonationDialog {
    pub fn open(&mut self) {
        self.open = true;
        self.error = None;
    }

    pub fn show(&mut self, ctx: &egui::Context) {
        if !self.open {
            return;
        }
        if self.qr.is_none() {
            if let Ok(image) = image::load_from_memory(include_bytes!("../assets/donation-qr.png")) {
                let rgba = image.to_rgba8();
                self.qr = Some(ctx.load_texture(
                    "automazionehc-donation-qr",
                    egui::ColorImage::from_rgba_unmultiplied(
                        [rgba.width() as usize, rgba.height() as usize],
                        rgba.as_raw(),
                    ),
                    TextureOptions::LINEAR,
                ));
            }
        }
        let tr = crate::localization::translate;
        let mut open = self.open;
        let mut close = false;
        let mut visit = false;
        let center = ctx.viewport_rect().center();
        egui::Window::new(tr("Sostieni AutomAzioneHC"))
            .id(Id::new("next.donation"))
            .open(&mut open)
            .collapsible(false)
            .resizable(true)
            .default_width(600.0)
            .min_width(300.0)
            .default_pos(center - Vec2::new(300.0, 170.0))
            .order(egui::Order::Foreground)
            .show(ctx, |ui| {
                ui.vertical_centered(|ui| {
                    ui.add(egui::Label::new(egui::RichText::new(tr("Il programma è gratis e open source. Il caffè, purtroppo, no."))
                        .strong().size(17.0).color(Color32::from_rgb(180, 95, 220))).wrap());
                });
                ui.add_space(12.0);
                donation_content(ui, self.qr.as_ref(), &mut visit);
                ui.separator();
                ui.horizontal_wrapped(|ui| {
                    if ui.button(tr("Chiudi")).clicked() {
                        close = true;
                    }
                    if ui.button(tr("Dona con PayPal")).clicked() {
                        visit = true;
                    }
                });
                if let Some(error) = &self.error {
                    ui.colored_label(Color32::LIGHT_RED, error);
                }
            });
        if visit {
            self.error = crate::external_link::open(ctx, PAYPAL_URL).err();
        }
        if close || ctx.input(|i| i.key_pressed(egui::Key::Escape)) {
            open = false;
        }
        self.open = open;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn donation_dialog_opens_and_loads_qr_without_visiting_paypal() {
        let ctx = egui::Context::default();
        let mut dialog = DonationDialog::default();
        dialog.open();
        let _ = ctx.run_ui(egui::RawInput::default(), |ui| dialog.show(ui.ctx()));
        assert!(dialog.open);
        assert!(dialog.qr.is_some());
        assert!(dialog.error.is_none());
    }

    #[test]
    fn donation_text_and_qr_do_not_overlap_in_any_language() {
        let previous = crate::localization::current_language();
        for (language, _) in crate::localization::supported_languages() {
            assert!(crate::localization::set_current_language(&language));
            for width in [300.0_f32, 479.0, 480.0, 600.0] {
                let ctx = egui::Context::default();
                let qr = ctx.load_texture(
                    "test-qr",
                    egui::ColorImage::filled([1, 1], Color32::WHITE),
                    TextureOptions::LINEAR,
                );
                let _ = ctx.run_ui(egui::RawInput::default(), |ui| {
                    ui.allocate_ui_with_layout(Vec2::new(width, 0.0), Layout::top_down(Align::Min), |ui| {
                        ui.set_width(width);
                        let (text, image) = donation_content(ui, Some(&qr), &mut false);
                        assert!(!text.intersects(image), "{language} at {width}: {text:?} {image:?}");
                    });
                });
            }
        }
        crate::localization::set_current_language(&previous);
    }
}
