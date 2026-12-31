use super::*;
use localization::translate as tr;
use std::collections::BTreeMap;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
struct Preset {
    antialias: bool,
    auto: bool,
    feather: f32,
    intensity: u8,
    sharpness: u8,
    strength: u8,
    angle: f32,
    radius: f32,
    color: u8,
    alpha: u8,
    use_color: bool,
    use_alpha: bool,
    edge: bool,
}
impl Preset {
    fn capture(v: &ImageView) -> Self {
        Self {
            antialias: v.lasso_antialias,
            auto: v.lasso_auto_feather,
            feather: v.selection_feather_radius,
            intensity: v.selection_feather_intensity,
            sharpness: v.selection_feather_sharpness,
            strength: v.lasso_strength,
            angle: v.lasso_angle_step_degrees,
            radius: v.lasso_magnetic_radius,
            color: v.lasso_magnetic_color_threshold,
            alpha: v.lasso_magnetic_opacity_threshold,
            use_color: v.lasso_magnetic_use_color,
            use_alpha: v.lasso_magnetic_use_opacity,
            edge: v.lasso_magnetic_only_on_edge,
        }
    }
    fn apply(&self, v: &mut ImageView) {
        v.lasso_antialias = self.antialias;
        v.lasso_auto_feather = self.auto;
        v.selection_feather_radius = self.feather.clamp(0., 100.);
        v.selection_feather_intensity = self.intensity.clamp(1, 100);
        v.selection_feather_sharpness = self.sharpness.min(100);
        v.lasso_strength = self.strength.clamp(1, 100);
        v.lasso_angle_step_degrees = self.angle.clamp(1., 90.);
        v.lasso_magnetic_radius = self.radius.clamp(2., 64.);
        v.lasso_magnetic_color_threshold = self.color;
        v.lasso_magnetic_opacity_threshold = self.alpha.min(100);
        v.lasso_magnetic_use_color = self.use_color;
        v.lasso_magnetic_use_opacity = self.use_alpha;
        v.lasso_magnetic_only_on_edge = self.edge;
    }
}
type Entries = BTreeMap<String, Preset>;
#[derive(Default)]
pub(super) struct Library {
    entries: Option<Result<Entries, String>>,
    name: String,
    confirm: Option<(String, bool)>,
    error: String,
}
fn load(path: &Path) -> Result<Entries, String> {
    match std::fs::read(path) {
        Ok(data) => serde_json::from_slice(&data).map_err(|e| e.to_string()),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(Entries::new()),
        Err(e) => Err(e.to_string()),
    }
}
fn save(path: &Path, entries: &Entries) -> Result<(), String> {
    let tmp = path.with_extension(format!("{}.tmp", std::process::id()));
    std::fs::create_dir_all(path.parent().unwrap()).map_err(|e| e.to_string())?;
    let json = serde_json::to_vec_pretty(entries).map_err(|e| e.to_string())?;
    std::fs::write(&tmp, json)
        .and_then(|_| automation_config::replace_file(&tmp, path))
        .map_err(|e| e.to_string())
}
pub(super) fn panel(v: &mut ImageView, ui: &mut egui::Ui) {
    ui.collapsing(tr("PRESET LACCIO"), |ui| {
        let path = automation_config::app_config_path().with_file_name("next_lasso_presets.json");
        let current = Preset::capture(v);
        let lib = &mut v.lasso_library;
        let entries = match lib.entries.get_or_insert_with(|| load(&path)) {
            Ok(e) => e,
            Err(e) => {
                ui.label(e.as_str());
                return;
            }
        };
        let mut chosen = None;
        egui::ComboBox::from_id_salt("lasso-presets")
            .selected_text(if lib.name.is_empty() {
                tr("Preset laccio")
            } else {
                if lib.name == "Default" { tr("Predefinito") } else { lib.name.clone() }
            })
            .show_ui(ui, |ui| {
                if ui.button(tr("Predefinito")).clicked() {
                    chosen = Some(("Default".to_owned(), Preset::capture(&ImageView::default())));
                }
                for (name, p) in entries.iter() {
                    if ui.button(name.as_str()).clicked() {
                        chosen = Some((name.clone(), p.clone()));
                    }
                }
            });
        ui.add(
            egui::TextEdit::singleline(&mut lib.name)
                .hint_text(tr("Nome del preset da salvare"))
                .desired_width(ui.available_width()),
        );
        let key = lib.name.trim().to_owned();
        let mut change = None;
        ui.horizontal_wrapped(|ui| {
            if ui
                .add_enabled(
                    !key.is_empty() && !key.eq_ignore_ascii_case("Default"),
                    egui::Button::new(tr("Salva preset laccio")),
                )
                .clicked()
            {
                if entries.contains_key(&key) {
                    lib.confirm = Some((key.clone(), false));
                } else {
                    change = Some(false);
                    lib.confirm = None;
                }
            }
            if ui
                .add_enabled(entries.contains_key(&key), egui::Button::new(tr("Elimina")))
                .clicked()
            {
                lib.confirm = Some((key.clone(), true));
            }
        });
        if let Some((name, delete)) = lib.confirm.clone() {
            if name != key {
                lib.confirm = None;
            } else {
                ui.horizontal_wrapped(|ui| {
                    ui.label(if delete {
                        tr("Elimina preset")
                    } else {
                        tr("Sostituire il preset?")
                    });
                    if ui.button(tr("Conferma")).clicked() {
                        change = Some(delete);
                    }
                    if ui.button(tr("Annulla")).clicked() {
                        lib.confirm = None;
                    }
                });
            }
        }
        if let Some(delete) = change {
            let mut copy = entries.clone();
            if delete {
                copy.remove(&key);
            } else {
                copy.insert(key, current);
            }
            match save(&path, &copy) {
                Ok(()) => {
                    *entries = copy;
                    lib.error.clear();
                    lib.confirm = None;
                    if delete {
                        lib.name.clear();
                    }
                }
                Err(e) => lib.error = e,
            }
        }
        if !lib.error.is_empty() {
            ui.label(&lib.error);
        }
        if let Some((name, p)) = chosen {
            lib.name = name;
            lib.confirm = None;
            p.apply(v);
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn lasso_preset_round_trip_preserves_feather_and_magnet() {
        let mut view = ImageView::default();
        view.lasso_auto_feather = true;
        view.selection_feather_radius = 3.4;
        view.lasso_magnetic_radius = 24.;
        let preset = Preset::capture(&view);
        let path =
            std::env::temp_dir().join(format!("next-lasso-test-{}.json", std::process::id()));
        save(&path, &Entries::from([("test".into(), preset.clone())])).unwrap();
        let mut other = ImageView::default();
        load(&path).unwrap()["test"].apply(&mut other);
        assert_eq!(Preset::capture(&other), preset);
        let _ = std::fs::remove_file(path);
    }
}
