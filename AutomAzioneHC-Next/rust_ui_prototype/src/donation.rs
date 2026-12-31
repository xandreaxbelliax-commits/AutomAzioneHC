use eframe::egui::{self, Color32, Id, TextureHandle, TextureOptions, Vec2};

const PAYPAL_URL: &str = "https://paypal.me/6Sh6in6";
const DONATION_COPY: &str = concat!(
    "Se AutomAzioneHC ti evita qualche clic o il mouse in sciopero, ",
    "puoi sostenere sviluppo e manutenzione.\n\n",
    "Anche 2 spicci fanno la differenza.\n\n",
    "È facoltativo: puoi continuare senza donare.\n",
    "Niente paywall, niente ricatto cyberpunk."
);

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
            .resizable(false)
            .default_pos(center - Vec2::new(280.0, 155.0))
            .order(egui::Order::Foreground)
            .show(ctx, |ui| {
                ui.set_width(550.0);
                ui.vertical_centered(|ui| {
                    ui.label(egui::RichText::new(tr("Il programma è gratis e open source. Il caffè, purtroppo, no."))
                        .strong().size(17.0).color(Color32::from_rgb(180, 95, 220)));
                });
                ui.add_space(12.0);
                ui.horizontal_top(|ui| {
                    ui.allocate_ui(Vec2::new(340.0, 195.0), |ui| {
                        ui.label(tr(DONATION_COPY));
                    });
                    ui.vertical_centered(|ui| {
                        if let Some(qr) = &self.qr {
                            ui.add(egui::Image::new((qr.id(), Vec2::splat(180.0))));
                        }
                        if ui.link("paypal.me/6Sh6in6").clicked() {
                            visit = true;
                        }
                    });
                });
                ui.separator();
                ui.horizontal(|ui| {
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
}
