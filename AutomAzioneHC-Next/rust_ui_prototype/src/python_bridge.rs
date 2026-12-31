use std::sync::mpsc::RecvTimeoutError;
use std::{
    env,
    ffi::OsString,
    io::{BufRead, BufReader, Write},
    path::PathBuf,
    process::{Child, ChildStdin, Command, Stdio},
    sync::mpsc::{self, Receiver, Sender, TryRecvError},
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BridgeMode {
    #[cfg(test)]
    Success,
    Error,
    LongRunning,
}

impl BridgeMode {
    fn protocol_name(self) -> &'static str {
        match self {
            #[cfg(test)]
            Self::Success => "success",
            Self::Error => "error",
            Self::LongRunning => "long",
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum BridgeEvent {
    Ready,
    Progress {
        percent: u8,
        total_percent: Option<u8>,
        label: String,
    },
    Result {
        status: String,
        message: String,
    },
    Stopped,
    ProtocolError(String),
    Closed,
}

fn parse_event(line: &str) -> BridgeEvent {
    let mut fields = line.splitn(4, '\t');
    match fields.next() {
        Some("READY") => BridgeEvent::Ready,
        Some("PROGRESS") => {
            let percent = fields
                .next()
                .and_then(|value| value.parse::<u8>().ok())
                .unwrap_or_default()
                .min(100);
            BridgeEvent::Progress {
                percent,
                total_percent: None,
                label: fields.next().unwrap_or_default().to_owned(),
            }
        }
        Some("PROGRESS2") => {
            let percent = fields
                .next()
                .and_then(|value| value.parse::<u8>().ok())
                .unwrap_or_default()
                .min(100);
            let total_percent = fields
                .next()
                .and_then(|value| value.parse::<u8>().ok())
                .unwrap_or_default()
                .min(100);
            BridgeEvent::Progress {
                percent,
                total_percent: Some(total_percent),
                label: fields.next().unwrap_or_default().to_owned(),
            }
        }
        Some("RESULT") => BridgeEvent::Result {
            status: fields.next().unwrap_or("error").to_owned(),
            message: fields.next().unwrap_or_default().to_owned(),
        },
        Some("STOPPED") => BridgeEvent::Stopped,
        Some("ERROR") => {
            BridgeEvent::ProtocolError(fields.next().unwrap_or("Errore del worker").to_owned())
        }
        Some(other) => BridgeEvent::ProtocolError(format!("Evento sconosciuto: {other}")),
        None => BridgeEvent::ProtocolError("Evento vuoto".to_owned()),
    }
}

pub struct PythonBridge {
    child: Child,
    stdin: Option<ChildStdin>,
    events: Receiver<BridgeEvent>,
    reader: Option<JoinHandle<()>>,
    stopped: bool,
}

impl PythonBridge {
    pub fn start() -> Result<Self, String> {
        let python_label = PathBuf::from(default_python_command()).display().to_string();
        let mut bridge = Self::start_async()?;
        match bridge.events.recv_timeout(Duration::from_secs(30)) {
            Ok(BridgeEvent::Ready) => Ok(bridge),
            Ok(BridgeEvent::ProtocolError(error)) => {
                let _ = bridge.shutdown();
                Err(error)
            }
            Ok(BridgeEvent::Closed) => {
                let exit = bridge.child.try_wait().ok().flatten()
                    .map(|status| status.to_string())
                    .unwrap_or_else(|| "codice non disponibile".to_owned());
                let _ = bridge.shutdown();
                Err(format!("Il worker Python {python_label} si è chiuso prima di READY ({exit}). Controlla l’ambiente Python e le dipendenze."))
            }
            Ok(event) => {
                let _ = bridge.shutdown();
                Err(format!("Risposta inattesa all'avvio: {event:?}"))
            }
            Err(RecvTimeoutError::Timeout) => {
                let _ = bridge.shutdown();
                Err("Il worker Python non ha risposto entro 30 secondi. Riprova l’avvio.".to_owned())
            }
            Err(RecvTimeoutError::Disconnected) => {
                let _ = bridge.shutdown();
                Err("Il worker Python si è disconnesso durante l’avvio.".to_owned())
            }
        }
    }

    /// Spawn the worker without waiting for READY on the UI thread.
    /// The caller must handle READY, Closed and a startup deadline.
    pub fn start_async() -> Result<Self, String> {
        let python = default_python_command();
        let worker = crate::runtime_paths::project_root()
            .ok_or_else(|| "Cartella runtime di AutomAzioneHC Next non trovata.".to_owned())?
            .join("runtime")
            .join("python_ui_bridge_worker.py");
        if !worker.is_file() {
            return Err(format!("Worker Python non trovato: {}", worker.display()));
        }

        let mut command = Command::new(&python);
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            command.creation_flags(CREATE_NO_WINDOW);
        }
        let mut child = command
            .arg(worker)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|error| format!("Avvio del worker Python non riuscito: {error}"))?;
        let stdin = child
            .stdin
            .take()
            .ok_or_else(|| "Input del worker Python non disponibile".to_owned())?;
        let stdout = child
            .stdout
            .take()
            .ok_or_else(|| "Output del worker Python non disponibile".to_owned())?;
        let (event_tx, events) = mpsc::channel();
        let reader = thread::Builder::new()
            .name("python-bridge-reader".to_owned())
            .spawn(move || read_events(stdout, event_tx))
            .map_err(|error| format!("Avvio del lettore Python non riuscito: {error}"))?;

        Ok(Self {
            child,
            stdin: Some(stdin),
            events,
            reader: Some(reader),
            stopped: false,
        })
    }

    pub fn run_mock(&mut self, mode: BridgeMode) -> Result<(), String> {
        self.send(&format!("RUN_MOCK\t{}", mode.protocol_name()))
            .map_err(|error| format!("Invio test al worker non riuscito: {error}"))
    }

    pub fn run_image(
        &mut self,
        model: &str,
        image_path: &std::path::Path,
        mask_path: &std::path::Path,
    ) -> Result<(), String> {
        if !matches!(model, "inspyrenet-onnx" | "birefnet-dynamic") {
            return Err("Modello non supportato dal prototipo UI.".to_owned());
        }
        let image = image_path.to_string_lossy();
        let mask = mask_path.to_string_lossy();
        if [image.as_ref(), mask.as_ref()]
            .iter()
            .any(|value| value.contains(['\t', '\r', '\n']))
        {
            return Err("Il percorso contiene caratteri non supportati dal protocollo.".to_owned());
        }
        self.send(&format!("RUN_IMAGE\t{model}\t{image}\t{mask}"))
            .map_err(|error| format!("Invio immagine al worker non riuscito: {error}"))
    }

    pub fn run_upscale(&mut self, request: &serde_json::Value) -> Result<(), String> {
        let payload = serde_json::to_string(request).map_err(|error| {
            format!("Preparazione richiesta di ingrandimento non riuscita: {error}")
        })?;
        self.send(&format!("RUN_UPSCALE\t{payload}"))
            .map_err(|error| format!("Invio ingrandimento IA al worker non riuscito: {error}"))
    }

    pub fn run_content_fill(&mut self, request: &serde_json::Value) -> Result<(), String> {
        let payload = serde_json::to_string(request).map_err(|error| {
            format!("Preparazione richiesta di riempimento non riuscita: {error}")
        })?;
        self.send(&format!("RUN_CONTENT_FILL\t{payload}"))
            .map_err(|error| format!("Invio riempimento al worker non riuscito: {error}"))
    }

    pub fn list_components(&mut self) -> Result<(), String> {
        self.send("LIST_COMPONENTS")
            .map_err(|error| format!("Richiesta catalogo componenti non riuscita: {error}"))
    }

    pub fn generation_profiles(&mut self) -> Result<(), String> {
        self.send("GET_GENERATION_PROFILES")
            .map_err(|error| format!("Richiesta profili IA non riuscita: {error}"))
    }

    pub fn run_generation(&mut self, request: &serde_json::Value) -> Result<(), String> {
        let payload = serde_json::to_string(request)
            .map_err(|error| format!("Preparazione richiesta generativa non riuscita: {error}"))?;
        self.send(&format!("RUN_GENERATION\t{payload}"))
            .map_err(|error| format!("Invio richiesta generativa non riuscito: {error}"))
    }

    pub fn install_component(&mut self, component_id: &str) -> Result<(), String> {
        self.send_component_command("INSTALL_COMPONENT", component_id)
            .map_err(|error| format!("Richiesta installazione componente non riuscita: {error}"))
    }

    pub fn remove_component(&mut self, component_id: &str) -> Result<(), String> {
        self.send_component_command("REMOVE_COMPONENT", component_id)
            .map_err(|error| format!("Richiesta rimozione componente non riuscita: {error}"))
    }

    fn send_component_command(&mut self, command: &str, component_id: &str) -> std::io::Result<()> {
        if component_id.is_empty()
            || !component_id
                .bytes()
                .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
        {
            return Err(std::io::Error::new(
                std::io::ErrorKind::InvalidInput,
                "identificativo componente non valido",
            ));
        }
        self.send(&format!("{command}\t{component_id}"))
    }

    pub fn run_video(
        &mut self,
        video_path: &std::path::Path,
        cache_root: &std::path::Path,
    ) -> Result<(), String> {
        let video = video_path.to_string_lossy();
        let cache = cache_root.to_string_lossy();
        if [video.as_ref(), cache.as_ref()]
            .iter()
            .any(|value| value.contains(['\t', '\r', '\n']))
        {
            return Err("Il percorso contiene caratteri non supportati dal protocollo.".to_owned());
        }
        self.send(&format!("RUN_VIDEO\t{video}\t{cache}"))
            .map_err(|error| format!("Invio video al worker non riuscito: {error}"))
    }

    /// Run the existing Python still-image batch pipeline using paths and
    /// settings only. Image pixels stay in the Python worker process.
    pub fn run_image_batch(&mut self, request: &serde_json::Value) -> Result<(), String> {
        let payload = serde_json::to_string(request)
            .map_err(|error| format!("Preparazione batch immagini non riuscita: {error}"))?;
        self.send(&format!("RUN_IMAGE_BATCH\t{payload}"))
            .map_err(|error| format!("Invio batch immagini al worker non riuscito: {error}"))
    }

    pub fn run_video_export(
        &mut self,
        project_path: &std::path::Path,
        output_path: &std::path::Path,
    ) -> Result<(), String> {
        let project = project_path.to_string_lossy();
        let output = output_path.to_string_lossy();
        if [project.as_ref(), output.as_ref()]
            .iter()
            .any(|value| value.contains(['\t', '\r', '\n']))
        {
            return Err("Il percorso contiene caratteri non supportati dal protocollo.".to_owned());
        }
        self.send(&format!("EXPORT_VIDEO\t{project}\t{output}"))
            .map_err(|error| format!("Invio esportazione video non riuscito: {error}"))
    }

    pub fn cancel(&mut self) -> Result<(), String> {
        self.send("CANCEL")
            .map_err(|error| format!("Invio annullamento non riuscito: {error}"))
    }

    fn send(&mut self, value: &str) -> std::io::Result<()> {
        let Some(stdin) = &mut self.stdin else {
            return Err(std::io::Error::new(
                std::io::ErrorKind::BrokenPipe,
                "worker già chiuso",
            ));
        };
        writeln!(stdin, "{value}")?;
        stdin.flush()
    }

    pub fn drain_events(&self) -> Vec<BridgeEvent> {
        let mut messages = Vec::new();
        loop {
            match self.events.try_recv() {
                Ok(event) => messages.push(event),
                Err(TryRecvError::Empty | TryRecvError::Disconnected) => return messages,
            }
        }
    }

    #[cfg(test)]
    fn recv_timeout(&self, timeout: Duration) -> Result<BridgeEvent, RecvTimeoutError> {
        self.events.recv_timeout(timeout)
    }

    pub fn shutdown(&mut self) -> Result<(), String> {
        if self.stopped {
            return Ok(());
        }
        let _ = self.send("SHUTDOWN");
        self.stdin.take();

        let deadline = Instant::now() + Duration::from_secs(2);
        let mut exited = false;
        while Instant::now() < deadline {
            match self.child.try_wait() {
                Ok(Some(_)) => {
                    exited = true;
                    break;
                }
                Ok(None) => thread::sleep(Duration::from_millis(10)),
                Err(error) => return Err(format!("Verifica worker Python non riuscita: {error}")),
            }
        }
        if !exited {
            let _ = self.child.kill();
            let _ = self.child.wait();
        }
        if let Some(reader) = self.reader.take() {
            let _ = reader.join();
        }
        self.stopped = true;
        if exited {
            Ok(())
        } else {
            Err("Worker Python terminato forzatamente dopo il timeout".to_owned())
        }
    }
}

impl Drop for PythonBridge {
    fn drop(&mut self) {
        let _ = self.shutdown();
    }
}

fn read_events(stdout: impl std::io::Read, sender: Sender<BridgeEvent>) {
    for line in BufReader::new(stdout).lines() {
        match line {
            Ok(line) => {
                if sender.send(parse_event(&line)).is_err() {
                    break;
                }
            }
            Err(error) => {
                let _ = sender.send(BridgeEvent::ProtocolError(format!(
                    "Lettura worker non riuscita: {error}"
                )));
                break;
            }
        }
    }
    let _ = sender.send(BridgeEvent::Closed);
}

fn find_existing_python(candidates: impl IntoIterator<Item = PathBuf>) -> Option<OsString> {
    candidates
        .into_iter()
        .find(|candidate| candidate.is_file())
        .map(PathBuf::into_os_string)
}

fn default_python_command() -> OsString {
    if let Some(configured) = env::var_os("AUTOMAZIONEHC_PYTHON") {
        return configured;
    }
    let mut candidates = Vec::new();
    if let Some(root) = crate::runtime_paths::project_root() {
        if cfg!(windows) {
            candidates.push(root.join(".venv").join("Scripts").join("python.exe"));
        } else {
            candidates.push(root.join(".venv").join("bin").join("python3"));
        }
    }
    if let Some(dir) = env::current_exe().ok().and_then(|path| path.parent().map(PathBuf::from)) {
        if cfg!(windows) {
            candidates.push(dir.join("python").join("python.exe"));
            candidates.push(dir.join("runtime").join("python.exe"));
        }
    }
    find_existing_python(candidates)
        .unwrap_or_else(|| OsString::from(if cfg!(windows) { "python" } else { "python3" }))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{ImageView, PrototypeApp, default_dock_state, load_checkerboard};

    fn python_for_integration_test() -> Option<OsString> {
        env::var_os("AUTOMAZIONEHC_PYTHON")
    }

    #[test]
    fn async_start_accepts_a_command_before_ready() {
        if python_for_integration_test().is_none() { return; }
        let mut bridge = PythonBridge::start_async().expect("spawn worker");
        bridge.run_mock(BridgeMode::Success).expect("queue command");
        let deadline = Instant::now() + Duration::from_secs(10);
        let mut ready = false;
        loop {
            assert!(Instant::now() < deadline, "worker timed out");
            match bridge.recv_timeout(Duration::from_millis(100)) {
                Ok(BridgeEvent::Ready) => ready = true,
                Ok(BridgeEvent::Result { status, .. }) => {
                    assert!(ready);
                    assert_eq!(status, "ok");
                    break;
                }
                Ok(BridgeEvent::Closed | BridgeEvent::ProtocolError(_)) => panic!("worker closed"),
                Err(RecvTimeoutError::Disconnected) => panic!("worker disconnected"),
                Ok(_) | Err(RecvTimeoutError::Timeout) => {}
            }
        }
        bridge.shutdown().expect("stop worker");
    }

    fn await_result(bridge: &PythonBridge) -> BridgeEvent {
        let deadline = Instant::now() + Duration::from_secs(4);
        while Instant::now() < deadline {
            match bridge.recv_timeout(Duration::from_millis(100)) {
                Ok(event @ BridgeEvent::Result { .. }) => return event,
                Ok(BridgeEvent::ProtocolError(error)) => panic!("bridge protocol error: {error}"),
                Ok(_) | Err(RecvTimeoutError::Timeout) => {}
                Err(RecvTimeoutError::Disconnected) => panic!("bridge closed before result"),
            }
        }
        panic!("bridge result timed out")
    }

    #[test]
    fn parses_progress_result_and_protocol_errors() {
        assert_eq!(
            parse_event("PROGRESS\t120\tLavoro"),
            BridgeEvent::Progress {
                percent: 100,
                total_percent: None,
                label: "Lavoro".to_owned()
            }
        );
        assert_eq!(
            parse_event("PROGRESS2\t42\t17\tFrame 2"),
            BridgeEvent::Progress {
                percent: 42,
                total_percent: Some(17),
                label: "Frame 2".to_owned()
            }
        );
        assert_eq!(
            parse_event("RESULT\tcancelled\tStop"),
            BridgeEvent::Result {
                status: "cancelled".to_owned(),
                message: "Stop".to_owned()
            }
        );
        assert!(matches!(
            parse_event("non valido"),
            BridgeEvent::ProtocolError(_)
        ));
    }

    #[test]
    fn default_python_prefers_existing_release_environment_without_override() {
        let root = env::temp_dir().join(format!(
            "aahc-python-discovery-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .expect("system clock after Unix epoch")
                .as_nanos()
        ));
        let python = root
            .join(".venv-release-312")
            .join("Scripts")
            .join("python.exe");
        std::fs::create_dir_all(python.parent().expect("python path parent"))
            .expect("create test environment directory");
        std::fs::write(&python, b"test interpreter marker").expect("create test interpreter");
        let selected = find_existing_python([python.clone(), root.join("missing/python.exe")]);
        assert_eq!(selected.as_deref(), Some(python.as_os_str()));
        let _ = std::fs::remove_dir_all(root);
    }

    #[test]
    #[ignore = "Richiede AUTOMAZIONEHC_PYTHON impostato all'interprete release locale"]
    fn worker_catalogs_models_and_rejects_unavailable_external_actions() {
        let Some(python) = python_for_integration_test() else {
            panic!("Impostare AUTOMAZIONEHC_PYTHON per eseguire il test componenti esterni");
        };
        env::set_var("AUTOMAZIONEHC_PYTHON", python);
        let mut bridge = PythonBridge::start().expect("worker componenti");
        bridge.list_components().expect("richiedi catalogo");

        let deadline = Instant::now() + Duration::from_secs(30);
        let catalog = loop {
            assert!(Instant::now() < deadline, "catalogo componenti scaduto");
            match bridge
                .recv_timeout(Duration::from_millis(250))
                .expect("catalogo componenti")
            {
                BridgeEvent::Result { status, message } => {
                    assert_eq!(status, "ok", "catalogo: {message}");
                    break serde_json::from_str::<Vec<serde_json::Value>>(&message)
                        .expect("JSON catalogo componenti");
                }
                BridgeEvent::ProtocolError(error) => panic!("protocollo: {error}"),
                BridgeEvent::Progress { .. } | BridgeEvent::Ready | BridgeEvent::Stopped => {}
                BridgeEvent::Closed => panic!("worker chiuso durante la scansione componenti"),
            }
        };
        assert_eq!(catalog.len(), 16);
        assert!(catalog.iter().all(|component| {
            component
                .get("id")
                .and_then(serde_json::Value::as_str)
                .is_some()
                && [
                    "name",
                    "author",
                    "license",
                    "source_url",
                    "license_url",
                    "size",
                ]
                .iter()
                .all(|field| {
                    component
                        .get(*field)
                        .and_then(serde_json::Value::as_str)
                        .is_some_and(|value| !value.trim().is_empty())
                })
                && matches!(
                    component.get("status").and_then(serde_json::Value::as_str),
                    Some("installed" | "missing" | "corrupt")
                )
        }));

        bridge
            .generation_profiles()
            .expect("richiedi profili generativi");
        match await_result(&bridge) {
            BridgeEvent::Result { status, message } => {
                assert_eq!(status, "ok", "profili: {message}");
                let profiles = serde_json::from_str::<Vec<serde_json::Value>>(&message)
                    .expect("JSON profili generativi");
                assert_eq!(profiles.len(), 4);
                assert!(profiles.iter().any(|profile| {
                    profile.get("name").and_then(serde_json::Value::as_str) == Some("SD 1.5")
                }));
                assert!(profiles.iter().all(|profile| {
                    profile.get("ready").and_then(serde_json::Value::as_bool) == Some(false)
                }));
            }
            event => panic!("esito profili inatteso: {event:?}"),
        }

        bridge
            .run_generation(&serde_json::json!({
                "mode": "image",
                "source_path": "C:/aahc-test-missing/source.png",
                "settings": {},
            }))
            .expect("richiedi trasformazione immagine con sorgente assente");
        match await_result(&bridge) {
            BridgeEvent::Result { status, message } => {
                assert_eq!(status, "error");
                assert!(
                    message.contains("immagine di partenza non esiste"),
                    "la modalità image deve raggiungere la verifica della sorgente: {message}"
                );
            }
            event => panic!("esito trasformazione immagine inatteso: {event:?}"),
        }

        bridge
            .run_generation(&serde_json::json!({
                "mode": "structural",
                "source_path": "C:/aahc-test-missing/source.png",
                "settings": {},
            }))
            .expect("richiedi modifica strutturale con sorgente assente");
        match await_result(&bridge) {
            BridgeEvent::Result { status, message } => {
                assert_eq!(status, "error");
                assert!(
                    message.contains("modifica strutturale"),
                    "la modalità structural deve raggiungere la verifica della sorgente: {message}"
                );
            }
            event => panic!("esito modifica strutturale inatteso: {event:?}"),
        }

        bridge
            .run_generation(&serde_json::json!({
                "settings": {                    "executable": "C:/aahc-test-missing/sd-cli.exe",
                    "model": "C:/aahc-test-missing/model.safetensors",
                    "profile": "SD 1.5",
                    "prompt": "test",
                    "negative": "",
                    "width": 512,
                    "height": 512,
                    "steps": 20,
                    "seed": 1,
                    "strength": 0.75
                }
            }))
            .expect("richiedi generazione senza modello");
        match await_result(&bridge) {
            BridgeEvent::Result { status, message } => {
                assert_eq!(status, "error");
                assert!(
                    message.contains("sd-cli.exe"),
                    "errore atteso sulle dipendenze: {message}"
                );
            }
            event => panic!("esito generazione inatteso: {event:?}"),
        }

        bridge
            .install_component("not-in-catalog")
            .expect("invia richiesta con id ignoto");
        match await_result(&bridge) {
            BridgeEvent::Result { status, message } => {
                assert_eq!(status, "error");
                assert!(message.contains("non presente nel catalogo"));
            }
            event => panic!("esito inatteso del componente: {event:?}"),
        }
        bridge.shutdown().expect("arresto worker");
    }

    #[test]
    #[ignore = "Richiede AUTOMAZIONEHC_PYTHON impostato a un interprete Python locale"]
    fn python_worker_progress_cancel_error_and_shutdown_lifecycle() {
        let Some(python) = python_for_integration_test() else {
            panic!("Impostare AUTOMAZIONEHC_PYTHON per eseguire il test bridge Python");
        };
        env::set_var("AUTOMAZIONEHC_PYTHON", python);

        let mut success = PythonBridge::start().expect("worker success");
        success.run_mock(BridgeMode::Success).expect("run success");
        let mut saw_progress = false;
        loop {
            match success
                .recv_timeout(Duration::from_secs(2))
                .expect("progress/result")
            {
                BridgeEvent::Progress { .. } => saw_progress = true,
                BridgeEvent::Result { status, message } => {
                    assert_eq!(status, "ok");
                    assert!(
                        message.contains('è'),
                        "UTF-8 response was corrupted: {message}"
                    );
                    break;
                }
                BridgeEvent::ProtocolError(error) => panic!("protocol error: {error}"),
                _ => {}
            }
        }
        assert!(
            saw_progress,
            "worker must report progress before completing"
        );
        // The same process and loaded worker can serve another request.
        success.run_mock(BridgeMode::Success).expect("reuse worker");
        assert!(matches!(
            await_result(&success),
            BridgeEvent::Result { status, .. } if status == "ok"
        ));
        success.shutdown().expect("graceful success shutdown");

        let mut cancelled = PythonBridge::start().expect("worker cancel");
        cancelled
            .run_mock(BridgeMode::LongRunning)
            .expect("run long");
        loop {
            match cancelled
                .recv_timeout(Duration::from_secs(2))
                .expect("cancel progress/result")
            {
                BridgeEvent::Progress { .. } => {
                    cancelled.cancel().expect("send cancel");
                    break;
                }
                BridgeEvent::ProtocolError(error) => panic!("protocol error: {error}"),
                _ => {}
            }
        }
        assert!(matches!(
            await_result(&cancelled),
            BridgeEvent::Result { status, .. } if status == "cancelled"
        ));
        cancelled.shutdown().expect("graceful cancel shutdown");

        let mut failed = PythonBridge::start().expect("worker error");
        failed.run_mock(BridgeMode::Error).expect("run error");
        assert!(matches!(
            await_result(&failed),
            BridgeEvent::Result { status, .. } if status == "error"
        ));
        failed.shutdown().expect("graceful error shutdown");

        let mut closing = PythonBridge::start().expect("worker close");
        closing
            .run_mock(BridgeMode::LongRunning)
            .expect("run before close");
        let _ = closing
            .recv_timeout(Duration::from_secs(2))
            .expect("first progress");
        closing.shutdown().expect("shutdown while task is active");

        // Loading another image while inference runs cancels the old request;
        // the UI must not paint that request's mask over the new image.
        use image::{Rgba, RgbaImage};
        use std::time::{SystemTime, UNIX_EPOCH};
        let image_path = std::env::temp_dir().join(format!(
            "aahc-rust-image-switch-{}-{}.png",
            std::process::id(),
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .expect("system clock after Unix epoch")
                .as_nanos()
        ));
        RgbaImage::from_pixel(8, 8, Rgba([40, 45, 54, 255]))
            .save(&image_path)
            .expect("write image-switch fixture");
        let ctx = eframe::egui::Context::default();
        let checkerboard = load_checkerboard(&ctx);
        let mut app = PrototypeApp::empty(default_dock_state(), ImageView::default(), checkerboard);
        app.python_bridge = Some(PythonBridge::start().expect("worker image switch"));
        app.python_bridge
            .as_mut()
            .expect("worker available")
            .run_mock(BridgeMode::LongRunning)
            .expect("start mock inference");
        app.bridge_running = true;

        let deadline = Instant::now() + Duration::from_secs(3);
        let mut saw_progress = false;
        while Instant::now() < deadline && !saw_progress {
            saw_progress = app
                .python_bridge
                .as_ref()
                .expect("worker available")
                .drain_events()
                .iter()
                .any(|event| matches!(event, BridgeEvent::Progress { .. }));
            if !saw_progress {
                thread::sleep(Duration::from_millis(10));
            }
        }
        assert!(saw_progress, "mock worker should begin before image switch");

        app.load_image(&image_path, &ctx);
        let deadline = Instant::now() + Duration::from_secs(3);
        while app.bridge_running && Instant::now() < deadline {
            app.poll_python_bridge(&ctx);
            thread::sleep(Duration::from_millis(10));
        }
        assert!(
            !app.bridge_running,
            "image switch should cancel old inference"
        );
        assert!(app.bridge_message.contains("cancelled"));
        assert_eq!(app.image.generation, 1);
        assert!(app.mask_preview_pixels.is_none());
        assert!(app.mask_preview_raw_pixels.is_none());
        assert!(app.pending_mask_adjustment.is_none());
        app.python_bridge
            .as_mut()
            .expect("worker available")
            .shutdown()
            .expect("close image-switch worker");
        let _ = std::fs::remove_file(image_path);
    }

    #[test]
    #[ignore = "Richiede AUTOMAZIONEHC_PYTHON impostato all'interprete release locale"]
    fn python_worker_runs_image_batch_and_returns_per_file_errors() {
        let Some(python) = python_for_integration_test() else {
            panic!("Impostare AUTOMAZIONEHC_PYTHON per eseguire il test batch immagini");
        };
        env::set_var("AUTOMAZIONEHC_PYTHON", python);
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("system clock after Unix epoch")
            .as_nanos();
        let destination = std::env::temp_dir().join(format!(
            "aahc-rust-image-batch-{}-{nonce}",
            std::process::id()
        ));
        let missing_image = destination.join("missing.png");
        let mut bridge = PythonBridge::start().expect("worker batch immagini");
        bridge
            .run_image_batch(&serde_json::json!({
                "files": [missing_image],
                "destination": destination,
                "settings": {"control": false, "steps": {}}
            }))
            .expect("invia richiesta batch immagini");
        match await_result(&bridge) {
            BridgeEvent::Result { status, message } => {
                assert_eq!(status, "ok", "batch: {message}");
                let result: serde_json::Value =
                    serde_json::from_str(&message).expect("JSON del risultato batch");
                assert_eq!(result["done"].as_array().map(Vec::len), Some(0));
                assert!(
                    result["failed"]["0"]
                        .as_str()
                        .is_some_and(|error| error.contains("missing.png"))
                );
            }
            event => panic!("esito batch inatteso: {event:?}"),
        }
        bridge.shutdown().expect("arresto worker batch");
        std::fs::remove_dir_all(destination).expect("rimuovi output temporaneo del test");
    }

    #[test]
    #[ignore = "Richiede AUTOMAZIONEHC_PYTHON impostato a un interprete con OpenCV e Pillow"]
    fn python_worker_contextual_fill_returns_a_complete_image() {
        let Some(python) = python_for_integration_test() else {
            panic!("Impostare AUTOMAZIONEHC_PYTHON per eseguire il test riempimento contestuale");
        };
        env::set_var("AUTOMAZIONEHC_PYTHON", python);
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("system clock after Unix epoch")
            .as_nanos();
        let directory = std::env::temp_dir().join(format!(
            "aahc-rust-context-fill-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir_all(&directory).expect("create contextual-fill fixture folder");
        let source_path = directory.join("source.png");
        let mask_path = directory.join("selection.png");
        let output_path = directory.join("result.png");
        let mut source = image::RgbaImage::from_fn(32, 24, |x, y| {
            let band = if (x / 4) % 2 == 0 { 35 } else { 185 };
            let shade = (x * 3 + y * 2) as u8;
            image::Rgba([band, shade, 255 - shade, 255])
        });
        let mut mask = image::GrayImage::new(32, 24);
        for y in 8..16 {
            for x in 14..18 {
                mask.put_pixel(x, y, image::Luma([255]));
                source.put_pixel(x, y, image::Rgba([255, 0, 255, 255]));
            }
        }
        source.save(&source_path).expect("save source fixture");
        mask.save(&mask_path).expect("save selection fixture");

        let mut bridge = PythonBridge::start().expect("start Python worker");
        bridge
            .run_content_fill(&serde_json::json!({
                "image_path": source_path,
                "mask_path": mask_path,
                "output_path": output_path,
                "patch": 5,
                "context": 24,
                "iterations": 7
            }))
            .expect("send contextual-fill request");
        let deadline = Instant::now() + Duration::from_secs(30);
        let message = loop {
            assert!(Instant::now() < deadline, "contextual fill timed out");
            let event = match bridge.recv_timeout(Duration::from_millis(100)) {
                Ok(event) => event,
                Err(RecvTimeoutError::Timeout) => continue,
                Err(RecvTimeoutError::Disconnected) => panic!("worker event channel closed"),
            };
            match event {
                BridgeEvent::Result { status, message } => {
                    assert_eq!(status, "ok", "contextual fill: {message}");
                    break message;
                }
                BridgeEvent::ProtocolError(error) => panic!("worker protocol error: {error}"),
                BridgeEvent::Closed => panic!("worker closed before returning the fill"),
                BridgeEvent::Progress { .. } | BridgeEvent::Ready | BridgeEvent::Stopped => {}
            }
        };
        assert_eq!(message, "32x24");
        let output = image::open(&output_path)
            .expect("read filled image")
            .to_rgba8();
        assert_eq!(output.dimensions(), source.dimensions());
        assert_eq!(output.get_pixel(0, 0), source.get_pixel(0, 0));
        assert_ne!(output.get_pixel(15, 10), source.get_pixel(15, 10));
        bridge.shutdown().expect("stop Python worker");
        std::fs::remove_dir_all(directory).expect("remove contextual-fill fixture folder");
    }

    #[test]
    #[ignore = "Richiede AUTOMAZIONEHC_PYTHON impostato a un interprete con OpenCV e Pillow"]
    fn python_worker_contextual_fill_cancels_without_writing_a_partial_image() {
        let Some(python) = python_for_integration_test() else {
            panic!("Impostare AUTOMAZIONEHC_PYTHON per eseguire il test riempimento contestuale");
        };
        env::set_var("AUTOMAZIONEHC_PYTHON", python);
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("system clock after Unix epoch")
            .as_nanos();
        let directory = std::env::temp_dir().join(format!(
            "aahc-rust-context-fill-cancel-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir_all(&directory).expect("create contextual-fill cancellation folder");
        let source_path = directory.join("source.png");
        let mask_path = directory.join("selection.png");
        let output_path = directory.join("result.png");
        let source = image::RgbaImage::from_fn(256, 192, |x, y| {
            let stripe = if (x / 8) % 2 == 0 { 35 } else { 185 };
            let shade = (x * 3 + y * 2) as u8;
            image::Rgba([stripe, shade, 255 - shade, 255])
        });
        let mut mask = image::GrayImage::new(256, 192);
        for y in 32..160 {
            for x in 64..192 {
                mask.put_pixel(x, y, image::Luma([255]));
            }
        }
        source
            .save(&source_path)
            .expect("save cancellation source fixture");
        mask.save(&mask_path)
            .expect("save cancellation selection fixture");

        let mut bridge = PythonBridge::start().expect("start Python worker");
        bridge
            .run_content_fill(&serde_json::json!({
                "image_path": source_path,
                "mask_path": mask_path,
                "output_path": output_path,
                "patch": 7,
                "context": 64,
                "iterations": 10
            }))
            .expect("send cancellable contextual-fill request");
        let deadline = Instant::now() + Duration::from_secs(30);
        let mut cancelled = false;
        loop {
            assert!(
                Instant::now() < deadline,
                "contextual-fill cancellation timed out"
            );
            match bridge.recv_timeout(Duration::from_millis(100)) {
                Ok(BridgeEvent::Progress { .. }) if !cancelled => {
                    bridge.cancel().expect("send contextual-fill cancellation");
                    cancelled = true;
                }
                Ok(BridgeEvent::Result { status, .. }) => {
                    assert!(cancelled, "fill completed before the test could cancel it");
                    assert_eq!(status, "cancelled");
                    break;
                }
                Ok(BridgeEvent::ProtocolError(error)) => panic!("worker protocol error: {error}"),
                Ok(BridgeEvent::Closed) => panic!("worker closed before cancellation result"),
                Ok(BridgeEvent::Progress { .. } | BridgeEvent::Ready | BridgeEvent::Stopped) => {}
                Err(RecvTimeoutError::Timeout) => {}
                Err(RecvTimeoutError::Disconnected) => panic!("worker event channel closed"),
            }
        }
        bridge.shutdown().expect("stop Python worker");
        assert!(
            !output_path.exists(),
            "cancelled fill must not write a result image"
        );
        std::fs::remove_dir_all(directory).expect("remove cancellation fixture folder");
    }

    #[test]
    #[ignore = "Richiede AUTOMAZIONEHC_PYTHON impostato all'interprete release locale"]
    fn python_worker_scans_folder_and_supplies_default_automation_settings() {
        let Some(python) = python_for_integration_test() else {
            panic!("Impostare AUTOMAZIONEHC_PYTHON per eseguire il test batch cartella");
        };
        env::set_var("AUTOMAZIONEHC_PYTHON", python);
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("system clock after Unix epoch")
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "aahc-rust-folder-batch-{}-{nonce}",
            std::process::id()
        ));
        let source_folder = root.join("source");
        std::fs::create_dir_all(&source_folder).expect("crea cartella sorgente vuota");
        let destination = root.join("destination");
        let mut bridge = PythonBridge::start().expect("worker batch cartella");
        bridge
            .run_image_batch(&serde_json::json!({
                "folder": source_folder,
                "recursive": true,
                "destination": destination,
                "control": true
            }))
            .expect("invia richiesta batch cartella");
        match await_result(&bridge) {
            BridgeEvent::Result { status, message } => {
                assert_eq!(status, "error", "batch: {message}");
                assert!(
                    message.contains("non contiene immagini"),
                    "batch: {message}"
                );
            }
            event => panic!("esito batch cartella inatteso: {event:?}"),
        }
        bridge.shutdown().expect("arresto worker batch cartella");
        std::fs::remove_dir_all(root).expect("rimuovi cartelle temporanee del test");
    }

    #[test]
    #[ignore = "Richiede AUTOMAZIONEHC_PYTHON e AUTOMAZIONEHC_TEST_VIDEO locali"]
    fn python_worker_decodes_video_fixture_over_bridge() {
        use std::{
            path::PathBuf,
            time::{SystemTime, UNIX_EPOCH},
        };

        let Some(python) = python_for_integration_test() else {
            panic!("Impostare AUTOMAZIONEHC_PYTHON al Python dell'ambiente locale");
        };
        let video = env::var_os("AUTOMAZIONEHC_TEST_VIDEO")
            .map(PathBuf::from)
            .expect("Impostare AUTOMAZIONEHC_TEST_VIDEO al file MP4 di prova");
        assert!(
            video.is_file(),
            "video fixture not found: {}",
            video.display()
        );
        env::set_var("AUTOMAZIONEHC_PYTHON", python);

        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_nanos();
        let cache_root = env::temp_dir().join(format!(
            "aahc-rust-video-bridge-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir_all(&cache_root).expect("create video cache");

        let mut bridge = PythonBridge::start_async().expect("spawn configured Python video worker");
        bridge
            .run_video(&video, &cache_root)
            .expect("send video to Python bridge");

        let deadline = Instant::now() + Duration::from_secs(30);
        let mut ready = false;
        let (status, message) = loop {
            assert!(Instant::now() < deadline, "video bridge timed out");
            match bridge.recv_timeout(Duration::from_millis(250)) {
                Ok(BridgeEvent::Progress { percent, label, .. }) => {
                    assert!(ready, "progress before READY");
                    println!("VIDEO_BRIDGE_PROGRESS={percent}% {label}");
                }
                Ok(BridgeEvent::Result { status, message }) => {
                    assert!(ready, "result before READY");
                    break (status, message)
                }
                Ok(BridgeEvent::ProtocolError(error)) => {
                    panic!("video bridge protocol error: {error}");
                }
                Ok(BridgeEvent::Closed) => {
                    panic!("video bridge closed before returning a result");
                }
                Ok(BridgeEvent::Ready) => ready = true,
                Ok(BridgeEvent::Stopped) | Err(RecvTimeoutError::Timeout) => {}
                Err(RecvTimeoutError::Disconnected) => {
                    panic!("video bridge event channel disconnected");
                }
            }
        };
        assert_eq!(status, "ok", "video worker failed: {message}");
        let result: serde_json::Value =
            serde_json::from_str(&message).expect("video worker JSON result");
        assert_eq!(result["count"].as_u64(), Some(10));
        assert_eq!(result["fps"].as_f64(), Some(5.0));
        assert_eq!(result["size"][0].as_u64(), Some(64));
        assert_eq!(result["size"][1].as_u64(), Some(48));
        println!("VIDEO_BRIDGE_RESULT={result}");
        bridge.shutdown().expect("stop configured Python worker");

        let extracted = PathBuf::from(
            result["folder"]
                .as_str()
                .expect("worker result folder path"),
        );
        let frame_count = std::fs::read_dir(extracted)
            .expect("read extracted frames")
            .filter_map(Result::ok)
            .filter(|entry| {
                entry.file_name().to_string_lossy().starts_with("frame_")
                    && entry.path().extension().is_some_and(|ext| ext == "png")
            })
            .count();
        assert_eq!(frame_count, 10);
        std::fs::remove_dir_all(cache_root).expect("remove extracted video test frames");
    }

    #[test]
    #[ignore = "Richiede il modello InSPyReNet locale e circa 1–2 minuti su CPU"]
    fn persistent_worker_runs_the_real_engine_with_cancel_and_reuse() {
        use image::{Rgba, RgbaImage};
        use std::{
            fs,
            path::Path,
            time::{SystemTime, UNIX_EPOCH},
        };

        let Some(python) = python_for_integration_test() else {
            panic!("Impostare AUTOMAZIONEHC_PYTHON per eseguire il test AI reale");
        };
        env::set_var("AUTOMAZIONEHC_PYTHON", python);
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_nanos();
        let temp = env::temp_dir();
        let input_path = temp.join(format!(
            "aahc-rust-ai-input-{}-{nonce}.png",
            std::process::id()
        ));
        let missing_path = temp.join(format!("aahc-rust-ai-missing-{nonce}.png"));
        let cancelled_output = temp.join(format!("aahc-rust-ai-cancel-{nonce}.png"));
        let first_output = temp.join(format!("aahc-rust-ai-first-{nonce}.png"));
        let second_output = temp.join(format!("aahc-rust-ai-second-{nonce}.png"));

        let fixture = RgbaImage::from_fn(320, 240, |x, y| {
            let head = (x as i32 - 160).pow(2) + (y as i32 - 55).pow(2) < 24_i32.pow(2);
            let body = (118..203).contains(&x) && (78..173).contains(&y);
            let left_leg = (125..158).contains(&x) && (165..225).contains(&y);
            let right_leg = (164..197).contains(&x) && (165..225).contains(&y);
            if head || body || left_leg || right_leg {
                Rgba([40, 45, 54, 255])
            } else {
                Rgba([245, 245, 245, 255])
            }
        });
        fixture.save(&input_path).expect("write AI fixture");

        let mut bridge = PythonBridge::start().expect("persistent Python worker");

        // A request-level file error must be reported without killing the
        // worker or leaving it unable to accept the next request.
        bridge
            .run_image("inspyrenet-onnx", &missing_path, &cancelled_output)
            .expect("send missing-image request");
        assert!(matches!(
            await_result(&bridge),
            BridgeEvent::Result { status, .. } if status == "error"
        ));

        bridge
            .run_image("inspyrenet-onnx", &input_path, &cancelled_output)
            .expect("send cancellable real inference");
        let deadline = Instant::now() + Duration::from_secs(90);
        let mut cancelled_at_inference = false;
        let mut got_cancel_result = false;
        while Instant::now() < deadline {
            let event = match bridge.recv_timeout(Duration::from_millis(250)) {
                Ok(event) => event,
                Err(RecvTimeoutError::Timeout) => continue,
                Err(RecvTimeoutError::Disconnected) => panic!("worker closed before cancel result"),
            };
            match event {
                BridgeEvent::Progress { percent: 40, .. } if !cancelled_at_inference => {
                    bridge.cancel().expect("send real inference cancellation");
                    cancelled_at_inference = true;
                }
                BridgeEvent::Result { status, message } => {
                    assert!(
                        cancelled_at_inference,
                        "worker returned {status} before cancellation: {message}"
                    );
                    assert_eq!(status, "cancelled");
                    got_cancel_result = true;
                    break;
                }
                BridgeEvent::ProtocolError(error) => panic!("worker protocol: {error}"),
                BridgeEvent::Closed => panic!("worker closed before inference cancellation"),
                _ => {}
            }
        }
        assert!(
            cancelled_at_inference,
            "real model never reported inference progress"
        );
        assert!(got_cancel_result, "real model cancellation timed out");

        let mut outputs = Vec::new();
        for output_path in [&first_output, &second_output] {
            bridge
                .run_image("inspyrenet-onnx", &input_path, output_path)
                .expect("send real Engine.predict request");
            let mut saw_completion = false;
            let mut got_result = false;
            let deadline = Instant::now() + Duration::from_secs(180);
            while Instant::now() < deadline {
                let event = match bridge.recv_timeout(Duration::from_secs(1)) {
                    Ok(event) => event,
                    Err(RecvTimeoutError::Timeout) => continue,
                    Err(RecvTimeoutError::Disconnected) => {
                        panic!("worker closed before real inference result")
                    }
                };
                match event {
                    BridgeEvent::Progress { percent: 100, .. } => saw_completion = true,
                    BridgeEvent::Result { status, .. } => {
                        assert_eq!(status, "ok");
                        got_result = true;
                        break;
                    }
                    BridgeEvent::ProtocolError(error) => panic!("worker protocol: {error}"),
                    BridgeEvent::Closed => panic!("worker closed before inference result"),
                    _ => {}
                }
            }
            assert!(saw_completion, "Engine.predict must report completion");
            assert!(got_result, "Engine.predict result timed out");
            let mask = image::open(output_path)
                .expect("worker mask output")
                .to_luma8();
            assert_eq!(mask.dimensions(), (320, 240));
            let min = mask.as_raw().iter().min().copied().unwrap_or_default();
            let max = mask.as_raw().iter().max().copied().unwrap_or_default();
            assert!(max > min, "mask should contain more than one alpha value");
            outputs.push(mask.into_raw());
        }
        assert_eq!(
            outputs[0], outputs[1],
            "warm worker should return identical masks"
        );
        assert!(
            !cancelled_output.exists(),
            "cancelled inference must not leave a partial mask"
        );
        bridge.shutdown().expect("graceful worker shutdown");

        for path in [
            input_path,
            missing_path,
            cancelled_output,
            first_output,
            second_output,
        ] {
            if Path::new(&path).exists() {
                fs::remove_file(path).expect("remove AI test fixture");
            }
        }
    }
}
