#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde::{Deserialize, Serialize};
use std::{path::PathBuf, sync::Mutex, time::{SystemTime, UNIX_EPOCH}};
use tauri::{AppHandle, Emitter, LogicalPosition, LogicalSize, Manager, RunEvent, WebviewUrl, WebviewWindowBuilder};
use tauri::webview::{DownloadEvent, PermissionResponse, WebviewBuilder};
use tauri::window::{Window, WindowBuilder};
use url::Url;
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};
use tauri_plugin_shell::{
    process::{CommandChild, CommandEvent},
    ShellExt,
};

struct ArcanaServiceChild(Mutex<Option<CommandChild>>);

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct BrowserTab {
    id: String,
    title: String,
    url: String,
    private_mode: bool,
    #[serde(default)]
    pinned: bool,
    active: bool,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct BrowserBookmark {
    id: String,
    title: String,
    url: String,
    added_at: u64,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct BrowserHistoryItem {
    id: String,
    title: String,
    url: String,
    visited_at: u64,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct BrowserDownload {
    id: String,
    url: String,
    file_name: String,
    path: String,
    status: String,
    started_at: u64,
    finished_at: Option<u64>,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct SavedBrowserTab {
    id: String,
    title: String,
    url: String,
    pinned: bool,
    active: bool,
}

#[derive(Clone, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
struct BrowserStore {
    bookmarks: Vec<BrowserBookmark>,
    history: Vec<BrowserHistoryItem>,
    downloads: Vec<BrowserDownload>,
    #[serde(default)]
    session_tabs: Vec<SavedBrowserTab>,
}

struct BrowserState {
    store: Mutex<BrowserStore>,
    tabs: Mutex<Vec<BrowserTab>>,
    data_file: PathBuf,
    profile_dir: PathBuf,
}

fn now_ms() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_millis() as u64
}

fn persist_browser_store(state: &BrowserState) -> Result<(), String> {
    let snapshot = state.store.lock().map_err(|_| "Browser data is unavailable.".to_string())?.clone();
    let bytes = serde_json::to_vec_pretty(&snapshot).map_err(|error| error.to_string())?;
    if let Some(parent) = state.data_file.parent() {
        std::fs::create_dir_all(parent).map_err(|error| error.to_string())?;
    }
    let temporary = state.data_file.with_extension("json.tmp");
    std::fs::write(&temporary, bytes).map_err(|error| format!("Could not save browser data: {error}"))?;
    std::fs::rename(&temporary, &state.data_file).map_err(|error| format!("Could not finish saving browser data: {error}"))
}

fn snapshot_session_tabs(tabs: &[BrowserTab]) -> Vec<SavedBrowserTab> {
    tabs.iter().filter(|tab| !tab.private_mode).map(|tab| SavedBrowserTab {
        id: tab.id.clone(),
        title: tab.title.clone(),
        url: tab.url.clone(),
        pinned: tab.pinned,
        active: tab.active,
    }).collect()
}

fn persist_browser_session(app: &AppHandle) {
    let Some(state) = app.try_state::<BrowserState>() else { return; };
    let snapshot = match state.tabs.lock() {
        Ok(tabs) => snapshot_session_tabs(&tabs),
        Err(_) => return,
    };
    if let Ok(mut store) = state.store.lock() {
        store.session_tabs = snapshot;
    }
    let _ = persist_browser_store(&state);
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

fn tab_label(tab_id: &str) -> Result<String, String> {
    if tab_id.is_empty() || tab_id.len() > 48 || !tab_id.chars().all(|c| c.is_ascii_alphanumeric() || c == '-') {
        return Err("Invalid browser tab identifier.".into());
    }
    Ok(format!("browser-page-{tab_id}"))
}

fn emit_browser_tabs(app: &AppHandle) {
    if let Some(state) = app.try_state::<BrowserState>() {
        if let Ok(tabs) = state.tabs.lock() {
            let _ = app.emit_to("browser-shell", "arcana://browser-tabs", tabs.clone());
        }
    }
}

fn record_visit(app: &AppHandle, tab_id: &str, url: &str, title: Option<String>) {
    let Ok(parsed) = validate_browser_url(url) else { return; };
    let Some(state) = app.try_state::<BrowserState>() else { return; };
    let is_private = match state.tabs.lock() {
        Ok(mut tabs) => {
            let Some(tab) = tabs.iter_mut().find(|tab| tab.id == tab_id) else {
                // A navigation callback can race tab registration. Never assume an
                // unknown tab is public: that could leak a private URL into history.
                return;
            };
            tab.url = parsed.to_string();
            if let Some(value) = title.clone().filter(|value| !value.trim().is_empty()) {
                tab.title = value;
            }
            tab.private_mode
        }
        Err(_) => return,
    };
    if !is_private {
        if let Ok(mut store) = state.store.lock() {
            let page_title = title.filter(|value| !value.trim().is_empty())
                .unwrap_or_else(|| parsed.host_str().unwrap_or("Website").to_string());
            store.history.push(BrowserHistoryItem {
                id: format!("history-{}", now_ms()),
                title: page_title,
                url: parsed.to_string(),
                visited_at: now_ms(),
            });
            if store.history.len() > 1500 {
                let excess = store.history.len() - 1500;
                store.history.drain(0..excess);
            }
        }
        let _ = persist_browser_store(&state);
    }
    persist_browser_session(app);
    let _ = app.emit_to("browser-shell", "arcana://browser-url", serde_json::json!({
        "id": tab_id, "url": parsed.as_str()
    }));
    emit_browser_tabs(app);
}

fn safe_download_name(url: &Url) -> String {
    let raw = url.path_segments().and_then(|mut parts| parts.next_back()).unwrap_or("download");
    let cleaned: String = raw.chars()
        .filter(|c| c.is_ascii_alphanumeric() || matches!(c, '.' | '-' | '_' | ' '))
        .take(120)
        .collect();
    let cleaned = cleaned.trim().trim_matches('.');
    if cleaned.is_empty() { "download".into() } else { cleaned.into() }
}

fn unique_download_path(directory: &std::path::Path, file_name: &str) -> PathBuf {
    let mut candidate = directory.join(file_name);
    if !candidate.exists() { return candidate; }
    let path = std::path::Path::new(file_name);
    let stem = path.file_stem().and_then(|v| v.to_str()).unwrap_or("download");
    let extension = path.extension().and_then(|v| v.to_str()).unwrap_or("");
    for index in 1..10000 {
        let name = if extension.is_empty() { format!("{stem} ({index})") } else { format!("{stem} ({index}).{extension}") };
        candidate = directory.join(name);
        if !candidate.exists() { return candidate; }
    }
    directory.join(format!("download-{}.bin", now_ms()))
}

fn add_download_record(app: &AppHandle, item: BrowserDownload) {
    if let Some(state) = app.try_state::<BrowserState>() {
        if let Ok(mut store) = state.store.lock() {
            store.downloads.push(item.clone());
        }
        let _ = persist_browser_store(&state);
    }
    let _ = app.emit_to("browser-shell", "arcana://browser-download", item);
}

fn finish_download_record(app: &AppHandle, url: &Url, path: Option<PathBuf>, success: bool) {
    if let Some(state) = app.try_state::<BrowserState>() {
        let mut changed = None;
        if let Ok(mut store) = state.store.lock() {
            if let Some(item) = store.downloads.iter_mut().rev().find(|item| item.url == url.as_str() && item.status == "downloading") {
                item.status = if success { "complete" } else { "failed" }.into();
                item.finished_at = Some(now_ms());
                if let Some(path) = path {
                    item.path = path.to_string_lossy().into_owned();
                    item.file_name = path.file_name().and_then(|name| name.to_str()).unwrap_or(&item.file_name).to_string();
                }
                changed = Some(item.clone());
            }
        }
        let _ = persist_browser_store(&state);
        if let Some(item) = changed {
            let _ = app.emit_to("browser-shell", "arcana://browser-download", item);
        }
    }
}

#[tauri::command]
async fn open_companion_window(app: AppHandle) -> Result<(), String> {
    if let Some(window) = app.get_webview_window("companion") {
        let _ = window.show();
        let _ = window.set_focus();
        return Ok(());
    }
    WebviewWindowBuilder::new(&app, "companion", WebviewUrl::App("index.html".into()))
        .title("Arcana Companion").inner_size(390.0, 540.0)
        .min_inner_size(280.0, 360.0).decorations(false).transparent(true)
        .always_on_top(true).resizable(true).shadow(true).build()
        .map(|_| ()).map_err(|error| format!("Could not open the companion window: {error}"))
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
    std::process::Command::new("rundll32").args(["url.dll,FileProtocolHandler", url.as_str()])
        .spawn().map(|_| ()).map_err(|error| format!("Could not open the system browser: {error}"))
}

fn create_browser_window(app: &AppHandle) -> Result<(Window, bool), String> {
    if let Some(window) = app.get_window("browser") {
        let _ = window.show();
        let _ = window.set_focus();
        return Ok((window, false));
    }
    let window = WindowBuilder::new(app, "browser").title("Arcana Browser")
        .inner_size(1280.0, 900.0).min_inner_size(820.0, 620.0).resizable(true)
        .build().map_err(|error| format!("Could not create Arcana Browser: {error}"))?;
    let shell = WebviewBuilder::new("browser-shell", WebviewUrl::App("browser.html".into())).auto_resize();
    window.add_child(shell, LogicalPosition::new(0.0, 0.0), LogicalSize::new(1280.0, 900.0))
        .map_err(|error| format!("Could not create browser interface: {error}"))?;
    if let Some(state) = app.try_state::<BrowserState>() {
        if let Ok(mut tabs) = state.tabs.lock() { tabs.clear(); }
    }
    Ok((window, true))
}

async fn create_browser_tab_inner(app: &AppHandle, tab_id: String, target: Url, private_mode: bool) -> Result<BrowserTab, String> {
    let label = tab_label(&tab_id)?;
    if app.get_webview(&label).is_some() {
        return Err("That browser tab already exists.".into());
    }
    let window = app.get_window("browser").ok_or_else(|| "Arcana Browser is not open.".to_string())?;
    let state = app.try_state::<BrowserState>().ok_or_else(|| "Browser storage is unavailable.".to_string())?;
    let existing_tabs = state.tabs.lock().map_err(|_| "Browser tabs are unavailable.".to_string())?.clone();
    let tab_for_navigation = tab_id.clone();
    let navigation_app = app.clone();
    let title_app = app.clone();
    let title_tab_id = tab_id.clone();
    let download_app = app.clone();
    let mut builder = WebviewBuilder::new(label.clone(), WebviewUrl::External(target.clone()))
        .auto_resize()
        .incognito(private_mode)
        .on_navigation(move |next_url| {
            let allowed = matches!(next_url.scheme(), "http" | "https")
                && next_url.host_str().is_some()
                && next_url.username().is_empty()
                && next_url.password().is_none();
            if allowed {
                record_visit(&navigation_app, &tab_for_navigation, next_url.as_str(), None);
            }
            allowed
        })
        .on_document_title_changed(move |_webview, title| {
            if let Some(state) = title_app.try_state::<BrowserState>() {
                if let Ok(mut tabs) = state.tabs.lock() {
                    if let Some(tab) = tabs.iter_mut().find(|tab| tab.id == title_tab_id) {
                        tab.title = title.clone();
                    }
                }
                persist_browser_session(&title_app);
                let _ = title_app.emit_to("browser-shell", "arcana://browser-title", serde_json::json!({"id": title_tab_id, "title": title}));
                emit_browser_tabs(&title_app);
            }
        })
        .on_permission_request(|_, _| PermissionResponse::Deny)
        .on_download(move |_webview, event| {
            match event {
                DownloadEvent::Requested { url, destination } => {
                    let directory = download_app.path().download_dir()
                        .or_else(|_| download_app.path().app_data_dir().map(|path| path.join("Downloads")));
                    if let Ok(directory) = directory {
                        if std::fs::create_dir_all(&directory).is_ok() {
                            let file_name = safe_download_name(&url);
                            let path = unique_download_path(&directory, &file_name);
                            *destination = path.clone();
                            add_download_record(&download_app, BrowserDownload {
                                id: format!("download-{}", now_ms()),
                                url: url.to_string(),
                                file_name,
                                path: path.to_string_lossy().into_owned(),
                                status: "downloading".into(),
                                started_at: now_ms(),
                                finished_at: None,
                            });
                        }
                    }
                }
                DownloadEvent::Finished { url, path, success } => {
                    finish_download_record(&download_app, &url, path, success);
                }
                _ => {}
            }
            true
        });
    if !private_mode {
        builder = builder.data_directory(state.profile_dir.clone());
    }
    let webview = window.add_child(builder, LogicalPosition::new(0.0, 132.0), LogicalSize::new(1280.0, 768.0))
        .map_err(|error| format!("Could not create browser tab: {error}"))?;
    let tab = BrowserTab {
        id: tab_id,
        title: target.host_str().unwrap_or("New tab").to_string(),
        url: target.to_string(),
        private_mode,
        pinned: false,
        active: true,
    };
    for existing in &existing_tabs {
        if let Some(previous) = app.get_webview(&tab_label(&existing.id)?) { let _ = previous.hide(); }
    }
    let _ = webview.show();
    let _ = webview.set_focus();
    {
        let mut tabs = state.tabs.lock().map_err(|_| "Browser tabs are unavailable.".to_string())?;
        for existing in tabs.iter_mut() { existing.active = false; }
        tabs.push(tab.clone());
    }
    persist_browser_session(app);
    emit_browser_tabs(app);
    Ok(tab)
}

#[tauri::command]
async fn open_browser_window(app: AppHandle, url: String) -> Result<(), String> {
    let target = validate_browser_url(&url)?;
    let (window, created) = create_browser_window(&app)?;
    if created {
        let saved = app.try_state::<BrowserState>()
            .and_then(|state| state.store.lock().ok().map(|store| store.session_tabs.clone()))
            .unwrap_or_default();
        let mut restored_ids = Vec::new();
        for saved_tab in &saved {
            if tab_label(&saved_tab.id).is_err() { continue; }
            let Ok(saved_url) = validate_browser_url(&saved_tab.url) else { continue; };
            if create_browser_tab_inner(&app, saved_tab.id.clone(), saved_url, false).await.is_ok() {
                if let Some(state) = app.try_state::<BrowserState>() {
                    if let Ok(mut tabs) = state.tabs.lock() {
                        if let Some(tab) = tabs.iter_mut().find(|tab| tab.id == saved_tab.id) {
                            tab.title = saved_tab.title.clone();
                            tab.pinned = saved_tab.pinned;
                        }
                    }
                }
                restored_ids.push(saved_tab.id.clone());
            }
        }
        if restored_ids.is_empty() {
            create_browser_tab_inner(&app, "tab-1".into(), target, false).await?;
        } else {
            let selected = saved.iter().find(|tab| tab.active && restored_ids.contains(&tab.id))
                .map(|tab| tab.id.clone()).unwrap_or_else(|| restored_ids[0].clone());
            activate_browser_tab(app.clone(), selected).await?;
            persist_browser_session(&app);
        }
    } else {
        let _ = window.show();
        let _ = window.set_focus();
    }
    Ok(())
}

#[tauri::command]
async fn create_browser_tab(app: AppHandle, tab_id: String, url: String, private_mode: bool) -> Result<BrowserTab, String> {
    let target = validate_browser_url(&url)?;
    let tab = create_browser_tab_inner(&app, tab_id.clone(), target, private_mode).await?;
    activate_browser_tab(app.clone(), tab_id).await?;
    Ok(tab)
}

#[tauri::command]
fn list_browser_tabs(state: tauri::State<BrowserState>) -> Result<Vec<BrowserTab>, String> {
    state.tabs.lock().map(|tabs| tabs.clone()).map_err(|_| "Browser tabs are unavailable.".into())
}

#[tauri::command]
async fn activate_browser_tab(app: AppHandle, tab_id: String) -> Result<(), String> {
    let tabs = app.try_state::<BrowserState>().ok_or_else(|| "Browser tabs are unavailable.".to_string())?
        .tabs.lock().map_err(|_| "Browser tabs are unavailable.".to_string())?.clone();
    if !tabs.iter().any(|tab| tab.id == tab_id) { return Err("That tab no longer exists.".into()); }
    for tab in &tabs {
        if let Some(webview) = app.get_webview(&tab_label(&tab.id)?) {
            if tab.id == tab_id { let _ = webview.show(); let _ = webview.set_focus(); }
            else { let _ = webview.hide(); }
        }
    }
    if let Some(state) = app.try_state::<BrowserState>() {
        if let Ok(mut current) = state.tabs.lock() {
            for tab in current.iter_mut() { tab.active = tab.id == tab_id; }
        }
    }
    persist_browser_session(&app);
    emit_browser_tabs(&app);
    Ok(())
}

#[tauri::command]
fn toggle_browser_tab_pin(app: AppHandle, tab_id: String) -> Result<BrowserTab, String> {
    let state = app.try_state::<BrowserState>().ok_or_else(|| "Browser tabs are unavailable.".to_string())?;
    let updated = {
        let mut tabs = state.tabs.lock().map_err(|_| "Browser tabs are unavailable.".to_string())?;
        let tab = tabs.iter_mut().find(|tab| tab.id == tab_id).ok_or_else(|| "That tab no longer exists.".to_string())?;
        tab.pinned = !tab.pinned;
        tab.clone()
    };
    persist_browser_session(&app);
    emit_browser_tabs(&app);
    Ok(updated)
}

#[tauri::command]
async fn close_browser_tab(app: AppHandle, tab_id: String) -> Result<Vec<BrowserTab>, String> {
    if let Some(webview) = app.get_webview(&tab_label(&tab_id)?) {
        webview.close().map_err(|error| format!("Could not close tab: {error}"))?;
    }
    let state = app.try_state::<BrowserState>().ok_or_else(|| "Browser tabs are unavailable.".to_string())?;
    let mut tabs = state.tabs.lock().map_err(|_| "Browser tabs are unavailable.".to_string())?;
    let was_active = tabs.iter().find(|tab| tab.id == tab_id).map(|tab| tab.active).unwrap_or(false);
    tabs.retain(|tab| tab.id != tab_id);
    if was_active {
        if let Some(next) = tabs.first_mut() { next.active = true; }
    }
    let snapshot = tabs.clone();
    drop(tabs);
    persist_browser_session(&app);
    if let Some(active) = snapshot.iter().find(|tab| tab.active) {
        if let Some(webview) = app.get_webview(&tab_label(&active.id)?) { let _ = webview.show(); let _ = webview.set_focus(); }
    }
    emit_browser_tabs(&app);
    Ok(snapshot)
}


#[tauri::command]
async fn set_browser_tab_visibility(app: AppHandle, tab_id: String, visible: bool) -> Result<(), String> {
    let webview = app.get_webview(&tab_label(&tab_id)?).ok_or_else(|| "That browser tab is not open.".to_string())?;
    if visible { webview.show().map_err(|error| error.to_string())?; }
    else { webview.hide().map_err(|error| error.to_string())?; }
    Ok(())
}

#[tauri::command]
async fn navigate_browser_tab(app: AppHandle, tab_id: String, url: String) -> Result<(), String> {
    let target = validate_browser_url(&url)?;
    let webview = app.get_webview(&tab_label(&tab_id)?).ok_or_else(|| "That browser tab is not open.".to_string())?;
    webview.navigate(target).map_err(|error| format!("Could not navigate: {error}"))
}

#[tauri::command]
async fn browser_back(app: AppHandle, tab_id: String) -> Result<(), String> {
    app.get_webview(&tab_label(&tab_id)?).ok_or_else(|| "That browser tab is not open.".to_string())?
        .eval("history.back()").map_err(|error| format!("Could not go back: {error}"))
}
#[tauri::command]
async fn browser_forward(app: AppHandle, tab_id: String) -> Result<(), String> {
    app.get_webview(&tab_label(&tab_id)?).ok_or_else(|| "That browser tab is not open.".to_string())?
        .eval("history.forward()").map_err(|error| format!("Could not go forward: {error}"))
}
#[tauri::command]
async fn browser_reload(app: AppHandle, tab_id: String) -> Result<(), String> {
    app.get_webview(&tab_label(&tab_id)?).ok_or_else(|| "That browser tab is not open.".to_string())?
        .eval("location.reload()").map_err(|error| format!("Could not reload: {error}"))
}

#[tauri::command]
fn get_browser_bookmarks(state: tauri::State<BrowserState>) -> Result<Vec<BrowserBookmark>, String> {
    state.store.lock().map(|store| store.bookmarks.clone()).map_err(|_| "Browser data is unavailable.".into())
}
#[tauri::command]
fn add_browser_bookmark(state: tauri::State<BrowserState>, title: String, url: String) -> Result<Vec<BrowserBookmark>, String> {
    let parsed = validate_browser_url(&url)?;
    {
        let mut store = state.store.lock().map_err(|_| "Browser data is unavailable.".to_string())?;
        if !store.bookmarks.iter().any(|item| item.url == parsed.as_str()) {
            store.bookmarks.push(BrowserBookmark {
                id: format!("bookmark-{}", now_ms()),
                title: if title.trim().is_empty() { parsed.host_str().unwrap_or("Website").into() } else { title },
                url: parsed.to_string(),
                added_at: now_ms(),
            });
        }
    }
    persist_browser_store(&state)?;
    get_browser_bookmarks(state)
}
#[tauri::command]
fn remove_browser_bookmark(state: tauri::State<BrowserState>, bookmark_id: String) -> Result<Vec<BrowserBookmark>, String> {
    state.store.lock().map_err(|_| "Browser data is unavailable.".to_string())?.bookmarks.retain(|item| item.id != bookmark_id);
    persist_browser_store(&state)?;
    get_browser_bookmarks(state)
}
#[tauri::command]
fn get_browser_history(state: tauri::State<BrowserState>) -> Result<Vec<BrowserHistoryItem>, String> {
    state.store.lock().map(|store| store.history.iter().rev().cloned().collect()).map_err(|_| "Browser data is unavailable.".into())
}
#[tauri::command]
fn clear_browser_history(state: tauri::State<BrowserState>) -> Result<(), String> {
    state.store.lock().map_err(|_| "Browser data is unavailable.".to_string())?.history.clear();
    persist_browser_store(&state)
}
#[tauri::command]
fn get_browser_downloads(state: tauri::State<BrowserState>) -> Result<Vec<BrowserDownload>, String> {
    state.store.lock().map(|store| store.downloads.iter().rev().cloned().collect()).map_err(|_| "Browser data is unavailable.".into())
}

#[tauri::command]
fn reveal_browser_download(app: AppHandle, state: tauri::State<BrowserState>, download_id: String) -> Result<(), String> {
    let item = state.store.lock().map_err(|_| "Browser downloads are unavailable.".to_string())?
        .downloads.iter().find(|item| item.id == download_id).cloned()
        .ok_or_else(|| "That download record no longer exists.".to_string())?;
    let base = app.path().download_dir()
        .or_else(|_| app.path().app_data_dir().map(|path| path.join("Downloads")))
        .map_err(|error| format!("Could not locate the Downloads folder: {error}"))?;
    let expected = base.canonicalize().map_err(|error| format!("Downloads folder is unavailable: {error}"))?;
    let path = PathBuf::from(item.path).canonicalize().map_err(|error| format!("Downloaded file is not available: {error}"))?;
    if !path.starts_with(&expected) {
        return Err("That file is outside Arcana's Downloads folder.".into());
    }
    std::process::Command::new("explorer.exe")
        .arg(format!("/select,{}", path.display()))
        .spawn().map(|_| ())
        .map_err(|error| format!("Could not open File Explorer: {error}"))
}

#[tauri::command]
fn clear_browser_download_list(state: tauri::State<BrowserState>) -> Result<(), String> {
    state.store.lock().map_err(|_| "Browser data is unavailable.".to_string())?.downloads.clear();
    persist_browser_store(&state)
}

#[tauri::command]
async fn clear_browser_site_data(app: AppHandle) -> Result<(), String> {
    let state = app.try_state::<BrowserState>().ok_or_else(|| "Browser storage is unavailable.".to_string())?;
    let tabs = state.tabs.lock().map_err(|_| "Browser tabs are unavailable.".to_string())?.clone();
    for tab in &tabs {
        if let Some(webview) = app.get_webview(&tab_label(&tab.id)?) {
            webview.close().map_err(|error| format!("Could not close tabs before clearing site data: {error}"))?;
        }
    }
    state.tabs.lock().map_err(|_| "Browser tabs are unavailable.".to_string())?.clear();
    if state.profile_dir.exists() {
        std::fs::remove_dir_all(&state.profile_dir)
            .map_err(|error| format!("Could not clear browser cookies and site storage: {error}"))?;
    }
    std::fs::create_dir_all(&state.profile_dir)
        .map_err(|error| format!("Could not recreate browser profile: {error}"))?;
    for tab in &tabs {
        create_browser_tab_inner(&app, tab.id.clone(), validate_browser_url(&tab.url)?, tab.private_mode).await?;
        if let Ok(mut current) = state.tabs.lock() {
            if let Some(restored) = current.iter_mut().find(|restored| restored.id == tab.id) {
                restored.title = tab.title.clone();
                restored.pinned = tab.pinned;
            }
        }
    }
    if let Some(active) = tabs.iter().find(|tab| tab.active) {
        activate_browser_tab(app.clone(), active.id.clone()).await?;
    }
    persist_browser_session(&app);
    Ok(())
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
    #[test] fn session_snapshot_excludes_private_tabs_and_keeps_pins() {
        use super::{snapshot_session_tabs, BrowserTab};
        let tabs = vec![
            BrowserTab { id: "normal".into(), title: "Normal".into(), url: "https://example.com".into(), private_mode: false, pinned: true, active: true },
            BrowserTab { id: "private".into(), title: "Private".into(), url: "https://private.example".into(), private_mode: true, pinned: false, active: false },
        ];
        let saved = snapshot_session_tabs(&tabs);
        assert_eq!(saved.len(), 1);
        assert_eq!(saved[0].id, "normal");
        assert!(saved[0].pinned);
        assert!(saved[0].active);
    }
    #[test] fn rejects_invalid_tab_labels() {
        assert!(super::tab_label("../bad").is_err());
        assert!(super::tab_label("tab-123").is_ok());
    }
}

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_handler(|app, shortcut, event| {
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
            let browser_file = data_dir.join("browser-data.json");
            let profile_dir = data_dir.join("browser-profile");
            let browser_store = std::fs::read(&browser_file).ok()
                .and_then(|bytes| serde_json::from_slice::<BrowserStore>(&bytes).ok())
                .unwrap_or_default();
            app.manage(BrowserState {
                store: Mutex::new(browser_store),
                tabs: Mutex::new(Vec::new()),
                data_file: browser_file,
                profile_dir,
            });
            let service_data_dir = data_dir.to_string_lossy().into_owned();

            let (mut events, child) = app
                .shell()
                .sidecar("arcana-service")?
                .args(["--host", "127.0.0.1", "--port", "8765"])
                .set_process_group(true)
                .kill_on_drop(true)
                .env("ARCANA_DATA_DIR", service_data_dir)
                .spawn()?;
            app.manage(ArcanaServiceChild(Mutex::new(Some(child))));
            tauri::async_runtime::spawn(async move {
                while let Some(event) = events.recv().await {
                    match event {
                        CommandEvent::Stderr(line) => eprintln!("Arcana service: {}", String::from_utf8_lossy(&line)),
                        CommandEvent::Terminated(payload) => eprintln!("Arcana service terminated: {payload:?}"),
                        _ => {}
                    }
                }
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            open_lastfm_auth, open_companion_window, close_companion_window,
            open_browser_window, create_browser_tab, list_browser_tabs, activate_browser_tab,
            close_browser_tab, navigate_browser_tab, set_browser_tab_visibility, toggle_browser_tab_pin, browser_back, browser_forward, browser_reload,
            get_browser_bookmarks, add_browser_bookmark, remove_browser_bookmark,
            get_browser_history, clear_browser_history, get_browser_downloads, clear_browser_download_list, reveal_browser_download,
            clear_browser_site_data
        ])
        .build(tauri::generate_context!())
        .expect("error while building Arcana");

    app.run(|handle, event| {
        if matches!(event, RunEvent::Exit) {
            if let Some(state) = handle.try_state::<ArcanaServiceChild>() {
                if let Ok(mut guard) = state.0.lock() {
                    if let Some(child) = guard.take() { let _ = child.kill(); }
                }
            }
        }
    });
}
