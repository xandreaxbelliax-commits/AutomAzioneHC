use serde_json::{Value, json};
use std::{
    cell::RefCell,
    collections::HashMap,
    path::{Path, PathBuf},
    sync::OnceLock,
};

const CATALOG_JSON: &str = include_str!("../assets/localization_catalog.json");
const DEFAULT_LANGUAGE: &str = "en";

static CATALOG: OnceLock<Value> = OnceLock::new();
thread_local! {
    static CURRENT_LANGUAGE: RefCell<String> = RefCell::new(DEFAULT_LANGUAGE.to_owned());
    static RTL_LINES: RefCell<HashMap<(String, String, u32, String, u32), Vec<String>>> = RefCell::new(HashMap::new());
    // UI labels are translated on every frame. Cache misses as well as hits so
    // untranslated labels do not repeatedly scan and sort dynamic templates.
    static TRANSLATION_CACHE: RefCell<HashMap<String, HashMap<String, String>>> = RefCell::new(HashMap::new());
}

fn catalog() -> &'static Value {
    CATALOG.get_or_init(|| {
        serde_json::from_str(CATALOG_JSON)
            .expect("embedded localization catalog must be valid JSON")
    })
}

pub fn supported_languages() -> Vec<(String, String)> {
    catalog()
        .get("languages")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter_map(|row| {
            Some((
                row.get("code")?.as_str()?.to_owned(),
                row.get("name")?.as_str()?.to_owned(),
            ))
        })
        .collect()
}

pub fn is_supported_language(code: &str) -> bool {
    catalog()
        .get("languages")
        .and_then(Value::as_array)
        .is_some_and(|rows| {
            rows.iter()
                .any(|row| row.get("code").and_then(Value::as_str) == Some(code))
        })
}

pub fn current_language() -> String {
    CURRENT_LANGUAGE.with(|language| language.borrow().clone())
}

pub fn set_current_language(code: &str) -> bool {
    if !is_supported_language(code) {
        return false;
    }
    CURRENT_LANGUAGE.with(|language| {
        *language.borrow_mut() = code.to_owned();
    });
    true
}

pub fn is_rtl(code: &str) -> bool {
    catalog()
        .get("rtl")
        .and_then(Value::as_array)
        .is_some_and(|rows| rows.iter().any(|row| row.as_str() == Some(code)))
}

pub fn translate(key: &str) -> String {
    CURRENT_LANGUAGE.with(|language| {
        let language = language.borrow();
        display_text(&language, &translate_for(&language, key))
    })
}

pub fn translate_for(language: &str, key: &str) -> String {
    if language == "it" {
        return key.to_owned();
    }
    if let Some(result) = TRANSLATION_CACHE.with(|cache| {
        cache.borrow().get(language).and_then(|entries| entries.get(key)).cloned()
    }) {
        return result;
    }
    let result = translate_uncached(language, key);
    // Dynamic messages may include arbitrary file paths. Keep the cache bounded.
    if key.len() <= 256 && is_supported_language(language) {
        TRANSLATION_CACHE.with(|cache| {
            let mut cache = cache.borrow_mut();
            let entries = cache.entry(language.to_owned()).or_default();
            if entries.len() < 4096 {
                entries.insert(key.to_owned(), result.clone());
            }
        });
    }
    result
}

/// Compose the shortcut before applying bidirectional display formatting.
pub fn label_with_shortcut(key: &str, shortcut: &str) -> String {
    let language = current_language();
    let label = translate_for(&language, key);
    display_text(&language, &format!("{label} · {shortcut}"))
}

fn translate_uncached(language: &str, key: &str) -> String {
    if language == "it" || !is_supported_language(language) {
        return key.to_owned();
    }
    if let Some(value) = catalog()
        .get("translations")
        .and_then(|translations| translations.get(language))
        .and_then(|translations| translations.get(key))
        .and_then(Value::as_str)
    {
        return value.to_owned();
    }
    translate_dynamic(language, key).unwrap_or_else(|| key.to_owned())
}

#[cfg(test)]
pub fn has_translation_for(language: &str, key: &str) -> bool {
    language == "it"
        || catalog()
            .get("translations")
            .and_then(|translations| translations.get(language))
            .and_then(Value::as_object)
            .is_some_and(|translations| translations.contains_key(key))
}

fn translate_dynamic(language: &str, source: &str) -> Option<String> {
    type Table = HashMap<&'static str, Vec<(&'static str, &'static str)>>;
    static SORTED: OnceLock<Table> = OnceLock::new();
    let tables = SORTED.get_or_init(|| {
        let mut tables = Table::new();
        for (code, entries) in catalog()["dynamic"].as_object().expect("dynamic catalog") {
            let Some(entries) = entries.as_object() else { continue };
            let mut rows: Vec<_> = entries.iter().filter_map(|(key, text)|
                Some((key.as_str(), text.as_str()?))).collect();
            // An explicit message prefix takes priority over a generic suffix
            // that could also be part of a file name.
            rows.sort_by_key(|(key, _)| (key.starts_with('{'), std::cmp::Reverse(key.len())));
            tables.insert(code.as_str(), rows);
        }
        tables
    });
    tables.get(language)?.iter().find_map(|&(template, translated)| {
        let mut captures = match_template(template, source)?;
        // Only these arguments are internal labels. Paths, user names, model
        // identifiers, error details and sampled colors must stay verbatim.
        if matches!(template, "Pennello caricato: {0}" | "Modalità laccio: {0}" | "{0}: completato"
            | "Scheda {0} non disponibile." | "{0} applicato. Ctrl+Z annulla."
            | "Intervallo colori: {0} #{1}.") {
            if let Some(label) = catalog()["translations"][language].get(&captures[0]).and_then(Value::as_str) {
                captures[0] = label.to_owned();
            }
        }
        Some(format_template(translated, &captures))
    })
}

fn match_template(template: &str, value: &str) -> Option<Vec<String>> {
    let mut captures = Vec::new();
    let mut template_cursor = 0;
    let mut value_cursor = 0;

    while let Some(open_relative) = template[template_cursor..].find('{') {
        let open = template_cursor + open_relative;
        let close = template[open..].find('}')? + open;
        let literal = &template[template_cursor..open];
        if !value[value_cursor..].starts_with(literal) {
            return None;
        }
        value_cursor += literal.len();

        let following_template = close + 1;
        let next_open = template[following_template..]
            .find('{')
            .map(|relative| following_template + relative);
        let next_literal_end = next_open.unwrap_or(template.len());
        let following_literal = &template[following_template..next_literal_end];
        let capture_end = if following_literal.is_empty() {
            value.len()
        } else if next_open.is_none() {
            value[value_cursor..].strip_suffix(following_literal)?.len() + value_cursor
        } else if matches!(template, "Sorgente clone impostata - {0} - {1}, {2}" | "Video MP4 esportato: {0} ({1} frame)") {
            value[value_cursor..].rfind(following_literal)? + value_cursor
        } else {
            value[value_cursor..].find(following_literal)? + value_cursor
        };
        if capture_end == value_cursor {
            return None;
        }
        captures.push(value[value_cursor..capture_end].to_owned());
        value_cursor = capture_end;
        template_cursor = following_template;
    }

    let suffix = &template[template_cursor..];
    if !value[value_cursor..].starts_with(suffix) || value_cursor + suffix.len() != value.len() {
        return None;
    }
    Some(captures)
}

fn format_template(template: &str, captures: &[String]) -> String {
    let mut output =
        String::with_capacity(template.len() + captures.iter().map(String::len).sum::<usize>());
    let mut cursor = 0;
    while let Some(open_relative) = template[cursor..].find('{') {
        let open = cursor + open_relative;
        output.push_str(&template[cursor..open]);
        let Some(close_relative) = template[open..].find('}') else {
            output.push_str(&template[open..]);
            return output;
        };
        let close = open + close_relative;
        let index = template[open + 1..close].parse::<usize>().ok();
        if let Some(value) = index.and_then(|index| captures.get(index)) {
            output.push_str(value);
        } else {
            output.push_str(&template[open..=close]);
        }
        cursor = close + 1;
    }
    output.push_str(&template[cursor..]);
    output
}

fn language_path() -> Option<PathBuf> {
    let root = std::env::var_os("LOCALAPPDATA")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("USERPROFILE").map(PathBuf::from))?;
    Some(root.join("AutomAzioneHC-Next").join("language.json"))
}

pub fn load_language() -> String {
    let Some(path) = language_path() else {
        return DEFAULT_LANGUAGE.to_owned();
    };
    read_language_from(&path)
}

fn read_language_from(path: &Path) -> String {
    let Ok(data) = std::fs::read(path) else {
        return DEFAULT_LANGUAGE.to_owned();
    };
    let code = serde_json::from_slice::<Value>(&data)
        .ok()
        .and_then(|value| value.get("language")?.as_str().map(str::to_owned));
    code.filter(|code| is_supported_language(code))
        .unwrap_or_else(|| DEFAULT_LANGUAGE.to_owned())
}

pub fn save_language(code: &str) -> std::io::Result<()> {
    let path = language_path().ok_or_else(|| {
        std::io::Error::new(
            std::io::ErrorKind::NotFound,
            "user data directory is unavailable",
        )
    })?;
    save_language_to(&path, code)
}

fn save_language_to(path: &Path, code: &str) -> std::io::Result<()> {
    if !is_supported_language(code) {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "unsupported language code",
        ));
    }
    let parent = path.parent().ok_or_else(|| {
        std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "language file has no parent",
        )
    })?;
    std::fs::create_dir_all(parent)?;
    let bytes =
        serde_json::to_vec_pretty(&json!({"language": code})).map_err(std::io::Error::other)?;
    let temporary = path.with_extension("json.tmp");
    std::fs::write(&temporary, &bytes)?;
    match std::fs::rename(&temporary, &path) {
        Ok(()) => Ok(()),
        Err(rename_error) => {
            let fallback = std::fs::write(&path, &bytes);
            let _ = std::fs::remove_file(temporary);
            fallback.map_err(|_| rename_error)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shortcut_labels_translate_the_action_and_preserve_key_names() {
        let previous = current_language();
        for (language, _) in supported_languages() {
            assert!(set_current_language(&language));
            let label = label_with_shortcut("Aggiungi", "2 / Alt");
            let expected = display_text(
                &language,
                &format!("{} · 2 / Alt", translate_for(&language, "Aggiungi")),
            );
            assert_eq!(label, expected, "{language}");
            assert!(label.contains("Alt"), "{language}");
            if language != "it" {
                assert_ne!(translate_for(&language, "Aggiungi"), "Aggiungi", "{language}");
            }
        }
        set_current_language(&previous);
    }

    #[test]
    fn dynamic_status_preserves_user_values_and_localizes_only_internal_labels() {
        for (code, _) in supported_languages() {
            for name in [r"C:\Foto di prova\A (2) - {0} 01.png", "Livello", "A: completato"] {
                let message = format!("Salvato {name}");
                let result = translate_for(&code, &message);
                assert!(result.contains(name), "{code} {result}");
                if code != "it" { assert_ne!(result, message); }
            }
            let rgb = translate_for(&code, "Intervallo colori: colore aggiunto #AC045F.");
            assert!(rgb.contains("#AC045F"), "{code} {rgb}");
            assert!(rgb.contains(&translate_for(&code,"colore aggiunto")));
        }
        assert_eq!(translate_for("en", "Modalità laccio: Aggiungi"), "Lasso mode: Add");
        assert_eq!(translate_for("en", "Scheda Livelli non disponibile."), "Tab unavailable: Layers");
        assert_eq!(translate_for("en", "Sorgente clone impostata - A - B - 23, 45"), "Clone source · A - B · 23, 45");
    }

    #[test]
    fn editor_status_labels_keep_shortcuts_and_dimensions_in_all_locales() {
        for (code, _) in supported_languages() {
            for source in ["Stile livello applicato. Ctrl+Z annulla.", "Marionetta applicata. Ctrl+Z annulla.",
                "La punta deve essere un PNG fino a 4096 × 4096 px.", "Ogni segmento deve essere un PNG fino a 4096 × 4096 px."] {
                assert!(has_translation_for(&code,source), "{code}: {source}");
                let result = translate_for(&code,source);
                for literal in ["Ctrl+Z","4096 × 4096","PNG"] {
                    if source.contains(literal) { assert!(result.contains(literal), "{code}: {result}"); }
                }
            }
        }
    }

    #[test]
    fn layer_count_messages_are_localized_without_singular_mismatches() {
        for (code, _) in supported_languages() {
            for count in [1, 2, 10] {
                for source in [
                    format!("Livelli copiati: {count}"),
                    format!("Livelli incollati: {count}"),
                    format!("Livelli tagliati: {count}"),
                    format!("Pixel selezionati cancellati · livelli interessati: {count}."),
                    format!("Riquadro · livelli selezionati: {count}"),
                ] {
                    let result = translate_for(&code, &source);
                    assert!(result.contains(&count.to_string()), "{code}: {result}");
                    if code != "it" { assert_ne!(result, source, "{code}: {source}"); }
                }
            }
        }
        assert_eq!(translate_for("en", "Livelli copiati: 1"), "Layers copied: 1");
    }

    #[test]
    fn history_and_dialog_actions_have_distinct_english_labels() {
        assert_eq!(translate_for("en", "Annulla modifica"), "Undo");
        assert_eq!(translate_for("en", "Annulla"), "Cancel");
        assert_eq!(translate_for("en", "Formato storia"), "Story");
        assert_eq!(translate_for("en", "Storia"), "History");
    }

    #[test]
    fn catalog_exposes_all_eleven_languages_and_defaults_to_english() {
        let languages = supported_languages();
        assert_eq!(languages.len(), 11);
        assert_eq!(languages.first().map(|row| row.0.as_str()), Some("it"));
        assert!(is_supported_language(DEFAULT_LANGUAGE));
    }

    #[test]
    fn brush_gallery_controls_are_translated_in_every_supported_language() {
        let keys = [
            "Pennelli predefiniti",
            "Generali",
            "Tecniche secche",
            "Tecniche umide",
            "Effetti speciali",
            "Palette colori pesata per impronta",
            "Attiva con colore in primo piano",
            "Ogni impronta sceglie un colore; le percentuali devono sommare 100%.",
            "Disattiva palette casuale",
        ];
        for (language, _) in supported_languages() {
            for key in keys {
                assert!(has_translation_for(&language, key), "{language}: {key}");
            }
        }
    }

    #[test]
    fn layer_panel_labels_are_translated_in_every_supported_language() {
        let keys = [
            "Immagine originale",
            "Livelli selezionati",
            "Unisci con immagine originale",
            "Unisci sotto",
            "Unisci selezionati",
        ];
        for (language, _) in supported_languages() {
            for key in keys {
                assert!(has_translation_for(&language, key), "{language}: {key}");
            }
        }
        assert_eq!(translate_for("en", "Immagine originale"), "Original image");
    }

    #[test]
    fn gradient_opacity_controls_are_translated_in_every_supported_language() {
        for (language, _) in supported_languages() {
            for key in ["Aggiungi punto", "Opacità"] {
                assert!(has_translation_for(&language, key), "{language}: {key}");
            }
        }
        assert_eq!(translate_for("en", "Aggiungi punto"), "Add point");
    }

    #[test]
    fn dock_titles_and_empty_canvas_hint_are_translated() {
        let keys = [
            "Canvas", "Strumenti", "Livelli", "Video", "IA", "Proprietà", "Selezione",
            "Automazioni", "Cartella", "Stili", "Cronologia", "Opzioni strumento",
            "Lineare", "Circolare", "Riflessa", "Diamante", "Angolare",
            "Trascina un’immagine qui o caricala dal percorso.\nRotella: zoom · Trascina: sposta la vista",
        ];
        for (language, _) in supported_languages() {
            for key in keys {
                assert!(has_translation_for(&language, key), "{language}: {key}");
            }
        }
        assert_eq!(translate_for("en", "Livelli"), "Layers");
        assert_eq!(translate_for("es", "Stili"), "Estilos");
    }

    #[test]
    fn static_translation_uses_locale_override_and_falls_back_to_source() {
        assert_eq!(translate_for("es", "File"), "Archivo");
        assert_eq!(translate_for("en", "File"), "File");
        assert_eq!(
            translate_for("fr", "A source-only label"),
            "A source-only label"
        );
        assert_eq!(translate_for("it", "File"), "File");
    }

    #[test]
    fn lasso_status_messages_are_translated_in_every_language() {
        let messages = [
            "Selezione con laccio creata",
            "Laccio riaperto; Ctrl+Z rimuove l’ultimo vertice",
            "Tracciato del laccio annullato.",
            "Vertice del laccio spostato",
            "Vertice del laccio rimosso",
            "Il laccio richiede almeno tre punti e un’area interna.",
            "Ultima modifica del laccio annullata",
            "Ultima modifica del laccio ripristinata",
            "Prototipo UI: nessuna modifica al documento Python.",
        ];
        for (language, _) in supported_languages() {
            for message in messages {
                assert!(has_translation_for(&language, message), "{language}: {message}");
                if language != "it" {
                    assert_ne!(translate_for(&language, message), message, "{language}: {message}");
                }
            }
        }
        assert_eq!(translate_for("en", messages[0]), "Lasso selection created");
    }

    #[test]
    fn dynamic_templates_keep_runtime_values() {
        assert_eq!(
            translate_for("es", "Sposta nel gruppo Strumenti"),
            "Mover al grupo Strumenti"
        );
    }

    #[test]
    fn cached_translations_match_uncached_for_all_catalog_entries_and_dynamic_labels() {
        for (language, _) in supported_languages() {
            let translations = catalog().get("translations").and_then(|v| v.get(&language))
                .and_then(Value::as_object).unwrap();
            for key in translations.keys().map(String::as_str).chain([
                "Sposta nel gruppo Strumenti", "A source-only label", "Frame 120",
            ]) {
                let expected = translate_uncached(&language, key);
                assert_eq!(translate_for(&language, key), expected);
                assert_eq!(translate_for(&language, key), expected);
            }
        }
        assert_eq!(translate_for("unknown", "Livelli"), "Livelli");
    }

    #[test]
    #[ignore = "Opt-in benchmark of repeated UI translation lookups"]
    fn benchmark_translation_cache() {
        let labels = ["File", "Modifica", "Livelli", "Video", "Proprietà", "Selezione",
            "Automazioni", "Strumenti", "Cronologia", "Opzioni strumento", "Sposta nel gruppo Strumenti",
            "A source-only label", "Mostra solo selezionati", "Riconosci soggetto"];
        let mut uncached = Vec::new();
        let mut cached = Vec::new();
        for _ in 0..5 {
            let started = std::time::Instant::now();
            for _ in 0..1000 {
                for key in labels { std::hint::black_box(translate_uncached("en", key)); }
            }
            uncached.push(started.elapsed().as_secs_f64() * 1000.0);
            let started = std::time::Instant::now();
            for _ in 0..1000 {
                for key in labels { std::hint::black_box(translate_for("en", key)); }
            }
            cached.push(started.elapsed().as_secs_f64() * 1000.0);
        }
        uncached.sort_by(f64::total_cmp);
        cached.sort_by(f64::total_cmp);
        eprintln!("UI_TRANSLATION_BENCH uncached_ms={:.3} cached_ms={:.3}", uncached[2], cached[2]);
    }

    #[test]
    fn language_selection_rejects_unknown_codes_and_recognizes_rtl() {
        assert!(is_rtl("ar"));
        assert!(is_rtl("ur"));
        assert!(!is_rtl("en"));
        assert!(!set_current_language("xx"));
        assert!(set_current_language("fr"));
        assert_eq!(current_language(), "fr");
        assert!(set_current_language(DEFAULT_LANGUAGE));
    }

    #[test]
    fn language_preference_roundtrips_and_invalid_files_fall_back_to_english() {
        let unique = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("system clock is after the Unix epoch")
            .as_nanos();
        let directory = std::env::temp_dir().join(format!(
            "automazionehc-next-language-test-{}-{unique}",
            std::process::id()
        ));
        let path = directory.join("language.json");
        assert_eq!(read_language_from(&path), DEFAULT_LANGUAGE);
        save_language_to(&path, "pt-BR").expect("language preference should save");
        assert_eq!(read_language_from(&path), "pt-BR");
        std::fs::write(&path, b"not json").expect("test preference should be corrupted");
        assert_eq!(read_language_from(&path), DEFAULT_LANGUAGE);
        let _ = std::fs::remove_dir_all(directory);
    }
}

/// Rebuild on language or workspace changes, never on every repaint.
pub fn dock_translations(language: &str) -> egui_dock::Translations {
    let tr = |key| translate_for(language, key);
    let mut dock = egui_dock::Translations::english();
    let menu = &mut dock.tab_context_menu;
    menu.close_button = tr("Chiudi");
    menu.eject_button = tr("Sgancia pannello");
    menu.hide_tab_bar_button = tr("Nascondi barra delle schede");
    menu.show_tab_bar_button = tr("Mostra barra delle schede");
    let leaf = &mut dock.leaf;
    leaf.close_button_disabled_tooltip = tr("Alcune schede non possono essere chiuse.");
    leaf.close_all_button_disabled_tooltip = leaf.close_button_disabled_tooltip.clone();
    leaf.close_all_button = tr("Chiudi finestra");
    leaf.minimize_button = tr("Riduci finestra");
    let hint = |action: &str, gesture: &str| format!("{action} ({gesture})");
    let right = tr("Clic destro");
    let either = tr("Maiusc o clic destro");
    let shift = match language { "it" => "Maiusc", "es" => "Mayús", "fr" => "Maj", _ => "Shift" };
    leaf.close_all_button_menu_hint = hint(&leaf.close_all_button, &right);
    leaf.close_all_button_modifier_hint = hint(&leaf.close_all_button, shift);
    leaf.close_all_button_modifier_menu_hint = hint(&leaf.close_all_button, &either);
    leaf.minimize_button_menu_hint = hint(&leaf.minimize_button, &right);
    leaf.minimize_button_modifier_hint = hint(&leaf.minimize_button, shift);
    leaf.minimize_button_modifier_menu_hint = hint(&leaf.minimize_button, &either);
    let labels = &mut dock.accessibility;
    labels.close_button = tr("Chiudi scheda");
    labels.add_button = tr("Aggiungi scheda");
    labels.close_all_button = tr("Chiudi tutte le schede");
    labels.collapse_button = tr("Riduci pannello");
    labels.expand_button = tr("Espandi pannello");
    labels.expand_window_button = tr("Espandi finestra");
    dock
}

#[test]
fn dock_menus_and_accessibility_follow_language() {
    for (lang, _) in supported_languages() {
        let dock = dock_translations(&lang);
        assert!(has_translation_for(&lang, "Foglio"));
        assert_ne!(dock.tab_context_menu.eject_button, "Eject");
        assert!(dock.leaf.minimize_button_menu_hint.contains(&dock.leaf.minimize_button));
        if lang != "it" {
            assert_ne!(dock.tab_context_menu.eject_button, "Sgancia pannello");
            assert_ne!(dock.accessibility.expand_button, "Espandi pannello");
        }
    }
}

pub fn component_name(name: &str) -> String {
    name.split(" · ").map(|part| match part {
        "BiRefNet Lite dinamico" => format!("BiRefNet Lite {}", translate("dinamico")),
        "scontorno 1024 px" | "illustrazioni" | "immagini IA" | "foto e strutture"
        | "dettagli e strutture" | "modello diffusione" | "encoder testuale"
        | "modello base" => translate(part),
        _ => part.to_owned(),
    }).collect::<Vec<_>>().join(" · ")
}

pub fn component_size(size: &str) -> String {
    let Some(value) = size.strip_prefix("circa ") else { return size.to_owned() };
    let value = match current_language().as_str() {
        "en" | "zh-CN" | "hi" | "bn" | "ur" | "ar" => value.replace(',', "."),
        _ => value.to_owned(),
    };
    format!("≈ {value}")
}

#[test]
fn component_model_ids_are_not_translated() {
    assert_eq!(component_name("FLUX.2 VAE"), "FLUX.2 VAE");
    assert_eq!(component_name("ControlNet v1.1 Canny · SD 1.5"), "ControlNet v1.1 Canny · SD 1.5");
    for (lang, _) in supported_languages() {
        for key in ["Installato · verificato", "Installa", "Sgancia pannello", "Reinstalla",
                    "Contatta autore", "Fonte", "Conferma disinstallazione", "illustrazioni"] {
            assert!(has_translation_for(&lang, key), "{lang}: {key}");
        }
        let status = translate_for(&lang, "Stato verificato: 16 componenti. Nessun download automatico.");
        assert!(status.contains("16"));
        if lang != "it" { assert!(!status.contains("Stato verificato")); }
    }
}

/// Localize the operation, keeping history tokens, paths and snapshot names intact.
pub fn history_text(event: &str) -> String {
    history_text_for(&current_language(), event)
}

fn history_text_for(language: &str, event: &str) -> String {
    let tr = |key: &str| translate_for(language, key);
    let (arrow, text) = ["↶ ", "↷ "].into_iter()
        .find_map(|arrow| event.strip_prefix(arrow).map(|text| (arrow, text)))
        .unwrap_or(("", event));
    if let Some(tool) = text.strip_prefix("Strumento: ") {
        return format!("{arrow}{}: {}", tr("Strumento"), tr(tool));
    }
    for key in ["Nuovo documento", "Apri progetto video", "Video aperto", "Apri",
                "Salva sequenza", "Salva", "Esporta video", "Esporta"] {
        if let Some(value) = text.strip_prefix(key).and_then(|tail| tail.strip_prefix(": ")) {
            return format!("{arrow}{}: {value}", tr(key));
        }
    }
    for key in ["Cronologia: stato", "Ripristina snapshot", "Ingrandimento IA"] {
        if let Some(value) = text.strip_prefix(key).and_then(|tail| tail.strip_prefix(' ')) {
            return format!("{arrow}{} {value}", tr(key));
        }
    }
    format!("{arrow}{}", tr(text))
}

#[test]
fn timeline_preserves_direction_and_user_values() {
    for (lang, _) in supported_languages() {
        for key in ["Stato corrente", "Crea livello", "Selezione con laccio", "Modifica livelli",
                    "Scegli una cartella di immagini e una destinazione."] {
            assert!(has_translation_for(&lang, key), "{lang}: {key}");
            assert_eq!(history_text_for(&lang, &format!("↷ {key}")),
                format!("↷ {}", translate_for(&lang, key)));
        }
        let event = history_text_for(&lang, "Apri: C:/Selezione/Salva.png");
        assert!(event.ends_with(": C:/Selezione/Salva.png"));
    }
    assert_eq!(history_text_for("en", "↶ Crea livello"), "↶ Create layer");
    assert_eq!(history_text_for("en", "Nuovo documento: Foto (1920 × 1080 px)"),
               "New document: Foto (1920 × 1080 px)");
}

// Wrap in logical reading order before preparing each RTL line for egui.
// Reordering the entire paragraph first would put the last line at the top.
fn wrap_rtl_lines(
    language: &str, text: &str, width: f32, mut measure: impl FnMut(&str) -> f32,
) -> Vec<String> {
    let mut result = Vec::new();
    for paragraph in text.split('\n') {
        let mut line = String::new();
        for word in paragraph.split_whitespace() {
            let candidate = if line.is_empty() { word.to_owned() } else { format!("{line} {word}") };
            if !line.is_empty() && measure(&display_text(language, &candidate)) > width {
                result.push(display_text(language, &line));
                line.clear();
                line.push_str(word);
            } else {
                line = candidate;
            }
        }
        result.push(display_text(language, &line));
    }
    result
}

pub fn label(ui: &mut eframe::egui::Ui, key: &str) -> eframe::egui::Response {
    styled_label(ui, key, eframe::egui::TextStyle::Body)
}

pub fn small_label(ui: &mut eframe::egui::Ui, key: &str) -> eframe::egui::Response {
    styled_label(ui, key, eframe::egui::TextStyle::Small)
}

fn styled_label(ui: &mut eframe::egui::Ui, key: &str, style: eframe::egui::TextStyle) -> eframe::egui::Response {
    use eframe::egui::{self, Align, Layout, TextStyle};
    fn one_line(ui: &mut egui::Ui, text: String, style: &TextStyle) -> egui::Response {
        if *style == TextStyle::Small { ui.small(text) } else { ui.label(text) }
    }
    let language = current_language();
    if !matches!(language.as_str(), "ar" | "ur") {
        return one_line(ui, translate_for(&language, key), &style);
    }
    let logical = translate_for(&language, key);
    if !logical.chars().any(|c| (0x600..=0x8ff).contains(&(c as u32))) {
        return one_line(ui, logical, &style);
    }
    let font = style.resolve(ui.style());
    let width = (ui.available_width() - 2.0).max(1.0).floor();
    let measure = |text: &str| ui.fonts_mut(|fonts|
        fonts.layout_no_wrap(text.to_owned(), font.clone(), egui::Color32::WHITE).size().x);
    let visual = display_text(&language, &logical);
    if !logical.contains('\n') && measure(&visual) <= width {
        return one_line(ui, visual, &style);
    }
    // Cache measured line breaks for the frequently redrawn help and panel text.
    let cache_key = (language.clone(), logical.clone(), width.to_bits(),
        format!("{font:?}"), ui.ctx().pixels_per_point().to_bits());
    let cached = RTL_LINES.with(|cache| cache.borrow().get(&cache_key).cloned());
    let lines = cached.unwrap_or_else(|| {
        let lines = wrap_rtl_lines(&language, &logical, width, measure);
        RTL_LINES.with(|cache| {
            let mut cache = cache.borrow_mut();
            if cache.len() >= 1024 { cache.clear(); }
            cache.insert(cache_key, lines.clone());
        });
        lines
    });
    ui.with_layout(Layout::top_down(Align::Max), |ui| {
        ui.spacing_mut().item_spacing.y = 0.0;
        for line in lines {
            ui.add(egui::Label::new(egui::RichText::new(line).text_style(style.clone())).wrap());
        }
    }).response
}

// egui shapes font runs without a full bidirectional layout pass. Arrange
// the runs for visual placement while keeping Arabic letters in logical order
// within each word so the font shaper can join them. Never store this form.
fn mirrored_rtl_punctuation(c: char) -> char {
    match c {
        '(' => ')', ')' => '(', '[' => ']', ']' => '[',
        '{' => '}', '}' => '{', '<' => '>', '>' => '<',
        '«' => '»', '»' => '«', '‹' => '›', '›' => '‹',
        _ => c,
    }
}

fn arabic_number_character(c: char) -> bool {
    matches!(c, '\u{0660}'..='\u{0669}' | '\u{06f0}'..='\u{06f9}' |
        '\u{066a}' | '\u{066b}' | '\u{066c}')
}

pub fn display_text(language: &str, text: &str) -> String {
    // Templates remain logical until their arguments have been inserted.
    if text.contains('{') && text.contains('}') { return text.to_owned(); }
    if !matches!(language, "ar" | "ur") || !text.chars().any(|c| (0x600..=0x8ff).contains(&(c as u32))) {
        return text.to_owned();
    }
    let bidi = unicode_bidi::BidiInfo::new(text, Some(unicode_bidi::Level::rtl()));
    let mut result = String::new();
    for (index, para) in bidi.paragraphs.iter().enumerate() {
        if index > 0 { result.push('\n'); }
        let (levels, runs) = bidi.visual_runs(para, para.range.clone());
        for run in runs {
            let segment = &text[run.clone()];
            if levels[run.start].is_rtl() {
                let mut chunks: Vec<&str> = Vec::new();
                let mut start = 0;
                let mut previous = None;
                for (i, c) in segment.char_indices() {
                    let kind = if c.is_whitespace() { 1 }
                        else if c.is_ascii_punctuation() || matches!(c, '«' | '»' | '‹' | '›' | '·' | '–' | '—') { 2 }
                        else { 0 };
                    // Punctuation in a different font is laid out separately
                    // by egui. Place it on the correct side of the word.
                    if previous.is_some_and(|p| p != kind || kind == 2) {
                        chunks.push(&segment[start..i]);
                        start = i;
                    }
                    previous = Some(kind);
                }
                if start < segment.len() { chunks.push(&segment[start..]); }
                for chunk in chunks.into_iter().rev() {
                    result.extend(chunk.chars().map(mirrored_rtl_punctuation));
                }
            } else {
                result.push_str(segment);
            }
        }
    }
    // Arabic-script digits share the Arabic font, whose shaper guesses RTL.
    // Reverse each numeric run once here so its painted order remains LTR.
    let mut visual = String::with_capacity(result.len());
    let mut digits = Vec::new();
    for c in result.chars().chain(std::iter::once(' ')) {
        if arabic_number_character(c) {
            digits.push(c);
        } else {
            visual.extend(digits.drain(..).rev());
            visual.push(c);
        }
    }
    visual.pop();
    visual
}
#[cfg(test)]
mod display_tests {
    use super::*;
    #[test]
    fn rtl_wrap_preserves_paragraph_reading_order() {
        let logical = "الصور طبقات في المستند نفسه. اختر الخطوات ثم تابع.";
        let lines = wrap_rtl_lines("ar", logical, 19.0, |s| s.chars().count() as f32);
        assert!(lines.len() > 1);
        assert_eq!(lines[0], display_text("ar", "الصور طبقات في"));
        assert_eq!(lines.last().unwrap(), &display_text("ar", "الخطوات ثم تابع."));
        assert!(lines.iter().all(|line| line.chars().count() <= 19));
    }
    #[test]
    fn rtl_templates_keep_placeholders_until_formatted() {
        let template = "الملف {path} · {count}";
        assert_eq!(display_text("ar", template), template);
        let formatted = template.replace("{path}", "C:/test.aahc").replace("{count}", "12");
        let visual = display_text("ar", &formatted);
        assert!(visual.contains("C:/test.aahc"));
        assert!(visual.contains("12"));
    }
    #[test]
    fn visual_arabic_preserves_latin_numbers_and_logical_data() {
        let original = "مرحبا Ctrl+Z 123";
        let visual = display_text("ar", original);
        assert!(visual.contains("Ctrl+Z"));
        assert!(visual.contains("123"));
        assert_ne!(visual, original);
        assert_eq!(display_text("en", original), original);
    }
}

#[cfg(test)]
mod startup_translation_tests {
    use super::*;

    #[test]
    fn batch_review_and_completion_messages_are_localized() {
        let messages = [
            "Controllo pronto: correggi le maschere sul soggetto e premi Continua.",
            "Controllo pronto, ma il worker non ha restituito le immagini da rivedere.",
            "Worker batch chiuso prima del risultato. Puoi riprovare.",
            "Interruzione richiesta; sto salvando lo stato riprendibile…",
            "Controllo pronto · immagini riconosciute: 3. Correggi le maschere nel pannello e premi Continua.",
            "Automazione completata: 3/5 immagini pronte, 2 errori.",
            "Automazione completata: 3/5 immagini pronte, 2 errori. test",
            "Automazione interrotta: 3/5 immagini pronte, 2 errori. Puoi continuare dal punto salvato.",
            "Controllo maschere non disponibile: test",
            "Automazione cartella non riuscita: test",
            "Worker batch interrotto: test",
        ];
        for (language, _) in supported_languages() {
            for message in messages {
                let translated = translate_for(&language, message);
                if language != "it" {
                    assert_ne!(translated, message, "{language}: {message}");
                }
                for value in ["3", "5", "2", "test"] {
                    if message.contains(value) {
                        assert!(translated.contains(value), "{language}: {translated}");
                    }
                }
            }
        }
    }

    #[test]
    fn startup_messages_and_file_names_are_localized() {
        let keys = [
            "Preparazione di AutomAzioneHC…",
            "Avvio degli strumenti…",
            "Completamento dell’avvio…",
            "Ripristino dell’avvio…",
            "L’avvio si è interrotto durante il caricamento.",
        ];
        for (language, _) in supported_languages() {
            for key in keys {
                let translated = translate_for(&language, key);
                assert!(!translated.is_empty(), "{language}: {key}");
                if language != "it" {
                    assert_ne!(translated, key, "{language}: {key}");
                }
            }
            let opening = translate_for(&language, "Apertura di test file.png…");
            assert!(opening.contains("test file.png"), "{language}: {opening}");
            if language != "it" {
                assert_ne!(opening, "Apertura di test file.png…", "{language}");
            }
        }
    }
}
