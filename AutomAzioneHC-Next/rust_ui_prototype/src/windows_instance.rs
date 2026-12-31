use std::{ffi::OsString, path::PathBuf};

pub fn file_arguments(args: &[OsString]) -> Vec<PathBuf> {
    args.iter()
        .filter(|arg| {
            !matches!(
                arg.to_string_lossy().as_ref(),
                "--ui-vulkan" | "--smoke-test"
            )
        })
        .map(PathBuf::from)
        .collect()
}

#[cfg(test)]
mod argument_tests {
    use super::file_arguments;
    use std::{ffi::OsString, path::PathBuf};

    #[test]
    fn launching_without_file_arguments_keeps_the_new_instance_independent() {
        assert!(file_arguments(&[]).is_empty());
    }

    #[test]
    fn launcher_preserves_multiple_unicode_paths_and_filters_only_known_switches() {
        let args = vec![
            OsString::from("--ui-vulkan"),
            OsString::from(r"C:\Users\test user\first image.png"),
            OsString::from("--smoke-test"),
            OsString::from(r"C:\Users\test\猫\second project.aahc"),
            OsString::from("--aahc-missing-file.png"),
        ];

        assert_eq!(
            file_arguments(&args),
            vec![
                PathBuf::from(r"C:\Users\test user\first image.png"),
                PathBuf::from(r"C:\Users\test\猫\second project.aahc"),
                PathBuf::from("--aahc-missing-file.png"),
            ]
        );
    }
}

#[cfg(windows)]
mod platform {
    use std::{
        env,
        ffi::{OsStr, OsString},
        io,
        os::windows::ffi::{OsStrExt, OsStringExt},
        path::PathBuf,
        ptr,
        sync::mpsc::{self, Receiver},
        thread,
        time::Duration,
    };

    use windows_sys::Win32::{
        Foundation::{
            CloseHandle, ERROR_ACCESS_DENIED, ERROR_FILE_NOT_FOUND, ERROR_PIPE_BUSY,
            ERROR_PIPE_CONNECTED, ERROR_SEM_TIMEOUT, GetLastError, HANDLE, INVALID_HANDLE_VALUE,
        },
        Storage::FileSystem::{FlushFileBuffers, PIPE_ACCESS_DUPLEX, ReadFile, WriteFile},
        System::Pipes::{
            CallNamedPipeW, ConnectNamedPipe, CreateNamedPipeW, DisconnectNamedPipe,
            PIPE_READMODE_MESSAGE, PIPE_REJECT_REMOTE_CLIENTS, PIPE_TYPE_MESSAGE,
            PIPE_UNLIMITED_INSTANCES, PIPE_WAIT, WaitNamedPipeW,
        },
    };

    const MAX_OPEN_PATHS: usize = 64;
    const MAX_PATH_UNITS: usize = 32_767;
    const MAX_REQUEST_BYTES: usize = 60 * 1024;

    fn terminated_wide(value: &OsStr) -> Vec<u16> {
        value.encode_wide().chain(Some(0)).collect()
    }

    fn default_pipe_name() -> Vec<u16> {
        let profile = env::var_os("LOCALAPPDATA").unwrap_or_else(|| OsString::from("default"));
        let hash = profile
            .encode_wide()
            .fold(0xcbf29ce484222325_u64, |hash, unit| {
                (hash ^ u64::from(unit)).wrapping_mul(0x100000001b3)
            });
        let name = terminated_wide(OsStr::new(&format!(
            "\\\\.\\pipe\\AutomAzioneHCNext-{hash:016x}"
        )));
        name
    }

    fn encode_paths(paths: &[PathBuf]) -> Result<Vec<u8>, String> {
        if paths.is_empty() || paths.len() > MAX_OPEN_PATHS {
            return Err(format!("Numero di file non valido: {}", paths.len()));
        }
        let mut bytes = Vec::new();
        bytes.extend_from_slice(&(paths.len() as u32).to_le_bytes());
        for path in paths {
            let wide: Vec<u16> = path.as_os_str().encode_wide().collect();
            if wide.is_empty() || wide.len() > MAX_PATH_UNITS {
                return Err(format!("Percorso non valido: {}", path.display()));
            }
            bytes.extend_from_slice(&(wide.len() as u32).to_le_bytes());
            for unit in wide {
                bytes.extend_from_slice(&unit.to_le_bytes());
            }
            if bytes.len() > MAX_REQUEST_BYTES {
                return Err("Richiesta di apertura troppo grande.".to_owned());
            }
        }
        Ok(bytes)
    }

    fn decode_paths(bytes: &[u8]) -> Result<Vec<PathBuf>, String> {
        let mut cursor = 0;
        let count = read_u32(bytes, &mut cursor)? as usize;
        if count == 0 || count > MAX_OPEN_PATHS {
            return Err(format!("Numero di file non valido: {count}"));
        }
        let mut paths = Vec::with_capacity(count);
        for _ in 0..count {
            let units = read_u32(bytes, &mut cursor)? as usize;
            if units == 0 || units > MAX_PATH_UNITS {
                return Err(format!("Lunghezza percorso non valida: {units}"));
            }
            let byte_len = units
                .checked_mul(2)
                .ok_or_else(|| "Lunghezza richiesta non valida.".to_owned())?;
            let end = cursor
                .checked_add(byte_len)
                .filter(|end| *end <= bytes.len())
                .ok_or_else(|| "Richiesta di apertura incompleta.".to_owned())?;
            let wide = bytes[cursor..end]
                .chunks_exact(2)
                .map(|pair| u16::from_le_bytes([pair[0], pair[1]]))
                .collect::<Vec<_>>();
            paths.push(PathBuf::from(OsString::from_wide(&wide)));
            cursor = end;
        }
        if cursor != bytes.len() {
            return Err("La richiesta di apertura contiene dati finali inattesi.".to_owned());
        }
        Ok(paths)
    }

    fn read_u32(bytes: &[u8], cursor: &mut usize) -> Result<u32, String> {
        let end = cursor
            .checked_add(4)
            .filter(|end| *end <= bytes.len())
            .ok_or_else(|| "Richiesta di apertura incompleta.".to_owned())?;
        let value = u32::from_le_bytes(bytes[*cursor..end].try_into().unwrap());
        *cursor = end;
        Ok(value)
    }

    fn write_pipe_exact(pipe: HANDLE, mut source: &[u8]) -> io::Result<()> {
        while !source.is_empty() {
            let mut written = 0;
            let ok = unsafe {
                WriteFile(
                    pipe,
                    source.as_ptr(),
                    source.len().min(u32::MAX as usize) as u32,
                    &mut written,
                    ptr::null_mut(),
                )
            };
            if ok == 0 || written == 0 {
                return Err(io::Error::last_os_error());
            }
            source = &source[written as usize..];
        }
        Ok(())
    }

    fn read_request(pipe: HANDLE) -> Result<Vec<PathBuf>, String> {
        let mut bytes = vec![0; MAX_REQUEST_BYTES];
        let mut read = 0;
        let ok = unsafe {
            ReadFile(
                pipe,
                bytes.as_mut_ptr(),
                bytes.len() as u32,
                &mut read,
                ptr::null_mut(),
            )
        };
        if ok == 0 {
            return Err(io::Error::last_os_error().to_string());
        }
        decode_paths(&bytes[..read as usize])
    }

    fn start_server_with_name(
        name: Vec<u16>,
        wake: impl Fn() + Send + 'static,
    ) -> Option<Receiver<Vec<PathBuf>>> {
        let (sender, receiver) = mpsc::channel();
        let server = thread::Builder::new()
            .name("aahc-open-request-pipe".to_owned())
            .spawn(move || {
                loop {
                    let pipe = unsafe {
                        CreateNamedPipeW(
                            name.as_ptr(),
                            PIPE_ACCESS_DUPLEX,
                            PIPE_TYPE_MESSAGE
                                | PIPE_READMODE_MESSAGE
                                | PIPE_WAIT
                                | PIPE_REJECT_REMOTE_CLIENTS,
                            PIPE_UNLIMITED_INSTANCES,
                            MAX_REQUEST_BYTES as u32,
                            MAX_REQUEST_BYTES as u32,
                            0,
                            ptr::null(),
                        )
                    };
                    if pipe == INVALID_HANDLE_VALUE {
                        let error = unsafe { GetLastError() };
                        if error == ERROR_ACCESS_DENIED {
                            break;
                        }
                        thread::sleep(Duration::from_millis(100));
                        continue;
                    }
                    let connected = unsafe { ConnectNamedPipe(pipe, ptr::null_mut()) } != 0
                        || unsafe { GetLastError() } == ERROR_PIPE_CONNECTED;
                    if connected {
                        let request = read_request(pipe);
                        let accepted = match request {
                            Ok(paths) => {
                                let accepted = sender.send(paths).is_ok();
                                if accepted {
                                    wake();
                                }
                                accepted
                            },
                            Err(_) => false,
                        };
                        let response = [u8::from(accepted)];
                        let _ = write_pipe_exact(pipe, &response);
                        unsafe {
                            FlushFileBuffers(pipe);
                            DisconnectNamedPipe(pipe);
                            CloseHandle(pipe);
                        }
                        if !accepted {
                            break;
                        }
                    } else {
                        unsafe {
                            DisconnectNamedPipe(pipe);
                            CloseHandle(pipe);
                        }
                    }
                }
            });
        if server.is_err() {
            return None;
        }
        Some(receiver)
    }

    pub fn start_open_request_server(wake: impl Fn() + Send + 'static) -> Option<Receiver<Vec<PathBuf>>> {
        start_server_with_name(default_pipe_name(), wake)
    }

    fn send_to_named_pipe(name: &[u16], paths: &[PathBuf]) -> Result<bool, String> {
        let payload = encode_paths(paths)?;
        let mut response = [0_u8; 1];
        let mut received = 0;
        for attempt in 0..8 {
            let ok = unsafe {
                CallNamedPipeW(
                    name.as_ptr(),
                    payload.as_ptr().cast(),
                    payload.len() as u32,
                    response.as_mut_ptr().cast(),
                    response.len() as u32,
                    &mut received,
                    300,
                )
            };
            if ok != 0 {
                return Ok(received == 1 && response[0] == 1);
            }
            let error = unsafe { GetLastError() };
            if error == ERROR_PIPE_BUSY {
                unsafe { WaitNamedPipeW(name.as_ptr(), 300) };
            } else if error == ERROR_FILE_NOT_FOUND || error == ERROR_SEM_TIMEOUT {
                thread::sleep(Duration::from_millis(40));
            } else {
                return Err(format!(
                    "Non riesco a inoltrare i file all’istanza aperta: errore Windows {error}."
                ));
            }
            if attempt == 7 {
                return Ok(false);
            }
        }
        Ok(false)
    }

    pub fn forward_open_request(paths: &[PathBuf]) -> Result<bool, String> {
        send_to_named_pipe(&default_pipe_name(), paths)
    }

    #[cfg(test)]
    mod tests {
        use super::*;
        use std::sync::atomic::{AtomicU64, Ordering};

        static NEXT_PIPE: AtomicU64 = AtomicU64::new(1);

        fn test_pipe_name() -> Vec<u16> {
            let id = NEXT_PIPE.fetch_add(1, Ordering::Relaxed);
            terminated_wide(OsStr::new(&format!(
                "\\\\.\\pipe\\AutomAzioneHCNext-test-{}-{id}",
                std::process::id()
            )))
        }

        #[test]
        fn named_pipe_routes_unicode_paths_to_the_existing_instance() {
            let name = test_pipe_name();
            let (wake_tx, wake_rx) = mpsc::channel();
            let receiver = start_server_with_name(name.clone(), move || {
                let _ = wake_tx.send(());
            }).expect("start test pipe");
            let paths = vec![
                PathBuf::from(r"C:\Users\test\Immagine punk.png"),
                PathBuf::from(r"C:\Users\test\猫\secondo.aahc"),
            ];
            assert!(send_to_named_pipe(&name, &paths).unwrap());
            wake_rx.recv_timeout(Duration::from_secs(2)).expect("UI wake");
            assert_eq!(
                receiver.recv_timeout(Duration::from_secs(2)).unwrap(),
                paths
            );
        }

        #[test]
        fn named_pipe_rejects_truncated_or_oversized_path_data() {
            assert!(decode_paths(&[1, 0, 0, 0, 2, 0, 0, 0, 0x41]).is_err());
            let mut invalid_count = Vec::new();
            invalid_count.extend_from_slice(&((MAX_OPEN_PATHS as u32) + 1).to_le_bytes());
            assert!(decode_paths(&invalid_count).is_err());
        }
    }
}

#[cfg(windows)]
#[allow(dead_code)]
pub fn forward_open_request(paths: &[PathBuf]) -> Result<bool, String> {
    platform::forward_open_request(paths)
}

#[cfg(windows)]
#[allow(dead_code)]
pub fn start_open_request_server(wake: impl Fn() + Send + 'static) -> Option<std::sync::mpsc::Receiver<Vec<PathBuf>>> {
    platform::start_open_request_server(wake)
}

#[cfg(not(windows))]
pub fn forward_open_request(_paths: &[PathBuf]) -> Result<bool, String> {
    Ok(false)
}

#[cfg(not(windows))]
pub fn start_open_request_server(_wake: impl Fn() + Send + 'static) -> Option<std::sync::mpsc::Receiver<Vec<PathBuf>>> {
    None
}
