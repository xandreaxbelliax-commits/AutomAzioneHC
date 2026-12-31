use eframe::egui;

pub fn open(ctx: &egui::Context, url: &str) -> Result<(), String> {
    if !url.starts_with("https://") || url.chars().any(char::is_control) {
        return Err(crate::localization::translate("Indirizzo HTTPS non valido."));
    }
    open_platform(ctx, url)
}

#[cfg(windows)]
fn open_platform(_: &egui::Context, url: &str) -> Result<(), String> {
    use std::{ffi::OsStr, os::windows::ffi::OsStrExt, ptr};
    use windows_sys::Win32::UI::Shell::ShellExecuteW;
    let wide = |s: &str| OsStr::new(s).encode_wide().chain(Some(0)).collect::<Vec<_>>();
    let verb = wide("open");
    let url = wide(url);
    let result = unsafe {
        ShellExecuteW(ptr::null_mut(), verb.as_ptr(), url.as_ptr(), ptr::null(), ptr::null(), 1)
    };
    if result as isize <= 32 {
        Err(crate::localization::translate("Impossibile aprire il browser."))
    } else {
        Ok(())
    }
}

#[cfg(not(windows))]
fn open_platform(ctx: &egui::Context, url: &str) -> Result<(), String> {
    ctx.open_url(egui::OpenUrl::new_tab(url));
    Ok(())
}
