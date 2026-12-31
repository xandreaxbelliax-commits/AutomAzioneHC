//! Persistent, single-file presets for raster brush tips.

use crate::brush_engine::{BrushColorStop, BrushPaletteColor, BrushSegments, BrushSettings};
use crate::fill_engine::{GradientMode, GradientOpacityStop};
use image::RgbaImage;
use serde_json::{Value, json};
use std::fs::{self, File};
use std::io::{Cursor, Read, Write};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use zip::{CompressionMethod, ZipArchive, ZipWriter, write::SimpleFileOptions};

const PRESET_EXTENSION: &str = "ahbrush";
const MANIFEST_ENTRY: &str = "preset.json";
const TIP_ENTRY: &str = "tip.png";
const HEAD_ENTRY: &str = "head.png";
const BODY_ENTRY: &str = "body.png";
const TAIL_ENTRY: &str = "tail.png";
const MAX_MANIFEST_BYTES: u64 = 64 * 1024;
const MAX_PNG_BYTES: u64 = 128 * 1024 * 1024;
const MAX_ARCHIVE_BYTES: u64 = MAX_PNG_BYTES * 4 + MAX_MANIFEST_BYTES;
const MAX_TIP_DIMENSION: u32 = 4096;
const MAX_TIP_PIXELS: u64 = 16_777_216;
const MAX_TOTAL_IMAGE_PIXELS: u64 = 16_777_216;
static NEXT_TEMP_FILE: AtomicU64 = AtomicU64::new(1);

#[derive(Clone, Debug)]
pub struct SavedBrushPreset {
    pub name: String,
    pub effects: Value,
    pub settings: BrushSettings,
    pub stabilization: f32,
    pub curve_smoothing: f32,
    pub line_step_degrees: f32,
    pub preserve_color: bool,
    pub align_to_path: bool,
    pub use_gradient: bool,
    pub gradient_stops: Vec<BrushColorStop>,
    pub gradient_opacity_stops: Vec<GradientOpacityStop>,
    pub tip: Option<RgbaImage>,
    pub palette: Vec<BrushPaletteColor>,
    pub segments: Option<BrushSegments>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct BrushPresetEntry {
    pub name: String,
    pub path: PathBuf,
}

pub fn preset_directory() -> PathBuf {
    #[cfg(target_os = "windows")]
    let root = std::env::var_os("LOCALAPPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(std::env::temp_dir);

    #[cfg(not(target_os = "windows"))]
    let root = std::env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|home| PathBuf::from(home).join(".local/share")))
        .unwrap_or_else(std::env::temp_dir);

    root.join("AutomAzioneHC-Next").join("brush-presets")
}

pub fn list_presets(directory: &Path) -> Result<Vec<BrushPresetEntry>, String> {
    let entries = match fs::read_dir(directory) {
        Ok(entries) => entries,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(Vec::new()),
        Err(error) => return Err(format!("Lettura preset pennello non riuscita: {error}")),
    };
    let mut presets = Vec::new();
    for entry in entries.flatten() {
        let path = entry.path();
        if path.extension().and_then(|extension| extension.to_str()) != Some(PRESET_EXTENSION) {
            continue;
        }
        if let Ok(name) = read_name(&path) {
            presets.push(BrushPresetEntry { name, path });
        }
    }
    presets.sort_by(|first, second| first.name.to_lowercase().cmp(&second.name.to_lowercase()));
    Ok(presets)
}

pub fn save_preset(directory: &Path, preset: &SavedBrushPreset) -> Result<PathBuf, String> {
    let name = preset.name.trim();
    let stem = safe_stem(name)?;
    validate_preset(preset)?;
    fs::create_dir_all(directory)
        .map_err(|error| format!("Creazione cartella preset non riuscita: {error}"))?;

    let path = directory.join(format!("{stem}.{PRESET_EXTENSION}"));
    let temp_id = NEXT_TEMP_FILE.fetch_add(1, Ordering::Relaxed);
    let temp_path = directory.join(format!(".{stem}-{}-{temp_id}.tmp", std::process::id()));
    let manifest = serde_json::to_vec(&manifest_value(preset))
        .map_err(|error| format!("Serializzazione preset non riuscita: {error}"))?;
    let tip_png = preset
        .tip
        .as_ref()
        .map(|tip| encode_png(tip, "punta"))
        .transpose()?;
    let segment_pngs = preset
        .segments
        .as_ref()
        .map(|segments| {
            Ok::<_, String>((
                encode_png(segments.head.as_deref().expect("validated head"), "testa")?,
                encode_png(segments.body.as_deref().expect("validated body"), "corpo")?,
                encode_png(segments.tail.as_deref().expect("validated tail"), "coda")?,
            ))
        })
        .transpose()?;

    let mut writer = ZipWriter::new(
        File::create(&temp_path)
            .map_err(|error| format!("Creazione file preset non riuscita: {error}"))?,
    );
    let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
    writer
        .start_file(MANIFEST_ENTRY, options)
        .map_err(|error| format!("Scrittura impostazioni preset non riuscita: {error}"))?;
    writer
        .write_all(&manifest)
        .map_err(|error| format!("Scrittura impostazioni preset non riuscita: {error}"))?;
    if let Some(tip_png) = tip_png {
        writer
            .start_file(TIP_ENTRY, options)
            .map_err(|error| format!("Scrittura punta preset non riuscita: {error}"))?;
        writer
            .write_all(&tip_png)
            .map_err(|error| format!("Scrittura punta preset non riuscita: {error}"))?;
    }
    if let Some((head, body, tail)) = segment_pngs {
        for (entry, png) in [(HEAD_ENTRY, head), (BODY_ENTRY, body), (TAIL_ENTRY, tail)] {
            writer
                .start_file(entry, options)
                .map_err(|error| format!("Scrittura segmento {entry} non riuscita: {error}"))?;
            writer
                .write_all(&png)
                .map_err(|error| format!("Scrittura segmento {entry} non riuscita: {error}"))?;
        }
    }
    let file = writer
        .finish()
        .map_err(|error| format!("Chiusura file preset non riuscita: {error}"))?;
    file.sync_all()
        .map_err(|error| format!("Salvataggio preset su disco non riuscito: {error}"))?;

    replace_file(&temp_path, &path)?;
    Ok(path)
}

pub fn load_preset(path: &Path) -> Result<SavedBrushPreset, String> {
    let file =
        File::open(path).map_err(|error| format!("Apertura preset non riuscita: {error}"))?;
    let size = file
        .metadata()
        .map_err(|error| format!("Lettura dimensione preset non riuscita: {error}"))?
        .len();
    if size > MAX_ARCHIVE_BYTES {
        return Err("Il file preset supera la dimensione massima consentita.".to_owned());
    }
    let mut archive = ZipArchive::new(file)
        .map_err(|error| format!("Il file non è un preset pennello valido: {error}"))?;
    if archive.len() > 8 {
        return Err("Il preset contiene troppe voci.".to_owned());
    }
    let mut manifest_bytes = read_entry_limited(&mut archive, MANIFEST_ENTRY, MAX_MANIFEST_BYTES)?;
    let manifest: Value = serde_json::from_slice(&manifest_bytes)
        .map_err(|error| format!("Impostazioni preset non valide: {error}"))?;
    manifest_bytes.clear();
    let version = manifest.get("version").and_then(Value::as_u64).unwrap_or(0);
    let tip = if version >= 7 && manifest.get("has_tip").and_then(Value::as_bool) == Some(false) {
        None
    } else {
        Some(read_png_entry(&mut archive, TIP_ENTRY, "punta")?)
    };
    let segments =
        if version >= 4 && manifest.get("composable").and_then(Value::as_bool) == Some(true) {
            Some(BrushSegments {
                head: Some(Arc::new(read_png_entry(&mut archive, HEAD_ENTRY, "testa")?)),
                body: Some(Arc::new(read_png_entry(&mut archive, BODY_ENTRY, "corpo")?)),
                tail: Some(Arc::new(read_png_entry(&mut archive, TAIL_ENTRY, "coda")?)),
            })
        } else {
            None
        };
    preset_from_manifest(manifest, tip, segments)
}

pub fn delete_preset(path: &Path) -> Result<(), String> {
    if path.extension().and_then(|extension| extension.to_str()) != Some(PRESET_EXTENSION) {
        return Err("Seleziona un preset .ahbrush per eliminarlo.".to_owned());
    }
    fs::remove_file(path).map_err(|error| format!("Eliminazione preset non riuscita: {error}"))
}

fn read_name(path: &Path) -> Result<String, String> {
    let file = File::open(path).map_err(|error| error.to_string())?;
    let mut archive = ZipArchive::new(file).map_err(|error| error.to_string())?;
    if archive.len() > 8 {
        return Err("Il preset contiene troppe voci.".to_owned());
    }
    let mut bytes = read_entry_limited(&mut archive, MANIFEST_ENTRY, MAX_MANIFEST_BYTES)?;
    let manifest: Value = serde_json::from_slice(&bytes).map_err(|error| error.to_string())?;
    bytes.clear();
    if !supported_manifest(&manifest) {
        return Err("Formato o versione preset non supportati.".to_owned());
    }
    manifest
        .get("name")
        .and_then(Value::as_str)
        .filter(|name| !name.trim().is_empty())
        .map(str::to_owned)
        .ok_or_else(|| "Il preset non contiene un nome valido.".to_owned())
}

fn read_entry_limited<R: Read + std::io::Seek>(
    archive: &mut ZipArchive<R>,
    name: &str,
    limit: u64,
) -> Result<Vec<u8>, String> {
    let mut entry = archive
        .by_name(name)
        .map_err(|error| format!("Il preset non contiene {name}: {error}"))?;
    if entry.size() > limit {
        return Err(format!("La voce {name} supera la dimensione consentita."));
    }
    let mut bytes = Vec::with_capacity(entry.size() as usize);
    entry
        .read_to_end(&mut bytes)
        .map_err(|error| format!("Lettura di {name} non riuscita: {error}"))?;
    Ok(bytes)
}

fn read_png_entry<R: Read + std::io::Seek>(
    archive: &mut ZipArchive<R>,
    name: &str,
    label: &str,
) -> Result<RgbaImage, String> {
    let mut bytes = read_entry_limited(archive, name, MAX_PNG_BYTES)?;
    let decoded = image::load_from_memory_with_format(&bytes, image::ImageFormat::Png)
        .map_err(|error| format!("Segmento PNG {label} non valido: {error}"))?
        .to_rgba8();
    bytes.clear();
    validate_tip(&decoded)?;
    Ok(decoded)
}

fn encode_png(image: &RgbaImage, label: &str) -> Result<Vec<u8>, String> {
    let mut png = Cursor::new(Vec::new());
    image::DynamicImage::ImageRgba8(image.clone())
        .write_to(&mut png, image::ImageFormat::Png)
        .map_err(|error| format!("Codifica PNG {label} non riuscita: {error}"))?;
    if png.get_ref().len() as u64 > MAX_PNG_BYTES {
        return Err(format!(
            "Il PNG {label} supera la dimensione massima consentita."
        ));
    }
    Ok(png.into_inner())
}

fn manifest_value(preset: &SavedBrushPreset) -> Value {
    json!({
        "format": "automazionehc-brush",
        "version": 8,
        "has_tip": preset.tip.is_some(),
        "composable": preset.segments.is_some(),
        "name": preset.name.trim(),
        "settings": {
            "size": preset.settings.size,
            "hardness": preset.settings.hardness,
            "feather": preset.settings.feather,
            "opacity": preset.settings.opacity,
            "flow": preset.settings.flow,
            "spacing": preset.settings.spacing,
            "scatter": preset.settings.scatter,
            "scatter_both_axes": preset.settings.scatter_both_axes,
            "count": preset.settings.count,
            "count_jitter": preset.settings.count_jitter,
            "size_jitter": preset.settings.size_jitter,
            "rotation_jitter": preset.settings.rotation_jitter,
            "angle_degrees": preset.settings.angle_degrees,
            "roundness": preset.settings.roundness,
            "flip_x": preset.settings.flip_x,
            "flip_y": preset.settings.flip_y,
            "follow_direction": preset.settings.follow_direction,
            "grain": preset.settings.grain,
            "weave": preset.settings.weave,
            "weave_period": preset.settings.weave_period,
            "opacity_jitter": preset.settings.opacity_jitter,
            "fade_imprints": preset.settings.fade_imprints,
            "gradient_mode": preset.settings.gradient_mode.key(),
            "gradient_angle_degrees": preset.settings.gradient_angle_degrees,
            "use_gradient": preset.use_gradient,
            "gradient_stops": preset.gradient_stops.iter().map(|stop| json!({
                "position": stop.position,
                "color": stop.color,
            })).collect::<Vec<_>>(),
            "gradient_opacity_stops": preset.gradient_opacity_stops.iter().map(|stop| json!({
                "position": stop.position,
                "opacity": stop.opacity,
            })).collect::<Vec<_>>(),
            "palette": preset.palette.iter().map(|entry| json!({
                "color": entry.color,
                "weight": entry.weight,
            })).collect::<Vec<_>>(),
            "stabilization": preset.stabilization,
            "curve_smoothing": preset.curve_smoothing,
            "line_step_degrees": preset.line_step_degrees,
            "preserve_color": preset.preserve_color,
            "align_to_path": preset.align_to_path,
            "effects": preset.effects
        }
    })
}

fn preset_from_manifest(
    manifest: Value,
    tip: Option<RgbaImage>,
    segments: Option<BrushSegments>,
) -> Result<SavedBrushPreset, String> {
    if !supported_manifest(&manifest) {
        return Err("Versione o formato preset pennello non supportato.".to_owned());
    }
    let version = manifest.get("version").and_then(Value::as_u64).unwrap_or(0);
    let name = manifest
        .get("name")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|name| !name.is_empty())
        .ok_or_else(|| "Nome preset mancante.".to_owned())?;
    let settings = manifest
        .get("settings")
        .ok_or_else(|| "Impostazioni preset mancanti.".to_owned())?;
    let preset = SavedBrushPreset {
        name: name.to_owned(),
        effects: settings.get("effects").cloned().unwrap_or_else(|| json!({})),
        settings: BrushSettings {
            lock_alpha: false,
            size: read_float(settings, "size")?,
            hardness: read_float(settings, "hardness")?,
            feather: if settings.get("feather").is_some() { read_float(settings, "feather")? } else { 0.0 },
            gradient_mode: match settings.get("gradient_mode") {
                Some(value) => value.as_str().and_then(GradientMode::from_key)
                    .ok_or_else(|| "Il tipo di gradiente del preset non è valido.".to_owned())?,
                None => GradientMode::Linear,
            },
            gradient_angle_degrees: if settings.get("gradient_angle_degrees").is_some() {
                read_float(settings, "gradient_angle_degrees")?
            } else {
                0.0
            },
            opacity: read_float(settings, "opacity")?,
            flow: read_float(settings, "flow")?,
            spacing: read_float(settings, "spacing")?,
            scatter: if version >= 2 {
                read_float(settings, "scatter")?
            } else {
                0.0
            },
            scatter_both_axes: if version >= 5 {
                read_bool(settings, "scatter_both_axes")?
            } else {
                true
            },
            count: if version >= 2 {
                settings
                    .get("count")
                    .and_then(Value::as_u64)
                    .and_then(|value| u8::try_from(value).ok())
                    .ok_or_else(|| "Il valore count del preset non è valido.".to_owned())?
            } else {
                1
            },
            count_jitter: if version >= 5 {
                read_float(settings, "count_jitter")?
            } else {
                0.0
            },
            size_jitter: if version >= 2 {
                read_float(settings, "size_jitter")?
            } else {
                0.0
            },
            rotation_jitter: if version >= 2 {
                read_float(settings, "rotation_jitter")?
            } else {
                0.0
            },
            angle_degrees: if version >= 6 {
                read_float(settings, "angle_degrees")?
            } else {
                0.0
            },
            roundness: if version >= 6 {
                read_float(settings, "roundness")?
            } else {
                1.0
            },
            flip_x: if version >= 6 {
                read_bool(settings, "flip_x")?
            } else {
                false
            },
            flip_y: if version >= 6 {
                read_bool(settings, "flip_y")?
            } else {
                false
            },
            follow_direction: if version >= 6 {
                read_bool(settings, "follow_direction")?
            } else {
                false
            },
            grain: if version >= 6 {
                read_float(settings, "grain")?
            } else {
                0.0
            },
            weave: if version >= 6 {
                read_float(settings, "weave")?
            } else {
                0.0
            },
            weave_period: if version >= 6 {
                read_float(settings, "weave_period")?
            } else {
                8.0
            },
            opacity_jitter: if version >= 6 {
                read_float(settings, "opacity_jitter")?
            } else {
                0.0
            },
            fade_imprints: if version >= 6 {
                settings
                    .get("fade_imprints")
                    .and_then(Value::as_u64)
                    .and_then(|value| u16::try_from(value).ok())
                    .ok_or_else(|| "Il valore fade_imprints del preset non è valido.".to_owned())?
            } else {
                0
            },
        },
        stabilization: read_float(settings, "stabilization")?,
        curve_smoothing: if settings.get("curve_smoothing").is_some() {
            read_float(settings, "curve_smoothing")?
        } else {
            0.0
        },
        line_step_degrees: read_float(settings, "line_step_degrees")?,
        preserve_color: read_bool(settings, "preserve_color")?,
        align_to_path: read_bool(settings, "align_to_path")?,
        use_gradient: if version >= 3 {
            read_bool(settings, "use_gradient")?
        } else {
            false
        },
        gradient_stops: if version >= 3 {
            read_gradient_stops(settings)?
        } else {
            Vec::new()
        },
        gradient_opacity_stops: if version >= 8 {
            read_gradient_opacity_stops(settings)?
        } else {
            Vec::new()
        },
        tip,
        palette: if version >= 7 {
            read_palette(settings)?
        } else {
            Vec::new()
        },
        segments,
    };
    validate_preset(&preset)?;
    Ok(preset)
}

fn supported_manifest(manifest: &Value) -> bool {
    manifest.get("format").and_then(Value::as_str) == Some("automazionehc-brush")
        && matches!(
            manifest.get("version").and_then(Value::as_u64),
            Some(1 | 2 | 3 | 4 | 5 | 6 | 7 | 8)
        )
}

fn read_gradient_stops(settings: &Value) -> Result<Vec<BrushColorStop>, String> {
    let stops = settings
        .get("gradient_stops")
        .and_then(Value::as_array)
        .ok_or_else(|| "I colori del gradiente preset non sono validi.".to_owned())?;
    if stops.len() > 16 {
        return Err("Il gradiente può contenere al massimo 16 colori.".to_owned());
    }
    stops
        .iter()
        .map(|stop| {
            let position = stop
                .get("position")
                .and_then(Value::as_f64)
                .filter(|value| value.is_finite())
                .ok_or_else(|| "Posizione colore gradiente non valida.".to_owned())?
                as f32;
            let channels = stop
                .get("color")
                .and_then(Value::as_array)
                .filter(|channels| channels.len() == 4)
                .ok_or_else(|| "Colore gradiente preset non valido.".to_owned())?;
            let mut color = [0_u8; 4];
            for (index, channel) in channels.iter().enumerate() {
                color[index] = channel
                    .as_u64()
                    .and_then(|value| u8::try_from(value).ok())
                    .ok_or_else(|| "Canale colore gradiente fuori intervallo.".to_owned())?;
            }
            Ok(BrushColorStop { position, color })
        })
        .collect()
}

fn read_gradient_opacity_stops(settings: &Value) -> Result<Vec<GradientOpacityStop>, String> {
    let stops = settings.get("gradient_opacity_stops").and_then(Value::as_array)
        .ok_or_else(|| "Le opacità del gradiente preset non sono valide.".to_owned())?;
    if stops.len() > 16 {
        return Err("Il gradiente può contenere al massimo 16 punti di opacità.".to_owned());
    }
    stops.iter().map(|stop| {
        let position = stop.get("position").and_then(Value::as_f64)
            .filter(|value| value.is_finite()).ok_or_else(|| "Posizione opacità non valida.".to_owned())? as f32;
        let opacity = stop.get("opacity").and_then(Value::as_f64)
            .filter(|value| value.is_finite()).ok_or_else(|| "Opacità gradiente non valida.".to_owned())? as f32;
        Ok(GradientOpacityStop { position, opacity })
    }).collect()
}

fn read_palette(settings: &Value) -> Result<Vec<BrushPaletteColor>, String> {
    let palette = settings
        .get("palette")
        .and_then(Value::as_array)
        .ok_or_else(|| "La palette colori preset non è valida.".to_owned())?;
    if palette.len() > 32 {
        return Err("La palette può contenere al massimo 32 colori.".to_owned());
    }
    palette
        .iter()
        .map(|entry| {
            let channels = entry
                .get("color")
                .and_then(Value::as_array)
                .filter(|channels| channels.len() == 4)
                .ok_or_else(|| "Il colore della palette preset non è valido.".to_owned())?;
            let mut color = [0; 4];
            for (index, channel) in channels.iter().enumerate() {
                color[index] = channel
                    .as_u64()
                    .and_then(|value| u8::try_from(value).ok())
                    .ok_or_else(|| "Canale colore della palette fuori intervallo.".to_owned())?;
            }
            let weight = entry
                .get("weight")
                .and_then(Value::as_u64)
                .and_then(|value| u8::try_from(value).ok())
                .ok_or_else(|| "Peso colore della palette fuori intervallo.".to_owned())?;
            Ok(BrushPaletteColor { color, weight })
        })
        .collect()
}

fn read_float(object: &Value, key: &str) -> Result<f32, String> {
    let value = object
        .get(key)
        .and_then(Value::as_f64)
        .filter(|value| value.is_finite())
        .ok_or_else(|| format!("Il valore {key} del preset non è valido."))? as f32;
    Ok(value)
}

fn read_bool(object: &Value, key: &str) -> Result<bool, String> {
    object
        .get(key)
        .and_then(Value::as_bool)
        .ok_or_else(|| format!("L’opzione {key} del preset non è valida."))
}

fn validate_preset(preset: &SavedBrushPreset) -> Result<(), String> {
    safe_stem(&preset.name)?;
    if !preset.effects.as_object().is_some_and(|effects| effects.iter().all(|(key, value)| {
        crate::LAYER_STYLE_KEYS.contains(&key.as_str()) && value.is_object()
    })) {
        return Err("Gli effetti del pennello non sono validi.".to_owned());
    }
    if let Some(tip) = &preset.tip {
        validate_tip(tip)?;
    } else if preset.segments.is_some() {
        return Err("Il pennello componibile deve avere una punta base.".to_owned());
    }
    let settings = preset.settings;
    let valid = settings.size.is_finite()
        && (1.0..=4096.0).contains(&settings.size)
        && settings.hardness.is_finite()
        && (0.0..=1.0).contains(&settings.hardness)
        && settings.feather.is_finite()
        && (0.0..=1.0).contains(&settings.feather)
        && settings.opacity.is_finite()
        && (0.0..=1.0).contains(&settings.opacity)
        && settings.flow.is_finite()
        && (0.0..=1.0).contains(&settings.flow)
        && settings.spacing.is_finite()
        && (0.0..=10.0).contains(&settings.spacing)
        && settings.scatter.is_finite()
        && (0.0..=2.0).contains(&settings.scatter)
        && settings.count_jitter.is_finite()
        && (0.0..=1.0).contains(&settings.count_jitter)
        && (1..=16).contains(&settings.count)
        && settings.size_jitter.is_finite()
        && (0.0..=1.0).contains(&settings.size_jitter)
        && settings.rotation_jitter.is_finite()
        && (0.0..=180.0).contains(&settings.rotation_jitter)
        && settings.angle_degrees.is_finite()
        && (-180.0..=180.0).contains(&settings.angle_degrees)
        && settings.roundness.is_finite()
        && (0.05..=1.0).contains(&settings.roundness)
        && settings.grain.is_finite()
        && (0.0..=1.0).contains(&settings.grain)
        && settings.weave.is_finite()
        && (0.0..=1.0).contains(&settings.weave)
        && settings.weave_period.is_finite()
        && (2.0..=32.0).contains(&settings.weave_period)
        && settings.opacity_jitter.is_finite()
        && (0.0..=1.0).contains(&settings.opacity_jitter)
        && settings.fade_imprints <= 500
        && settings.gradient_angle_degrees.is_finite()
        && (0.0..=360.0).contains(&settings.gradient_angle_degrees)
        && preset.stabilization.is_finite()
        && (0.0..=500.0).contains(&preset.stabilization)
        && preset.curve_smoothing.is_finite()
        && (0.0..=100.0).contains(&preset.curve_smoothing)
        && preset.line_step_degrees.is_finite()
        && (1.0..=90.0).contains(&preset.line_step_degrees)
        && preset.gradient_stops.len() <= 16
        && preset.gradient_opacity_stops.len() <= 16
        && (preset.gradient_opacity_stops.is_empty() || (
            preset.gradient_opacity_stops.len() >= 2
            && preset.gradient_opacity_stops.first().is_some_and(|stop| stop.position == 0.0)
            && preset.gradient_opacity_stops.last().is_some_and(|stop| stop.position == 1.0)
        ))
        && preset.gradient_opacity_stops.iter().enumerate().all(|(index, stop)| {
            stop.position.is_finite() && (0.0..=1.0).contains(&stop.position)
                && stop.opacity.is_finite() && (0.0..=1.0).contains(&stop.opacity)
                && (index == 0 || preset.gradient_opacity_stops[index - 1].position < stop.position)
        })
        && preset.palette.len() <= 32
        && (preset.palette.is_empty()
            || preset
                .palette
                .iter()
                .map(|entry| u16::from(entry.weight))
                .sum::<u16>()
                == 100)
        && preset
            .segments
            .as_ref()
            .is_none_or(BrushSegments::is_complete)
        && preset.segments.as_ref().is_none_or(|segments| {
            let images = [
                segments.head.as_deref().expect("complete segments"),
                segments.body.as_deref().expect("complete segments"),
                segments.tail.as_deref().expect("complete segments"),
            ];
            images.iter().all(|image| validate_tip(image).is_ok())
                && preset
                    .tip
                    .as_ref()
                    .map_or(0, |tip| u64::from(tip.width()) * u64::from(tip.height()))
                    + images
                        .iter()
                        .map(|image| u64::from(image.width()) * u64::from(image.height()))
                        .sum::<u64>()
                    <= MAX_TOTAL_IMAGE_PIXELS
        })
        && (!preset.use_gradient || preset.gradient_stops.len() >= 2)
        && preset
            .gradient_stops
            .iter()
            .enumerate()
            .all(|(index, stop)| {
                stop.position.is_finite()
                    && (0.0..=1.0).contains(&stop.position)
                    && (index == 0 || preset.gradient_stops[index - 1].position < stop.position)
            })
        && (!preset.use_gradient
            || (preset
                .gradient_stops
                .first()
                .is_some_and(|stop| stop.position == 0.0)
                && preset
                    .gradient_stops
                    .last()
                    .is_some_and(|stop| stop.position == 1.0)));
    if !valid {
        return Err("Le impostazioni del preset sono fuori dai limiti supportati.".to_owned());
    }
    Ok(())
}

fn validate_tip(tip: &RgbaImage) -> Result<(), String> {
    let pixels = u64::from(tip.width()) * u64::from(tip.height());
    if tip.width() == 0
        || tip.height() == 0
        || tip.width() > MAX_TIP_DIMENSION
        || tip.height() > MAX_TIP_DIMENSION
        || pixels > MAX_TIP_PIXELS
    {
        return Err("La punta deve misurare al massimo 4096 × 4096 px.".to_owned());
    }
    Ok(())
}

fn safe_stem(name: &str) -> Result<String, String> {
    let name = name.trim();
    if name.is_empty() || name.chars().count() > 100 {
        return Err("Inserisci un nome preset da 1 a 100 caratteri.".to_owned());
    }
    if name
        .chars()
        .any(|character| matches!(character, '/' | '\\' | ':'))
    {
        return Err("Il nome preset non può contenere separatori di percorso.".to_owned());
    }
    let mut stem = String::new();
    let mut separator = false;
    for character in name.chars() {
        if character.is_alphanumeric() || character == '_' || character == '-' {
            stem.push(character);
            separator = false;
        } else if character.is_whitespace() || character == '.' {
            if !separator && !stem.is_empty() {
                stem.push('-');
                separator = true;
            }
        }
    }
    while stem.ends_with('-') || stem.ends_with('.') {
        stem.pop();
    }
    if stem.is_empty() {
        return Err("Il nome preset deve contenere almeno una lettera o un numero.".to_owned());
    }
    Ok(format!("brush-{stem}"))
}

fn replace_file(temp_path: &Path, destination: &Path) -> Result<(), String> {
    if !destination.exists() {
        return fs::rename(temp_path, destination)
            .map_err(|error| format!("Pubblicazione del preset non riuscita: {error}"));
    }
    let backup = destination.with_extension(format!("{PRESET_EXTENSION}.bak"));
    if backup.exists() {
        fs::remove_file(&backup)
            .map_err(|error| format!("Pulizia backup preset non riuscita: {error}"))?;
    }
    fs::rename(destination, &backup)
        .map_err(|error| format!("Preparazione aggiornamento preset non riuscita: {error}"))?;
    match fs::rename(temp_path, destination) {
        Ok(()) => {
            let _ = fs::remove_file(backup);
            Ok(())
        }
        Err(error) => {
            let _ = fs::rename(backup, destination);
            let _ = fs::remove_file(temp_path);
            Err(format!("Aggiornamento preset non riuscito: {error}"))
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    static NEXT_TEST_DIRECTORY: AtomicU64 = AtomicU64::new(1);

    fn temp_directory() -> PathBuf {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let sequence = NEXT_TEST_DIRECTORY.fetch_add(1, Ordering::Relaxed);
        std::env::temp_dir().join(format!(
            "aahc-brush-preset-test-{}-{nonce}-{sequence}",
            std::process::id(),
        ))
    }

    fn sample() -> SavedBrushPreset {
        let mut tip = RgbaImage::new(3, 2);
        tip.put_pixel(1, 0, image::Rgba([22, 200, 80, 255]));
        SavedBrushPreset {
            name: "Erba realistica 1".to_owned(),
            effects: json!({"outer_glow": {"enabled": true, "color": "#33FF77", "size": 4}}),
            settings: BrushSettings {
                lock_alpha: false,
                size: 72.0,
                hardness: 0.6,
                feather: 0.4,
                opacity: 0.8,
                flow: 0.7,
                spacing: 0.23,
                scatter: 0.72,
                scatter_both_axes: false,
                count: 5,
                count_jitter: 0.35,
                size_jitter: 0.3,
                rotation_jitter: 45.0,
                angle_degrees: 28.0,
                roundness: 0.62,
                flip_x: true,
                flip_y: false,
                follow_direction: true,
                grain: 0.35,
                weave: 0.42,
                weave_period: 11.0,
                opacity_jitter: 0.27,
                fade_imprints: 85,
                gradient_mode: GradientMode::Diamond,
                gradient_angle_degrees: 42.0,
            },
            stabilization: 185.0,
            curve_smoothing: 42.0,
            line_step_degrees: 15.0,
            preserve_color: true,
            align_to_path: true,
            use_gradient: true,
            gradient_opacity_stops: vec![
                GradientOpacityStop { position: 0.0, opacity: 1.0 },
                GradientOpacityStop { position: 0.3, opacity: 0.2 },
                GradientOpacityStop { position: 1.0, opacity: 0.8 },
            ],
            gradient_stops: vec![
                BrushColorStop {
                    position: 0.0,
                    color: [20, 200, 80, 255],
                },
                BrushColorStop {
                    position: 0.5,
                    color: [240, 180, 30, 200],
                },
                BrushColorStop {
                    position: 1.0,
                    color: [180, 40, 220, 255],
                },
            ],
            tip: Some(tip),
            palette: vec![
                BrushPaletteColor {
                    color: [20, 200, 80, 255],
                    weight: 40,
                },
                BrushPaletteColor {
                    color: [240, 180, 30, 200],
                    weight: 35,
                },
                BrushPaletteColor {
                    color: [180, 40, 220, 255],
                    weight: 25,
                },
            ],
            segments: Some(BrushSegments {
                head: Some(Arc::new(RgbaImage::from_pixel(
                    2,
                    1,
                    image::Rgba([255, 0, 0, 255]),
                ))),
                body: Some(Arc::new(RgbaImage::from_pixel(
                    3,
                    1,
                    image::Rgba([0, 255, 0, 255]),
                ))),
                tail: Some(Arc::new(RgbaImage::from_pixel(
                    2,
                    1,
                    image::Rgba([0, 0, 255, 255]),
                ))),
            }),
        }
    }

    #[test]
    fn brush_preset_roundtrips_tip_alpha_and_all_settings() {
        let directory = temp_directory();
        let preset = sample();
        let path = save_preset(&directory, &preset).unwrap();
        let loaded = load_preset(&path).unwrap();

        assert_eq!(loaded.name, preset.name);
        assert_eq!(loaded.effects, preset.effects);
        assert_eq!(loaded.settings, preset.settings);
        assert_eq!(loaded.stabilization, preset.stabilization);
        assert_eq!(loaded.curve_smoothing, preset.curve_smoothing);
        assert_eq!(loaded.line_step_degrees, preset.line_step_degrees);
        assert_eq!(loaded.preserve_color, preset.preserve_color);
        assert_eq!(loaded.align_to_path, preset.align_to_path);
        assert_eq!(loaded.use_gradient, preset.use_gradient);
        assert_eq!(loaded.gradient_stops, preset.gradient_stops);
        assert_eq!(loaded.gradient_opacity_stops, preset.gradient_opacity_stops);
        assert_eq!(loaded.tip, preset.tip);
        assert_eq!(loaded.palette, preset.palette);
        let expected_segments = preset.segments.as_ref().unwrap();
        let loaded_segments = loaded.segments.as_ref().unwrap();
        assert_eq!(
            loaded_segments.head.as_deref(),
            expected_segments.head.as_deref()
        );
        assert_eq!(
            loaded_segments.body.as_deref(),
            expected_segments.body.as_deref()
        );
        assert_eq!(
            loaded_segments.tail.as_deref(),
            expected_segments.tail.as_deref()
        );
        assert!(
            list_presets(&directory)
                .unwrap()
                .iter()
                .any(|entry| entry.name == preset.name)
        );

        delete_preset(&path).unwrap();
        assert!(list_presets(&directory).unwrap().is_empty());
        fs::remove_dir_all(directory).unwrap();
    }

    #[test]
    fn saving_same_brush_preset_replaces_it_without_duplicate_entries() {
        let directory = temp_directory();
        let mut first = sample();
        let path = save_preset(&directory, &first).unwrap();
        first.settings.size = 144.0;
        let replaced = save_preset(&directory, &first).unwrap();

        assert_eq!(path, replaced);
        assert_eq!(list_presets(&directory).unwrap().len(), 1);
        assert_eq!(load_preset(&path).unwrap().settings.size, 144.0);
        fs::remove_dir_all(directory).unwrap();
    }

    #[test]
    fn analytic_brush_settings_roundtrip_without_a_png_tip() {
        let directory = temp_directory();
        let mut preset = sample();
        preset.name = "Pennello rotondo".to_owned();
        preset.tip = None;
        preset.palette.clear();
        preset.segments = None;
        let path = save_preset(&directory, &preset).unwrap();
        let loaded = load_preset(&path).unwrap();
        assert!(loaded.tip.is_none());
        assert_eq!(loaded.settings, preset.settings);
        assert_eq!(loaded.name, preset.name);
        assert!(loaded.use_gradient);
        assert_eq!(loaded.gradient_stops, preset.gradient_stops);
        assert_eq!(loaded.gradient_opacity_stops, preset.gradient_opacity_stops);
        assert!(loaded.palette.is_empty());
        fs::remove_dir_all(directory).unwrap();
    }

    #[test]
    fn brush_preset_rejects_path_traversal_and_unsupported_size() {
        let directory = temp_directory();
        let mut preset = sample();
        preset.name = "../../outside".to_owned();
        assert!(save_preset(&directory, &preset).is_err());
        preset.name = "Bad size".to_owned();
        preset.settings.size = 9000.0;
        assert!(save_preset(&directory, &preset).is_err());
        assert!(!directory.exists());
    }

    #[test]
    fn version_one_presets_load_with_neutral_scatter_defaults() {
        let directory = temp_directory();
        fs::create_dir_all(&directory).unwrap();
        let preset = sample();
        let mut manifest = manifest_value(&preset);
        manifest["version"] = json!(1);
        for key in [
            "scatter",
            "scatter_both_axes",
            "count",
            "count_jitter",
            "size_jitter",
            "rotation_jitter",
            "use_gradient",
            "gradient_stops",
        ] {
            manifest["settings"].as_object_mut().unwrap().remove(key);
        }
        let mut png = Cursor::new(Vec::new());
        image::DynamicImage::ImageRgba8(preset.tip.as_ref().unwrap().clone())
            .write_to(&mut png, image::ImageFormat::Png)
            .unwrap();
        let file = File::create(directory.join("legacy.ahbrush")).unwrap();
        let mut archive = ZipWriter::new(file);
        let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
        archive.start_file(MANIFEST_ENTRY, options).unwrap();
        archive
            .write_all(&serde_json::to_vec(&manifest).unwrap())
            .unwrap();
        archive.start_file(TIP_ENTRY, options).unwrap();
        archive.write_all(png.get_ref()).unwrap();
        archive.finish().unwrap();

        let loaded = load_preset(&directory.join("legacy.ahbrush")).unwrap();
        assert_eq!(loaded.settings.scatter, 0.0);
        assert!(loaded.settings.scatter_both_axes);
        assert_eq!(loaded.settings.count, 1);
        assert_eq!(loaded.settings.count_jitter, 0.0);
        assert_eq!(loaded.settings.size_jitter, 0.0);
        assert_eq!(loaded.settings.rotation_jitter, 0.0);
        fs::remove_dir_all(directory).unwrap();
    }

    #[test]
    fn version_two_presets_keep_scatter_and_load_without_gradient_defaults() {
        let directory = temp_directory();
        fs::create_dir_all(&directory).unwrap();
        let preset = sample();
        let mut manifest = manifest_value(&preset);
        manifest["version"] = json!(2);
        for key in ["use_gradient", "gradient_stops"] {
            manifest["settings"].as_object_mut().unwrap().remove(key);
        }
        let mut png = Cursor::new(Vec::new());
        image::DynamicImage::ImageRgba8(preset.tip.as_ref().unwrap().clone())
            .write_to(&mut png, image::ImageFormat::Png)
            .unwrap();
        let file = File::create(directory.join("legacy-v2.ahbrush")).unwrap();
        let mut archive = ZipWriter::new(file);
        let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
        archive.start_file(MANIFEST_ENTRY, options).unwrap();
        archive
            .write_all(&serde_json::to_vec(&manifest).unwrap())
            .unwrap();
        archive.start_file(TIP_ENTRY, options).unwrap();
        archive.write_all(png.get_ref()).unwrap();
        archive.finish().unwrap();

        let loaded = load_preset(&directory.join("legacy-v2.ahbrush")).unwrap();
        assert_eq!(loaded.settings.scatter, preset.settings.scatter);
        assert!(loaded.settings.scatter_both_axes);
        assert_eq!(loaded.settings.count, preset.settings.count);
        assert_eq!(loaded.settings.count_jitter, 0.0);
        assert!(!loaded.use_gradient);
        assert!(loaded.gradient_stops.is_empty());
        fs::remove_dir_all(directory).unwrap();
    }

    #[test]
    fn version_four_presets_load_with_neutral_new_scatter_controls() {
        let directory = temp_directory();
        fs::create_dir_all(&directory).unwrap();
        let preset = sample();
        let mut manifest = manifest_value(&preset);
        manifest["version"] = json!(4);
        manifest["composable"] = json!(false);
        manifest["settings"]
            .as_object_mut()
            .unwrap()
            .remove("scatter_both_axes");
        manifest["settings"]
            .as_object_mut()
            .unwrap()
            .remove("count_jitter");
        let mut png = Cursor::new(Vec::new());
        image::DynamicImage::ImageRgba8(preset.tip.as_ref().unwrap().clone())
            .write_to(&mut png, image::ImageFormat::Png)
            .unwrap();
        let file = File::create(directory.join("legacy-v4.ahbrush")).unwrap();
        let mut archive = ZipWriter::new(file);
        let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
        archive.start_file(MANIFEST_ENTRY, options).unwrap();
        archive
            .write_all(&serde_json::to_vec(&manifest).unwrap())
            .unwrap();
        archive.start_file(TIP_ENTRY, options).unwrap();
        archive.write_all(png.get_ref()).unwrap();
        archive.finish().unwrap();

        let loaded = load_preset(&directory.join("legacy-v4.ahbrush")).unwrap();
        assert!(loaded.settings.scatter_both_axes);
        assert_eq!(loaded.settings.count_jitter, 0.0);
        fs::remove_dir_all(directory).unwrap();
    }

    #[test]
    fn version_five_presets_keep_scatter_and_load_neutral_shape_texture_defaults() {
        let directory = temp_directory();
        fs::create_dir_all(&directory).unwrap();
        let preset = sample();
        let mut manifest = manifest_value(&preset);
        manifest["version"] = json!(5);
        manifest["composable"] = json!(false);
        for key in [
            "angle_degrees",
            "roundness",
            "flip_x",
            "flip_y",
            "follow_direction",
            "grain",
            "weave",
            "weave_period",
            "opacity_jitter",
            "fade_imprints",
        ] {
            manifest["settings"].as_object_mut().unwrap().remove(key);
        }
        let mut png = Cursor::new(Vec::new());
        image::DynamicImage::ImageRgba8(preset.tip.as_ref().unwrap().clone())
            .write_to(&mut png, image::ImageFormat::Png)
            .unwrap();
        let file = File::create(directory.join("legacy-v5.ahbrush")).unwrap();
        let mut archive = ZipWriter::new(file);
        let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
        archive.start_file(MANIFEST_ENTRY, options).unwrap();
        archive
            .write_all(&serde_json::to_vec(&manifest).unwrap())
            .unwrap();
        archive.start_file(TIP_ENTRY, options).unwrap();
        archive.write_all(png.get_ref()).unwrap();
        archive.finish().unwrap();

        let loaded = load_preset(&directory.join("legacy-v5.ahbrush")).unwrap();
        assert_eq!(loaded.settings.scatter, preset.settings.scatter);
        assert_eq!(
            loaded.settings.scatter_both_axes,
            preset.settings.scatter_both_axes
        );
        assert_eq!(loaded.settings.count_jitter, preset.settings.count_jitter);
        assert_eq!(loaded.settings.angle_degrees, 0.0);
        assert_eq!(loaded.settings.roundness, 1.0);
        assert!(!loaded.settings.flip_x);
        assert!(!loaded.settings.flip_y);
        assert!(!loaded.settings.follow_direction);
        assert_eq!(loaded.settings.grain, 0.0);
        assert_eq!(loaded.settings.weave, 0.0);
        assert_eq!(loaded.settings.weave_period, 8.0);
        assert_eq!(loaded.settings.opacity_jitter, 0.0);
        assert_eq!(loaded.settings.fade_imprints, 0);
        fs::remove_dir_all(directory).unwrap();
    }

    #[test]
    fn version_three_presets_keep_gradients_without_composable_segments() {
        let directory = temp_directory();
        fs::create_dir_all(&directory).unwrap();
        let preset = sample();
        let mut manifest = manifest_value(&preset);
        manifest["version"] = json!(3);
        manifest.as_object_mut().unwrap().remove("composable");
        let mut png = Cursor::new(Vec::new());
        image::DynamicImage::ImageRgba8(preset.tip.as_ref().unwrap().clone())
            .write_to(&mut png, image::ImageFormat::Png)
            .unwrap();
        let file = File::create(directory.join("legacy-v3.ahbrush")).unwrap();
        let mut archive = ZipWriter::new(file);
        let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
        archive.start_file(MANIFEST_ENTRY, options).unwrap();
        archive
            .write_all(&serde_json::to_vec(&manifest).unwrap())
            .unwrap();
        archive.start_file(TIP_ENTRY, options).unwrap();
        archive.write_all(png.get_ref()).unwrap();
        archive.finish().unwrap();

        let loaded = load_preset(&directory.join("legacy-v3.ahbrush")).unwrap();
        assert!(loaded.use_gradient);
        assert_eq!(loaded.gradient_stops, preset.gradient_stops);
        assert!(loaded.segments.is_none());
        fs::remove_dir_all(directory).unwrap();
    }
}
