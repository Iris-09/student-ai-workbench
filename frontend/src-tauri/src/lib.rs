use std::sync::Mutex;
use tauri::Manager;
use tauri_plugin_shell::ShellExt;
use tauri_plugin_shell::process::{CommandChild, CommandEvent};

struct BackendState(Mutex<Option<CommandChild>>);

fn kill_backend(state: &BackendState) {
    if let Ok(mut guard) = state.0.lock() {
        if let Some(child) = guard.take() {
            let pid = child.pid();
            #[cfg(target_os = "windows")]
            {
                use std::os::windows::process::CommandExt;
                const CREATE_NO_WINDOW: u32 = 0x08000000;
                let _ = std::process::Command::new("taskkill")
                    .args(["/F", "/T", "/PID", &pid.to_string()])
                    .creation_flags(CREATE_NO_WINDOW)
                    .status();
            }
            let _ = child.kill();
        }
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_process::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        .manage(BackendState(Mutex::new(None)))
        .setup(|app| {
            let work_dir = if cfg!(debug_assertions) {
                let repo_root = std::env::current_dir()
                    .ok()
                    .and_then(|p| p.parent().and_then(|p| p.parent()).map(|p| p.to_path_buf()));
                match repo_root {
                    Some(root) if root.join("data").exists() => root,
                    _ => app
                        .path()
                        .app_local_data_dir()
                        .unwrap_or_else(|_| std::env::temp_dir()),
                }
            } else {
                let dir = app
                    .path()
                    .app_local_data_dir()
                    .unwrap_or_else(|_| std::env::temp_dir());
                let _ = std::fs::create_dir_all(&dir);
                dir
            };

            println!("[tauri] Backend working directory: {}", work_dir.display());

            match app.shell().sidecar("workbench-backend") {
                Ok(sidecar) => match sidecar.current_dir(work_dir).spawn() {
                    Ok((mut rx, child)) => {
                        if let Ok(mut guard) = app.state::<BackendState>().0.lock() {
                            *guard = Some(child);
                        }
                        tauri::async_runtime::spawn(async move {
                            while let Some(event) = rx.recv().await {
                                match event {
                                    CommandEvent::Stdout(line) => {
                                        println!("[backend] {}", String::from_utf8_lossy(&line));
                                    }
                                    CommandEvent::Stderr(line) => {
                                        eprintln!("[backend] {}", String::from_utf8_lossy(&line));
                                    }
                                    CommandEvent::Error(err) => {
                                        eprintln!("[backend error] {err}");
                                    }
                                    CommandEvent::Terminated(payload) => {
                                        eprintln!("[backend terminated] code={:?}", payload.code);
                                    }
                                    _ => {}
                                }
                            }
                        });
                    }
                    Err(err) => eprintln!("[tauri] Failed to spawn backend sidecar: {err}"),
                },
                Err(err) => eprintln!("[tauri] Failed to resolve backend sidecar: {err}"),
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building tauri application")
        .run(|app_handle, event| {
            if let tauri::RunEvent::Exit = event {
                let state = app_handle.state::<BackendState>();
                kill_backend(&state);
            }
        });
}
