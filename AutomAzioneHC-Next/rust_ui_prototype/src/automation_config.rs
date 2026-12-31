use std::{
    collections::BTreeMap,
    env, fs,
    io::{self, Write},
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};

use serde_json::{Map, Value, json};

static NEXT_TEMP_FILE: AtomicU64 = AtomicU64::new(1);

const ACTIONS: &[&str] = &[
    "recognize",
    "invert",
    "delete",
    "select_layer",
    "expand",
    "contract",
    "feather",
    "repeat_cleanup",
];

fn step(id: &str, action: &str, enabled: bool) -> Value {
    let mut result = json!({"id": id, "action": action, "enabled": enabled});
    match action {
        "delete" => result["count"] = json!(1),
        "expand" | "contract" => {}
        "feather" => {
            result["amount"] = json!(1.0);
            result["intensity"] = json!(100);
            result["sharpness"] = json!(0);
        }
        "repeat_cleanup" => {
            result["count"] = json!(1);
            result["amount"] = json!(0.6);
            result["flatten"] = json!(false);
        }
        _ => {}
    }
    result
}

pub fn default_workflow() -> Vec<Value> {
    let mut first_delete = step("delete_1", "delete", true);
    first_delete["count"] = json!(3);
    let mut second_delete = step("delete_2", "delete", true);
    second_delete["count"] = json!(1);
    let mut repeat = step("repeat_cleanup", "repeat_cleanup", false);
    repeat["count"] = json!(1);
    repeat["amount"] = json!(0.6);
    repeat["flatten"] = json!(false);
    vec![
        step("recognize", "recognize", true),
        step("invert_first", "invert", true),
        first_delete,
        step("select_layer", "select_layer", true),
        step("invert_second", "invert", true),
        step("expand", "expand", true),
        second_delete,
        repeat,
    ]
}

pub fn default_preset() -> Value {
    let workflow = default_workflow();
    let mut steps = Map::new();
    for action in ACTIONS {
        steps.insert(
            (*action).to_owned(),
            json!(
                workflow.iter().any(
                    |item| item["action"] == *action && item["enabled"].as_bool() == Some(true)
                )
            ),
        );
    }
    steps.insert("recognize".to_owned(), json!(true));
    json!({
        "cleanup_count": 1,
        "cleanup_expand": 0.6,
        "cleanup_flatten": false,
        "version": 6,
        "model": "inspyrenet-onnx",
        "independent_selection": true,
        "control": true,
        "crop_content": false,
        "export": false,
        "first_count": 3,
        "second_count": 1,
        "expand": 0.2,
        "steps": steps,
        "workflow": workflow,
        "step_order": workflow.iter().map(|item| item["id"].clone()).collect::<Vec<_>>(),
        "mask": [0, 255, 0, 0, 0, 0],
        "clean": false,
        "export_format": "PNG trasparente",
        "folder_save": true,
        "folder_recursive": false,
        "video_every": 1,
        "upscale": {
            "enabled": false,
            "model": "Real-ESRGAN — generale",
            "factor": 4,
            "tile": 96,
            "device": "Auto"
        }
    })
}

fn normalized_step(raw: &Value, id: String, action: &str) -> Value {
    let mut normalized = step(&id, action, raw["enabled"].as_bool().unwrap_or(true));
    if let Some(object) = normalized.as_object_mut() {
        if let Some(raw_object) = raw.as_object() {
            for (key, value) in raw_object {
                if key != "id" && key != "action" && key != "enabled" {
                    object.insert(key.clone(), value.clone());
                }
            }
        }
    }
    if action == "delete" || action == "repeat_cleanup" {
        let count = normalized["count"].as_i64().unwrap_or(1).clamp(1, 100);
        normalized["count"] = json!(count);
    }
    if action == "repeat_cleanup" || action == "feather" {
        let (minimum, maximum) = if action == "repeat_cleanup" {
            (0.0, 200.0)
        } else {
            (0.0, 100.0)
        };
        let amount = normalized["amount"]
            .as_f64()
            .filter(|value| value.is_finite())
            .unwrap_or(if action == "repeat_cleanup" { 0.6 } else { 1.0 })
            .clamp(minimum, maximum);
        normalized["amount"] = json!(amount);
    }
    if action == "feather" {
        normalized["intensity"] = json!(
            normalized["intensity"]
                .as_i64()
                .unwrap_or(100)
                .clamp(1, 100)
        );
        normalized["sharpness"] =
            json!(normalized["sharpness"].as_i64().unwrap_or(0).clamp(0, 100));
    }
    if action == "repeat_cleanup" {
        normalized["flatten"] = json!(normalized["flatten"].as_bool().unwrap_or(false));
    }
    normalized
}

pub fn normalize_workflow(config: &Value) -> Vec<Value> {
    let mut result = vec![step("recognize", "recognize", true)];
    let mut used = BTreeMap::<String, usize>::new();
    if let Some(items) = config["workflow"].as_array() {
        for raw in items {
            let Some(action) = raw["action"]
                .as_str()
                .filter(|action| ACTIONS.contains(action))
            else {
                continue;
            };
            if action == "recognize" {
                continue;
            }
            let base_id = raw["id"].as_str().unwrap_or(action).to_owned();
            let ordinal = used.entry(base_id.clone()).or_default();
            *ordinal += 1;
            let id = if *ordinal == 1 {
                base_id
            } else {
                format!("{base_id}_{}", *ordinal)
            };
            result.push(normalized_step(raw, id, action));
        }
        return result;
    }

    // Older presets stored a fixed list of named steps and a shared flags map.
    let defaults = default_preset();
    let order = config["step_order"].as_array().cloned().unwrap_or_else(|| {
        [
            "recognize",
            "invert_first",
            "delete_first",
            "select_layer",
            "invert_second",
            "expand_enabled",
            "delete_second",
            "repeat_cleanup",
        ]
        .into_iter()
        .map(|value| json!(value))
        .collect()
    });
    let flags = &config["steps"];
    for old in order.iter().filter_map(Value::as_str) {
        let (action, id, count) = match old {
            "invert_first" | "invert_second" => ("invert", old, None),
            "delete_first" => (
                "delete",
                "delete_1",
                Some(config["first_count"].as_i64().unwrap_or(3)),
            ),
            "delete_second" => (
                "delete",
                "delete_2",
                Some(config["second_count"].as_i64().unwrap_or(1)),
            ),
            "select_layer" => ("select_layer", "select_layer", None),
            "expand_enabled" => ("expand", "expand", None),
            "repeat_cleanup" => ("repeat_cleanup", "repeat_cleanup", None),
            _ => continue,
        };
        let enabled = flags[old]
            .as_bool()
            .unwrap_or_else(|| defaults["steps"][action].as_bool().unwrap_or(true));
        let mut item = step(id, action, enabled);
        if let Some(count) = count {
            item["count"] = json!(count);
        }
        if action == "repeat_cleanup" {
            item["count"] = json!(config["cleanup_count"].as_i64().unwrap_or(1));
            item["amount"] = config.get("cleanup_expand").cloned().unwrap_or(json!(0.6));
            item["flatten"] = json!(config["cleanup_flatten"].as_bool().unwrap_or(false));
        }
        result.push(normalized_step(&item, id.to_owned(), action));
    }
    result
}

pub fn normalize_preset(config: &Value) -> Result<Value, String> {
    if !config.is_object() {
        return Err("Il preset di automazione deve essere un oggetto JSON.".to_owned());
    }
    let mut normalized = default_preset();
    let target = normalized
        .as_object_mut()
        .expect("preset predefinito deve essere un oggetto");
    if let Some(source) = config.as_object() {
        for (key, value) in source {
            target.insert(key.clone(), value.clone());
        }
    }
    let workflow = normalize_workflow(config);
    let mut flags = Map::new();
    for action in ACTIONS {
        let enabled = workflow
            .iter()
            .any(|item| item["action"] == *action && item["enabled"].as_bool() == Some(true));
        flags.insert((*action).to_owned(), json!(enabled));
    }
    flags.insert("recognize".to_owned(), json!(true));
    normalized["workflow"] = json!(workflow);
    normalized["step_order"] = json!(
        normalized["workflow"]
            .as_array()
            .expect("workflow normalizzato")
            .iter()
            .map(|item| item["id"].clone())
            .collect::<Vec<_>>()
    );
    normalized["steps"] = Value::Object(flags);
    normalized["control"] = json!(config["control"].as_bool().unwrap_or(true));
    normalized["independent_selection"] =
        json!(config["independent_selection"].as_bool().unwrap_or(true));
    let expand = config["expand"]
        .as_f64()
        .filter(|value| value.is_finite())
        .unwrap_or(0.2)
        .clamp(0.0, 200.0);
    normalized["expand"] = json!(expand);
    let Some(mask) = config["mask"].as_array().filter(|values| values.len() == 6) else {
        return Err("I parametri della maschera IA devono contenere sei valori.".to_owned());
    };
    let mask_values = mask
        .iter()
        .map(Value::as_f64)
        .collect::<Option<Vec<_>>>()
        .filter(|values| values.iter().all(|value| value.is_finite()))
        .ok_or_else(|| "I parametri della maschera IA devono essere numeri finiti.".to_owned())?;
    let [low, high, edge, feather, width, transparency] = mask_values.as_slice() else {
        unreachable!("la maschera valida contiene sei valori");
    };
    if !(0.0..=254.0).contains(low)
        || !((low + 1.0)..=255.0).contains(high)
        || !(-5.0..=5.0).contains(edge)
        || !(0.0..=3.0).contains(feather)
        || !(0.0..=20.0).contains(width)
        || !(0.0..=100.0).contains(transparency)
    {
        return Err("I parametri della maschera IA sono fuori intervallo.".to_owned());
    }
    normalized["mask"] = json!(mask_values);
    Ok(normalized)
}

pub(crate) fn app_config_path() -> PathBuf {
    let data_root = env::var_os("AUTOMAZIONEHC_DATA_DIR")
        .map(PathBuf::from)
        .or_else(|| {
            env::var_os("LOCALAPPDATA").map(|path| PathBuf::from(path).join("AutomAzioneHC-Next"))
        })
        .or_else(|| {
            env::var_os("XDG_DATA_HOME").map(|path| PathBuf::from(path).join("AutomAzioneHC-Next"))
        })
        .or_else(|| {
            env::var_os("USERPROFILE")
                .map(|path| PathBuf::from(path).join("AppData/Local/AutomAzioneHC-Next"))
        })
        .or_else(|| {
            env::var_os("HOME").map(|path| PathBuf::from(path).join(".local/share/AutomAzioneHC-Next"))
        })
        .unwrap_or_else(|| env::temp_dir().join("AutomAzioneHC-Next"));
    data_root.join("config").join("automation_presets.json")
}

fn automation_configuration_path() -> PathBuf {
    app_config_path().with_file_name("automation_config.json")
}

fn read_automation_configuration(path: &Path) -> Result<Option<Value>, String> {
    if !path.is_file() {
        return Ok(None);
    }
    let bytes = fs::read(path)
        .map_err(|error| format!("Lettura configurazione automazione non riuscita: {error}"))?;
    let value: Value = serde_json::from_slice(&bytes)
        .map_err(|error| format!("Configurazione automazione non valida: {error}"))?;
    normalize_preset(&value).map(Some)
}

fn write_automation_configuration(path: &Path, config: &Value) -> Result<(), String> {
    let config = normalize_preset(config)?;
    let parent = path
        .parent()
        .ok_or_else(|| "Percorso configurazione non valido.".to_owned())?;
    fs::create_dir_all(parent)
        .map_err(|error| format!("Cartella configurazione non disponibile: {error}"))?;
    let payload = serde_json::to_vec_pretty(&config)
        .map_err(|error| format!("Serializzazione configurazione non riuscita: {error}"))?;
    let nonce = NEXT_TEMP_FILE.fetch_add(1, Ordering::Relaxed);
    let temp = path.with_file_name(format!(
        ".automation_config.{}.{}.tmp",
        std::process::id(),
        nonce
    ));
    let result = (|| -> io::Result<()> {
        let mut file = fs::File::create(&temp)?;
        file.write_all(&payload)?;
        file.sync_all()?;
        replace_file(&temp, path)
    })();
    if result.is_err() {
        let _ = fs::remove_file(&temp);
    }
    result.map_err(|error| format!("Salvataggio configurazione non riuscito: {error}"))
}

#[derive(Clone, Debug)]
pub struct PresetStore {
    path: PathBuf,
}

impl PresetStore {
    pub fn user() -> Self {
        Self {
            path: app_config_path(),
        }
    }

    pub fn at(path: impl Into<PathBuf>) -> Self {
        Self { path: path.into() }
    }

    pub fn load(&self) -> Result<BTreeMap<String, Value>, String> {
        let mut presets = BTreeMap::new();
        presets.insert("Default".to_owned(), default_preset());
        if !self.path.is_file() {
            return Ok(presets);
        }
        let bytes = fs::read(&self.path)
            .map_err(|error| format!("Lettura preset non riuscita: {error}"))?;
        let root: Value = serde_json::from_slice(&bytes)
            .map_err(|error| format!("Archivio preset non valido: {error}"))?;
        let stored = root
            .get("presets")
            .and_then(Value::as_object)
            .ok_or_else(|| "Archivio preset senza sezione ‘presets’.".to_owned())?;
        for (name, config) in stored {
            if name.trim().is_empty() || name.trim().eq_ignore_ascii_case("default") {
                continue;
            }
            presets.insert(name.clone(), normalize_preset(config)?);
        }
        Ok(presets)
    }

    pub fn save(&self, name: &str, config: &Value) -> Result<String, String> {
        let name = name.trim();
        if name.is_empty() || name.chars().any(char::is_control) || name.chars().count() > 80 {
            return Err("Il nome del preset deve avere da 1 a 80 caratteri.".to_owned());
        }
        if name.eq_ignore_ascii_case("default") {
            return Err("Il preset Default è protetto e non si può modificare.".to_owned());
        }
        let mut presets = self.load()?;
        let key = presets
            .keys()
            .find(|existing| existing.eq_ignore_ascii_case(name))
            .cloned()
            .unwrap_or_else(|| name.to_owned());
        presets.insert(key.clone(), normalize_preset(config)?);
        self.write(&presets)?;
        Ok(key)
    }

    pub fn delete(&self, name: &str) -> Result<(), String> {
        if name.trim().eq_ignore_ascii_case("default") {
            return Err("Il preset Default è protetto e non si può eliminare.".to_owned());
        }
        let mut presets = self.load()?;
        if presets.remove(name).is_none() {
            return Err("Preset non trovato.".to_owned());
        }
        self.write(&presets)
    }

    fn write(&self, presets: &BTreeMap<String, Value>) -> Result<(), String> {
        let parent = self
            .path
            .parent()
            .ok_or_else(|| "Percorso preset non valido.".to_owned())?;
        fs::create_dir_all(parent)
            .map_err(|error| format!("Cartella preset non disponibile: {error}"))?;
        let mut stored = Map::new();
        stored.insert("Default".to_owned(), default_preset());
        for (name, config) in presets {
            if !name.eq_ignore_ascii_case("default") {
                stored.insert(name.clone(), normalize_preset(config)?);
            }
        }
        let payload = serde_json::to_vec_pretty(&json!({"version": 1, "presets": stored}))
            .map_err(|error| format!("Serializzazione preset non riuscita: {error}"))?;
        let nonce = NEXT_TEMP_FILE.fetch_add(1, Ordering::Relaxed);
        let temp = self.path.with_file_name(format!(
            ".automation_presets.{}.{}.tmp",
            std::process::id(),
            nonce
        ));
        let result = (|| -> io::Result<()> {
            let mut file = fs::File::create(&temp)?;
            file.write_all(&payload)?;
            file.sync_all()?;
            replace_file(&temp, &self.path)
        })();
        if result.is_err() {
            let _ = fs::remove_file(&temp);
        }
        result.map_err(|error| format!("Salvataggio preset non riuscito: {error}"))
    }
}

#[derive(Clone, Debug)]
pub struct AutomationSettings {
    pub workflow: Vec<Value>,
    pub control: bool,
    pub independent_selection: bool,
    pub expand: f64,
    pub selection_flatten: bool,
    pub clean: bool,
    pub crop_content: bool,
    pub export: bool,
    pub upscale_enabled: bool,
    pub upscale_model: String,
    pub upscale_factor: u8,
    pub upscale_tile: u16,
    pub upscale_device: String,
    pub mask: [f64; 6],
    pub selected_preset: String,
    pub preset_name: String,
    pub presets: BTreeMap<String, Value>,
    pub message: String,
    pub step_to_add: String,
    pub insert_position: usize,
    pub confirm_overwrite: bool,
    pub confirm_delete: bool,
    base: Value,
    store: PresetStore,
}

impl AutomationSettings {
    pub fn load() -> Self {
        let store = PresetStore::user();
        let (presets, message) = match store.load() {
            Ok(presets) => (presets, "Preset pronti.".to_owned()),
            Err(error) => {
                let mut presets = BTreeMap::new();
                presets.insert("Default".to_owned(), default_preset());
                (presets, format!("Preset non leggibili: {error}"))
            }
        };
        let mut settings = Self {
            workflow: default_workflow(),
            control: true,
            independent_selection: true,
            expand: 0.2,
            selection_flatten: false,
            clean: false,
            crop_content: false,
            export: false,
            upscale_enabled: false,
            upscale_model: "Real-ESRGAN — generale".to_owned(),
            upscale_factor: 4,
            upscale_tile: 96,
            upscale_device: "Auto".to_owned(),
            mask: [0.0, 255.0, 0.0, 0.0, 0.0, 0.0],
            selected_preset: "Default".to_owned(),
            preset_name: String::new(),
            presets,
            message,
            step_to_add: "delete".to_owned(),
            insert_position: 2,
            confirm_overwrite: false,
            confirm_delete: false,
            base: default_preset(),
            store,
        };
        if let Some(default) = settings.presets.get("Default").cloned() {
            settings.apply_value(default);
        }
        match read_automation_configuration(&automation_configuration_path()) {
            Ok(Some(config)) => {
                settings.apply_value(config);
                settings.message = "Configurazione automazione personale caricata.".to_owned();
            }
            Ok(None) => {}
            Err(error) => settings.message = error,
        }
        settings
    }

    fn apply_value(&mut self, value: Value) {
        self.base = match normalize_preset(&value) {
            Ok(normalized) => normalized,
            Err(error) => {
                self.message = error;
                default_preset()
            }
        };
        self.workflow = normalize_workflow(&self.base);
        self.control = self.base["control"].as_bool().unwrap_or(true);
        self.independent_selection = self.base["independent_selection"].as_bool().unwrap_or(true);
        self.expand = self.base["expand"]
            .as_f64()
            .unwrap_or(0.2)
            .clamp(0.0, 200.0);
        self.selection_flatten = self.base["selection_flatten"].as_bool().unwrap_or(false);
        self.clean = self.base["clean"].as_bool().unwrap_or(false);
        self.crop_content = self.base["crop_content"].as_bool().unwrap_or(false);
        self.export = self.base["export"].as_bool().unwrap_or(false);
        self.upscale_enabled = self.base["upscale"]["enabled"].as_bool().unwrap_or(false);
        self.upscale_model = self.base["upscale"]["model"]
            .as_str()
            .unwrap_or("Real-ESRGAN — generale")
            .to_owned();
        self.upscale_factor = self.base["upscale"]["factor"]
            .as_u64()
            .unwrap_or(4)
            .clamp(2, 4) as u8;
        self.upscale_tile = self.base["upscale"]["tile"]
            .as_u64()
            .unwrap_or(96)
            .clamp(64, 256) as u16;
        self.upscale_device = self.base["upscale"]["device"]
            .as_str()
            .unwrap_or("Auto")
            .to_owned();
        if let Some(values) = self.base["mask"]
            .as_array()
            .filter(|values| values.len() == 6)
        {
            for (target, value) in self.mask.iter_mut().zip(values) {
                *target = value.as_f64().unwrap_or(0.0);
            }
        }
    }

    pub fn load_preset(&mut self, name: &str) -> bool {
        let Some(value) = self.presets.get(name).cloned() else {
            self.message = "Preset non trovato.".to_owned();
            return false;
        };
        self.apply_value(value);
        self.selected_preset = name.to_owned();
        self.preset_name = if name.eq_ignore_ascii_case("default") {
            String::new()
        } else {
            name.to_owned()
        };
        self.message = format!("Caricato: {name}");
        true
    }

    pub fn current_value(&self) -> Value {
        let mut value = self.base.clone();
        value["workflow"] = json!(self.workflow);
        value["step_order"] = json!(
            self.workflow
                .iter()
                .map(|item| item["id"].clone())
                .collect::<Vec<_>>()
        );
        let mut flags = Map::new();
        for action in ACTIONS {
            flags.insert(
                (*action).to_owned(),
                json!(self.workflow.iter().any(
                    |item| item["action"] == *action && item["enabled"].as_bool() == Some(true)
                )),
            );
        }
        flags.insert("recognize".to_owned(), json!(true));
        value["steps"] = Value::Object(flags);
        value["control"] = json!(self.control);
        value["independent_selection"] = json!(self.independent_selection);
        value["expand"] = json!(self.expand.clamp(0.0, 200.0));
        value["selection_flatten"] = json!(self.selection_flatten);
        value["clean"] = json!(self.clean);
        value["crop_content"] = json!(self.crop_content);
        value["export"] = json!(self.export);
        value["upscale"] = json!({
            "enabled": self.upscale_enabled,
            "model": self.upscale_model,
            "factor": self.upscale_factor,
            "tile": self.upscale_tile,
            "device": self.upscale_device,
        });
        value["mask"] = json!(self.mask);
        value
    }

    pub fn save_preset(&mut self) -> bool {
        match self.store.save(&self.preset_name, &self.current_value()) {
            Ok(name) => match self.store.load() {
                Ok(presets) => {
                    self.presets = presets;
                    self.selected_preset = name.clone();
                    self.preset_name = name.clone();
                    self.base = self.current_value();
                    self.message = format!("Preset salvato: {name}");
                    true
                }
                Err(error) => {
                    self.message = format!("Preset salvato, ma la rilettura è fallita: {error}");
                    false
                }
            },
            Err(error) => {
                self.message = error;
                false
            }
        }
    }

    pub fn save_configuration(&mut self) -> bool {
        match write_automation_configuration(&automation_configuration_path(), &self.current_value()) {
            Ok(()) => {
                self.message = "Configurazione automazione salvata per i prossimi avvii.".to_owned();
                true
            }
            Err(error) => {
                self.message = error;
                false
            }
        }
    }

    pub fn add_step(&mut self, action: &str, position: usize) -> bool {
        if !ACTIONS.contains(&action) || action == "recognize" {
            self.message = "Riconosci soggetto è sempre il primo passaggio.".to_owned();
            return false;
        }
        let next_id = (1..=self.workflow.len() + 1)
            .map(|index| format!("{action}_{index}"))
            .find(|id| !self.workflow.iter().any(|item| item["id"] == *id))
            .unwrap_or_else(|| action.to_owned());
        let step = normalized_step(&json!({"enabled": true}), next_id, action);
        let index = position.clamp(1, self.workflow.len());
        self.workflow.insert(index, step);
        self.insert_position = index + 1;
        self.confirm_overwrite = false;
        self.message = format!("Passaggio aggiunto in posizione {}.", index + 1);
        true
    }

    pub fn move_step(&mut self, index: usize, delta: isize) -> bool {
        let Some(target) = index.checked_add_signed(delta) else {
            return false;
        };
        if index == 0 || target == 0 || target >= self.workflow.len() {
            return false;
        }
        self.workflow.swap(index, target);
        self.insert_position = (target + 1).min(self.workflow.len());
        self.confirm_overwrite = false;
        true
    }

    pub fn remove_step(&mut self, index: usize) -> bool {
        if index == 0 || index >= self.workflow.len() {
            return false;
        }
        self.workflow.remove(index);
        self.insert_position = self.insert_position.min(self.workflow.len()).max(1);
        self.confirm_overwrite = false;
        true
    }

    pub fn delete_selected_preset(&mut self) -> bool {
        let name = self.selected_preset.clone();
        match self.store.delete(&name) {
            Ok(()) => match self.store.load() {
                Ok(presets) => {
                    self.presets = presets;
                    self.preset_name.clear();
                    self.selected_preset = "Default".to_owned();
                    self.load_preset("Default");
                    self.message = format!("Preset eliminato: {name}");
                    true
                }
                Err(error) => {
                    self.message = format!("Preset eliminato, ma la rilettura è fallita: {error}");
                    false
                }
            },
            Err(error) => {
                self.message = error;
                false
            }
        }
    }
}

pub(crate) fn replace_file(temp: &Path, destination: &Path) -> io::Result<()> {
    #[cfg(windows)]
    {
        use std::{ffi::OsStr, os::windows::ffi::OsStrExt};
        #[link(name = "kernel32")]
        unsafe extern "system" {
            fn MoveFileExW(existing: *const u16, replacement: *const u16, flags: u32) -> i32;
        }
        fn wide(value: &OsStr) -> Vec<u16> {
            value.encode_wide().chain(std::iter::once(0)).collect()
        }
        let from = wide(temp.as_os_str());
        let to = wide(destination.as_os_str());
        if unsafe { MoveFileExW(from.as_ptr(), to.as_ptr(), 0x1 | 0x8) } != 0 {
            Ok(())
        } else {
            Err(io::Error::last_os_error())
        }
    }
    #[cfg(not(windows))]
    {
        fs::rename(temp, destination)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        sync::atomic::{AtomicU64, Ordering},
        time::{SystemTime, UNIX_EPOCH},
    };

    static NEXT_TEST_DIR: AtomicU64 = AtomicU64::new(1);

    fn temp_store() -> (PathBuf, PresetStore) {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock after epoch")
            .as_nanos();
        let unique = NEXT_TEST_DIR.fetch_add(1, Ordering::Relaxed);
        let dir = env::temp_dir().join(format!(
            "aahc-automation-store-{}-{nonce}-{unique}",
            std::process::id()
        ));
        let path = dir.join("config").join("automation_presets.json");
        (dir, PresetStore::at(path))
    }

    #[test]
    fn default_workflow_starts_with_recognition_and_has_repeatable_deletions() {
        let workflow = default_workflow();
        assert_eq!(workflow.first().unwrap()["action"], "recognize");
        assert_eq!(
            workflow
                .iter()
                .filter(|item| item["action"] == "delete")
                .count(),
            2
        );
        assert_eq!(workflow[2]["count"], 3);
        assert!(
            workflow
                .iter()
                .any(|item| item["action"] == "repeat_cleanup" && item["enabled"] == false)
        );
    }

    #[test]
    fn normalizes_duplicate_actions_and_rejects_bad_legacy_mask() {
        let config = json!({
            "workflow": [
                {"id":"recognize","action":"recognize","enabled":false},
                {"id":"erase","action":"delete","count":1000,"enabled":true},
                {"id":"erase","action":"delete","count":0,"enabled":true},
                {"id":"unknown","action":"delete_all","enabled":true}
            ],
            "mask": [0,255,0,0,0,0]
        });
        let normalized = normalize_preset(&config).unwrap();
        let workflow = normalized["workflow"].as_array().unwrap();
        assert_eq!(workflow.len(), 3);
        assert_eq!(workflow[0]["action"], "recognize");
        assert_eq!(workflow[1]["count"], 100);
        assert_eq!(workflow[2]["count"], 1);
        assert_ne!(workflow[1]["id"], workflow[2]["id"]);
        assert!(normalize_preset(&json!({"mask": [0, 255]})).is_err());
    }

    #[test]
    fn rejects_mask_values_outside_the_python_worker_ranges() {
        for mask in [
            json!([0, 255, 0, 0, 0, 101]),
            json!([0, 255, 0, 3.1, 0, 0]),
            json!([240, 200, 0, 0, 0, 0]),
            json!([0, 255, -5.1, 0, 0, 0]),
            json!([0, 255, 0, 0, 20.1, 0]),
        ] {
            let mut config = default_preset();
            config["mask"] = mask;
            assert!(normalize_preset(&config).is_err());
        }

        let mut valid = default_preset();
        valid["mask"] = json!([254, 255, 5, 3, 20, 100]);
        assert!(normalize_preset(&valid).is_ok());
    }

    #[test]
    fn migrates_fixed_legacy_sequence() {
        let old = json!({
            "step_order": ["recognize", "delete_first", "invert_second", "delete_second"],
            "steps": {"delete_first": true, "invert_second": false, "delete_second": true},
            "first_count": 4,
            "second_count": 2,
            "mask": [0,255,0,0,0,0]
        });
        let workflow = normalize_preset(&old).unwrap()["workflow"]
            .as_array()
            .unwrap()
            .clone();
        assert_eq!(workflow[0]["action"], "recognize");
        assert_eq!(workflow[1]["count"], 4);
        assert_eq!(workflow[2]["enabled"], false);
        assert_eq!(workflow[3]["count"], 2);
    }

    #[test]
    fn preset_store_roundtrips_custom_and_protects_default() {
        let (dir, store) = temp_store();
        let config = default_preset();
        assert!(store.save("Default", &config).is_err());
        assert_eq!(store.save("Test", &config).unwrap(), "Test");
        assert_eq!(store.load().unwrap().len(), 2);
        assert!(store.delete("Default").is_err());
        store.delete("Test").unwrap();
        assert_eq!(store.load().unwrap().len(), 1);
        let _ = fs::remove_dir_all(dir);
    }

    #[test]
    fn automation_configuration_roundtrips_independently_of_presets() {
        let (dir, store) = temp_store();
        let path = store.path.with_file_name("automation_config.json");
        let mut config = default_preset();
        config["control"] = json!(false);
        config["expand"] = json!(3.5);

        write_automation_configuration(&path, &config).unwrap();
        let loaded = read_automation_configuration(&path).unwrap().unwrap();
        assert_eq!(loaded["control"], false);
        assert_eq!(loaded["expand"], 3.5);
        assert!(store.load().unwrap().keys().all(|name| name == "Default"));

        fs::write(&path, b"not json").unwrap();
        assert!(read_automation_configuration(&path).is_err());
        let _ = fs::remove_dir_all(dir);
    }

    #[test]
    fn workflow_editor_inserts_reorders_and_removes_without_moving_recognition() {
        let (dir, store) = temp_store();
        let mut presets = BTreeMap::new();
        presets.insert("Default".to_owned(), default_preset());
        let mut settings = AutomationSettings {
            workflow: default_workflow(),
            control: true,
            independent_selection: true,
            expand: 0.2,
            selection_flatten: false,
            clean: false,
            crop_content: false,
            export: false,
            upscale_enabled: false,
            upscale_model: "Real-ESRGAN — generale".to_owned(),
            upscale_factor: 4,
            upscale_tile: 96,
            upscale_device: "Auto".to_owned(),
            mask: [0.0, 255.0, 0.0, 0.0, 0.0, 0.0],
            selected_preset: "Default".to_owned(),
            preset_name: String::new(),
            presets,
            message: String::new(),
            step_to_add: "delete".to_owned(),
            insert_position: 2,
            confirm_overwrite: false,
            confirm_delete: false,
            base: default_preset(),
            store,
        };

        assert!(settings.add_step("delete", 2));
        assert_eq!(settings.workflow[0]["action"], "recognize");
        assert_eq!(
            settings
                .workflow
                .iter()
                .filter(|item| item["action"] == "delete")
                .count(),
            3
        );
        assert!(settings.move_step(1, 1));
        assert_eq!(settings.workflow[0]["action"], "recognize");
        assert!(settings.remove_step(2));
        assert_eq!(settings.workflow[0]["action"], "recognize");
        assert!(!settings.remove_step(0));
        let _ = fs::remove_dir_all(dir);
    }

    #[test]
    fn automation_settings_save_load_and_delete_custom_presets() {
        let (dir, store) = temp_store();
        let mut settings = AutomationSettings {
            workflow: default_workflow(),
            control: true,
            independent_selection: true,
            expand: 0.2,
            selection_flatten: false,
            clean: false,
            crop_content: false,
            export: false,
            upscale_enabled: false,
            upscale_model: "Real-ESRGAN — generale".to_owned(),
            upscale_factor: 4,
            upscale_tile: 96,
            upscale_device: "Auto".to_owned(),
            mask: [0.0, 255.0, 0.0, 0.0, 0.0, 0.0],
            selected_preset: "Default".to_owned(),
            preset_name: "Batch accurato".to_owned(),
            presets: store.load().unwrap(),
            message: String::new(),
            step_to_add: "delete".to_owned(),
            insert_position: 2,
            confirm_overwrite: false,
            confirm_delete: false,
            base: default_preset(),
            store,
        };

        settings
            .workflow
            .insert(2, step("delete_3", "delete", true));
        settings.workflow[2]["count"] = json!(4);
        settings.control = false;
        settings.export = true;
        settings.upscale_enabled = true;
        settings.upscale_model = "Real-ESRGAN — anime".to_owned();
        settings.upscale_factor = 3;
        settings.upscale_tile = 128;
        settings.upscale_device = "GPU NVIDIA".to_owned();
        assert!(settings.save_preset());
        assert_eq!(settings.selected_preset, "Batch accurato");
        assert_eq!(
            settings.presets["Batch accurato"]["workflow"][2]["count"],
            4
        );

        settings.workflow.clear();
        settings.control = true;
        assert!(settings.load_preset("Batch accurato"));
        assert_eq!(settings.workflow[0]["action"], "recognize");
        assert_eq!(settings.workflow[2]["count"], 4);
        assert!(!settings.control);
        assert!(settings.export);
        assert!(settings.upscale_enabled);
        assert_eq!(settings.upscale_model, "Real-ESRGAN — anime");
        assert_eq!(settings.upscale_factor, 3);
        assert_eq!(settings.upscale_tile, 128);
        assert_eq!(settings.upscale_device, "GPU NVIDIA");
        assert!(settings.delete_selected_preset());
        // The helper reloads from disk and cannot delete the protected Default preset.
        assert!(settings.load_preset("Default"));
        assert!(!settings.delete_selected_preset());
        assert!(settings.presets.contains_key("Default"));
        assert!(!settings.presets.contains_key("Batch accurato"));
        let _ = fs::remove_dir_all(dir);
    }
}
