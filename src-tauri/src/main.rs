#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::sync::Mutex;
use tauri::{AppHandle, Emitter, Manager, RunEvent, WebviewUrl, WebviewWindowBuilder};
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};
use tauri_plugin_shell::{
    process::{CommandChild, CommandEvent},
    ShellExt,
};

struct ArcanaServiceChild(Mutex<Option<CommandChild>>);

#[tauri::command]
fn open_companion_window(app: AppHandle) -> Result<(), String> {
    if let Some(window) = app.get_webview_window("companion") {
        let _ = window.show();
        let _ = window.set_focus();
        return Ok(());
    }

    WebviewWindowBuilder::new(
        &app,
        "companion",
        WebviewUrl::App("index.html?companion=1".into()),
    )
    .title("Arcana Companion")
    .inner_size(390.0, 540.0)
    .min_inner_size(280.0, 360.0)
    .decorations(false)
    .transparent(true)
    .always_on_top(true)
    .resizable(true)
    .shadow(true)
    .build()
    .map(|_| ())
    .map_err(|error| format!("Could not open the companion window: {error}"))
}

#[tauri::command]
fn close_companion_window(app: AppHandle) -> Result<(), String> {
    if let Some(window) = app.get_webview_window("companion") {
        window.close().map_err(|error| format!("Could not close the companion window: {error}"))?;
    }
    Ok(())
}

#[tauri::command]
fn open_lastfm_auth(url: String) -> Result<(), String> {
    if !url.starts_with("https://www.last.fm/api/auth/?api_key=") {
        return Err("Only Last.fm's official authorisation URL can be opened.".into());
    }
    std::process::Command::new("rundll32")
        .args(["url.dll,FileProtocolHandler", url.as_str()])
        .spawn()
        .map(|_| ())
        .map_err(|error| format!("Could not open the system browser: {error}"))
}

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_handler(|app, shortcut, event| {
                    // Ctrl+Shift+Space brings Arcana to the front from anywhere, and tells the UI to focus the composer.
                    if shortcut.matches(Modifiers::CONTROL | Modifiers::SHIFT, Code::Space)
                        && event.state() == ShortcutState::Pressed
                    {
                        if let Some(window) = app.get_webview_window("main") {
                            let _ = window.unminimize();
                            let _ = window.show();
                            let _ = window.set_focus();
                        }
                        let _ = app.emit("arcana://summon", ());
                    }
                })
                .build(),
        )
        .setup(|app| {
            app.global_shortcut()
                .register(Shortcut::new(Some(Modifiers::CONTROL | Modifiers::SHIFT), Code::Space))?;

            let data_dir = app.path().app_data_dir()?;
            std::fs::create_dir_all(&data_dir)?;
            let data_dir = data_dir.to_string_lossy().into_owned();

            let (mut events, child) = app
                .shell()
                .sidecar("arcana-service")?
                .args(["--host", "127.0.0.1", "--port", "8765"])
                .set_process_group(true)
                .kill_on_drop(true)
                .env("ARCANA_DATA_DIR", data_dir)
                .spawn()?;

            app.manage(ArcanaServiceChild(Mutex::new(Some(child))));

            tauri::async_runtime::spawn(async move {
                while let Some(event) = events.recv().await {
                    match event {
                        CommandEvent::Stderr(line) => {
                            eprintln!("Arcana service: {}", String::from_utf8_lossy(&line));
                        }
                        CommandEvent::Terminated(payload) => {
                            eprintln!("Arcana service terminated: {payload:?}");
                        }
                        _ => {}
                    }
                }
            });

            Ok(())
        })
        .invoke_handler(tauri::generate_handler![open_lastfm_auth, open_companion_window, close_companion_window])
        .build(tauri::generate_context!())
        .expect("error while building Arcana");

    app.run(|handle, event| {
        if matches!(event, RunEvent::Exit) {
            if let Some(state) = handle.try_state::<ArcanaServiceChild>() {
                if let Ok(mut guard) = state.0.lock() {
                    if let Some(child) = guard.take() {
                        let _ = child.kill();
                    }
                }
            }
        }
    });
}
