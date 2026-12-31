//! Opt-in CPU-side timing for live brush and lasso gestures.
use std::io::{BufWriter, Write};
use std::sync::{Mutex, OnceLock};
use std::time::Duration;

struct Trace {
    output: BufWriter<std::fs::File>,
    last: Option<(&'static str, u32, u32)>,
}
static TRACE: OnceLock<Option<Mutex<Trace>>> = OnceLock::new();

pub fn enabled() -> bool {
    TRACE.get_or_init(|| {
        let path = std::env::var_os("AAHC_TOOL_UI_TRACE")?;
        let mut output = BufWriter::new(std::fs::File::create(path).ok()?);
        writeln!(output, "tool,ui_cpu_ms").ok()?;
        output.flush().ok()?;
        Some(Mutex::new(Trace { output, last: None }))
    }).is_some()
}

pub fn record(kind: &'static str, x: f32, y: f32, elapsed: Duration) {
    if let Some(Some(trace)) = TRACE.get() {
        if let Ok(mut trace) = trace.lock() {
            let key = (kind, x.to_bits(), y.to_bits());
            if trace.last != Some(key) {
                let _ = writeln!(trace.output, "{kind},{:.4}", elapsed.as_secs_f64() * 1000.0);
                let _ = trace.output.flush();
                trace.last = Some(key);
            }
        }
    }
}

pub fn end_gesture() {
    if let Some(Some(trace)) = TRACE.get() {
        if let Ok(mut trace) = trace.lock() { trace.last = None; }
    }
}

// Optional phase timings for the start of a brush stroke.
pub struct BrushBeginTrace(Option<std::time::Instant>);
static BRUSH_PHASES: OnceLock<Option<Mutex<BufWriter<std::fs::File>>>> = OnceLock::new();
impl BrushBeginTrace {
    pub fn new() -> Self {
        let enabled = BRUSH_PHASES.get_or_init(|| {
            let path = std::env::var_os("AAHC_BRUSH_PHASE_TRACE")?;
            let mut file = BufWriter::new(std::fs::File::create(path).ok()?);
            writeln!(file, "phase,ms").ok()?;
            Some(Mutex::new(file))
        }).is_some();
        Self(enabled.then(std::time::Instant::now))
    }
    pub fn mark(&mut self, phase: &str) {
        if let Some(started) = self.0 {
            let elapsed = started.elapsed().as_secs_f64() * 1000.0;
            if let Some(Some(file)) = BRUSH_PHASES.get() {
                if let Ok(mut file) = file.lock() {
                    let _ = writeln!(file, "{phase},{elapsed:.4}");
                    let _ = file.flush();
                }
            }
            self.0 = Some(std::time::Instant::now());
        }
    }
}
