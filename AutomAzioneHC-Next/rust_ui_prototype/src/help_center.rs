use eframe::egui;
use serde::Deserialize;
use std::sync::OnceLock;

const HELP_CATALOG_JSON: &str = include_str!("../assets/help_catalog.json");

#[derive(Debug, Deserialize)]
struct HelpCatalog {
    tools: Vec<ToolHelp>,
    shortcuts: Vec<ShortcutHelp>,
}

#[derive(Debug, Deserialize)]
struct ToolHelp {
    name: String,
    summary: String,
    usage: String,
    options: String,
    requirements: String,
}

#[derive(Debug, Deserialize)]
struct ShortcutHelp {
    key: String,
    action: String,
    path: String,
    description: String,
}

static HELP_CATALOG: OnceLock<HelpCatalog> = OnceLock::new();

fn catalog() -> &'static HelpCatalog {
    HELP_CATALOG.get_or_init(|| {
        serde_json::from_str(HELP_CATALOG_JSON).expect("embedded help catalog must be valid JSON")
    })
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum HelpSection {
    #[default]
    Tools,
    Shortcuts,
}

#[derive(Default)]
pub struct HelpCenterState {
    pub open: bool,
    pub section: HelpSection,
    pub query: String,
    selected_tool: String,
}

impl HelpCenterState {
    pub fn open_tools(&mut self) {
        self.section = HelpSection::Tools;
        self.open = true;
    }

    pub fn open_shortcuts(&mut self) {
        self.section = HelpSection::Shortcuts;
        self.open = true;
    }

    pub fn show(&mut self, ctx: &egui::Context) {
        if !self.open {
            return;
        }

        let mut open = self.open;
        egui::Window::new(crate::localization::translate("Guida"))
            .id(egui::Id::unique("next-help-center"))
            .open(&mut open)
            .resizable(true)
            .default_width(760.0)
            .default_height(520.0)
            .show(ctx, |ui| {
                ui.horizontal_wrapped(|ui| {
                    ui.selectable_value(
                        &mut self.section,
                        HelpSection::Tools,
                        crate::localization::translate("Istruzioni strumenti"),
                    );
                    ui.selectable_value(
                        &mut self.section,
                        HelpSection::Shortcuts,
                        crate::localization::translate("Comandi rapidi"),
                    );
                });
                ui.add(
                    egui::TextEdit::singleline(&mut self.query)
                        .hint_text(crate::localization::translate("Cerca"))
                        .desired_width(ui.available_width().min(960.0)),
                );
                ui.separator();

                match self.section {
                    HelpSection::Tools => self.show_tools(ui),
                    HelpSection::Shortcuts => self.show_shortcuts(ui),
                }
            });
        self.open = open;
    }

    fn show_tools(&mut self, ui: &mut egui::Ui) {
        let query = self.query.trim().to_lowercase();
        let matches: Vec<&ToolHelp> = catalog()
            .tools
            .iter()
            .filter(|entry| {
                query.is_empty()
                    || [
                        &entry.name,
                        &entry.summary,
                        &entry.usage,
                        &entry.options,
                        &entry.requirements,
                    ]
                    .into_iter()
                    .any(|value| localized(value).to_lowercase().contains(&query))
            })
            .collect();

        if matches.is_empty() {
            crate::localization::label(ui, "Nessun risultato.");
            return;
        }
        if !matches.iter().any(|entry| entry.name == self.selected_tool) {
            self.selected_tool = matches[0].name.clone();
        }

        let width = ui.available_width().min(960.0);
        let height = ui.available_height().clamp(120.0, 480.0);
        if width < 500.0 {
            self.show_tool_list(ui, &matches, width, (height * 0.32).max(56.0));
            ui.separator();
            self.show_tool_details(ui, &matches, width, (height * 0.62).max(64.0));
        } else {
            let list_width = (width * 0.30).min(230.0);
            let detail_width = (width - list_width - 20.0).max(1.0);
            ui.horizontal_top(|ui| {
                ui.allocate_ui_with_layout(
                    egui::vec2(list_width, height),
                    egui::Layout::top_down(egui::Align::Min),
                    |ui| self.show_tool_list(ui, &matches, list_width, height),
                );
                ui.separator();
                ui.allocate_ui_with_layout(
                    egui::vec2(detail_width, height),
                    egui::Layout::top_down(egui::Align::Min),
                    |ui| self.show_tool_details(ui, &matches, detail_width, height),
                );
            });
        }
    }

    fn show_tool_list(&mut self, ui: &mut egui::Ui, matches: &[&ToolHelp], width: f32, height: f32) {
        egui::ScrollArea::vertical()
            .id_salt("help-tool-list")
            .max_width(width)
            .max_height(height)
            .show(ui, |ui| {
                ui.vertical(|ui| {
                    for entry in matches {
                        if ui.selectable_label(self.selected_tool == entry.name, localized(&entry.name)).clicked() {
                            self.selected_tool.clone_from(&entry.name);
                        }
                    }
                });
            });
    }

    fn show_tool_details(&self, ui: &mut egui::Ui, matches: &[&ToolHelp], width: f32, height: f32) {
        egui::ScrollArea::vertical()
            .id_salt("help-tool-details")
            .max_width(width)
            .max_height(height)
            .auto_shrink([false, false])
            .show(ui, |ui| {
                ui.style_mut().wrap_mode = Some(egui::TextWrapMode::Wrap);
                ui.vertical(|ui| {
                    if let Some(entry) = matches.iter().find(|entry| entry.name == self.selected_tool) {
                        ui.heading(localized(&entry.name));
                        section(ui, "Descrizione", &entry.summary);
                        section(ui, "Uso", &entry.usage);
                        section(ui, "Opzioni", &entry.options);
                        section(ui, "Requisiti", &entry.requirements);
                    }
                });
            });
    }

    fn show_shortcuts(&self, ui: &mut egui::Ui) {
        let query = self.query.trim().to_lowercase();
        let matches: Vec<&ShortcutHelp> = catalog()
            .shortcuts
            .iter()
            .filter(|entry| {
                query.is_empty()
                    || [&entry.key, &entry.action, &entry.path, &entry.description]
                        .into_iter()
                        .any(|value| localized(value).to_lowercase().contains(&query))
            })
            .collect();

        if matches.is_empty() {
            crate::localization::label(ui, "Nessun risultato.");
            return;
        }
        egui::ScrollArea::vertical()
            .id_salt("help-shortcut-table")
            .auto_shrink([false, false])
            .show(ui, |ui| {
                ui.set_min_width(ui.available_width());
                for entry in matches {
                    let width = ui.available_width();
                    ui.group(|ui| {
                        ui.set_width((width - 16.0).max(0.0));
                        ui.add(egui::Label::new(egui::RichText::new(localized(&entry.key)).strong()).wrap());
                        ui.add(egui::Label::new(localized(&entry.action)).wrap());
                        let path = match entry.key.as_str() {
                            "Ctrl+Z" => format!("{} → {}", localized("Modifica"), localized("Annulla modifica")),
                            "Ctrl+Y" => format!("{} → {}", localized("Modifica"), localized("Ripristina ↷").trim_end_matches(" ↷")),
                            _ => localized(&entry.path),
                        };
                        ui.add(egui::Label::new(path).wrap());
                        crate::localization::label(ui, &entry.description);
                    });
                    ui.add_space(4.0);
                }
            });
    }
}

fn localized(text: &str) -> String {
    crate::localization::translate(text)
}

fn section(ui: &mut egui::Ui, label: &str, body: &str) {
    ui.add_space(8.0);
    ui.strong(crate::localization::translate(label));
    crate::localization::label(ui, body);
}

#[cfg(test)]
mod tests {
    use crate::TestUi;
    use super::*;

    #[test]
    fn embedded_help_catalog_has_all_maintained_entries() {
        let catalog = catalog();
        assert_eq!(catalog.tools.len(), 24);
        assert_eq!(catalog.shortcuts.len(), 34);
        assert!(catalog.tools.iter().any(|entry| entry.name == "Pennello"));
        assert!(catalog.shortcuts.iter().any(|entry| entry.key == "Ctrl+Z"));
    }

    #[test]
    fn all_help_text_has_a_catalog_entry_for_every_non_italian_language() {
        for (language, _) in crate::localization::supported_languages() {
            if language == "it" {
                continue;
            }
            for label in ["Descrizione", "Uso", "Opzioni", "Requisiti"] {
                assert!(crate::localization::has_translation_for(&language, label),
                    "missing {language} help heading: {label}");
            }
            for entry in &catalog().tools {
                for text in [
                    &entry.name,
                    &entry.summary,
                    &entry.usage,
                    &entry.options,
                    &entry.requirements,
                ] {
                    assert!(
                        crate::localization::has_translation_for(&language, text),
                        "missing {language} help translation: {text}"
                    );
                }
            }
            for entry in &catalog().shortcuts {
                for text in [&entry.action, &entry.path, &entry.description] {
                    assert!(
                        crate::localization::has_translation_for(&language, text),
                        "missing {language} shortcut translation: {text}"
                    );
                }
            }
        }
    }

    #[test]
    fn help_window_renders_tools_and_shortcuts() {
        std::thread::Builder::new()
            .stack_size(16 * 1024 * 1024)
            .spawn(|| {
                let context = egui::Context::default();
                let mut state = HelpCenterState::default();
                for section in [HelpSection::Tools, HelpSection::Shortcuts] {
                    state.open = true;
                    state.section = section;
                    let mut output = context.run_ui_test(
                        egui::RawInput {
                            screen_rect: Some(egui::Rect::from_min_size(
                                egui::Pos2::ZERO,
                                egui::vec2(1280.0, 900.0),
                            )),
                            ..Default::default()
                        },
                        |ui| state.show(ui.ctx()),
                    );
                    assert!(!output.shapes.is_empty());
                    output.textures_delta.clear();
                }
            })
            .expect("help UI test thread should start")
            .join()
            .expect("help UI sections should render without panicking");
    }

    #[test]
    fn opening_each_help_section_keeps_the_window_open() {
        let mut state = HelpCenterState::default();
        state.open_tools();
        assert!(state.open);
        assert_eq!(state.section, HelpSection::Tools);
        state.open_shortcuts();
        assert!(state.open);
        assert_eq!(state.section, HelpSection::Shortcuts);
    }

    #[test]
    fn tool_help_stays_inside_narrow_and_wide_panels() {
        std::thread::Builder::new()
            .stack_size(16 * 1024 * 1024)
            .spawn(|| {
                for width in [380.0, 760.0, 1200.0] {
                    let ctx = egui::Context::default();
                    let mut state = HelpCenterState::default();
                    for _ in 0..3 {
                        let mut output = ctx.run_ui_test(
                            egui::RawInput {
                                screen_rect: Some(egui::Rect::from_min_size(
                                    egui::Pos2::ZERO, egui::vec2(width + 32.0, 900.0),
                                )),
                                ..Default::default()
                            },
                            |ui| {
                                ui.set_width(width);
                                let left = ui.min_rect().left();
                                state.show_tools(ui);
                                assert!(ui.min_rect().right() <= left + width + 2.0);
                            },
                        );
                        output.textures_delta.clear();
                    }
                    assert!(!state.selected_tool.is_empty());
                }
            })
            .expect("help layout test thread")
            .join()
            .expect("help content must fit its available width");
    }
}
