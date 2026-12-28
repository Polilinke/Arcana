import { useEffect, useMemo, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import {
  ArrowLeft, ArrowRight, Bookmark, BookmarkCheck, Check, Clock3, Download, Globe, History,
  Home, LockKeyhole, Plus, RotateCw, Search, ShieldCheck, Trash2, X, EyeOff, ExternalLink, Pin, CopyPlus
} from "lucide-react";
import "./browser.css";

type BrowserTab = { id: string; title: string; url: string; privateMode: boolean; pinned: boolean; active: boolean };
type BookmarkItem = { id: string; title: string; url: string; addedAt: number };
type HistoryItem = { id: string; title: string; url: string; visitedAt: number };
type DownloadItem = { id: string; url: string; fileName: string; path: string; status: string; startedAt: number; finishedAt?: number | null };
type Panel = "bookmarks" | "history" | "downloads" | "privacy" | null;

const HOME = "https://www.bing.com";
function resolveAddress(value: string) {
  const input = value.trim();
  if (!input) return HOME;
  if (/\s/.test(input)) return `https://www.bing.com/search?q=${encodeURIComponent(input)}`;
  const candidate = /^[a-z][a-z0-9+.-]*:\/\//i.test(input) ? input : `https://${input}`;
  try {
    const parsed = new URL(candidate);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") return parsed.href;
  } catch { /* Treat malformed input as a search query. */ }
  return `https://www.bing.com/search?q=${encodeURIComponent(input)}`;
}
function newTabId() { return `tab-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`; }
function formatDate(value: number) {
  try { return new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }); }
  catch { return ""; }
}

export default function BrowserWindow() {
  const [tabs, setTabs] = useState<BrowserTab[]>([]);
  const [activeTabId, setActiveTabId] = useState("");
  const [draft, setDraft] = useState(HOME);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [panel, setPanel] = useState<Panel>(null);
  const [privateNext, setPrivateNext] = useState(false);
  const [tabQuery, setTabQuery] = useState("");
  const [bookmarks, setBookmarks] = useState<BookmarkItem[]>([]);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [downloads, setDownloads] = useState<DownloadItem[]>([]);
  const [confirmAction, setConfirmAction] = useState<"history" | "site-data" | "downloads" | null>(null);
  const [notice, setNotice] = useState("");

  const activeTab = useMemo(() => tabs.find(tab => tab.id === activeTabId) || tabs.find(tab => tab.active) || tabs[0], [tabs, activeTabId]);
  const visibleTabs = useMemo(() => tabs
    .filter(tab => !tabQuery.trim() || tab.title.toLowerCase().includes(tabQuery.trim().toLowerCase()) || tab.url.toLowerCase().includes(tabQuery.trim().toLowerCase()))
    .sort((a, b) => Number(b.pinned) - Number(a.pinned)), [tabs, tabQuery]);

  async function refreshTabs() {
    try {
      const next = await invoke<BrowserTab[]>("list_browser_tabs");
      setTabs(next);
      const selected = next.find(tab => tab.active) || next[0];
      if (selected) { setActiveTabId(selected.id); setDraft(selected.url); }
    } catch (reason) { setError(String(reason)); }
  }
  async function refreshBookmarks() { setBookmarks(await invoke<BookmarkItem[]>("get_browser_bookmarks")); }
  async function refreshHistory() { setHistory(await invoke<HistoryItem[]>("get_browser_history")); }
  async function refreshDownloads() { setDownloads(await invoke<DownloadItem[]>("get_browser_downloads")); }

  useEffect(() => {
    let cancelled = false;
    const stops: Array<() => void> = [];
    async function connect() {
      try {
        const handlers = await Promise.all([
          listen<BrowserTab[]>("arcana://browser-tabs", event => {
            if (cancelled) return;
            setTabs(event.payload);
            const selected = event.payload.find(tab => tab.active) || event.payload[0];
            if (selected) { setActiveTabId(selected.id); setDraft(selected.url); }
          }),
          listen<{ id: string; url: string }>("arcana://browser-url", event => {
            if (cancelled) return;
            setTabs(current => current.map(tab => tab.id === event.payload.id ? { ...tab, url: event.payload.url } : tab));
            if (event.payload.id === activeTabId) setDraft(event.payload.url);
            setLoading(false);
          }),
          listen<{ id: string; title: string }>("arcana://browser-title", event => {
            if (cancelled) return;
            setTabs(current => current.map(tab => tab.id === event.payload.id ? { ...tab, title: event.payload.title } : tab));
          }),
          listen<DownloadItem>("arcana://browser-download", () => { if (!cancelled) void refreshDownloads(); })
        ]);
        if (cancelled) handlers.forEach(stop => stop()); else stops.push(...handlers);
      } catch (reason) { if (!cancelled) setError(String(reason)); }
    }
    void connect();
    void refreshTabs();
    void refreshBookmarks();
    void refreshHistory();
    void refreshDownloads();
    return () => { cancelled = true; stops.forEach(stop => stop()); };
  }, []);

  useEffect(() => {
    if (activeTab) setDraft(activeTab.url);
  }, [activeTabId]);

  async function run(action: () => Promise<unknown>) {
    setLoading(true); setError("");
    try { await action(); }
    catch (reason) { setError(String(reason)); setLoading(false); }
  }
  async function createTab(privateMode = privateNext) {
    const id = newTabId();
    await run(async () => {
      await invoke("create_browser_tab", { tabId: id, url: HOME, privateMode });
      setPrivateNext(false);
      await refreshTabs();
    });
  }
  async function activateTab(id: string) {
    await run(async () => { await invoke("activate_browser_tab", { tabId: id }); setActiveTabId(id); setPanel(null); await invoke("set_browser_tab_visibility", { tabId: id, visible: true }); });
  }
  async function togglePin(id: string) {
    await run(async () => {
      await invoke("toggle_browser_tab_pin", { tabId: id });
      await refreshTabs();
    });
  }
  async function duplicateTab(tab: BrowserTab) {
    const id = newTabId();
    await run(async () => {
      await invoke("create_browser_tab", { tabId: id, url: tab.url, privateMode: tab.privateMode });
      await refreshTabs();
    });
  }
  async function closeTab(id: string) {
    await run(async () => {
      const remaining = await invoke<BrowserTab[]>("close_browser_tab", { tabId: id });
      setTabs(remaining);
      const selected = remaining.find(tab => tab.active) || remaining[0];
      if (selected) {
        setActiveTabId(selected.id); setDraft(selected.url);
        if (panel) await invoke("set_browser_tab_visibility", { tabId: selected.id, visible: false });
      } else { setActiveTabId(""); await createTab(false); }
    });
  }
  function navigate(value = draft) {
    if (!activeTab) { void createTab(false); return; }
    const target = resolveAddress(value);
    setDraft(target);
    setPanel(null);
    void run(() => invoke("navigate_browser_tab", { tabId: activeTab.id, url: target }));
  }
  async function showPanel(next: Exclude<Panel, null>) {
    setPanel(next); setConfirmAction(null); setNotice("");
    if (activeTab) await invoke("set_browser_tab_visibility", { tabId: activeTab.id, visible: false }).catch(reason => setError(String(reason)));
    if (next === "bookmarks") await refreshBookmarks();
    if (next === "history") await refreshHistory();
    if (next === "downloads") await refreshDownloads();
  }
  async function hidePanel() {
    setPanel(null); setConfirmAction(null);
    if (activeTab) await invoke("set_browser_tab_visibility", { tabId: activeTab.id, visible: true }).catch(reason => setError(String(reason)));
  }
  async function addBookmark() {
    if (!activeTab) return;
    await run(async () => {
      await invoke("add_browser_bookmark", { title: activeTab.title, url: activeTab.url });
      await refreshBookmarks();
      setNotice("Bookmark saved.");
    });
  }
  async function removeBookmark(id: string) {
    await run(async () => { setBookmarks(await invoke<BookmarkItem[]>("remove_browser_bookmark", { bookmarkId: id })); });
  }
  async function clearHistory() {
    await run(async () => { await invoke("clear_browser_history"); await refreshHistory(); setConfirmAction(null); setNotice("Browsing history cleared."); });
  }
  async function clearSiteData() {
    await run(async () => {
      await invoke("clear_browser_site_data");
      const restored = await invoke<BrowserTab[]>("list_browser_tabs");
      setTabs(restored);
      const selected = restored.find(tab => tab.active) || restored[0];
      if (selected) {
        setActiveTabId(selected.id); setDraft(selected.url);
        await invoke("set_browser_tab_visibility", { tabId: selected.id, visible: false });
      }
      setConfirmAction(null);
      setNotice("Cookies, cache and site storage cleared. Open tabs were restored.");
    });
  }
  async function clearDownloads() {
    await run(async () => { await invoke("clear_browser_download_list"); await refreshDownloads(); setConfirmAction(null); setNotice("Download list cleared. Downloaded files were not deleted."); });
  }
  const isBookmarked = Boolean(activeTab && bookmarks.some(item => item.url === activeTab.url));

  return <main className="arcana-browser">
    <header className="browser-chrome">
      <div className="browser-brand-row">
        <div className="browser-brand-mark"><Globe size={16}/></div>
        <strong>ARCANA <span>BROWSER</span></strong>
        <div className="browser-tab-strip" role="tablist" aria-label="Browser tabs">
          {visibleTabs.map(tab => <div className={`browser-tab-chip ${tab.id === activeTab?.id ? "active" : ""} ${tab.pinned ? "pinned" : ""}`} key={tab.id}>
            <button type="button" className="browser-tab-select" role="tab" aria-selected={tab.id === activeTab?.id} onClick={() => void activateTab(tab.id)} title={tab.url}>
              {tab.privateMode ? <EyeOff size={12}/> : <Globe size={12}/>}
              <span>{tab.title || "New tab"}</span>
            </button>
            <button type="button" className={`browser-tab-action ${tab.pinned ? "selected" : ""}`} onClick={() => void togglePin(tab.id)} title={tab.pinned ? "Unpin tab" : "Pin tab"} aria-label={tab.pinned ? "Unpin tab" : "Pin tab"}><Pin size={11}/></button>
            <button type="button" className="browser-tab-action" onClick={() => void duplicateTab(tab)} title="Duplicate tab" aria-label="Duplicate tab"><CopyPlus size={11}/></button>
            <button type="button" className="browser-tab-close" onClick={() => void closeTab(tab.id)} aria-label={`Close ${tab.title || "tab"}`}><X size={12}/></button>
          </div>)}
          <button type="button" className="browser-add-tab" onClick={() => void createTab(false)} title="New tab"><Plus size={15}/></button>
        </div>
        <input className="browser-tab-search" value={tabQuery} onChange={event => setTabQuery(event.target.value)} placeholder="Find tab…" aria-label="Search open tabs"/>
        <span className="browser-runtime">WEBVIEW2</span>
      </div>
      <form className="browser-toolbar" onSubmit={event => { event.preventDefault(); navigate(); }}>
        <button type="button" className="browser-control" title="Back" aria-label="Back" disabled={!activeTab} onClick={() => activeTab && void run(() => invoke("browser_back", { tabId: activeTab.id }))}><ArrowLeft size={17}/></button>
        <button type="button" className="browser-control" title="Forward" aria-label="Forward" disabled={!activeTab} onClick={() => activeTab && void run(() => invoke("browser_forward", { tabId: activeTab.id }))}><ArrowRight size={17}/></button>
        <button type="button" className="browser-control" title="Reload" aria-label="Reload" disabled={!activeTab} onClick={() => activeTab && void run(() => invoke("browser_reload", { tabId: activeTab.id }))}><RotateCw size={16}/></button>
        <button type="button" className="browser-control" title="Home" aria-label="Home" onClick={() => navigate(HOME)}><Home size={16}/></button>
        <div className="browser-address-wrap">
          <LockKeyhole size={14} className="browser-address-lock"/>
          <input value={draft} onChange={event => setDraft(event.target.value)} onFocus={event => event.currentTarget.select()} aria-label="Address or search" spellCheck={false} placeholder="Search or enter a website address"/>
          <button type="submit" className="browser-go" aria-label="Go"><Search size={16}/></button>
        </div>
        <button type="button" className={`browser-control browser-bookmark-button ${isBookmarked ? "saved" : ""}`} title={isBookmarked ? "Bookmarked" : "Bookmark this page"} aria-label="Bookmark this page" disabled={!activeTab} onClick={() => void addBookmark()}>{isBookmarked ? <BookmarkCheck size={17}/> : <Bookmark size={17}/>}</button>
      </form>
      <div className="browser-action-row">
        <div className="browser-status-row"><span>{loading ? "Loading page…" : activeTab?.privateMode ? "Private tab" : activeTab?.url.startsWith("https://") ? "HTTPS website" : "Ready"}</span><span className="browser-status-dot"/><span>Website permissions blocked by default</span>{error && <span className="browser-error" role="status">{error}</span>}</div>
        <div className="browser-quick-actions">
          <button type="button" className={panel === "bookmarks" ? "selected" : ""} onClick={() => panel === "bookmarks" ? void hidePanel() : void showPanel("bookmarks")} title="Bookmarks"><Bookmark size={14}/></button>
          <button type="button" className={panel === "history" ? "selected" : ""} onClick={() => panel === "history" ? void hidePanel() : void showPanel("history")} title="History"><History size={14}/></button>
          <button type="button" className={panel === "downloads" ? "selected" : ""} onClick={() => panel === "downloads" ? void hidePanel() : void showPanel("downloads")} title="Downloads"><Download size={14}/></button>
          <button type="button" className={panel === "privacy" ? "selected" : ""} onClick={() => panel === "privacy" ? void hidePanel() : void showPanel("privacy")} title="Privacy"><ShieldCheck size={14}/></button>
          <button type="button" className={`browser-private-toggle ${privateNext ? "selected" : ""}`} onClick={() => setPrivateNext(value => !value)} title="Make the next tab private"><EyeOff size={14}/><span>Private next</span></button>
        </div>
      </div>
    </header>

    {panel && <section className="browser-manager-panel">
      <div className="browser-manager-head">
        <div><span className="eyebrow">ARCANA BROWSER</span><h2>{panel === "bookmarks" ? "Bookmarks" : panel === "history" ? "Browsing history" : panel === "downloads" ? "Downloads" : "Privacy & data"}</h2></div>
        <button type="button" className="browser-manager-close" onClick={() => void hidePanel()} aria-label="Close panel"><X size={18}/></button>
      </div>
      {panel === "bookmarks" && <div className="browser-manager-list">
        {bookmarks.map(item => <article className="browser-manager-item" key={item.id}>
          <button type="button" className="browser-manager-item-main" onClick={() => { void hidePanel().then(() => navigate(item.url)); }}><Bookmark size={15}/><span><strong>{item.title}</strong><small>{item.url}</small></span></button>
          <button type="button" className="browser-icon-button danger" title="Remove bookmark" aria-label="Remove bookmark" onClick={() => void removeBookmark(item.id)}><Trash2 size={14}/></button>
        </article>)}
        {!bookmarks.length && <div className="browser-empty"><Bookmark size={22}/><strong>No bookmarks yet</strong><span>Use the bookmark icon beside the address bar to save a page.</span></div>}
      </div>}
      {panel === "history" && <div className="browser-manager-list">
        <div className="browser-list-toolbar"><span>{history.length} saved visits</span><button type="button" className="browser-text-action" onClick={() => setConfirmAction("history")}>Clear history</button></div>
        {confirmAction === "history" && <div className="browser-confirm"><span>Clear all saved browsing history?</span><button onClick={() => void clearHistory()}>Clear</button><button onClick={() => setConfirmAction(null)}>Cancel</button></div>}
        {history.map(item => <article className="browser-manager-item" key={item.id}>
          <button type="button" className="browser-manager-item-main" onClick={() => { void hidePanel().then(() => navigate(item.url)); }}><Clock3 size={15}/><span><strong>{item.title}</strong><small>{item.url}</small><small>{formatDate(item.visitedAt)}</small></span></button>
        </article>)}
        {!history.length && <div className="browser-empty"><History size={22}/><strong>No browsing history</strong><span>Private-tab visits are never added here.</span></div>}
      </div>}
      {panel === "downloads" && <div className="browser-manager-list">
        <div className="browser-list-toolbar"><span>{downloads.length} download records</span><button type="button" className="browser-text-action" onClick={() => setConfirmAction("downloads")}>Clear list</button></div>
        {confirmAction === "downloads" && <div className="browser-confirm"><span>Remove download records? Saved files will stay on your computer.</span><button onClick={() => void clearDownloads()}>Clear</button><button onClick={() => setConfirmAction(null)}>Cancel</button></div>}
        {downloads.map(item => <article className="browser-manager-item" key={item.id}>
          <div className="browser-manager-item-main"><Download size={15}/><span><strong>{item.fileName}</strong><small>{item.status} · {formatDate(item.startedAt)}</small><small className="browser-download-path">{item.path}</small></span></div>
          <div className="browser-download-actions"><span className={`browser-download-status ${item.status}`}>{item.status}</span><button type="button" className="browser-icon-button" title="Show in folder" aria-label="Show in folder" onClick={() => void run(() => invoke("reveal_browser_download", { downloadId: item.id }))}><ExternalLink size={14}/></button></div>
        </article>)}
        {!downloads.length && <div className="browser-empty"><Download size={22}/><strong>No downloads yet</strong><span>Files downloaded from websites will appear here.</span></div>}
      </div>}
      {panel === "privacy" && <div className="browser-privacy-content">
        <article className="browser-privacy-card"><div className="browser-privacy-icon"><EyeOff size={18}/></div><div><strong>Private tabs</strong><p>New private tabs use WebView2 incognito mode and do not add visited pages to Arcana's local history. Websites and network providers can still see network activity.</p><button type="button" className="browser-secondary-action" onClick={() => { void hidePanel().then(() => createTab(true)); }}>Open private tab</button></div></article>
        <article className="browser-privacy-card"><div className="browser-privacy-icon"><ShieldCheck size={18}/></div><div><strong>Website permissions</strong><p>Camera, microphone, location, notifications and other permission requests are denied by default. This browser version does not yet offer per-site permission exceptions.</p><span className="browser-policy-label"><Check size={12}/> Blocked by default</span></div></article>
        <article className="browser-privacy-card"><div className="browser-privacy-icon"><Trash2 size={18}/></div><div><strong>Clear browsing data</strong><p>Clear saved history or remove cookies, cached content and site storage from the persistent browser profile. Bookmarks are kept.</p>
          <div className="browser-privacy-actions">
            <button type="button" className="browser-secondary-action" onClick={() => setConfirmAction("history")}>Clear history</button>
            <button type="button" className="browser-secondary-action" onClick={() => setConfirmAction("site-data")}>Clear cookies & site data</button>
          </div>
          {confirmAction === "history" && <div className="browser-confirm"><span>Clear all saved browsing history?</span><button onClick={() => void clearHistory()}>Clear</button><button onClick={() => setConfirmAction(null)}>Cancel</button></div>}
          {confirmAction === "site-data" && <div className="browser-confirm"><span>Clear cookies, cache and site storage? Open tabs will be reloaded.</span><button onClick={() => void clearSiteData()}>Clear site data</button><button onClick={() => setConfirmAction(null)}>Cancel</button></div>}
        </div></article>
        <p className="browser-privacy-footnote">Private browsing is not anonymity. Downloads are still saved to your Downloads folder, and bookmarks you create are retained.</p>
      </div>}
      {notice && <div className="browser-notice"><Check size={14}/>{notice}</div>}
    </section>}

    {!panel && <div className="browser-page-underlay"><div className="browser-loading-line" style={{ opacity: loading ? 1 : 0 }}/></div>}
  </main>;
}
