//! Opt-in CPU-side UI timing. No files are opened during normal use.
use std::io::{BufWriter, Write};
use std::sync::{Mutex, OnceLock};
use std::time::Duration;

static TRACE: OnceLock<Option<Mutex<BufWriter<std::fs::File>>>> = OnceLock::new();

pub fn enabled() -> bool {
    TRACE.get_or_init(|| {
        let path = std::env::var_os("AAHC_SELECTION_UI_TRACE")?;
        let file = std::fs::File::create(path).ok()?;
        let mut writer = BufWriter::new(file);
        writeln!(writer, "tool,ui_cpu_ms,dispatch_to_ui_ms").ok()?;
        writer.flush().ok()?;
        Some(Mutex::new(writer))
    }).is_some()
}

pub fn record(tool: &str, elapsed: Duration, dispatch: Duration) {
    if let Some(Some(writer)) = TRACE.get() {
        if let Ok(mut writer) = writer.lock() {
            let _ = writeln!(writer, "{tool},{:.4},{:.4}", elapsed.as_secs_f64() * 1000.0, dispatch.as_secs_f64() * 1000.0);
        }
    }
}

pub fn flush() {
    if let Some(Some(writer)) = TRACE.get() {
        if let Ok(mut writer) = writer.lock() {
            let _ = writer.flush();
        }
    }
}
