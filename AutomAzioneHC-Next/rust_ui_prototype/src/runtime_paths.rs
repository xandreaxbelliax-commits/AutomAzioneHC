use std::path::PathBuf;

/// Find the source/runtime directory beside a relocated build or its target folder.
pub fn project_root() -> Option<PathBuf> {
    let is_root = |path: &std::path::Path| {
        path.join("runtime").join("python_ui_bridge_worker.py").is_file()
    };
    if let Ok(exe) = std::env::current_exe() {
        if let Some(root) = exe.ancestors().skip(1).take(6).find(|path| is_root(path)) {
            return Some(root.to_path_buf());
        }
    }
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    manifest.parent().filter(|path| is_root(path)).map(|path| path.to_path_buf())
}
