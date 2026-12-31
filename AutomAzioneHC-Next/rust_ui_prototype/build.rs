use std::{env, fs, path::{Path, PathBuf}, process::Command};

fn resource_compiler() -> PathBuf {
    if let Some(rc) = env::var_os("RC") {
        return rc.into();
    }
    if Command::new("rc.exe").arg("/?").output().is_ok() {
        return "rc.exe".into();
    }
    let kits = Path::new(r"C:\Program Files (x86)\Windows Kits\10\bin");
    let mut candidates: Vec<_> = fs::read_dir(kits).into_iter().flatten().flatten()
        .map(|entry| entry.path().join("x64").join("rc.exe"))
        .filter(|path| path.is_file()).collect();
    candidates.sort();
    candidates.pop().expect("Windows SDK resource compiler rc.exe is required")
}

fn main() {
    let icon = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap())
        .join("..").join("packaging").join("automazionehc.ico");
    println!("cargo:rerun-if-changed={}", icon.display());
    if env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows") {
        return;
    }
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let script = out.join("brand.rc");
    let resource = out.join("brand.res");
    let icon_path = icon.to_string_lossy().replace('\\', "\\\\").replace('"', "\\\"");
    fs::write(&script, format!("1 ICON \"{icon_path}\"\n")).unwrap();
    let status = Command::new(resource_compiler()).arg("/nologo")
        .arg(format!("/fo{}", resource.display())).arg(&script).status()
        .expect("Unable to run Windows resource compiler");
    assert!(status.success(), "Windows icon resource compilation failed");
    println!("cargo:rustc-link-arg-bins={}", resource.display());
}
