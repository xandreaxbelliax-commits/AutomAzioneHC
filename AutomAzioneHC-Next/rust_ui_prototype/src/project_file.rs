use std::{
    collections::HashSet,
    fs::{self, File, OpenOptions},
    io::{self, Cursor, Read, Write},
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};

use image::{GrayImage, ImageFormat, ImageReader, Rgba, RgbaImage};
use serde_json::{Map, Value, json};
use zip::{CompressionMethod, ZipArchive, ZipWriter, write::SimpleFileOptions};

const MAX_PROJECT_PIXELS: u64 = 320_000_000;
const MAX_PROJECT_LAYERS: usize = 512;
const MAX_ARCHIVE_ENTRIES: usize = 8_192;
const MAX_METADATA_BYTES: u64 = 32 * 1024 * 1024;
const MAX_LAYER_PNG_BYTES: u64 = MAX_PROJECT_PIXELS * 4 + 16 * 1024 * 1024;
const MAX_PRESERVED_ENTRY_BYTES: u64 = MAX_LAYER_PNG_BYTES;
const MAX_PRESERVED_TOTAL_BYTES: u64 = 4 * 1024 * 1024 * 1024;
const MAX_VIDEO_SEQUENCE_FRAMES: usize = 8_000;
const MAX_PROJECT_HISTORY_SNAPSHOTS: usize = 64;
const MAX_WAND_REFERENCES: usize = 1_024;
const HISTORY_SNAPSHOT_PREFIX: &str = "aahc/history/snapshots/";
const HISTORY_UNDO_PREFIX: &str = "aahc/history/undo/";
const HISTORY_REDO_PREFIX: &str = "aahc/history/redo/";
const FALLBACK_TOTAL_PIXELS: u64 = 64_000_000;
const THUMBNAIL_EDGE: u32 = 512;
static NEXT_TEMP_FILE: AtomicU64 = AtomicU64::new(1);

#[derive(Clone, Debug)]
pub struct ProjectLayer {
    pub name: String,
    pub identity: String,
    pub x: i32,
    pub y: i32,
    pub visible: bool,
    pub opacity: u8,
    pub blend_mode: String,
    pub pixels: RgbaImage,
    pub metadata: Value,
}

#[derive(Clone, Debug)]
pub struct ProjectDocument {
    pub size: (u32, u32),
    pub active: usize,
    pub layers: Vec<ProjectLayer>,
    pub selection: Option<GrayImage>,
    pub selection_offset: (i32, i32),
    pub selection_wand_references: Vec<[u8; 3]>,
    pub layer_selections: Vec<ProjectLayerSelection>,
    pub history_snapshots: Vec<ProjectHistorySnapshot>,
    pub history_undo: Vec<ProjectHistorySnapshot>,
    pub history_redo: Vec<ProjectHistorySnapshot>,
    pub metadata: Value,
    pub source_path: Option<PathBuf>,
}

#[derive(Clone, Debug)]
pub struct ProjectHistorySnapshot {
    pub name: String,
    pub size: (u32, u32),
    pub active: usize,
    pub selected_layers: Vec<usize>,
    pub selection_anchor: usize,
            pub pages: Value,
    pub base_opacity: u8,
    pub base_visible: bool,
    pub layers: Vec<ProjectLayer>,
    pub selection: Option<GrayImage>,
    pub selection_offset: (i32, i32),
    pub selection_wand_references: Vec<[u8; 3]>,
    pub layer_selections: Vec<ProjectLayerSelection>,
}

#[derive(Clone, Debug)]
pub struct ProjectLayerSelection {
    pub identity: String,
    pub offset: (i32, i32),
    pub mask: GrayImage,
    pub wand_references: Vec<[u8; 3]>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct VideoSequenceManifest {
    pub source_name: String,
    pub frame_count: usize,
    pub fps: f64,
    pub size: (u32, u32),
    pub selected_frame: usize,
}

// The Python release embeds a session alongside the ordinary layer document.
// Its frame identities are one-based, unlike the Next timeline.
#[derive(Debug)]
pub struct LegacyVideoSession {
    pub source: String,
    pub count: usize,
    pub fps: f64,
    pub size: (u32, u32),
    pub current: usize,
    pub deleted: HashSet<usize>,
    pub enabled: HashSet<usize>,
    pub processed: bool,
    pub results: Value,
    pub offsets: Value,
}

pub fn read_legacy_video_session(path: &Path) -> Result<Option<LegacyVideoSession>, String> {
    let file = File::open(path).map_err(|e| e.to_string())?;
    let mut archive = ZipArchive::new(file).map_err(|e| e.to_string())?;
    if archive.len() > MAX_ARCHIVE_ENTRIES { return Err("Troppe voci nel progetto.".into()); }
    if archive.by_name("video/session.json").is_err() { return Ok(None); }
    let bytes = read_entry_limited(&mut archive, "video/session.json", MAX_METADATA_BYTES)?;
    let session: Value = serde_json::from_slice(&bytes).map_err(|e| format!("Sessione video non valida: {e}"))?;
    let info = &session["info"];
    let count = info["count"].as_u64().unwrap_or(0) as usize;
    let fps = info["fps"].as_f64().unwrap_or(0.0);
    let size = info["size"].as_array().filter(|v| v.len() == 2)
        .ok_or("Dimensioni della sessione video mancanti.")?;
    let size = (value_u32(&size[0], "larghezza video")?, value_u32(&size[1], "altezza video")?);
    validate_pixel_count(size.0, size.1, "Il video")?;
    if count == 0 || count > MAX_VIDEO_SEQUENCE_FRAMES || !fps.is_finite() || !(0.0 < fps && fps <= 240.0) {
        return Err("Numero di frame o frequenza video non validi.".into());
    }
    let indices = |key: &str| -> Result<HashSet<usize>, String> {
        session[key].as_array().ok_or_else(|| format!("Elenco {key} non valido."))?
            .iter().map(|v| v.as_u64().filter(|n| *n >= 1 && *n <= count as u64)
                .map(|n| n as usize - 1).ok_or_else(|| format!("Indice {key} non valido."))).collect()
    };
    let current = session["current"].as_u64().filter(|n| *n >= 1 && *n <= count as u64)
        .map_or(0, |n| n as usize - 1);
    Ok(Some(LegacyVideoSession {
        source: info["source"].as_str().unwrap_or("Video").to_owned(), count, fps, size, current,
        deleted: indices("deleted")?, enabled: indices("enabled")?,
        processed: session["processed"].as_bool().unwrap_or(false),
        results: session["results"].clone(), offsets: session["offsets"].clone(),
    }))
}

pub fn extract_legacy_video_frame(
    path: &Path, session: &LegacyVideoSession, frame: usize, folder: &Path,
) -> Result<(PathBuf, (i32, i32)), String> {
    if frame >= session.count { return Err("Frame fuori intervallo.".into()); }
    let number = frame + 1;
    let result_key = number.to_string();
    let result = session.processed.then(|| session.results.get(&result_key).and_then(Value::as_str)).flatten();
    let expected_result = format!("video/results/{number:08}.png");
    let original = format!("video/cache/frame_{number:08}.png");
    let entry_name = match result {
        Some(name) if name == expected_result => name,
        Some(_) => return Err("Percorso del risultato video non valido.".into()),
        None => &original,
    };
    let file = File::open(path).map_err(|e| e.to_string())?;
    let mut archive = ZipArchive::new(file).map_err(|e| e.to_string())?;
    let mut entry = archive.by_name(entry_name).map_err(|e| format!("Frame {number} mancante: {e}"))?;
    if entry.size() > MAX_LAYER_PNG_BYTES { return Err("Frame troppo grande.".into()); }
    fs::create_dir_all(folder).map_err(|e| e.to_string())?;
    let target = folder.join(format!("frame_{number:08}.png"));
    let mut output = File::create(&target).map_err(|e| e.to_string())?;
    let expected = entry.size();
    let copied = io::copy(&mut entry, &mut output).map_err(|e| e.to_string())?;
    if copied != expected { return Err("Frame incompleto.".into()); }
    let offset = if result.is_some() {
        session.offsets.get(&result_key).and_then(Value::as_array).filter(|v| v.len() == 2)
            .map(|v| (value_to_i64(&v[0]).unwrap_or(0) as i32, value_to_i64(&v[1]).unwrap_or(0) as i32))
            .unwrap_or((0, 0))
    } else { (0, 0) };
    Ok((target, offset))
}

impl ProjectDocument {
    pub fn read(path: &Path) -> Result<Self, String> {
        read_project(path)
    }

    pub fn write(&self, path: &Path) -> Result<(), String> {
        write_project(self, path)
    }
}

pub fn write_video_sequence<F>(
    mut active_frame: ProjectDocument,
    path: &Path,
    manifest: &VideoSequenceManifest,
    mut frame_document: F,
) -> Result<(), String>
where
    F: FnMut(usize, &ProjectDocument) -> Result<ProjectDocument, String>,
{
    validate_video_manifest(manifest)?;
    if active_frame.size != manifest.size {
        return Err("Le dimensioni del frame attivo non corrispondono alla sequenza.".to_owned());
    }
    if let Some(parent) = path
        .parent()
        .filter(|parent| !parent.as_os_str().is_empty())
    {
        if !parent.is_dir() {
            return Err(format!(
                "La cartella di destinazione non esiste: {}",
                parent.display()
            ));
        }
    }

    let staging = std::env::temp_dir().join(format!(
        "automazionehc-video-project-{}-{}",
        std::process::id(),
        NEXT_TEMP_FILE.fetch_add(1, Ordering::Relaxed)
    ));
    fs::create_dir(&staging)
        .map_err(|error| format!("Impossibile creare la cartella temporanea: {error}"))?;
    let root_path = staging.join("active-frame.aahc");
    let frame_path = staging.join("frame.aahc");
    let output_path = temporary_path(path);

    let result = (|| {
        // Only the root manifest differs. Keep a single copy of the sequence pixels.
        let mut metadata = active_frame
            .metadata
            .as_object()
            .cloned()
            .map(Value::Object)
            .unwrap_or_else(|| Value::Object(Map::new()));
        metadata["video_sequence"] = manifest.to_json();
        let original_metadata = std::mem::replace(&mut active_frame.metadata, metadata);
        let original_source = active_frame.source_path.take();
        active_frame.write(&root_path)?;
        active_frame.metadata = original_metadata;
        active_frame.source_path = original_source;

        let root_file = File::open(&root_path)
            .map_err(|error| format!("Impossibile rileggere il frame attivo: {error}"))?;
        let mut root_archive = ZipArchive::new(root_file)
            .map_err(|error| format!("Progetto temporaneo non valido: {error}"))?;
        if root_archive.len().saturating_add(manifest.frame_count) > MAX_ARCHIVE_ENTRIES {
            return Err("La sequenza contiene troppe voci per un progetto .aahc.".to_owned());
        }
        let mut output = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&output_path)
            .map_err(|error| format!("Impossibile creare il progetto temporaneo: {error}"))?;
        let mut writer = ZipWriter::new(output);
        let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
        for index in 0..root_archive.len() {
            let mut entry = root_archive
                .by_index(index)
                .map_err(|error| format!("Errore leggendo il frame attivo: {error}"))?;
            if entry.is_dir() {
                continue;
            }
            let name = entry.name().to_owned();
            if !is_safe_zip_name(&name) {
                return Err(format!("Percorso non sicuro nel progetto: {name}"));
            }
            writer
                .start_file(&name, options)
                .map_err(|error| format!("Impossibile copiare {name}: {error}"))?;
            io::copy(&mut entry, &mut writer)
                .map_err(|error| format!("Impossibile copiare {name}: {error}"))?;
        }

        for frame in 0..manifest.frame_count {
            if frame_path.exists() {
                fs::remove_file(&frame_path).map_err(|error| {
                    format!("Impossibile sostituire il frame temporaneo: {error}")
                })?;
            }
            let document = frame_document(frame, &active_frame)?;
            if document.size != manifest.size {
                return Err(format!(
                    "Le dimensioni del frame {} non corrispondono alla sequenza.",
                    frame + 1
                ));
            }
            document.write(&frame_path)?;
            let mut frame_file = File::open(&frame_path)
                .map_err(|error| format!("Impossibile aprire il frame salvato: {error}"))?;
            writer
                .start_file(video_frame_entry_name(frame), options)
                .map_err(|error| {
                    format!("Impossibile aggiungere il frame {}: {error}", frame + 1)
                })?;
            io::copy(&mut frame_file, &mut writer)
                .map_err(|error| format!("Impossibile scrivere il frame {}: {error}", frame + 1))?;
        }
        output = writer
            .finish()
            .map_err(|error| format!("Impossibile completare il progetto video: {error}"))?;
        output
            .flush()
            .map_err(|error| format!("Impossibile finalizzare il progetto video: {error}"))?;
        drop(output);
        replace_file(&output_path, path)
            .map_err(|error| format!("Impossibile completare il salvataggio: {error}"))
    })();

    if result.is_err() {
        let _ = fs::remove_file(&output_path);
    }
    let _ = fs::remove_dir_all(&staging);
    result
}

pub fn read_video_sequence_manifest(path: &Path) -> Result<Option<VideoSequenceManifest>, String> {
    let file = File::open(path)
        .map_err(|error| format!("Impossibile aprire il progetto {}: {error}", path.display()))?;
    let mut archive = ZipArchive::new(file)
        .map_err(|error| format!("Il file non è un progetto ZIP valido: {error}"))?;
    if archive.len() > MAX_ARCHIVE_ENTRIES {
        return Err("Il progetto contiene troppe voci ZIP.".to_owned());
    }
    let metadata_bytes = read_entry_limited(&mut archive, "project.json", MAX_METADATA_BYTES)?;
    let metadata: Value = serde_json::from_slice(&metadata_bytes)
        .map_err(|error| format!("project.json non è valido: {error}"))?;
    let Some(value) = metadata.get("video_sequence") else {
        return Ok(None);
    };
    let manifest = VideoSequenceManifest::from_json(value)?;
    validate_video_manifest(&manifest)?;
    let expected_entries = (0..manifest.frame_count)
        .map(video_frame_entry_name)
        .collect::<HashSet<_>>();
    if expected_entries.len() != manifest.frame_count {
        return Err("La sequenza contiene riferimenti a frame duplicati.".to_owned());
    }
    let mut found_entries = HashSet::with_capacity(expected_entries.len());
    for index in 0..archive.len() {
        let entry = archive
            .by_index(index)
            .map_err(|error| format!("Errore leggendo le voci del progetto: {error}"))?;
        if expected_entries.contains(entry.name()) && !found_entries.insert(entry.name().to_owned())
        {
            return Err(format!(
                "Voce duplicata per un frame salvato: {}",
                entry.name()
            ));
        }
    }
    if found_entries.len() != expected_entries.len() {
        return Err("La sequenza non contiene tutti i progetti dei frame.".to_owned());
    }
    for entry in expected_entries {
        let frame = archive
            .by_name(&entry)
            .map_err(|error| format!("Frame salvato mancante ({entry}): {error}"))?;
        if frame.size() > MAX_PRESERVED_ENTRY_BYTES {
            return Err(format!(
                "Il frame salvato {entry} supera il limite di sicurezza."
            ));
        }
    }
    Ok(Some(manifest))
}

pub fn extract_video_frame_project(
    project_path: &Path,
    frame: usize,
    folder: &Path,
) -> Result<PathBuf, String> {
    if !folder.is_dir() {
        fs::create_dir_all(folder)
            .map_err(|error| format!("Impossibile creare la cache della sequenza: {error}"))?;
    }
    let entry_name = video_frame_entry_name(frame);
    if !is_safe_zip_name(&entry_name) {
        return Err("Percorso non valido per il frame salvato.".to_owned());
    }
    let target = folder.join(format!("saved_{:08}.aahc", frame + 1));
    if target.is_file() {
        return Ok(target);
    }
    let file = File::open(project_path)
        .map_err(|error| format!("Impossibile aprire il progetto video: {error}"))?;
    let mut archive = ZipArchive::new(file)
        .map_err(|error| format!("Il progetto video non è un archivio ZIP valido: {error}"))?;
    let mut source = archive
        .by_name(&entry_name)
        .map_err(|error| format!("Frame salvato non trovato ({entry_name}): {error}"))?;
    if source.size() > MAX_PRESERVED_ENTRY_BYTES {
        return Err("Il frame salvato supera il limite di sicurezza.".to_owned());
    }
    let temp_target = target.with_extension("aahc.tmp");
    let mut destination = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&temp_target)
        .map_err(|error| format!("Impossibile estrarre il frame salvato: {error}"))?;
    let expected_size = source.size();
    let copy_result = (|| {
        let copied = io::copy(&mut source, &mut destination)
            .map_err(|error| format!("Impossibile estrarre il frame salvato: {error}"))?;
        destination
            .flush()
            .map_err(|error| format!("Impossibile finalizzare il frame salvato: {error}"))?;
        Ok::<u64, String>(copied)
    })();
    drop(destination);
    drop(source);
    drop(archive);
    match copy_result {
        Ok(copied) if copied == expected_size && copied <= MAX_PRESERVED_ENTRY_BYTES => copied,
        Ok(_) => {
            let _ = fs::remove_file(&temp_target);
            return Err(
                "Il frame salvato è incompleto o supera il limite di sicurezza.".to_owned(),
            );
        }
        Err(error) => {
            let _ = fs::remove_file(&temp_target);
            return Err(error);
        }
    };
    if let Err(error) = fs::rename(&temp_target, &target) {
        let _ = fs::remove_file(&temp_target);
        return Err(format!(
            "Impossibile completare l’estrazione del frame: {error}"
        ));
    }
    Ok(target)
}

impl VideoSequenceManifest {
    fn to_json(&self) -> Value {
        json!({
            "version": 1,
            "source_name": self.source_name,
            "frame_count": self.frame_count,
            "fps": self.fps,
            "size": [self.size.0, self.size.1],
            "selected_frame": self.selected_frame,
            "frames_prefix": "video/frames"
        })
    }

    fn from_json(value: &Value) -> Result<Self, String> {
        if value.get("version").and_then(Value::as_u64) != Some(1)
            || value.get("frames_prefix").and_then(Value::as_str) != Some("video/frames")
        {
            return Err("Versione o percorso dei frame della sequenza non supportato.".to_owned());
        }
        let source_name = value
            .get("source_name")
            .and_then(Value::as_str)
            .filter(|name| !name.trim().is_empty())
            .ok_or_else(|| "Nome del video mancante nel progetto.".to_owned())?
            .to_owned();
        let frame_count = value
            .get("frame_count")
            .and_then(Value::as_u64)
            .and_then(|count| usize::try_from(count).ok())
            .ok_or_else(|| "Numero di frame non valido nel progetto video.".to_owned())?;
        let fps = value.get("fps").and_then(Value::as_f64).unwrap_or_default();
        let size_values = value
            .get("size")
            .and_then(Value::as_array)
            .filter(|size| size.len() == 2)
            .ok_or_else(|| "Dimensioni mancanti nel progetto video.".to_owned())?;
        let width = value_u32(&size_values[0], "larghezza del video")?;
        let height = value_u32(&size_values[1], "altezza del video")?;
        let selected_frame = value
            .get("selected_frame")
            .and_then(Value::as_u64)
            .and_then(|frame| usize::try_from(frame).ok())
            .ok_or_else(|| "Frame selezionato non valido nel progetto video.".to_owned())?;
        Ok(Self {
            source_name,
            frame_count,
            fps,
            size: (width, height),
            selected_frame,
        })
    }
}

fn validate_video_manifest(manifest: &VideoSequenceManifest) -> Result<(), String> {
    if manifest.frame_count == 0 || manifest.frame_count > MAX_VIDEO_SEQUENCE_FRAMES {
        return Err(format!(
            "Il progetto video deve contenere da 1 a {MAX_VIDEO_SEQUENCE_FRAMES} frame."
        ));
    }
    if manifest.selected_frame >= manifest.frame_count {
        return Err("Il frame selezionato non appartiene alla sequenza.".to_owned());
    }
    if !manifest.fps.is_finite() || manifest.fps < 0.0 {
        return Err("La frequenza dei frame non è valida.".to_owned());
    }
    validate_pixel_count(manifest.size.0, manifest.size.1, "La sequenza")?;
    if manifest.source_name.len() > 4096 || manifest.source_name.trim().is_empty() {
        return Err("Nome del video non valido nel progetto.".to_owned());
    }
    Ok(())
}

fn video_frame_entry_name(frame: usize) -> String {
    format!("video/frames/frame_{:08}.aahc", frame + 1)
}

fn read_project(path: &Path) -> Result<ProjectDocument, String> {
    let file = File::open(path)
        .map_err(|error| format!("Impossibile aprire il progetto {}: {error}", path.display()))?;
    let mut archive = ZipArchive::new(file)
        .map_err(|error| format!("Il file non è un progetto ZIP valido: {error}"))?;
    if archive.len() > MAX_ARCHIVE_ENTRIES {
        return Err("Il progetto contiene troppe voci ZIP.".to_owned());
    }
    let metadata_bytes = read_entry_limited(&mut archive, "project.json", MAX_METADATA_BYTES)?;
    let metadata: Value = serde_json::from_slice(&metadata_bytes)
        .map_err(|error| format!("project.json non è valido: {error}"))?;
    if metadata.get("version").and_then(Value::as_u64) != Some(1) {
        return Err("Versione del progetto non supportata.".to_owned());
    }
    let size_values = metadata
        .get("size")
        .and_then(Value::as_array)
        .filter(|values| values.len() == 2)
        .ok_or_else(|| "Dimensioni del progetto mancanti o non valide.".to_owned())?;
    let width = value_u32(&size_values[0], "larghezza")?;
    let height = value_u32(&size_values[1], "altezza")?;
    validate_pixel_count(width, height, "Il foglio")?;

    let layer_values = metadata
        .get("layers")
        .and_then(Value::as_array)
        .ok_or_else(|| "Elenco livelli mancante o non valido.".to_owned())?;
    if layer_values.is_empty() || layer_values.len() > MAX_PROJECT_LAYERS {
        return Err("Numero di livelli non valido. Sono supportati da 1 a 512 livelli.".to_owned());
    }

    let mut descriptors = Vec::with_capacity(layer_values.len());
    let mut layer_files = HashSet::with_capacity(layer_values.len());
    let mut total_pixels = 0u64;
    let mut largest_layer_pixels = 0u64;
    for (index, item) in layer_values.iter().enumerate() {
        if !item.is_object() {
            return Err(format!("Metadati non validi per il livello {}.", index + 1));
        }
        let filename = item
            .get("file")
            .and_then(Value::as_str)
            .ok_or_else(|| format!("Percorso PNG mancante per il livello {}.", index + 1))?;
        if !is_safe_zip_name(filename) || !filename.starts_with("layers/") {
            return Err(format!("Percorso non sicuro per il livello {}.", index + 1));
        }
        if !layer_files.insert(filename.to_owned()) {
            return Err(format!("File PNG duplicato per il livello {}.", index + 1));
        }
        let png_bytes = read_entry_limited(&mut archive, filename, MAX_LAYER_PNG_BYTES)?;
        let dimensions = ImageReader::with_format(Cursor::new(&png_bytes), ImageFormat::Png)
            .into_dimensions()
            .map_err(|error| format!("PNG non valido nel livello {}: {error}", index + 1))?;
        let pixels = validate_pixel_count(
            dimensions.0,
            dimensions.1,
            &format!("Il livello {}", index + 1),
        )?;
        total_pixels = total_pixels
            .checked_add(pixels)
            .ok_or_else(|| "Dimensioni complessive del progetto troppo grandi.".to_owned())?;
        largest_layer_pixels = largest_layer_pixels.max(pixels);
        descriptors.push((filename.to_owned(), item.clone(), dimensions));
    }
    validate_available_memory(width, height, total_pixels, largest_layer_pixels)?;

    let active = metadata
        .get("active")
        .and_then(value_to_i64)
        .unwrap_or(0)
        .clamp(0, layer_values.len() as i64 - 1) as usize;
    let mut layers = Vec::with_capacity(descriptors.len());
    for (index, (filename, raw, expected_dimensions)) in descriptors.into_iter().enumerate() {
        let png_bytes = read_entry_limited(&mut archive, &filename, MAX_LAYER_PNG_BYTES)?;
        let pixels = image::load_from_memory_with_format(&png_bytes, ImageFormat::Png)
            .map_err(|error| format!("Impossibile decodificare il livello {}: {error}", index + 1))?
            .to_rgba8();
        if (pixels.width(), pixels.height()) != expected_dimensions {
            return Err(format!(
                "Le dimensioni del livello {} non sono coerenti.",
                index + 1
            ));
        }
        let name = raw
            .get("name")
            .and_then(Value::as_str)
            .unwrap_or("Livello")
            .to_owned();
        let identity = raw
            .get("identity")
            .and_then(Value::as_str)
            .map(str::to_owned)
            .unwrap_or_else(|| format!("legacy-rust-layer-{index}"));
        let x = value_i32(raw.get("x"), "posizione orizzontale")?;
        let y = value_i32(raw.get("y"), "posizione verticale")?;
        let visible = raw.get("visible").and_then(Value::as_bool).unwrap_or(true);
        let opacity = raw
            .get("opacity")
            .and_then(value_to_i64)
            .unwrap_or(100)
            .clamp(0, 100) as u8;
        let blend_mode = raw
            .get("blend_mode")
            .and_then(Value::as_str)
            .unwrap_or("normal")
            .to_owned();
        layers.push(ProjectLayer {
            name,
            identity,
            x,
            y,
            visible,
            opacity,
            blend_mode,
            pixels,
            metadata: raw,
        });
    }
    let history_snapshots = read_history_snapshots(
        &metadata,
        &mut archive,
        "history_snapshots",
        HISTORY_SNAPSHOT_PREFIX,
        &mut total_pixels,
        &mut largest_layer_pixels,
    )?;
    let history_undo = read_history_snapshots(
        &metadata,
        &mut archive,
        "history_undo",
        HISTORY_UNDO_PREFIX,
        &mut total_pixels,
        &mut largest_layer_pixels,
    )?;
    let history_redo = read_history_snapshots(
        &metadata,
        &mut archive,
        "history_redo",
        HISTORY_REDO_PREFIX,
        &mut total_pixels,
        &mut largest_layer_pixels,
    )?;
    let selection = if let Some(filename) = metadata.get("selection").and_then(Value::as_str) {
        if !is_safe_zip_name(filename) {
            return Err(format!(
                "Riferimento a un percorso ZIP non sicuro: {filename}"
            ));
        }
        let png_bytes = read_entry_limited(&mut archive, filename, MAX_LAYER_PNG_BYTES)?;
        let selection = image::load_from_memory_with_format(&png_bytes, ImageFormat::Png)
            .map_err(|error| format!("Maschera di selezione non valida: {error}"))?
            .to_luma8();
        let count = validate_pixel_count(selection.width(), selection.height(), "La selezione")?;
        total_pixels = total_pixels
            .checked_add(count)
            .ok_or_else(|| "Dimensioni complessive del progetto troppo grandi.".to_owned())?;
        largest_layer_pixels = largest_layer_pixels.max(count);
        Some(selection)
    } else {
        None
    };
    let selection_offset = read_selection_offset(metadata.get("selection_offset"), "selezione")?;
    let selection_wand_references =
        read_wand_references(metadata.get("selection_wand_references"), "selezione")?;
    let layer_selections = read_layer_selections(
        &metadata,
        &mut archive,
        None,
        &mut total_pixels,
        &mut largest_layer_pixels,
        width,
        height,
    )?;
    validate_available_memory(width, height, total_pixels, largest_layer_pixels)?;
    validate_referenced_entries(&metadata, &mut archive)?;
    Ok(ProjectDocument {
        size: (width, height),
        active,
        layers,
        selection,
        selection_offset,
        selection_wand_references,
        layer_selections,
        history_snapshots,
        history_undo,
        history_redo,
        metadata,
        source_path: Some(path.to_path_buf()),
    })
}

fn read_history_snapshots(
    metadata: &Value,
    archive: &mut ZipArchive<File>,
    metadata_key: &str,
    prefix: &str,
    total_pixels: &mut u64,
    largest_layer_pixels: &mut u64,
) -> Result<Vec<ProjectHistorySnapshot>, String> {
    let Some(value) = metadata.get(metadata_key) else {
        return Ok(Vec::new());
    };
    let snapshots = value
        .as_array()
        .ok_or_else(|| format!("Elenco {metadata_key} non valido nel progetto."))?;
    if snapshots.len() > MAX_PROJECT_HISTORY_SNAPSHOTS {
        return Err(format!(
            "L’elenco {metadata_key} supera il limite di {MAX_PROJECT_HISTORY_SNAPSHOTS} stati."
        ));
    }

    let mut loaded = Vec::with_capacity(snapshots.len());
    for (snapshot_index, raw_snapshot) in snapshots.iter().enumerate() {
        let name = raw_snapshot
            .get("name")
            .and_then(Value::as_str)
            .ok_or_else(|| format!("Nome mancante per lo snapshot {}.", snapshot_index + 1))?;
        if name.chars().count() > 120 {
            return Err(format!(
                "Nome troppo lungo per lo snapshot {}.",
                snapshot_index + 1
            ));
        }
        let dimensions = raw_snapshot
            .get("size")
            .and_then(Value::as_array)
            .filter(|values| values.len() == 2)
            .ok_or_else(|| format!("Dimensioni mancanti nello snapshot {}.", snapshot_index + 1))?;
        let width = value_u32(&dimensions[0], "larghezza snapshot")?;
        let height = value_u32(&dimensions[1], "altezza snapshot")?;
        validate_pixel_count(width, height, "Lo snapshot")?;
        let raw_layers = raw_snapshot
            .get("layers")
            .and_then(Value::as_array)
            .ok_or_else(|| format!("Livelli mancanti nello snapshot {}.", snapshot_index + 1))?;
        if raw_layers.is_empty() || raw_layers.len() > MAX_PROJECT_LAYERS {
            return Err(format!(
                "Numero di livelli non valido nello snapshot {}.",
                snapshot_index + 1
            ));
        }

        let active = raw_snapshot
            .get("active")
            .and_then(value_to_i64)
            .filter(|index| *index >= 0 && *index < raw_layers.len() as i64)
            .ok_or_else(|| {
                format!(
                    "Livello attivo non valido nello snapshot {}.",
                    snapshot_index + 1
                )
            })? as usize;
        let selection_anchor = raw_snapshot
            .get("selection_anchor")
            .and_then(value_to_i64)
            .filter(|index| *index >= 0 && *index < raw_layers.len() as i64)
            .unwrap_or(active as i64) as usize;
        let selected_layers = raw_snapshot
            .get("selected_layers")
            .and_then(Value::as_array)
            .map(|values| {
                values
                    .iter()
                    .filter_map(value_to_i64)
                    .filter(|index| *index >= 0 && *index < raw_layers.len() as i64)
                    .map(|index| index as usize)
                    .collect::<Vec<_>>()
            })
            .filter(|values| !values.is_empty())
            .unwrap_or_else(|| vec![active]);

        let expected_prefix = format!("{prefix}{snapshot_index}/layers/");
        let mut snapshot_layers = Vec::with_capacity(raw_layers.len());
        let mut seen_files = HashSet::with_capacity(raw_layers.len());
        for (layer_index, raw_layer) in raw_layers.iter().enumerate() {
            let filename = raw_layer
                .get("file")
                .and_then(Value::as_str)
                .ok_or_else(|| {
                    format!(
                        "PNG mancante per il livello {} dello snapshot {}.",
                        layer_index + 1,
                        snapshot_index + 1
                    )
                })?;
            let expected_filename = format!("{expected_prefix}{layer_index}.png");
            if !is_safe_zip_name(filename)
                || filename != expected_filename
                || !seen_files.insert(filename.to_owned())
            {
                return Err(format!(
                    "Percorso non valido nello snapshot {}.",
                    snapshot_index + 1
                ));
            }
            let png_bytes = read_entry_limited(archive, filename, MAX_LAYER_PNG_BYTES)?;
            let dimensions = ImageReader::with_format(Cursor::new(&png_bytes), ImageFormat::Png)
                .into_dimensions()
                .map_err(|error| {
                    format!(
                        "PNG non valido nello snapshot {}: {error}",
                        snapshot_index + 1
                    )
                })?;
            let pixel_count = validate_pixel_count(
                dimensions.0,
                dimensions.1,
                &format!(
                    "Il livello {} dello snapshot {}",
                    layer_index + 1,
                    snapshot_index + 1
                ),
            )?;
            *total_pixels = (*total_pixels)
                .checked_add(pixel_count)
                .ok_or_else(|| "Dimensioni complessive del progetto troppo grandi.".to_owned())?;
            *largest_layer_pixels = (*largest_layer_pixels).max(pixel_count);
            validate_available_memory(width, height, *total_pixels, *largest_layer_pixels)?;

            let pixels = image::load_from_memory_with_format(&png_bytes, ImageFormat::Png)
                .map_err(|error| {
                    format!(
                        "Impossibile decodificare lo snapshot {}: {error}",
                        snapshot_index + 1
                    )
                })?
                .to_rgba8();
            if (pixels.width(), pixels.height()) != dimensions {
                return Err(format!(
                    "Dimensioni incoerenti nello snapshot {}.",
                    snapshot_index + 1
                ));
            }
            let name = raw_layer
                .get("name")
                .and_then(Value::as_str)
                .unwrap_or("Livello")
                .to_owned();
            let identity = raw_layer
                .get("identity")
                .and_then(Value::as_str)
                .map(str::to_owned)
                .unwrap_or_else(|| format!("snapshot-{snapshot_index}-layer-{layer_index}"));
            let x = value_i32(raw_layer.get("x"), "posizione snapshot orizzontale")?;
            let y = value_i32(raw_layer.get("y"), "posizione snapshot verticale")?;
            let visible = raw_layer
                .get("visible")
                .and_then(Value::as_bool)
                .unwrap_or(true);
            let opacity = raw_layer
                .get("opacity")
                .and_then(value_to_i64)
                .unwrap_or(100)
                .clamp(0, 100) as u8;
            let blend_mode = raw_layer
                .get("blend_mode")
                .and_then(Value::as_str)
                .unwrap_or("normal")
                .to_owned();
            snapshot_layers.push(ProjectLayer {
                name,
                identity,
                x,
                y,
                visible,
                opacity,
                blend_mode,
                pixels,
                metadata: raw_layer.clone(),
            });
        }

        let base_opacity = raw_snapshot
            .get("base_opacity")
            .and_then(value_to_i64)
            .unwrap_or(100)
            .clamp(0, 100) as u8;
        let base_visible = raw_snapshot
            .get("base_visible")
            .and_then(Value::as_bool)
            .unwrap_or(true);
        let selection = read_optional_mask(
            raw_snapshot.get("selection"),
            archive,
            Some(&format!("{prefix}{snapshot_index}/")),
            &mut *total_pixels,
            &mut *largest_layer_pixels,
            width,
            height,
            "selezione snapshot",
        )?;
        let selection_offset =
            read_selection_offset(raw_snapshot.get("selection_offset"), "selezione snapshot")?;
        let selection_wand_references = read_wand_references(
            raw_snapshot.get("selection_wand_references"),
            "selezione snapshot",
        )?;
        let layer_selections = read_layer_selections(
            raw_snapshot,
            archive,
            Some(&format!("{prefix}{snapshot_index}/")),
            &mut *total_pixels,
            &mut *largest_layer_pixels,
            width,
            height,
        )?;
        loaded.push(ProjectHistorySnapshot {
            name: name.to_owned(),
            size: (width, height),
            active,
            selected_layers,
            selection_anchor,
                        pages: raw_snapshot.get("carousel").cloned().unwrap_or(Value::Null),
            base_opacity,
            base_visible,
            layers: snapshot_layers,
            selection,
            selection_offset,
            selection_wand_references,
            layer_selections,
        });
    }
    Ok(loaded)
}

fn read_entry_limited(
    archive: &mut ZipArchive<File>,
    filename: &str,
    limit: u64,
) -> Result<Vec<u8>, String> {
    let entry = archive
        .by_name(filename)
        .map_err(|error| format!("Voce {filename} mancante o non leggibile: {error}"))?;
    if entry.size() > limit {
        return Err(format!("La voce {filename} supera il limite di sicurezza."));
    }
    let capacity = entry.size().min(64 * 1024 * 1024) as usize;
    let mut bytes = Vec::with_capacity(capacity);
    entry
        .take(limit.saturating_add(1))
        .read_to_end(&mut bytes)
        .map_err(|error| format!("Errore leggendo {filename}: {error}"))?;
    if bytes.len() as u64 > limit {
        return Err(format!("La voce {filename} supera il limite di sicurezza."));
    }
    Ok(bytes)
}

fn read_selection_offset(value: Option<&Value>, label: &str) -> Result<(i32, i32), String> {
    let Some(value) = value else {
        return Ok((0, 0));
    };
    let coordinates = value
        .as_array()
        .filter(|coordinates| coordinates.len() == 2)
        .ok_or_else(|| format!("Offset della {label} non valido."))?;
    Ok((
        value_i32(Some(&coordinates[0]), "offset selezione orizzontale")?,
        value_i32(Some(&coordinates[1]), "offset selezione verticale")?,
    ))
}

fn read_wand_references(value: Option<&Value>, label: &str) -> Result<Vec<[u8; 3]>, String> {
    let Some(value) = value else {
        return Ok(Vec::new());
    };
    let references = value
        .as_array()
        .ok_or_else(|| format!("Riferimenti colore della bacchetta non validi ({label})."))?;
    if references.len() > MAX_WAND_REFERENCES {
        return Err(format!(
            "Troppi colori di riferimento della bacchetta ({label}); massimo {MAX_WAND_REFERENCES}."
        ));
    }
    references
        .iter()
        .map(|reference| {
            let channels = reference
                .as_array()
                .filter(|channels| channels.len() == 3)
                .ok_or_else(|| {
                    format!("Colore di riferimento della bacchetta non valido ({label}).")
                })?;
            let mut color = [0_u8; 3];
            for (index, channel) in channels.iter().enumerate() {
                color[index] = value_to_i64(channel)
                    .filter(|value| (0..=255).contains(value))
                    .ok_or_else(|| {
                        format!(
                            "Canale colore non valido nel riferimento della bacchetta ({label})."
                        )
                    })? as u8;
            }
            Ok(color)
        })
        .collect()
}

fn validate_wand_reference_count(references: &[[u8; 3]], label: &str) -> Result<(), String> {
    if references.len() > MAX_WAND_REFERENCES {
        return Err(format!(
            "Troppi colori di riferimento della bacchetta ({label}); massimo {MAX_WAND_REFERENCES}."
        ));
    }
    Ok(())
}

fn read_optional_mask(
    value: Option<&Value>,
    archive: &mut ZipArchive<File>,
    expected_prefix: Option<&str>,
    total_pixels: &mut u64,
    largest_layer_pixels: &mut u64,
    document_width: u32,
    document_height: u32,
    label: &str,
) -> Result<Option<GrayImage>, String> {
    let Some(value) = value else {
        return Ok(None);
    };
    let filename = value
        .as_str()
        .ok_or_else(|| format!("Percorso PNG non valido per la {label}."))?;
    if !is_safe_zip_name(filename)
        || expected_prefix.is_some_and(|prefix| !filename.starts_with(prefix))
    {
        return Err(format!("Percorso non sicuro per la {label}: {filename}"));
    }
    let png_bytes = read_entry_limited(archive, filename, MAX_LAYER_PNG_BYTES)?;
    let mask = image::load_from_memory_with_format(&png_bytes, ImageFormat::Png)
        .map_err(|error| format!("Maschera della {label} non valida: {error}"))?
        .to_luma8();
    let count = validate_pixel_count(mask.width(), mask.height(), &format!("La {label}"))?;
    *total_pixels = total_pixels
        .checked_add(count)
        .ok_or_else(|| "Dimensioni complessive del progetto troppo grandi.".to_owned())?;
    *largest_layer_pixels = (*largest_layer_pixels).max(count);
    validate_available_memory(
        document_width,
        document_height,
        *total_pixels,
        *largest_layer_pixels,
    )?;
    Ok(Some(mask))
}

fn read_layer_selections(
    metadata: &Value,
    archive: &mut ZipArchive<File>,
    expected_prefix: Option<&str>,
    total_pixels: &mut u64,
    largest_layer_pixels: &mut u64,
    document_width: u32,
    document_height: u32,
) -> Result<Vec<ProjectLayerSelection>, String> {
    let Some(value) = metadata.get("layer_selections") else {
        return Ok(Vec::new());
    };
    let maps = value
        .as_object()
        .ok_or_else(|| "Mappa delle selezioni per livello non valida.".to_owned())?;
    if maps.len() > MAX_PROJECT_LAYERS {
        return Err("Il progetto contiene troppe selezioni per livello.".to_owned());
    }
    let offsets = metadata
        .get("layer_selection_offsets")
        .map(|value| {
            value
                .as_object()
                .ok_or_else(|| "Offset delle selezioni per livello non validi.".to_owned())
        })
        .transpose()?;
    let wand_references = metadata
        .get("layer_selection_wand_references")
        .map(|value| {
            value.as_object().ok_or_else(|| {
                "Riferimenti colore delle selezioni per livello non validi.".to_owned()
            })
        })
        .transpose()?;
    let mut files = HashSet::with_capacity(maps.len());
    let mut selections = Vec::with_capacity(maps.len());
    for (identity, filename_value) in maps {
        if identity.is_empty() || identity.chars().count() > 256 {
            return Err("Identità non valida nella mappa delle selezioni.".to_owned());
        }
        let filename = filename_value
            .as_str()
            .ok_or_else(|| "Percorso PNG non valido nella mappa delle selezioni.".to_owned())?;
        if !is_safe_zip_name(filename)
            || expected_prefix.is_some_and(|prefix| !filename.starts_with(prefix))
            || !files.insert(filename.to_owned())
        {
            return Err(format!(
                "Percorso duplicato o non valido nella mappa: {filename}"
            ));
        }
        let mask = read_optional_mask(
            Some(filename_value),
            archive,
            expected_prefix,
            total_pixels,
            largest_layer_pixels,
            document_width,
            document_height,
            "selezione per livello",
        )?
        .ok_or_else(|| "Maschera di selezione per livello mancante.".to_owned())?;
        let offset = offsets
            .and_then(|offsets| offsets.get(identity))
            .map(|value| read_selection_offset(Some(value), "selezione per livello"))
            .transpose()?
            .unwrap_or((0, 0));
        let wand_references = wand_references
            .and_then(|references| references.get(identity))
            .map(|value| read_wand_references(Some(value), "selezione per livello"))
            .transpose()?
            .unwrap_or_default();
        selections.push(ProjectLayerSelection {
            identity: identity.clone(),
            offset,
            mask,
            wand_references,
        });
    }
    Ok(selections)
}

fn validate_referenced_entries(
    metadata: &Value,
    archive: &mut ZipArchive<File>,
) -> Result<(), String> {
    let mut names = Vec::new();
    if let Some(name) = metadata.get("selection").and_then(Value::as_str) {
        names.push(name);
    }
    if let Some(name) = metadata.get("thumbnail").and_then(Value::as_str) {
        names.push(name);
    }
    if let Some(maps) = metadata.get("layer_selections").and_then(Value::as_object) {
        names.extend(maps.values().filter_map(Value::as_str));
    }
    for name in names {
        if !is_safe_zip_name(name) {
            return Err(format!("Riferimento a un percorso ZIP non sicuro: {name}"));
        }
        archive
            .by_name(name)
            .map_err(|error| format!("Voce di progetto {name} non trovata: {error}"))?;
    }
    Ok(())
}

fn write_project(document: &ProjectDocument, path: &Path) -> Result<(), String> {
    document.validate()?;
    if let Some(parent) = path
        .parent()
        .filter(|parent| !parent.as_os_str().is_empty())
    {
        if !parent.is_dir() {
            return Err(format!(
                "La cartella di destinazione non esiste: {}",
                parent.display()
            ));
        }
    }

    let temp_path = temporary_path(path);
    let result = write_temporary(document, &temp_path).and_then(|()| {
        replace_file(&temp_path, path)
            .map_err(|error| format!("Impossibile completare il salvataggio: {error}"))
    });
    if result.is_err() {
        let _ = fs::remove_file(&temp_path);
    }
    result
}

fn write_temporary(document: &ProjectDocument, temp_path: &Path) -> Result<(), String> {
    let file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(temp_path)
        .map_err(|error| format!("Impossibile creare il file temporaneo: {error}"))?;
    let mut writer = ZipWriter::new(file);
    let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
    let old_layer_files = document
        .metadata
        .get("layers")
        .and_then(Value::as_array)
        .map(|items| {
            items
                .iter()
                .filter_map(|item| item.get("file").and_then(Value::as_str))
                .map(str::to_owned)
                .collect::<HashSet<_>>()
        })
        .unwrap_or_default();
    let old_selection_file = document
        .metadata
        .get("selection")
        .and_then(Value::as_str)
        .map(str::to_owned);
    let layer_selection_files = document
        .metadata
        .get("layer_selections")
        .and_then(Value::as_object)
        .map(|maps| {
            maps.values()
                .filter_map(Value::as_str)
                .map(str::to_owned)
                .collect::<HashSet<_>>()
        })
        .unwrap_or_default();
    let old_selection_is_layer_referenced = old_selection_file
        .as_ref()
        .is_some_and(|filename| layer_selection_files.contains(filename));
    let selection_filename = document.selection.as_ref().map(|_| {
        if old_selection_is_layer_referenced {
            format!(
                "aahc/selections/document-{}.png",
                NEXT_TEMP_FILE.fetch_add(1, Ordering::Relaxed)
            )
        } else {
            "selection.png".to_owned()
        }
    });
    // Saving again without reopening can leave the in-memory metadata older
    // than the archive. Reserve the entries we are about to write as well.
    let new_selection_files = (0..document.layer_selections.len())
        .map(|index| format!("layer_selections/{index}.png"))
        .chain(selection_filename.iter().cloned())
        .collect::<HashSet<_>>();

    if let Some(source) = document.source_path.as_deref() {
        if !source.is_file() {
            return Err(format!(
                "Il progetto sorgente non è più disponibile: {}",
                source.display()
            ));
        }
        let source_file = File::open(source)
            .map_err(|error| format!("Impossibile riaprire il progetto sorgente: {error}"))?;
        let mut archive = ZipArchive::new(source_file)
            .map_err(|error| format!("Progetto sorgente non valido: {error}"))?;
        let mut copied_names = HashSet::new();
        let mut copied_total = 0u64;
        for index in 0..archive.len() {
            let mut entry = archive
                .by_index(index)
                .map_err(|error| format!("Errore leggendo il progetto sorgente: {error}"))?;
            let name = entry.name().to_owned();
            if entry.is_dir()
                || name == "project.json"
                || name == "thumbnail.png"
                || name.starts_with(HISTORY_SNAPSHOT_PREFIX)
                || name.starts_with(HISTORY_UNDO_PREFIX)
                || name.starts_with(HISTORY_REDO_PREFIX)
                || old_layer_files.contains(&name)
                || new_selection_files.contains(&name)
                || layer_selection_files.contains(&name)
                || (name == "selection.png"
                    && (selection_filename.as_deref() == Some("selection.png")
                        || (document.selection.is_none() && !old_selection_is_layer_referenced)))
                || (old_selection_file.as_deref() == Some(name.as_str())
                    && !old_selection_is_layer_referenced)
            {
                continue;
            }
            if !is_safe_zip_name(&name) {
                return Err(format!(
                    "Il progetto contiene un percorso ZIP non sicuro: {name}"
                ));
            }
            if !copied_names.insert(name.clone()) {
                return Err(format!(
                    "Il progetto contiene una voce ZIP duplicata: {name}"
                ));
            }
            let declared_size = entry.size();
            if declared_size > MAX_PRESERVED_ENTRY_BYTES
                || declared_size > MAX_PRESERVED_TOTAL_BYTES.saturating_sub(copied_total)
            {
                return Err(
                    "I dati accessori del progetto superano il limite di sicurezza.".to_owned(),
                );
            }
            writer
                .start_file(&name, options)
                .map_err(|error| format!("Impossibile copiare {name}: {error}"))?;
            let copied = io::copy(&mut entry, &mut writer)
                .map_err(|error| format!("Impossibile copiare {name}: {error}"))?;
            if copied != declared_size {
                return Err(format!("La voce ZIP {name} è incompleta o danneggiata."));
            }
            copied_total += copied;
        }
    }

    let mut metadata = document
        .metadata
        .as_object()
        .cloned()
        .map(Value::Object)
        .unwrap_or_else(|| Value::Object(Map::new()));
    if let Some(selection) = &document.selection {
        let mut png = Cursor::new(Vec::new());
        selection
            .write_to(&mut png, ImageFormat::Png)
            .map_err(|error| format!("Impossibile codificare la selezione: {error}"))?;
        writer
            .start_file(
                selection_filename.as_deref().unwrap_or("selection.png"),
                options,
            )
            .map_err(|error| format!("Impossibile scrivere la selezione: {error}"))?;
        writer
            .write_all(png.get_ref())
            .map_err(|error| format!("Impossibile scrivere la selezione: {error}"))?;
        metadata["selection"] = json!(selection_filename.as_deref().unwrap_or("selection.png"));
    } else if let Some(object) = metadata.as_object_mut() {
        object.remove("selection");
    }
    if document.selection.is_some() {
        metadata["selection_offset"] =
            json!([document.selection_offset.0, document.selection_offset.1]);
    } else if let Some(object) = metadata.as_object_mut() {
        object.remove("selection_offset");
    }
    if !document.selection_wand_references.is_empty() {
        metadata["selection_wand_references"] = json!(document.selection_wand_references);
    } else if let Some(object) = metadata.as_object_mut() {
        object.remove("selection_wand_references");
    }
    if let Some(object) = metadata.as_object_mut() {
        object.remove("layer_selections");
        object.remove("layer_selection_offsets");
        object.remove("layer_selection_wand_references");
    }
    let mut encoded_layer_selections = Map::new();
    let mut encoded_layer_selection_offsets = Map::new();
    let mut encoded_layer_selection_wand_references = Map::new();
    for (index, selection) in document.layer_selections.iter().enumerate() {
        let filename = format!("layer_selections/{index}.png");
        let mut png = Cursor::new(Vec::new());
        selection
            .mask
            .write_to(&mut png, ImageFormat::Png)
            .map_err(|error| {
                format!("Impossibile codificare una selezione per livello: {error}")
            })?;
        writer
            .start_file(&filename, options)
            .map_err(|error| format!("Impossibile scrivere una selezione per livello: {error}"))?;
        writer
            .write_all(png.get_ref())
            .map_err(|error| format!("Impossibile scrivere una selezione per livello: {error}"))?;
        encoded_layer_selections.insert(selection.identity.clone(), json!(filename));
        encoded_layer_selection_offsets.insert(
            selection.identity.clone(),
            json!([selection.offset.0, selection.offset.1]),
        );
        if !selection.wand_references.is_empty() {
            encoded_layer_selection_wand_references
                .insert(selection.identity.clone(), json!(selection.wand_references));
        }
    }
    if !encoded_layer_selections.is_empty() {
        metadata["layer_selections"] = Value::Object(encoded_layer_selections);
        metadata["layer_selection_offsets"] = Value::Object(encoded_layer_selection_offsets);
        if !encoded_layer_selection_wand_references.is_empty() {
            metadata["layer_selection_wand_references"] =
                Value::Object(encoded_layer_selection_wand_references);
        }
    }
    metadata["version"] = json!(1);
    metadata["size"] = json!([document.size.0, document.size.1]);
    metadata["active"] = json!(document.active);
    let mut layer_metadata = Vec::with_capacity(document.layers.len());
    for (index, layer) in document.layers.iter().enumerate() {
        let filename = format!("layers/{index}.png");
        let mut item = layer.metadata.as_object().cloned().unwrap_or_default();
        item.insert("file".to_owned(), json!(filename));
        item.insert("name".to_owned(), json!(layer.name));
        item.insert("x".to_owned(), json!(layer.x));
        item.insert("y".to_owned(), json!(layer.y));
        item.insert("visible".to_owned(), json!(layer.visible));
        item.insert("identity".to_owned(), json!(layer.identity));
        item.insert("opacity".to_owned(), json!(layer.opacity));
        item.insert("blend_mode".to_owned(), json!(layer.blend_mode));
        for (key, value) in [
            ("lock_pixels", json!(false)),
            ("lock_alpha", json!(false)),
            ("lock_position", json!(false)),
            ("group_id", json!("")),
            ("group_name", json!("")),
            ("group_visible", json!(true)),
            ("clipped_to_below", json!(false)),
            ("effects", json!({})),
        ] {
            item.entry(key.to_owned()).or_insert(value);
        }

        writer
            .start_file(filename, options)
            .map_err(|error| format!("Impossibile scrivere il livello {}: {error}", index + 1))?;
        let mut png = Cursor::new(Vec::new());
        layer
            .pixels
            .write_to(&mut png, ImageFormat::Png)
            .map_err(|error| format!("Impossibile codificare il livello {}: {error}", index + 1))?;
        writer
            .write_all(png.get_ref())
            .map_err(|error| format!("Impossibile scrivere il livello {}: {error}", index + 1))?;
        layer_metadata.push(Value::Object(item));
    }
    metadata["layers"] = Value::Array(layer_metadata);
    metadata["history_snapshots"] = write_history_snapshots(
        &mut writer,
        &document.history_snapshots,
        HISTORY_SNAPSHOT_PREFIX,
        options,
    )?;
    metadata["history_undo"] = write_history_snapshots(
        &mut writer,
        &document.history_undo,
        HISTORY_UNDO_PREFIX,
        options,
    )?;
    metadata["history_redo"] = write_history_snapshots(
        &mut writer,
        &document.history_redo,
        HISTORY_REDO_PREFIX,
        options,
    )?;

    let thumbnail = make_thumbnail(document)?;
    let mut thumbnail_png = Cursor::new(Vec::new());
    thumbnail
        .write_to(&mut thumbnail_png, ImageFormat::Png)
        .map_err(|error| format!("Impossibile codificare l’anteprima: {error}"))?;
    writer
        .start_file("thumbnail.png", options)
        .map_err(|error| format!("Impossibile scrivere l’anteprima: {error}"))?;
    writer
        .write_all(thumbnail_png.get_ref())
        .map_err(|error| format!("Impossibile scrivere l’anteprima: {error}"))?;
    metadata["thumbnail"] = json!("thumbnail.png");

    writer
        .start_file("project.json", options)
        .map_err(|error| format!("Impossibile scrivere project.json: {error}"))?;
    let encoded = serde_json::to_vec_pretty(&metadata)
        .map_err(|error| format!("Impossibile serializzare il progetto: {error}"))?;
    writer
        .write_all(&encoded)
        .map_err(|error| format!("Impossibile scrivere project.json: {error}"))?;
    drop(
        writer
            .finish()
            .map_err(|error| format!("Impossibile completare l’archivio ZIP: {error}"))?,
    );
    Ok(())
}

fn write_history_snapshots(
    writer: &mut ZipWriter<File>,
    snapshots: &[ProjectHistorySnapshot],
    prefix: &str,
    options: SimpleFileOptions,
) -> Result<Value, String> {
    if snapshots.len() > MAX_PROJECT_HISTORY_SNAPSHOTS {
        return Err(format!(
            "Il progetto supera il limite di {MAX_PROJECT_HISTORY_SNAPSHOTS} snapshot fissati."
        ));
    }
    let mut encoded_snapshots = Vec::with_capacity(snapshots.len());
    for (snapshot_index, snapshot) in snapshots.iter().enumerate() {
        validate_wand_reference_count(&snapshot.selection_wand_references, "selezione snapshot")?;
        let mut encoded_layers = Vec::with_capacity(snapshot.layers.len());
        for (layer_index, layer) in snapshot.layers.iter().enumerate() {
            let filename = format!("{prefix}{snapshot_index}/layers/{layer_index}.png");
            let mut item = layer.metadata.as_object().cloned().unwrap_or_default();
            item.insert("file".to_owned(), json!(filename));
            item.insert("name".to_owned(), json!(layer.name));
            item.insert("x".to_owned(), json!(layer.x));
            item.insert("y".to_owned(), json!(layer.y));
            item.insert("visible".to_owned(), json!(layer.visible));
            item.insert("identity".to_owned(), json!(layer.identity));
            item.insert("opacity".to_owned(), json!(layer.opacity));
            item.insert("blend_mode".to_owned(), json!(layer.blend_mode));

            writer.start_file(&filename, options).map_err(|error| {
                format!(
                    "Impossibile scrivere lo snapshot {}: {error}",
                    snapshot_index + 1
                )
            })?;
            let mut png = Cursor::new(Vec::new());
            layer
                .pixels
                .write_to(&mut png, ImageFormat::Png)
                .map_err(|error| {
                    format!(
                        "Impossibile codificare lo snapshot {}: {error}",
                        snapshot_index + 1
                    )
                })?;
            writer.write_all(png.get_ref()).map_err(|error| {
                format!(
                    "Impossibile scrivere lo snapshot {}: {error}",
                    snapshot_index + 1
                )
            })?;
            encoded_layers.push(Value::Object(item));
        }
        let selection_filename = if let Some(selection) = &snapshot.selection {
            let filename = format!("{prefix}{snapshot_index}/selection.png");
            let mut png = Cursor::new(Vec::new());
            selection
                .write_to(&mut png, ImageFormat::Png)
                .map_err(|error| {
                    format!(
                        "Impossibile codificare la selezione nello snapshot {}: {error}",
                        snapshot_index + 1
                    )
                })?;
            writer.start_file(&filename, options).map_err(|error| {
                format!(
                    "Impossibile scrivere la selezione nello snapshot {}: {error}",
                    snapshot_index + 1
                )
            })?;
            writer.write_all(png.get_ref()).map_err(|error| {
                format!(
                    "Impossibile scrivere la selezione nello snapshot {}: {error}",
                    snapshot_index + 1
                )
            })?;
            Some(filename)
        } else {
            None
        };
        let mut encoded_layer_selections = Map::new();
        let mut encoded_layer_selection_offsets = Map::new();
        let mut encoded_layer_selection_wand_references = Map::new();
        for (selection_index, selection) in snapshot.layer_selections.iter().enumerate() {
            validate_wand_reference_count(
                &selection.wand_references,
                "selezione per livello nello snapshot",
            )?;
            let filename =
                format!("{prefix}{snapshot_index}/layer_selections/{selection_index}.png");
            let mut png = Cursor::new(Vec::new());
            selection.mask.write_to(&mut png, ImageFormat::Png).map_err(|error| {
                format!("Impossibile codificare la selezione del livello nello snapshot {}: {error}", snapshot_index + 1)
            })?;
            writer.start_file(&filename, options).map_err(|error| {
                format!(
                    "Impossibile scrivere la selezione del livello nello snapshot {}: {error}",
                    snapshot_index + 1
                )
            })?;
            writer.write_all(png.get_ref()).map_err(|error| {
                format!(
                    "Impossibile scrivere la selezione del livello nello snapshot {}: {error}",
                    snapshot_index + 1
                )
            })?;
            encoded_layer_selections.insert(selection.identity.clone(), json!(filename));
            encoded_layer_selection_offsets.insert(
                selection.identity.clone(),
                json!([selection.offset.0, selection.offset.1]),
            );
            if !selection.wand_references.is_empty() {
                encoded_layer_selection_wand_references
                    .insert(selection.identity.clone(), json!(selection.wand_references));
            }
        }
        let mut encoded_snapshot = json!({
            "name": snapshot.name,
            "size": [snapshot.size.0, snapshot.size.1],
            "active": snapshot.active,
            "selected_layers": snapshot.selected_layers,
            "selection_anchor": snapshot.selection_anchor,
            "carousel": snapshot.pages,
            "base_opacity": snapshot.base_opacity,
            "base_visible": snapshot.base_visible,
            "layers": encoded_layers,
            "selection_offset": [snapshot.selection_offset.0, snapshot.selection_offset.1],
            "selection_wand_references": snapshot.selection_wand_references,
        });
        if let Some(filename) = selection_filename {
            encoded_snapshot["selection"] = json!(filename);
        }
        if !encoded_layer_selections.is_empty() {
            encoded_snapshot["layer_selections"] = Value::Object(encoded_layer_selections);
            encoded_snapshot["layer_selection_offsets"] =
                Value::Object(encoded_layer_selection_offsets);
            if !encoded_layer_selection_wand_references.is_empty() {
                encoded_snapshot["layer_selection_wand_references"] =
                    Value::Object(encoded_layer_selection_wand_references);
            }
        }
        encoded_snapshots.push(encoded_snapshot);
    }
    Ok(Value::Array(encoded_snapshots))
}

impl ProjectDocument {
    fn validate(&self) -> Result<(), String> {
        validate_pixel_count(self.size.0, self.size.1, "Il foglio")?;
        validate_wand_reference_count(&self.selection_wand_references, "selezione")?;
        if self.layers.is_empty() || self.layers.len() > MAX_PROJECT_LAYERS {
            return Err(
                "Numero di livelli non valido. Sono supportati da 1 a 512 livelli.".to_owned(),
            );
        }
        if self.active >= self.layers.len() {
            return Err("Il livello attivo non è valido.".to_owned());
        }
        let mut total_pixels = 0u64;
        let mut largest = 0u64;
        let mut archive_entries = self.layers.len()
            + 2
            + usize::from(self.selection.is_some())
            + self.layer_selections.len();
        if self.layer_selections.len() > MAX_PROJECT_LAYERS {
            return Err("Il progetto contiene troppe selezioni per livello.".to_owned());
        }
        for (index, layer) in self.layers.iter().enumerate() {
            let count = validate_pixel_count(
                layer.pixels.width(),
                layer.pixels.height(),
                &format!("Il livello {}", index + 1),
            )?;
            total_pixels = total_pixels
                .checked_add(count)
                .ok_or_else(|| "Dimensioni complessive del progetto troppo grandi.".to_owned())?;
            largest = largest.max(count);
        }
        if let Some(selection) = &self.selection {
            let count =
                validate_pixel_count(selection.width(), selection.height(), "La selezione")?;
            total_pixels = total_pixels
                .checked_add(count)
                .ok_or_else(|| "Dimensioni complessive del progetto troppo grandi.".to_owned())?;
            largest = largest.max(count);
        }
        let mut selection_identities = HashSet::with_capacity(self.layer_selections.len());
        for selection in &self.layer_selections {
            validate_wand_reference_count(&selection.wand_references, "selezione per livello")?;
            if selection.identity.is_empty()
                || selection.identity.chars().count() > 256
                || !selection_identities.insert(selection.identity.as_str())
            {
                return Err("Identità duplicata o non valida nelle selezioni.".to_owned());
            }
            let count = validate_pixel_count(
                selection.mask.width(),
                selection.mask.height(),
                "La selezione per livello",
            )?;
            total_pixels = total_pixels
                .checked_add(count)
                .ok_or_else(|| "Dimensioni complessive del progetto troppo grandi.".to_owned())?;
            largest = largest.max(count);
        }
        for (collection_name, states) in [
            ("snapshot", self.history_snapshots.as_slice()),
            ("undo", self.history_undo.as_slice()),
            ("redo", self.history_redo.as_slice()),
        ] {
            if states.len() > MAX_PROJECT_HISTORY_SNAPSHOTS {
                return Err(format!(
                    "L’elenco {collection_name} supera il limite di {MAX_PROJECT_HISTORY_SNAPSHOTS} stati."
                ));
            }
            for (state_index, state) in states.iter().enumerate() {
                validate_pixel_count(state.size.0, state.size.1, "Lo snapshot")?;
                if state.name.chars().count() > 120 {
                    return Err(format!(
                        "Nome troppo lungo per lo stato {} {}.",
                        collection_name,
                        state_index + 1
                    ));
                }
                if state.layers.is_empty() || state.layers.len() > MAX_PROJECT_LAYERS {
                    return Err(format!(
                        "Numero di livelli non valido nello stato {} {}.",
                        collection_name,
                        state_index + 1
                    ));
                }
                archive_entries = archive_entries
                    .checked_add(state.layers.len())
                    .ok_or_else(|| "Il progetto contiene troppe voci ZIP.".to_owned())?;
                archive_entries = archive_entries
                    .checked_add(state.layer_selections.len())
                    .and_then(|count| count.checked_add(usize::from(state.selection.is_some())))
                    .ok_or_else(|| "Il progetto contiene troppe voci ZIP.".to_owned())?;
                if state.layer_selections.len() > MAX_PROJECT_LAYERS {
                    return Err(format!(
                        "Lo stato {} {} contiene troppe selezioni per livello.",
                        collection_name,
                        state_index + 1
                    ));
                }
                if state.active >= state.layers.len()
                    || state.selection_anchor >= state.layers.len()
                    || state
                        .selected_layers
                        .iter()
                        .any(|index| *index >= state.layers.len())
                {
                    return Err(format!(
                        "Selezione livelli non valida nello stato {} {}.",
                        collection_name,
                        state_index + 1
                    ));
                }
                for (layer_index, layer) in state.layers.iter().enumerate() {
                    let count = validate_pixel_count(
                        layer.pixels.width(),
                        layer.pixels.height(),
                        &format!(
                            "Il livello {} dello stato {} {}",
                            layer_index + 1,
                            collection_name,
                            state_index + 1
                        ),
                    )?;
                    total_pixels = total_pixels.checked_add(count).ok_or_else(|| {
                        "Dimensioni complessive del progetto troppo grandi.".to_owned()
                    })?;
                    largest = largest.max(count);
                }
                let mut state_selection_identities =
                    HashSet::with_capacity(state.layer_selections.len());
                for selection in &state.layer_selections {
                    if selection.identity.is_empty()
                        || selection.identity.chars().count() > 256
                        || !state_selection_identities.insert(selection.identity.as_str())
                    {
                        return Err(format!(
                            "Identità duplicata o non valida nelle selezioni dello stato {} {}.",
                            collection_name,
                            state_index + 1
                        ));
                    }
                    let count = validate_pixel_count(
                        selection.mask.width(),
                        selection.mask.height(),
                        "La selezione per livello nello snapshot",
                    )?;
                    total_pixels = total_pixels.checked_add(count).ok_or_else(|| {
                        "Dimensioni complessive del progetto troppo grandi.".to_owned()
                    })?;
                    largest = largest.max(count);
                }
                if let Some(selection) = &state.selection {
                    let count = validate_pixel_count(
                        selection.width(),
                        selection.height(),
                        "La selezione nello snapshot",
                    )?;
                    total_pixels = total_pixels.checked_add(count).ok_or_else(|| {
                        "Dimensioni complessive del progetto troppo grandi.".to_owned()
                    })?;
                    largest = largest.max(count);
                }
            }
        }
        if archive_entries > MAX_ARCHIVE_ENTRIES {
            return Err(format!(
                "Cronologia e livelli superano il limite di {MAX_ARCHIVE_ENTRIES} voci nel progetto."
            ));
        }
        validate_available_memory(self.size.0, self.size.1, total_pixels, largest)
    }
}

fn is_safe_zip_name(name: &str) -> bool {
    !name.is_empty()
        && !name.starts_with('/')
        && !name.contains('\\')
        && !name.contains(':')
        && name
            .split('/')
            .all(|component| !component.is_empty() && component != "." && component != "..")
}

fn value_u32(value: &Value, label: &str) -> Result<u32, String> {
    value
        .as_u64()
        .and_then(|value| u32::try_from(value).ok())
        .filter(|value| *value > 0)
        .ok_or_else(|| format!("Valore {label} non valido."))
}

fn value_to_i64(value: &Value) -> Option<i64> {
    value
        .as_i64()
        .or_else(|| value.as_u64().and_then(|value| i64::try_from(value).ok()))
}

fn value_i32(value: Option<&Value>, label: &str) -> Result<i32, String> {
    let value = value
        .and_then(value_to_i64)
        .ok_or_else(|| format!("Valore {label} non valido."))?;
    i32::try_from(value).map_err(|_| format!("Valore {label} fuori intervallo."))
}

fn validate_pixel_count(width: u32, height: u32, label: &str) -> Result<u64, String> {
    if width == 0 || height == 0 {
        return Err(format!("{label} ha dimensioni vuote."));
    }
    let pixels = u64::from(width) * u64::from(height);
    if pixels > MAX_PROJECT_PIXELS {
        return Err(format!("{label} supera il limite di 320 megapixel."));
    }
    Ok(pixels)
}

fn validate_available_memory(
    width: u32,
    height: u32,
    total_layer_pixels: u64,
    largest_layer_pixels: u64,
) -> Result<(), String> {
    let canvas_pixels = u64::from(width) * u64::from(height);
    let required = total_layer_pixels.saturating_mul(4).saturating_add(
        (128 * 1024 * 1024u64)
            .max(canvas_pixels.saturating_mul(24))
            .max(largest_layer_pixels.saturating_mul(12)),
    );
    if let Some(available) = available_memory_bytes() {
        if required > available.saturating_mul(4) / 5 {
            return Err(format!(
                "Memoria libera insufficiente per aprire il progetto: stima {:.1} GB, disponibili {:.1} GB.",
                required as f64 / 1024f64.powi(3),
                available as f64 / 1024f64.powi(3)
            ));
        }
    } else if total_layer_pixels > FALLBACK_TOTAL_PIXELS {
        return Err(
            "Senza una stima della RAM, il progetto supera il limite prudenziale di 64 megapixel."
                .to_owned(),
        );
    }
    Ok(())
}

#[cfg(windows)]
fn available_memory_bytes() -> Option<u64> {
    #[repr(C)]
    struct MemoryStatusEx {
        length: u32,
        memory_load: u32,
        total_phys: u64,
        avail_phys: u64,
        total_page_file: u64,
        avail_page_file: u64,
        total_virtual: u64,
        avail_virtual: u64,
        avail_extended_virtual: u64,
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn GlobalMemoryStatusEx(buffer: *mut MemoryStatusEx) -> i32;
    }
    let mut status = MemoryStatusEx {
        length: std::mem::size_of::<MemoryStatusEx>() as u32,
        memory_load: 0,
        total_phys: 0,
        avail_phys: 0,
        total_page_file: 0,
        avail_page_file: 0,
        total_virtual: 0,
        avail_virtual: 0,
        avail_extended_virtual: 0,
    };
    let succeeded = unsafe { GlobalMemoryStatusEx(&mut status) } != 0;
    succeeded.then_some(status.avail_phys)
}

#[cfg(not(windows))]
fn available_memory_bytes() -> Option<u64> {
    None
}

fn temporary_path(path: &Path) -> PathBuf {
    let id = NEXT_TEMP_FILE.fetch_add(1, Ordering::Relaxed);
    let mut name = path.file_name().unwrap_or_default().to_os_string();
    name.push(format!(".{}.{}.tmp", std::process::id(), id));
    path.with_file_name(name)
}

fn replace_file(temp: &Path, destination: &Path) -> io::Result<()> {
    #[cfg(windows)]
    {
        use std::{ffi::OsStr, os::windows::ffi::OsStrExt};
        #[link(name = "kernel32")]
        extern "system" {
            fn MoveFileExW(existing: *const u16, replacement: *const u16, flags: u32) -> i32;
        }
        fn wide(value: &OsStr) -> Vec<u16> {
            value.encode_wide().chain(std::iter::once(0)).collect()
        }
        let from = wide(temp.as_os_str());
        let to = wide(destination.as_os_str());
        let succeeded = unsafe { MoveFileExW(from.as_ptr(), to.as_ptr(), 0x1 | 0x8) } != 0;
        if succeeded {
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

fn make_thumbnail(document: &ProjectDocument) -> Result<RgbaImage, String> {
    let scale = (THUMBNAIL_EDGE as f32 / document.size.0.max(document.size.1) as f32).min(1.0);
    let width = (document.size.0 as f32 * scale).round().max(1.0) as u32;
    let height = (document.size.1 as f32 * scale).round().max(1.0) as u32;
    let mut output = RgbaImage::new(width, height);
    for layer in &document.layers {
        if !layer.visible || layer.opacity == 0 {
            continue;
        }
        let resized_width = (layer.pixels.width() as f32 * scale).round().max(1.0) as u32;
        let resized_height = (layer.pixels.height() as f32 * scale).round().max(1.0) as u32;
        let resized = image::imageops::resize(
            &layer.pixels,
            resized_width,
            resized_height,
            image::imageops::FilterType::Lanczos3,
        );
        let offset_x = (layer.x as f32 * scale).round() as i64;
        let offset_y = (layer.y as f32 * scale).round() as i64;
        for source_y in 0..resized.height() {
            let destination_y = offset_y + i64::from(source_y);
            if !(0..i64::from(height)).contains(&destination_y) {
                continue;
            }
            for source_x in 0..resized.width() {
                let destination_x = offset_x + i64::from(source_x);
                if !(0..i64::from(width)).contains(&destination_x) {
                    continue;
                }
                let mut source = *resized.get_pixel(source_x, source_y);
                source.0[3] =
                    ((u16::from(source.0[3]) * u16::from(layer.opacity) + 50) / 100) as u8;
                let destination = output.get_pixel_mut(destination_x as u32, destination_y as u32);
                *destination = composite_pixel(*destination, source);
            }
        }
    }
    Ok(output)
}

fn composite_pixel(below: Rgba<u8>, above: Rgba<u8>) -> Rgba<u8> {
    let below_alpha = below.0[3] as f32 / 255.0;
    let above_alpha = above.0[3] as f32 / 255.0;
    let output_alpha = above_alpha + below_alpha * (1.0 - above_alpha);
    if output_alpha <= f32::EPSILON {
        return Rgba([0, 0, 0, 0]);
    }
    let mut output = [0; 4];
    for channel in 0..3 {
        let premultiplied = above.0[channel] as f32 * above_alpha
            + below.0[channel] as f32 * below_alpha * (1.0 - above_alpha);
        output[channel] = (premultiplied / output_alpha).round().clamp(0.0, 255.0) as u8;
    }
    output[3] = (output_alpha * 255.0).round().clamp(0.0, 255.0) as u8;
    Rgba(output)
}

#[cfg(test)]
mod tests {
    use super::*;
    use image::{ImageFormat, Rgba};
    use serde_json::json;
    use std::{
        fs,
        io::{Cursor, Read, Write},
        path::PathBuf,
        sync::atomic::{AtomicU64, Ordering},
    };
    use zip::{CompressionMethod, ZipWriter, write::SimpleFileOptions};

    static NEXT_TEST_FILE: AtomicU64 = AtomicU64::new(1);

    fn test_path(extension: &str) -> PathBuf {
        let id = NEXT_TEST_FILE.fetch_add(1, Ordering::Relaxed);
        std::env::temp_dir().join(format!(
            "aahc-project-file-{}-{id}.{extension}",
            std::process::id()
        ))
    }

    fn png_bytes(image: &RgbaImage) -> Vec<u8> {
        let mut output = Cursor::new(Vec::new());
        image.write_to(&mut output, ImageFormat::Png).unwrap();
        output.into_inner()
    }

    fn one_layer_project(color: Rgba<u8>, name: &str) -> ProjectDocument {
        ProjectDocument {
            size: (2, 2),
            active: 0,
            layers: vec![ProjectLayer {
                name: name.to_owned(),
                identity: format!("identity-{name}"),
                x: 0,
                y: 0,
                visible: true,
                opacity: 100,
                blend_mode: "normal".to_owned(),
                pixels: RgbaImage::from_pixel(2, 2, color),
                metadata: json!({}),
            }],
            selection: None,
            selection_offset: (0, 0),
            selection_wand_references: Vec::new(),
            layer_selections: Vec::new(),
            history_snapshots: Vec::new(),
            history_undo: Vec::new(),
            history_redo: Vec::new(),
            metadata: json!({"version": 1}),
            source_path: None,
        }
    }

    fn write_entry(writer: &mut ZipWriter<fs::File>, name: &str, data: &[u8]) {
        let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
        writer.start_file(name, options).unwrap();
        writer.write_all(data).unwrap();
    }

    fn stable_layer(
        file: &str,
        name: &str,
        identity: &str,
        pixels: &RgbaImage,
    ) -> serde_json::Value {
        json!({
            "file": file,
            "name": name,
            "x": 0,
            "y": 0,
            "visible": true,
            "identity": identity,
            "opacity": 100,
            "blend_mode": "normal",
            "lock_pixels": false,
            "lock_alpha": false,
            "lock_position": false,
            "group_id": "",
            "group_name": "",
            "group_visible": true,
            "clipped_to_below": false,
            "effects": {},
            "width": pixels.width(),
            "height": pixels.height()
        })
    }

    fn create_stable_fixture(path: &Path, version: u64) {
        let base = RgbaImage::from_pixel(2, 1, Rgba([200, 10, 20, 255]));
        let overlay = RgbaImage::from_pixel(1, 1, Rgba([0, 100, 255, 128]));
        let selection = RgbaImage::from_pixel(2, 1, Rgba([128, 128, 128, 255]));
        let mut writer = ZipWriter::new(fs::File::create(path).unwrap());
        write_entry(&mut writer, "layers/0.png", &png_bytes(&base));
        write_entry(&mut writer, "layers/1.png", &png_bytes(&overlay));
        write_entry(&mut writer, "selection.png", &png_bytes(&selection));
        write_entry(&mut writer, "custom/opaque.bin", b"preserve me");
        let metadata = json!({
            "version": version,
            "size": [2, 1],
            "active": 1,
            "settings": {"preserve": "setting"},
            "guides": {"horizontal": [0.5], "vertical": [1.0]},
            "selection": "selection.png",
            "layer_selections": {"base-id": "selection.png"},
            "layers": [
                stable_layer("layers/0.png", "Base", "base-id", &base),
                {
                    "file": "layers/1.png",
                    "name": "Overlay",
                    "x": 1,
                    "y": 0,
                    "visible": false,
                    "identity": "overlay-id",
                    "opacity": 43,
                    "blend_mode": "normal",
                    "lock_pixels": true,
                    "lock_alpha": false,
                    "lock_position": false,
                    "group_id": "group-1",
                    "group_name": "Preserve metadata",
                    "group_visible": true,
                    "clipped_to_below": false,
                    "effects": {"outer_glow": {"enabled": true}}
                }
            ]
        });
        write_entry(
            &mut writer,
            "project.json",
            &serde_json::to_vec_pretty(&metadata).unwrap(),
        );
        writer.finish().unwrap();
    }

    #[test]
    fn new_project_round_trip_preserves_rgba_offsets_and_unknown_metadata() {
        let path = test_path("aahc");
        let pixels = RgbaImage::from_fn(2, 2, |x, y| {
            Rgba([x as u8 * 80, y as u8 * 90, 17, if x == 0 { 0 } else { 173 }])
        });
        let mut document = ProjectDocument {
            size: (4, 3),
            active: 1,
            layers: vec![
                ProjectLayer {
                    name: "Base".to_owned(),
                    identity: "base-id".to_owned(),
                    x: 0,
                    y: 0,
                    visible: true,
                    opacity: 100,
                    blend_mode: "normal".to_owned(),
                    pixels: RgbaImage::from_pixel(4, 3, Rgba([1, 2, 3, 255])),
                    metadata: json!({"file":"old/base.png","custom":{"keep":true}}),
                },
                ProjectLayer {
                    name: "Floating".to_owned(),
                    identity: "float-id".to_owned(),
                    x: -1,
                    y: 2,
                    visible: false,
                    opacity: 37,
                    blend_mode: "normal".to_owned(),
                    pixels,
                    metadata: json!({"effects":{"unknown_effect":{"enabled":true}}}),
                },
            ],
            selection: Some(GrayImage::from_pixel(4, 3, image::Luma([55]))),
            selection_offset: (1, -2),
            selection_wand_references: vec![[9, 8, 7], [6, 5, 4]],
            layer_selections: vec![ProjectLayerSelection {
                identity: "float-id".to_owned(),
                offset: (-2, 1),
                mask: GrayImage::from_pixel(3, 2, image::Luma([73])),
                wand_references: vec![[255, 255, 255], [240, 240, 240]],
            }],
            history_snapshots: vec![ProjectHistorySnapshot {
                name: "Prima rifinitura".to_owned(),
                size: (4, 3),
                active: 0,
                selected_layers: vec![0],
                selection_anchor: 0,
            pages: Value::Null,
                base_opacity: 73,
                base_visible: false,
                layers: vec![ProjectLayer {
                    name: "Base snapshot".to_owned(),
                    identity: "snapshot-base-id".to_owned(),
                    x: -2,
                    y: 1,
                    visible: true,
                    opacity: 82,
                    blend_mode: "normal".to_owned(),
                    pixels: RgbaImage::from_pixel(2, 1, Rgba([17, 44, 99, 123])),
                    metadata: json!({"effects":{"saved":true}}),
                }],
                selection: Some(GrayImage::from_pixel(3, 2, image::Luma([121]))),
                selection_offset: (-1, 2),
                selection_wand_references: vec![[20, 40, 60], [80, 100, 120]],
                layer_selections: vec![ProjectLayerSelection {
                    identity: "snapshot-base-id".to_owned(),
                    offset: (2, -3),
                    mask: GrayImage::from_pixel(1, 2, image::Luma([191])),
                    wand_references: vec![[5, 6, 7]],
                }],
            }],
            history_undo: Vec::new(),
            history_redo: Vec::new(),
            metadata: json!({
                "version": 1,
                "settings": {"keep": "yes"},
                "guides": {"horizontal": [2.5]},
                "extension_data": {"future": [1, 2, 3]}
            }),
            source_path: None,
        };
        let mut undo_state = document.history_snapshots[0].clone();
        undo_state.name = "Ritocco precedente".to_owned();
        undo_state.layers[0].name = "Livello prima".to_owned();
        document.history_undo.push(undo_state);
        let mut redo_state = document.history_snapshots[0].clone();
        redo_state.name = "Ritocco successivo".to_owned();
        redo_state.layers[0].name = "Livello dopo".to_owned();
        document.history_redo.push(redo_state);

        document.write(&path).unwrap();
        let loaded = ProjectDocument::read(&path).unwrap();

        assert_eq!(loaded.size, (4, 3));
        assert_eq!(loaded.active, 1);
        assert_eq!(loaded.layers.len(), 2);
        assert_eq!((loaded.layers[1].x, loaded.layers[1].y), (-1, 2));
        assert!(!loaded.layers[1].visible);
        assert_eq!(loaded.layers[1].opacity, 37);
        assert_eq!(
            loaded.layers[1].pixels.get_pixel(1, 0),
            &Rgba([80, 0, 17, 173])
        );
        assert_eq!(loaded.layers[1].pixels.get_pixel(0, 0).0[3], 0);
        assert_eq!(loaded.selection.as_ref().unwrap().get_pixel(0, 0)[0], 55);
        assert_eq!(loaded.selection_offset, (1, -2));
        assert_eq!(loaded.selection_wand_references, vec![[9, 8, 7], [6, 5, 4]]);
        assert_eq!(loaded.layer_selections.len(), 1);
        assert_eq!(loaded.layer_selections[0].identity, "float-id");
        assert_eq!(loaded.layer_selections[0].offset, (-2, 1));
        assert_eq!(loaded.layer_selections[0].mask.dimensions(), (3, 2));
        assert_eq!(loaded.layer_selections[0].mask.get_pixel(0, 0)[0], 73);
        assert_eq!(
            loaded.layer_selections[0].wand_references,
            vec![[255, 255, 255], [240, 240, 240]]
        );
        assert_eq!(loaded.history_snapshots.len(), 1);
        let snapshot = &loaded.history_snapshots[0];
        assert_eq!(snapshot.name, "Prima rifinitura");
        assert_eq!(snapshot.size, (4, 3));
        assert_eq!(snapshot.active, 0);
        assert_eq!(snapshot.selected_layers, vec![0]);
        assert_eq!(snapshot.selection_anchor, 0);
        assert_eq!(snapshot.base_opacity, 73);
        assert!(!snapshot.base_visible);
        assert_eq!(snapshot.selection.as_ref().unwrap().get_pixel(0, 0)[0], 121);
        assert_eq!(snapshot.selection_offset, (-1, 2));
        assert_eq!(
            snapshot.selection_wand_references,
            vec![[20, 40, 60], [80, 100, 120]]
        );
        assert_eq!(snapshot.layer_selections.len(), 1);
        assert_eq!(snapshot.layer_selections[0].identity, "snapshot-base-id");
        assert_eq!(snapshot.layer_selections[0].offset, (2, -3));
        assert_eq!(snapshot.layer_selections[0].mask.get_pixel(0, 0)[0], 191);
        assert_eq!(
            snapshot.layer_selections[0].wand_references,
            vec![[5, 6, 7]]
        );
        assert_eq!((snapshot.layers[0].x, snapshot.layers[0].y), (-2, 1));
        assert_eq!(snapshot.layers[0].opacity, 82);
        assert_eq!(
            snapshot.layers[0].pixels.get_pixel(1, 0),
            &Rgba([17, 44, 99, 123])
        );
        assert_eq!(snapshot.layers[0].metadata["effects"]["saved"], true);
        assert_eq!(loaded.history_undo.len(), 1);
        assert_eq!(loaded.history_undo[0].name, "Ritocco precedente");
        assert_eq!(loaded.history_undo[0].layers[0].name, "Livello prima");
        assert_eq!(loaded.history_undo[0].selection_offset, (-1, 2));
        assert_eq!(loaded.history_undo[0].layer_selections[0].offset, (2, -3));
        assert_eq!(loaded.history_redo.len(), 1);
        assert_eq!(loaded.history_redo[0].name, "Ritocco successivo");
        assert_eq!(loaded.history_redo[0].layers[0].name, "Livello dopo");
        assert_eq!(
            loaded.layers[1].metadata["effects"]["unknown_effect"]["enabled"],
            true
        );
        assert_eq!(loaded.metadata["extension_data"]["future"][2], 3);

        fs::remove_file(path).unwrap();
    }

    #[test]
    fn video_sequence_round_trip_keeps_each_frame_project_separate() {
        let path = test_path("aahc");
        let extraction = test_path("video-frames");
        let manifest = VideoSequenceManifest {
            source_name: "walking.mp4".to_owned(),
            frame_count: 2,
            fps: 12.5,
            size: (2, 2),
            selected_frame: 1,
        };
        let active = one_layer_project(Rgba([0, 0, 255, 255]), "Frame blu");
        write_video_sequence(active, &path, &manifest, |frame, _| {
            Ok(if frame == 0 {
                one_layer_project(Rgba([255, 0, 0, 255]), "Frame rosso")
            } else {
                one_layer_project(Rgba([0, 255, 0, 255]), "Frame verde")
            })
        })
        .unwrap();

        let loaded_manifest = read_video_sequence_manifest(&path).unwrap().unwrap();
        assert_eq!(loaded_manifest, manifest);
        let first = extract_video_frame_project(&path, 0, &extraction).unwrap();
        let second = extract_video_frame_project(&path, 1, &extraction).unwrap();
        let first_project = ProjectDocument::read(&first).unwrap();
        let second_project = ProjectDocument::read(&second).unwrap();
        assert_eq!(
            first_project.layers[0].pixels.get_pixel(0, 0),
            &Rgba([255, 0, 0, 255])
        );
        assert_eq!(
            second_project.layers[0].pixels.get_pixel(0, 0),
            &Rgba([0, 255, 0, 255])
        );
        assert_eq!(first_project.layers[0].name, "Frame rosso");
        assert_eq!(second_project.layers[0].name, "Frame verde");

        fs::remove_file(path).unwrap();
        fs::remove_dir_all(extraction).unwrap();
    }

    #[test]
    fn reads_stable_scontorno_and_preserves_selection_and_opaque_entries_on_resave() {
        let source = test_path("scontorno");
        let saved = test_path("aahc");
        create_stable_fixture(&source, 1);

        let mut document = ProjectDocument::read(&source).unwrap();
        document.selection_offset = (-3, 2);
        assert_eq!(document.size, (2, 1));
        assert_eq!(document.layers.len(), 2);
        assert!(document.history_undo.is_empty());
        assert!(document.history_redo.is_empty());
        assert_eq!(document.layers[1].identity, "overlay-id");
        assert_eq!(document.layers[1].x, 1);
        assert_eq!(document.layers[1].opacity, 43);
        assert_eq!(
            document.layers[1].metadata["effects"]["outer_glow"]["enabled"],
            true
        );
        assert_eq!(document.metadata["selection"], "selection.png");
        assert_eq!(document.selection.as_ref().unwrap().get_pixel(0, 0)[0], 128);
        assert_eq!(document.layer_selections.len(), 1);
        assert_eq!(document.layer_selections[0].identity, "base-id");
        assert_eq!(document.layer_selections[0].offset, (0, 0));
        assert_eq!(document.layer_selections[0].mask.get_pixel(0, 0)[0], 128);
        document
            .selection
            .as_mut()
            .unwrap()
            .put_pixel(0, 0, image::Luma([0]));
        document.write(&saved).unwrap();
        let reopened = ProjectDocument::read(&saved).unwrap();
        assert_eq!(reopened.selection.as_ref().unwrap().get_pixel(0, 0)[0], 0);
        assert_eq!(reopened.selection_offset, (-3, 2));

        let mut archive = zip::ZipArchive::new(fs::File::open(&saved).unwrap()).unwrap();
        let mut opaque = Vec::new();
        archive
            .by_name("custom/opaque.bin")
            .unwrap()
            .read_to_end(&mut opaque)
            .unwrap();
        assert_eq!(opaque, b"preserve me");
        let mut metadata = Vec::new();
        archive
            .by_name("project.json")
            .unwrap()
            .read_to_end(&mut metadata)
            .unwrap();
        let metadata: Value = serde_json::from_slice(&metadata).unwrap();
        assert!(
            archive
                .by_name(metadata["selection"].as_str().unwrap())
                .is_ok()
        );
        assert_eq!(metadata["settings"]["preserve"], "setting");
        assert_eq!(metadata["selection_offset"], json!([-3, 2]));
        assert_eq!(metadata["layers"][1]["lock_pixels"], true);
        assert_eq!(metadata["layers"][1]["group_name"], "Preserve metadata");
        let layer_selection_filename = metadata["layer_selections"]["base-id"].as_str().unwrap();
        assert_ne!(layer_selection_filename, "selection.png");
        assert_ne!(
            metadata["selection"],
            metadata["layer_selections"]["base-id"]
        );
        assert_eq!(reopened.layer_selections.len(), 1);
        assert_eq!(reopened.layer_selections[0].mask.get_pixel(0, 0)[0], 128);
        assert_eq!(reopened.layer_selections[0].offset, (0, 0));

        fs::remove_file(source).unwrap();
        fs::remove_file(saved).unwrap();
    }

    #[test]
    fn rejects_unsupported_project_version_and_traversal_layer_entry() {
        let unsupported = test_path("aahc");
        create_stable_fixture(&unsupported, 2);
        assert!(
            ProjectDocument::read(&unsupported)
                .unwrap_err()
                .to_lowercase()
                .contains("versione")
        );
        fs::remove_file(unsupported).unwrap();

        let traversal = test_path("aahc");
        create_stable_fixture(&traversal, 1);
        let mut source = zip::ZipArchive::new(fs::File::open(&traversal).unwrap()).unwrap();
        let mut bytes = Vec::new();
        source
            .by_name("project.json")
            .unwrap()
            .read_to_end(&mut bytes)
            .unwrap();
        let mut metadata: Value = serde_json::from_slice(&bytes).unwrap();
        metadata["layers"][0]["file"] = json!("../escape.png");
        let rewritten = test_path("invalid");
        let mut writer = ZipWriter::new(fs::File::create(&rewritten).unwrap());
        for (name, data) in [
            ("layers/0.png", b"not needed".as_slice()),
            (
                "project.json",
                serde_json::to_vec(&metadata).unwrap().as_slice(),
            ),
        ] {
            write_entry(&mut writer, name, data);
        }
        writer.finish().unwrap();
        assert!(
            ProjectDocument::read(&rewritten)
                .unwrap_err()
                .to_lowercase()
                .contains("percorso")
        );
        fs::remove_file(traversal).unwrap();
        fs::remove_file(rewritten).unwrap();
    }
}
