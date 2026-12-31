use super::*;
use localization::translate as tr;
use std::collections::BTreeMap;

const PRESETS: &[(&str, &[u32])] = &[
    ("Primo piano → trasparente", &[]),
    ("Tramonto", &[0x35185f, 0xdf3977, 0xffab52, 0xfff1ac]),
    ("Oceano", &[0x081844, 0x1568bb, 0x28d7cc]),
    ("Bosco", &[0x123927, 0x479542, 0xd2dd70]),
    ("Neon", &[0x04e6ff, 0x8126bf, 0xff2685]),
    (
        "Arcobaleno",
        &[0xff3030, 0xff9922, 0xffff33, 0x24c653, 0x2585ff, 0x8328cd],
    ),
    ("Bianco e nero", &[0xffffff, 0]),
];
const MODES: &[(GradientMode, &str)] = &[
    (GradientMode::Linear, "Lineare"),
    (GradientMode::Radial, "Circolare"),
    (GradientMode::Reflected, "Riflessa"),
    (GradientMode::Diamond, "Diamante"),
    (GradientMode::Angular, "Angolare"),
];

#[derive(Clone, PartialEq, serde::Serialize, serde::Deserialize)]
struct Preset {
    colors: Vec<FillStop>,
    alpha: Vec<GradientOpacityStop>,
    mode: GradientMode,
    angle: f32,
    opacity: f32,
}
impl Preset {
    fn capture(f: &FillToolState) -> Self {
        let mut p = Self {
            colors: f.gradient_stops.clone(),
            alpha: f.gradient_opacity_stops.clone(),
            mode: f.gradient_mode,
            angle: f.gradient_angle_degrees,
            opacity: f.gradient_opacity,
        };
        p.colors.sort_by(|a, b| a.position.total_cmp(&b.position));
        p.alpha.sort_by(|a, b| a.position.total_cmp(&b.position));
        p
    }
    fn preview(&self, w: usize, h: usize, bar: bool) -> egui::ColorImage {
        let geo = fill_engine::GradientGeometry::new(self.mode, self.angle);
        let mut pixels = Vec::with_capacity(w * h);
        for y in 0..h {
            for x in 0..w {
                let t = if bar {
                    x as f32 / (w - 1) as f32
                } else {
                    geo.position_in_bounds(x as f32, y as f32, w as u32, h as u32)
                };
                let rgb = fill_engine::sample_stops(&self.colors, t);
                let a = fill_engine::gradient_opacity(&self.alpha, t).unwrap_or(1.)
                    * if bar { 1. } else { self.opacity };
                let bg = if (x / 7 + y / 7) % 2 == 0 { 182. } else { 230. };
                let mix = |v: u8| (v as f32 * a + bg * (1. - a)).round() as u8;
                pixels.push(Color32::from_rgb(mix(rgb[0]), mix(rgb[1]), mix(rgb[2])));
            }
        }
        egui::ColorImage::new([w, h], pixels)
    }
}
type Library = BTreeMap<String, Preset>;
fn path() -> PathBuf {
    automation_config::app_config_path().with_file_name("next_fill_gradients.json")
}
fn load() -> Result<Library, String> {
    let bytes = match std::fs::read(path()) {
        Ok(b) => b,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Ok(Library::new()),
        Err(e) => return Err(e.to_string()),
    };
    let lib: Library = serde_json::from_slice(&bytes).map_err(|e| e.to_string())?;
    if lib
        .values()
        .any(|p| !(2..=16).contains(&p.colors.len()) || !(2..=16).contains(&p.alpha.len()))
    {
        return Err("Preset non valido".into());
    }
    Ok(lib)
}
fn save(lib: &Library) -> Result<(), String> {
    let dest = path();
    let tmp = dest.with_extension(format!("{}.tmp", std::process::id()));
    std::fs::create_dir_all(dest.parent().unwrap()).map_err(|e| e.to_string())?;
    let data = serde_json::to_vec_pretty(lib).map_err(|e| e.to_string())?;
    std::fs::write(&tmp, data)
        .and_then(|_| automation_config::replace_file(&tmp, &dest))
        .map_err(|e| e.to_string())
}
#[derive(Default)]
pub(super) struct Editor {
    pub(super) drag_start: Option<Pos2>,
    name: String,
    input: String,
    library: Option<Result<Library, String>>,
    alpha: bool,
    index: usize,
    cache: Option<(Preset, usize, TextureHandle, TextureHandle)>,
    confirm: Option<String>,
}
impl FillToolState {
    fn preset(&mut self, name: &str, fg: Color32) {
        if let Some((_, colors)) = PRESETS.iter().find(|p| p.0 == name) {
            let n = colors.len().max(2);
            self.gradient_stops = (0..n)
                .map(|i| {
                    let [r, g, b, _] = fg.to_array();
                    let color = colors.get(i).map_or([r, g, b, 255], |x| {
                        let [_, r, g, b] = x.to_be_bytes();
                        [r, g, b, 255]
                    });
                    FillStop {
                        position: ((100 * i) as f32 / (n - 1) as f32).round() / 100.,
                        color,
                    }
                })
                .collect();
            self.gradient_opacity_stops = vec![
                GradientOpacityStop {
                    position: 0.,
                    opacity: 1.,
                },
                GradientOpacityStop {
                    position: 1.,
                    opacity: if colors.is_empty() { 0. } else { 1. },
                },
            ];
        } else if let Some(Ok(lib)) = &self.editor.library {
            let Some(p) = lib.get(name) else { return };
            self.gradient_stops = p.colors.clone();
            self.gradient_opacity_stops = p.alpha.clone();
            self.gradient_mode = p.mode;
            self.gradient_angle_degrees = p.angle;
            self.gradient_opacity = p.opacity;
        }
        self.editor.name = name.into();
        self.editor.index = 0;
        self.editor.alpha = false;
        self.editor.confirm = None;
    }
    fn stops_ui(&mut self, ui: &mut egui::Ui, p: &Preset) {
        let width = ui.available_width().max(32.);
        let w = width.round().clamp(32., 1024.) as usize;
        if self
            .editor
            .cache
            .as_ref()
            .is_none_or(|(old, size, ..)| old != p || *size != w)
        {
            let tex = |bar| {
                ui.ctx().load_texture(
                    "fill-gradient",
                    p.preview(w, if bar { 32 } else { 70 }, bar),
                    TextureOptions::LINEAR,
                )
            };
            self.editor.cache = Some((p.clone(), w, tex(false), tex(true)));
        }
        let (_, _, preview, bar) = self.editor.cache.as_ref().unwrap();
        ui.image((preview.id(), Vec2::new(width, 70.)));
        ui.label(tr("Opacità sopra · Colori sotto"));
        let (rect, res) =
            ui.allocate_exact_size(Vec2::new(width, 68.), egui::Sense::click_and_drag());
        let strip = rect.shrink2(Vec2::new(8., 18.));
        ui.painter().image(
            bar.id(),
            strip,
            Rect::from_min_max(Pos2::ZERO, Pos2::new(1., 1.)),
            Color32::WHITE,
        );
        let x = |t: f32| strip.left() + strip.width() * t;
        let ed = &mut self.editor;
        if res.is_pointer_button_down_on() || res.clicked() {
            if let Some(pos) = res.interact_pointer_pos() {
                let t = ((pos.x - strip.left()) / strip.width()).clamp(0., 1.);
                if ui.input(|i| i.pointer.primary_pressed()) || res.clicked() {
                    ed.alpha = pos.y < strip.center().y;
                    let nearest = |points: Vec<f32>| {
                        points
                            .iter()
                            .enumerate()
                            .min_by(|a, b| (*a.1 - t).abs().total_cmp(&(*b.1 - t).abs()))
                            .map(|(i, v)| (i, (x(*v) - pos.x).abs()))
                            .unwrap()
                    };
                    if ed.alpha {
                        let a = &mut self.gradient_opacity_stops;
                        let (i, d) = nearest(a.iter().map(|s| s.position).collect());
                        ed.index = if d > 8. && a.len() < 16 {
                            a.push(GradientOpacityStop {
                                position: t,
                                opacity: fill_engine::gradient_opacity(&p.alpha, t).unwrap_or(1.),
                            });
                            a.len() - 1
                        } else {
                            i
                        };
                    } else {
                        let c = &mut self.gradient_stops;
                        let (i, d) = nearest(c.iter().map(|s| s.position).collect());
                        ed.index = if d > 8. && c.len() < 16 {
                            c.push(FillStop {
                                position: t,
                                color: fill_engine::sample_stops(&p.colors, t),
                            });
                            c.len() - 1
                        } else {
                            i
                        };
                    }
                }
                if res.dragged() {
                    if ed.alpha {
                        self.gradient_opacity_stops[ed.index].position = t
                    } else {
                        self.gradient_stops[ed.index].position = t
                    }
                }
            }
        }
        for alpha in [true, false] {
            let n = if alpha {
                self.gradient_opacity_stops.len()
            } else {
                self.gradient_stops.len()
            };
            for i in 0..n {
                let (t, col, y) = if alpha {
                    let s = self.gradient_opacity_stops[i];
                    (
                        s.position,
                        Color32::from_gray((255. * s.opacity) as u8),
                        strip.top() - 9.,
                    )
                } else {
                    let s = self.gradient_stops[i];
                    let [r, g, b, _] = s.color;
                    (s.position, Color32::from_rgb(r, g, b), strip.bottom() + 9.)
                };
                let r = Rect::from_center_size(Pos2::new(x(t), y), Vec2::splat(14.));
                ui.painter().rect_filled(
                    r,
                    2.,
                    if ed.alpha == alpha && ed.index == i {
                        Color32::from_rgb(0, 225, 255)
                    } else {
                        Color32::WHITE
                    },
                );
                ui.painter().rect_filled(r.shrink(2.), 1., col);
            }
        }
        ui.horizontal_wrapped(|ui| {
            if !ed.alpha {
                let s = &mut self.gradient_stops[ed.index];
                let mut rgb = [s.color[0], s.color[1], s.color[2]];
                if ui.color_edit_button_srgb(&mut rgb).changed() {
                    s.color[..3].copy_from_slice(&rgb);
                }
            }
            let n = if ed.alpha {
                self.gradient_opacity_stops.len()
            } else {
                self.gradient_stops.len()
            };
            if ui
                .add_enabled(n > 2, egui::Button::new(tr("Elimina punto")))
                .clicked()
            {
                if ed.alpha {
                    self.gradient_opacity_stops.remove(ed.index);
                } else {
                    self.gradient_stops.remove(ed.index);
                }
                ed.index = 0;
            }
            if ui.button(tr("Inverti")).clicked() {
                for s in &mut self.gradient_stops {
                    s.position = 1. - s.position;
                }
                for s in &mut self.gradient_opacity_stops {
                    s.position = 1. - s.position;
                }
            }
        });
        percent(
            ui,
            "Posizione %",
            if ed.alpha {
                &mut self.gradient_opacity_stops[ed.index].position
            } else {
                &mut self.gradient_stops[ed.index].position
            },
        );
        if ed.alpha {
            percent(
                ui,
                "Opacità %",
                &mut self.gradient_opacity_stops[ed.index].opacity,
            );
        }
        percent(ui, "Totale %", &mut self.gradient_opacity);
    }
    pub(super) fn gradient_ui(&mut self, ui: &mut egui::Ui, fg: Color32) {
        if self.editor.name.is_empty() {
            self.preset(PRESETS[0].0, fg);
        }
        let lib = self.editor.library.get_or_insert_with(load);
        let mut choice = None;
        egui::ComboBox::from_id_salt("fill.preset")
            .width(ui.available_width())
            .selected_text(tr(&self.editor.name))
            .show_ui(ui, |ui| {
                for (name, _) in PRESETS {
                    if ui
                        .selectable_label(self.editor.name == *name, tr(name))
                        .clicked()
                    {
                        choice = Some(name.to_string());
                    }
                }
                if let Ok(saved) = lib {
                    for name in saved.keys() {
                        if ui
                            .selectable_label(self.editor.name == *name, name)
                            .clicked()
                        {
                            choice = Some(name.clone());
                        }
                    }
                }
            });
        if let Some(name) = choice {
            self.preset(&name, fg);
        }
        ui.horizontal_wrapped(|ui| {
            egui::ComboBox::from_id_salt("fill.mode")
                .selected_text(tr(MODES
                    .iter()
                    .find(|m| m.0 == self.gradient_mode)
                    .unwrap()
                    .1))
                .show_ui(ui, |ui| {
                    for &(mode, label) in MODES {
                        ui.selectable_value(&mut self.gradient_mode, mode, tr(label));
                    }
                });
            ui.label(tr("Angolo °"));
            ui.add(egui::DragValue::new(&mut self.gradient_angle_degrees).range(0.0..=360.0));
        });
        self.stops_ui(ui, &Preset::capture(self));
        let current = Preset::capture(self);
        let ed = &mut self.editor;
        let Some(Ok(lib)) = &mut ed.library else {
            if let Some(Err(e)) = &ed.library {
                ui.label(e.as_str());
            }
            return;
        };
        ui.add(
            egui::TextEdit::singleline(&mut ed.input)
                .hint_text(tr("Nome"))
                .desired_width(ui.available_width()),
        );
        let name = ed.input.trim().to_owned();
        let mut change = None;
        ui.horizontal_wrapped(|ui| {
            if ui
                .add_enabled(
                    !name.is_empty() && !PRESETS.iter().any(|x| tr(x.0) == name || x.0 == name),
                    egui::Button::new(tr("Salva combinazione…")),
                )
                .clicked()
            {
                if lib.contains_key(&name) {
                    ed.confirm = Some(name.clone());
                } else {
                    change = Some(Some(name.clone()));
                }
            }
            if ui
                .add_enabled(
                    lib.contains_key(&ed.name),
                    egui::Button::new(tr("Elimina preset")),
                )
                .clicked()
            {
                ed.confirm = Some(String::new());
            }
        });
        if let Some(key) = ed.confirm.clone() {
            ui.label(if key.is_empty() {
                format!("{} {}", tr("Elimina preset"), ed.name)
            } else {
                format!("{} {}", tr("Sostituire il preset?"), key)
            });
            ui.horizontal(|ui| {
                if ui.button(tr("Conferma")).clicked() {
                    change = Some((!key.is_empty()).then_some(key));
                }
                if ui.button(tr("Annulla")).clicked() {
                    ed.confirm = None;
                }
            });
        }
        if let Some(key) = change {
            let mut next = lib.clone();
            if let Some(k) = &key {
                next.insert(k.clone(), current);
            } else {
                next.remove(&ed.name);
            }
            match save(&next) {
                Ok(()) => {
                    *lib = next;
                    ed.name = key.unwrap_or_else(|| tr("Personalizzato"));
                    ed.input.clear();
                    ed.confirm = None;
                }
                Err(e) => {
                    ui.label(e);
                }
            }
        }
        ui.small(tr("Clic sopra o sotto per aggiungere un punto. Trascina sul foglio per direzione e lunghezza o raggio."));
    }
}
pub(super) fn popup<'a>(window: egui::Window<'a>, ctx: &egui::Context) -> egui::Window<'a> {
    let size = ctx.content_rect().size();
    window.default_size([320.0, 420.0])
        .max_width((size.x - 40.0).clamp(140.0, 480.0))
        .max_height((size.y - 70.0).clamp(120.0, 540.0))
        .vscroll(true)
}

pub(super) fn percent(ui: &mut egui::Ui, label: &str, value: &mut f32) {
    let mut v = *value * 100.;
    // Keep the numeric field out of the slider's width calculation.
    ui.horizontal_wrapped(|ui| {
        ui.label(tr(label));
        if ui.add(egui::DragValue::new(&mut v).range(0.0..=100.0)
            .speed(1.0).max_decimals(0)).changed() {
            *value = v / 100.;
        }
    });
    ui.scope(|ui| {
        ui.spacing_mut().slider_width = (ui.available_width()-2.0).clamp(32.0, 478.0);
        if ui.add(egui::Slider::new(&mut v, 0.0..=100.0).integer().show_value(false)).changed() {
            *value = v / 100.;
        }
    });
}

#[cfg(test)]
mod tests {
    use crate::TestUi;
    use super::*;
    #[test]
    fn fill_presets_match_foreground_and_round_trip() {
        let mut f = FillToolState::default();
        for (name, _) in PRESETS {
            f.preset(name, Color32::RED);
            let p = Preset::capture(&f);
            assert!(p.colors.len() >= 2);
            let bytes = serde_json::to_vec(&p).unwrap();
            assert!(serde_json::from_slice::<Preset>(&bytes).unwrap() == p);
            if *name == PRESETS[0].0 {
                assert_eq!(p.colors[0].color, [255, 0, 0, 255]);
                assert_eq!(p.alpha[1].opacity, 0.);
            }
            for &(mode, _) in MODES {
                f.gradient_mode = mode;
                assert_eq!(
                    Preset::capture(&f).preview(64, 32, false).pixels().len(),
                    2048
                );
            }
        }
    }
    #[test]
    fn fill_popup_stays_compact_over_repeated_frames() {
        let ctx = egui::Context::default();
        let mut f = FillToolState::default();
        let mut width = 0.0;
        for frame in 0..90 {
            let _ = ctx.run_ui_test(egui::RawInput {
                screen_rect: Some(Rect::from_min_size(Pos2::ZERO, Vec2::new(1920.,1080.))),
                ..Default::default()
            }, |ui| {
                let w = popup(egui::Window::new("Opzioni strumento").collapsible(false),ui.ctx())
                    .show(ui.ctx(),|ui| {
                        ui.add_sized([ui.available_width(),32.],egui::Button::new("Riempi la selezione"));
                        if (30..60).contains(&frame) {
                            f.gradient_ui(ui,Color32::RED);
                        } else {
                            percent(ui,"Opacità %",&mut f.gradient_opacity);
                        }
                    }).unwrap();
                width = w.response.rect.width();
            });
            assert!(width < 400.0, "frame {frame}: width {width}");
        }
    }

    #[test]
    fn fill_panel_renders_in_narrow_and_wide_docks() {
        let ctx = egui::Context::default();
        let mut f = FillToolState::default();
        for width in [180., 340., 540.] {
            let _ = ctx.run_ui_test(
                egui::RawInput {
                    screen_rect: Some(Rect::from_min_size(Pos2::ZERO, Vec2::new(width, 900.))),
                    ..Default::default()
                },
                |ctx| {
                    egui::CentralPanel::default().show(ctx, |ui| {
                        f.gradient_ui(ui, Color32::RED);
                    });
                },
            );
        }
    }
    #[test]
    fn fill_selection_spans_disconnected_colors_and_drag_sets_length() {
        let ctx = egui::Context::default();
        let mut image = ImageView::blank("Fill", 5, 1, &ctx).unwrap();
        let original = image::RgbaImage::from_fn(5, 1, |x, _| image::Rgba([x as u8, 0, 0, 255]));
        image.asset.as_mut().unwrap().pixels = Arc::new(original.clone());
        image.selection_mask = Some(Arc::new(
            image::GrayImage::from_raw(5, 1, vec![255, 0, 128, 255, 255]).unwrap(),
        ));
        let mut f = FillToolState::default();
        let mut visible = true;
        assert!(
            image
                .fill_region(&ctx, visible, None, None, Color32::RED, &f, 1.)
                .unwrap()
        );
        let out = &image.asset.as_ref().unwrap().pixels;
        assert_eq!(out.get_pixel(4, 0)[0], 255);
        assert_eq!(out.get_pixel(1, 0)[0], 1);
        assert!((127..=130).contains(&out.get_pixel(2, 0)[0]));
        assert!(image.undo_layer_edit(&mut visible));
        assert_eq!(*image.asset.as_ref().unwrap().pixels, original);
        image.selection_mask = None;
        f.gradient_enabled = true;
        f.preset(PRESETS[0].0, Color32::RED);
        assert!(
            image
                .fill_region(
                    &ctx,
                    visible,
                    Some(Pos2::ZERO),
                    Some(Pos2::new(2., 0.)),
                    Color32::RED,
                    &f,
                    1.
                )
                .unwrap()
        );
        let out = &image.asset.as_ref().unwrap().pixels;
        assert_eq!(out.get_pixel(0, 0)[0], 255);
        assert_eq!(out.get_pixel(2, 0)[0], 2);
    }
}
