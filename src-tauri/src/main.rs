#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::sync::Mutex;
use tauri::{AppHandle, Emitter, LogicalPosition, LogicalSize, Manager, RunEvent, WebviewUrl, WebviewWindowBuilder};
use tauri::webview::WebviewBuilder;
use tauri::window::WindowBuilder;
use url::Url;
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};
use tauri_plugin_shell::{
    process::{CommandChild, CommandEvent},
    ShellExt,
};

struct ArcanaServiceChild(Mutex<Option<CommandChild>>);

#[tauri::command]
async fn open_companion_window(app: AppHandle) -> Result<(), String> {
    if let Some(window) = app.get_webview_window("companion") {
        let _ = window.show();
        let _ = window.set_focus();
        return Ok(());
    }

    WebviewWindowBuilder::new(
        &app,
        "companion",
        WebviewUrl::App("index.html".into()),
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


fn validate_browser_url(raw: &str) -> Result<Url, String> {
    let parsed = Url::parse(raw).map_err(|_| "Enter a valid web address or search query.".to_string())?;
    if !matches!(parsed.scheme(), "http" | "https") {
        return Err("Arcana Browser only opens HTTP and HTTPS websites.".into());
    }
    if parsed.host_str().is_none() || !parsed.username().is_empty() || parsed.password().is_some() {
        return Err("That web address is not supported.".into());
    }
    Ok(parsed)
}
#[tauri::command]
async fn open_browser_window(app: AppHandle, url: String) -> Result<(), String> {
    let target = validate_browser_url(&url)?;
    if let Some(window) = app.get_window("browser") {
        let _ = window.show(); let _ = window.set_focus();
        if let Some(webview) = app.get_webview("browser-content") {
            webview.navigate(target).map_err(|error| format!("Could not navigate: {error}"))?;
        }
        return Ok(());
    }
    let window = WindowBuilder::new(&app, "browser").title("Arcana Browser")
        .inner_size(1280.0, 900.0).min_inner_size(820.0, 620.0).resizable(true)
        .build().map_err(|error| format!("Could not create Arcana Browser: {error}"))?;
    let shell = WebviewBuilder::new("browser-shell", WebviewUrl::App("browser.html".into())).auto_resize();
    window.add_child(shell, LogicalPosition::new(0.0, 0.0), LogicalSize::new(1280.0, 900.0))
        .map_err(|error| format!("Could not create browser interface: {error}"))?;
    let navigation_app = app.clone();
    let page = WebviewBuilder::new("browser-content", WebviewUrl::External(target)).auto_resize()
        .on_navigation(move |next_url| {
            let allowed = matches!(next_url.scheme(), "http" | "https");
            if allowed { let _ = navigation_app.emit_to("browser-shell", "arcana://browser-url", next_url.as_str().to_string()); }
            allowed
        });
    window.add_child(page, LogicalPosition::new(0.0, 132.0), LogicalSize::new(1280.0, 768.0))
        .map_err(|error| format!("Could not create webpage view: {error}"))?;
    Ok(())
}
#[tauri::command]
fn navigate_browser(app: AppHandle, url: String) -> Result<(), String> {
    let target = validate_browser_url(&url)?;
    app.get_webview("browser-content").ok_or_else(|| "Arcana Browser is not open.".to_string())?
        .navigate(target).map_err(|error| format!("Could not navigate: {error}"))
}
#[tauri::command]
fn browser_back(app: AppHandle) -> Result<(), String> {
    app.get_webview("browser-content").ok_or_else(|| "Arcana Browser is not open.".to_string())?
        .eval("history.back()").map_err(|error| format!("Could not go back: {error}"))
}
#[tauri::command]
fn browser_forward(app: AppHandle) -> Result<(), String> {
    app.get_webview("browser-content").ok_or_else(|| "Arcana Browser is not open.".to_string())?
        .eval("history.forward()").map_err(|error| format!("Could not go forward: {error}"))
}
#[tauri::command]
fn browser_reload(app: AppHandle) -> Result<(), String> {
    app.get_webview("browser-content").ok_or_else(|| "Arcana Browser is not open.".to_string())?
        .eval("location.reload()").map_err(|error| format!("Could not reload: {error}"))
}
#[cfg(test)]
mod browser_url_tests {
    use super::validate_browser_url;
    #[test] fn accepts_web_protocols() {
        assert!(validate_browser_url("https://example.com").is_ok());
        assert!(validate_browser_url("http://example.com").is_ok());
    }
    #[test] fn rejects_non_web_protocols() {
        assert!(validate_browser_url("javascript:alert(1)").is_err());
        assert!(validate_browser_url("file:///C:/Windows/win.ini").is_err());
        assert!(validate_browser_url("data:text/html,hello").is_err());
    }
    #[test] fn rejects_embedded_credentials() {
        assert!(validate_browser_url("https://user:pass@example.com").is_err());
    }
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
        .invoke_handler(tauri::generate_handler![open_lastfm_auth, open_companion_window, close_companion_window, open_browser_window, navigate_browser, browser_back, browser_forward, browser_reload])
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
