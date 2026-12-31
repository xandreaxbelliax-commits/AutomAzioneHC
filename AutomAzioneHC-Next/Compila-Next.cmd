@echo off
setlocal
cd /d "%~dp0"
where cargo >nul 2>nul
if errorlevel 1 (
    echo Rust e Cargo non trovati. Installa Rust con il toolchain MSVC.
    pause
    exit /b 1
)
where link >nul 2>nul
if errorlevel 1 (
    set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
    if not exist "%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" goto no_vs
    for /f "usebackq tokens=*" %%I in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do call "%%I\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64
)
set "CARGO_TARGET_DIR=%~dp0target"
cargo build --release --locked --manifest-path "%~dp0rust_ui_prototype\Cargo.toml"
if errorlevel 1 (
    echo Compilazione non riuscita.
    pause
    exit /b 1
)
echo Compilazione completata. Avvia con Avvia-Next.cmd.
pause
exit /b 0
:no_vs
echo Installa Visual Studio Build Tools con gli strumenti C++ per desktop.
pause
exit /b 1
