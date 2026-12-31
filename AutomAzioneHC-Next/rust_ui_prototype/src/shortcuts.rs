use eframe::egui::{self, Key};
use serde_json::{Map, Value, json};
use std::path::{Path, PathBuf};

const ACTION_COUNT: usize = 21;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action {
    Navigate,
    MoveLayer,
    Brush,
    Lasso,
    Wand,
    Fit,
    Open,
    New,
    Cut,
    Copy,
    Paste,
    Undo,
    Redo,
    Save,
    LassoReplace,
    LassoAdd,
    LassoSubtract,
    SelectAll,
    Deselect,
    InvertSelection,
    Duplicate,
}

impl Action {
    pub const ALL: [Self; ACTION_COUNT] = [
        Self::Navigate,
        Self::MoveLayer,
        Self::Brush,
        Self::Lasso,
        Self::Wand,
        Self::Fit,
        Self::Open,
        Self::New,
        Self::Cut,
        Self::Copy,
        Self::Paste,
        Self::Undo,
        Self::Redo,
        Self::Save,
        Self::LassoReplace,
        Self::LassoAdd,
        Self::LassoSubtract,
        Self::SelectAll,
        Self::Deselect,
        Self::InvertSelection,
        Self::Duplicate,
    ];

    fn index(self) -> usize {
        match self {
            Self::Navigate => 0,
            Self::MoveLayer => 1,
            Self::Brush => 2,
            Self::Lasso => 3,
            Self::Wand => 4,
            Self::Fit => 5,
            Self::Open => 6,
            Self::New => 7,
            Self::Cut => 8,
            Self::Copy => 9,
            Self::Paste => 10,
            Self::Undo => 11,
            Self::Redo => 12,
            Self::Save => 13,
            Self::LassoReplace => 14,
            Self::LassoAdd => 15,
            Self::LassoSubtract => 16,
            Self::SelectAll => 17,
            Self::Deselect => 18,
            Self::InvertSelection => 19,
            Self::Duplicate => 20,
        }
    }

    fn id(self) -> &'static str {
        match self {
            Self::Navigate => "navigate",
            Self::MoveLayer => "move_layer",
            Self::Brush => "brush",
            Self::Lasso => "lasso",
            Self::Wand => "wand",
            Self::Fit => "fit",
            Self::Open => "open",
            Self::New => "new",
            Self::Cut => "cut",
            Self::Copy => "copy",
            Self::Paste => "paste",
            Self::Undo => "undo",
            Self::Redo => "redo",
            Self::Save => "save",
            Self::LassoReplace => "lasso_replace",
            Self::LassoAdd => "lasso_add",
            Self::LassoSubtract => "lasso_subtract",
            Self::SelectAll => "select_all",
            Self::Deselect => "deselect",
            Self::InvertSelection => "invert_selection",
            Self::Duplicate => "duplicate",
        }
    }

    fn label(self) -> &'static str {
        match self {
            Self::Navigate => "Naviga",
            Self::MoveLayer => "Sposta livello",
            Self::Brush => "Pennello",
            Self::Lasso => "Laccio",
            Self::Wand => "Bacchetta",
            Self::Fit => "Adatta vista",
            Self::Open => "Apri",
            Self::New => "Nuovo documento",
            Self::Cut => "Taglia livelli",
            Self::Copy => "Copia livelli",
            Self::Paste => "Incolla livelli",
            Self::Undo => "Annulla modifica",
            Self::Redo => "Ripristina",
            Self::Save => "Salva",
            Self::LassoReplace => "Laccio: sostituisci selezione",
            Self::LassoAdd => "Laccio: aggiungi selezione",
            Self::LassoSubtract => "Laccio: sottrai selezione",
            Self::SelectAll => "Seleziona tutto",
            Self::Deselect => "Deseleziona",
            Self::InvertSelection => "Inverti",
            Self::Duplicate => "Duplica selezionati",
        }
    }

    fn is_command(self) -> bool {
        matches!(
            self,
            Self::Open
                | Self::New
                | Self::Cut
                | Self::Copy
                | Self::Paste
                | Self::Undo
                | Self::Redo
                | Self::Save
                | Self::SelectAll
                | Self::Deselect
                | Self::InvertSelection
                | Self::Duplicate
        )
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Config {
    keys: [Key; ACTION_COUNT],
}

impl Default for Config {
    fn default() -> Self {
        Self {
            keys: [
                Key::H,
                Key::V,
                Key::B,
                Key::L,
                Key::W,
                Key::F,
                Key::O,
                Key::N,
                Key::X,
                Key::C,
                Key::V,
                Key::Z,
                Key::Y,
                Key::S,
                Key::Num1,
                Key::Num2,
                Key::Num3,
                Key::A,
                Key::D,
                Key::I,
                Key::J,
            ],
        }
    }
}

impl Config {
    pub fn load() -> Self {
        let Some(path) = config_path() else {
            return Self::default();
        };
        Self::load_from_path(&path)
    }

    fn load_from_path(path: &Path) -> Self {
        let Ok(data) = std::fs::read_to_string(path) else {
            return Self::default();
        };
        Self::from_value(serde_json::from_str(&data).unwrap_or(Value::Null))
    }

    pub fn save(self) -> Result<(), String> {
        let path =
            config_path().ok_or_else(|| "Percorso impostazioni non disponibile".to_owned())?;
        self.save_to_path(&path)
    }

    fn save_to_path(self, path: &Path) -> Result<(), String> {
        let parent = path
            .parent()
            .ok_or_else(|| "Cartella impostazioni non valida".to_owned())?;
        std::fs::create_dir_all(parent)
            .map_err(|error| format!("Creazione impostazioni non riuscita: {error}"))?;
        let serialized = serde_json::to_string_pretty(&self.to_value())
            .map_err(|error| format!("Salvataggio impostazioni non riuscito: {error}"))?;
        std::fs::write(path, serialized)
            .map_err(|error| format!("Salvataggio impostazioni non riuscito: {error}"))
    }

    fn to_value(self) -> Value {
        let mut data = Map::new();
        for action in Action::ALL {
            data.insert(
                action.id().to_owned(),
                json!(key_name(self.keys[action.index()])),
            );
        }
        Value::Object(data)
    }

    fn from_value(value: Value) -> Self {
        let mut config = Self::default();
        for action in Action::ALL {
            let Some(name) = value.get(action.id()).and_then(Value::as_str) else {
                continue;
            };
            if let Some(key) = parse_key(name) {
                config.keys[action.index()] = key;
            }
        }
        config
    }

    pub fn pressed(self, ctx: &egui::Context, action: Action) -> bool {
        let key = self.keys[action.index()];
        ctx.input(|input| {
            input.events.iter().any(|event| {
                let egui::Event::Key {
                    key: event_key,
                    pressed: true,
                    modifiers,
                    ..
                } = event
                else {
                    return false;
                };
                if *event_key != key {
                    return false;
                }
                let command = modifiers.command || modifiers.ctrl || modifiers.mac_cmd;
                let modified = command || modifiers.shift || modifiers.alt;
                if action.is_command() {
                    command && !modifiers.shift && !modifiers.alt
                } else {
                    !modified
                }
            })
        })
    }

    pub fn display(self, action: Action) -> String {
        let key = key_name(self.keys[action.index()]);
        if action.is_command() {
            format!("Ctrl+{key}")
        } else {
            key.to_owned()
        }
    }

    pub fn tool_labels(self) -> std::collections::HashMap<crate::Tool, String> {
        use crate::Tool;
        [
            (Tool::Navigate, Action::Navigate),
            (Tool::MoveLayer, Action::MoveLayer),
            (Tool::Brush, Action::Brush),
            (Tool::LassoShared, Action::Lasso),
            (Tool::WandShared, Action::Wand),
        ]
        .into_iter()
        .map(|(tool, action)| (tool, self.display(action)))
        .collect()
    }

    pub fn settings_window(&mut self, ctx: &egui::Context, open: &mut bool) -> Option<String> {
        let original = *self;
        let mut edited = *self;
        let mut reset = false;
        egui::Window::new(crate::localization::translate("Comandi rapidi"))
            .id(egui::Id::unique("shortcut-settings"))
            .open(open)
            .resizable(true)
            .default_width(420.0)
            .show(ctx, |ui| {
                crate::localization::label(ui, 
                    "Scegli un tasto per ogni comando. I comandi di documento usano Ctrl.",
                );
                ui.separator();
                egui::ScrollArea::vertical()
                    .max_height(440.0)
                    .show(ui, |ui| {
                        for action in Action::ALL {
                            ui.horizontal_wrapped(|ui| {
                                crate::localization::label(ui, action.label());
                                egui::ComboBox::from_id_salt(("shortcut-key", action.index()))
                                    .selected_text(crate::localization::translate(key_name(
                                        edited.keys[action.index()],
                                    )))
                                    .width(100.0)
                                    .show_ui(ui, |ui| {
                                        for (key, label) in key_options() {
                                            ui.selectable_value(
                                                &mut edited.keys[action.index()],
                                                key,
                                                crate::localization::translate(label),
                                            );
                                        }
                                    });
                            });
                        }
                    });
                ui.separator();
                reset = ui
                    .button(crate::localization::translate("Ripristina predefiniti"))
                    .clicked();
            });
        if reset {
            edited = Self::default();
        }
        if edited == original {
            return None;
        }
        for left in Action::ALL {
            for right in Action::ALL {
                if left.index() < right.index()
                    && edited.keys[left.index()] == edited.keys[right.index()]
                    && left.is_command() == right.is_command()
                {
                    return Some(conflict_message(edited.keys[right.index()],left));
                }
            }
        }
        *self = edited;
        self.save().err()
    }
}

fn conflict_message(key:Key, action:Action)->String{
    let language = crate::localization::current_language();
    let message = crate::localization::translate_for(&language, "Il tasto {key} è già assegnato a «{action}».")
        .replace("{key}", key_name(key))
        .replace("{action}", &crate::localization::translate_for(&language, action.label()));
    crate::localization::display_text(&language, &message)
}

#[test]
fn shortcut_conflicts_use_localized_command_and_literal_key(){
    for (code,_) in crate::localization::supported_languages(){
        crate::localization::set_current_language(&code);
        let text=conflict_message(Key::F7,Action::LassoAdd);
        let logical = crate::localization::translate_for(&code, "Il tasto {key} è già assegnato a «{action}».")
            .replace("{key}", "F7").replace("{action}", &crate::localization::translate_for(&code, Action::LassoAdd.label()));
        assert_eq!(text, crate::localization::display_text(&code, &logical));
        assert!(text.contains("F7"));
        assert!(!text.contains('{'));
        assert_eq!(text.starts_with("Il tasto "),code=="it");
    }
}

fn config_path() -> Option<PathBuf> {
    let root = std::env::var_os("LOCALAPPDATA")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("USERPROFILE").map(PathBuf::from))?;
    Some(root.join("AutomAzioneHC-Next").join("shortcuts.json"))
}

fn key_name(key: Key) -> &'static str {
    match key {
        Key::A => "A",
        Key::B => "B",
        Key::C => "C",
        Key::D => "D",
        Key::E => "E",
        Key::F => "F",
        Key::G => "G",
        Key::H => "H",
        Key::I => "I",
        Key::J => "J",
        Key::K => "K",
        Key::L => "L",
        Key::M => "M",
        Key::N => "N",
        Key::O => "O",
        Key::P => "P",
        Key::Q => "Q",
        Key::R => "R",
        Key::S => "S",
        Key::T => "T",
        Key::U => "U",
        Key::V => "V",
        Key::W => "W",
        Key::X => "X",
        Key::Y => "Y",
        Key::Z => "Z",
        Key::Num0 => "0",
        Key::Num1 => "1",
        Key::Num2 => "2",
        Key::Num3 => "3",
        Key::Num4 => "4",
        Key::Num5 => "5",
        Key::Num6 => "6",
        Key::Num7 => "7",
        Key::Num8 => "8",
        Key::Num9 => "9",
        Key::F1 => "F1",
        Key::F2 => "F2",
        Key::F3 => "F3",
        Key::F4 => "F4",
        Key::F5 => "F5",
        Key::F6 => "F6",
        Key::F7 => "F7",
        Key::F8 => "F8",
        Key::F9 => "F9",
        Key::F10 => "F10",
        Key::F11 => "F11",
        Key::F12 => "F12",
        _ => "?",
    }
}

fn parse_key(name: &str) -> Option<Key> {
    let upper = name.trim().to_ascii_uppercase();
    match upper.as_str() {
        "A" => Some(Key::A),
        "B" => Some(Key::B),
        "C" => Some(Key::C),
        "D" => Some(Key::D),
        "E" => Some(Key::E),
        "F" => Some(Key::F),
        "G" => Some(Key::G),
        "H" => Some(Key::H),
        "I" => Some(Key::I),
        "J" => Some(Key::J),
        "K" => Some(Key::K),
        "L" => Some(Key::L),
        "M" => Some(Key::M),
        "N" => Some(Key::N),
        "O" => Some(Key::O),
        "P" => Some(Key::P),
        "Q" => Some(Key::Q),
        "R" => Some(Key::R),
        "S" => Some(Key::S),
        "T" => Some(Key::T),
        "U" => Some(Key::U),
        "V" => Some(Key::V),
        "W" => Some(Key::W),
        "X" => Some(Key::X),
        "Y" => Some(Key::Y),
        "Z" => Some(Key::Z),
        "0" => Some(Key::Num0),
        "1" => Some(Key::Num1),
        "2" => Some(Key::Num2),
        "3" => Some(Key::Num3),
        "4" => Some(Key::Num4),
        "5" => Some(Key::Num5),
        "6" => Some(Key::Num6),
        "7" => Some(Key::Num7),
        "8" => Some(Key::Num8),
        "9" => Some(Key::Num9),
        "F1" => Some(Key::F1),
        "F2" => Some(Key::F2),
        "F3" => Some(Key::F3),
        "F4" => Some(Key::F4),
        "F5" => Some(Key::F5),
        "F6" => Some(Key::F6),
        "F7" => Some(Key::F7),
        "F8" => Some(Key::F8),
        "F9" => Some(Key::F9),
        "F10" => Some(Key::F10),
        "F11" => Some(Key::F11),
        "F12" => Some(Key::F12),
        _ => None,
    }
}

fn key_options() -> Vec<(Key, &'static str)> {
    [
        (Key::A, "A"),
        (Key::B, "B"),
        (Key::C, "C"),
        (Key::D, "D"),
        (Key::E, "E"),
        (Key::F, "F"),
        (Key::G, "G"),
        (Key::H, "H"),
        (Key::I, "I"),
        (Key::J, "J"),
        (Key::K, "K"),
        (Key::L, "L"),
        (Key::M, "M"),
        (Key::N, "N"),
        (Key::O, "O"),
        (Key::P, "P"),
        (Key::Q, "Q"),
        (Key::R, "R"),
        (Key::S, "S"),
        (Key::T, "T"),
        (Key::U, "U"),
        (Key::V, "V"),
        (Key::W, "W"),
        (Key::X, "X"),
        (Key::Y, "Y"),
        (Key::Z, "Z"),
        (Key::Num0, "0"),
        (Key::Num1, "1"),
        (Key::Num2, "2"),
        (Key::Num3, "3"),
        (Key::Num4, "4"),
        (Key::Num5, "5"),
        (Key::Num6, "6"),
        (Key::Num7, "7"),
        (Key::Num8, "8"),
        (Key::Num9, "9"),
        (Key::F1, "F1"),
        (Key::F2, "F2"),
        (Key::F3, "F3"),
        (Key::F4, "F4"),
        (Key::F5, "F5"),
        (Key::F6, "F6"),
        (Key::F7, "F7"),
        (Key::F8, "F8"),
        (Key::F9, "F9"),
        (Key::F10, "F10"),
        (Key::F11, "F11"),
        (Key::F12, "F12"),
    ]
    .to_vec()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shortcut_defaults_match_existing_bindings() {
        let config = Config::default();
        assert_eq!(config.display(Action::Navigate), "H");
        assert_eq!(config.display(Action::Fit), "F");
        assert_eq!(config.display(Action::Open), "Ctrl+O");
        assert_eq!(config.display(Action::Undo), "Ctrl+Z");
        assert_eq!(config.display(Action::SelectAll), "Ctrl+A");
        assert_eq!(config.display(Action::Deselect), "Ctrl+D");
        assert_eq!(config.display(Action::InvertSelection), "Ctrl+I");
        assert_eq!(config.display(Action::Duplicate), "Ctrl+J");
        assert_eq!(config.display(Action::Redo), "Ctrl+Y");
    }

    #[test]
    fn shortcut_config_persists_and_reloads_from_disk() {
        let path = std::env::temp_dir().join(format!(
            "aahc-shortcuts-test-{}-{}.json",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let config = Config::from_value(json!({"brush":"F8","open":"M","redo":"F12"}));
        config.save_to_path(&path).unwrap();
        assert_eq!(Config::load_from_path(&path), config);
        std::fs::remove_file(path).unwrap();
    }

    #[test]
    fn shortcut_config_round_trips_through_json() {
        let config = Config::from_value(json!({"brush":"F8","open":"M","redo":"F12"}));
        assert_eq!(Config::from_value(config.to_value()), config);
    }

    #[test]
    fn shortcut_key_names_round_trip() {
        for (key, name) in key_options() {
            assert_eq!(parse_key(name), Some(key));
            assert_eq!(key_name(key), name);
        }
    }

    #[test]
    fn shortcut_config_reads_valid_keys_and_ignores_invalid_values() {
        let config = Config::from_value(json!({"brush":"F8","open":"M","redo":"bogus"}));
        assert_eq!(config.display(Action::Brush), "F8");
        assert_eq!(config.display(Action::Open), "Ctrl+M");
        assert_eq!(config.display(Action::Redo), "Ctrl+Y");
    }
}
