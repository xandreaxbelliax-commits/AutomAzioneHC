#![cfg_attr(windows, windows_subsystem = "windows")]

#[path = "runtime_paths.rs"]
mod runtime_paths;

#[path = "windows_instance.rs"]
mod windows_instance;

#[cfg(windows)]
fn main() {
    if let Err(message) = launch() {
        show_error(&message);
    }
}

#[cfg(windows)]
fn launch() -> Result<(), String> {
    use std::{env, process::Command};

    let args: Vec<_> = env::args_os().skip(1).collect();
    let paths = windows_instance::file_arguments(&args);
    if !paths.is_empty() && windows_instance::forward_open_request(&paths)? {
        return Ok(());
    }

    let launcher = env::current_exe().map_err(|error| error.to_string())?;
    let app = launcher
        .parent()
        .ok_or_else(|| "Cartella del launcher non disponibile.".to_owned())?
        .join("automazionehc-ui-prototype.exe");
    if !app.is_file() {
        return Err(format!(
            "Non trovo {}. Compila prima la versione sperimentale con Compila-Next.cmd.",
            app.display()
        ));
    }

    let project_root = runtime_paths::project_root()
        .ok_or_else(|| "Cartella runtime di AutomAzioneHC Next non trovata.".to_owned())?;
    let mut command = Command::new(app);
    command.args(args).current_dir(project_root);
    command
        .spawn()
        .map_err(|error| format!("Non riesco ad avviare AutomAzioneHC: {error}"))?;
    Ok(())
}

#[cfg(windows)]
fn show_error(message: &str) {
    use std::ffi::OsStr;
    use std::os::windows::ffi::OsStrExt;
    use windows_sys::Win32::UI::WindowsAndMessaging::{MessageBoxW, MB_ICONERROR, MB_OK};

    let message: Vec<u16> = OsStr::new(message).encode_wide().chain(Some(0)).collect();
    let title: Vec<u16> = OsStr::new("AutomAzioneHC Next")
        .encode_wide()
        .chain(Some(0))
        .collect();
    unsafe {
        MessageBoxW(
            std::ptr::null_mut(),
            message.as_ptr(),
            title.as_ptr(),
            MB_OK | MB_ICONERROR,
        );
    }
}

#[cfg(not(windows))]
fn main() {
    eprintln!("Avvia-Next is currently a Windows-only launcher.");
}
