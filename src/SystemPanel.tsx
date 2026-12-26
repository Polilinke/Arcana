import { useCallback, useEffect, useState } from "react";
import { Activity, AppWindow, Battery, Clipboard, FileSearch, HardDrive, RefreshCw, Search, ShieldCheck, Cpu, MemoryStick } from "lucide-react";
import { API, errorText, readJson } from "./service";

type SystemInfo = {
  machine: string; processor: string; cpu_percent: number; uptime_seconds: number;
  memory: { total: number; available: number; used: number; percent: number };
  disk: { total: number; free: number; percent: number } | null;
  battery: { percent: number; plugged_in: boolean; seconds_left: number | null } | null;
};
type AppItem = { id: string; name: string; source: string };
type WindowItem = { id: number; title: string; minimised: boolean };
type FileItem = { name: string; path: string; size: number; modified: number };

function bytes(value: number) {
  if (!Number.isFinite(value)) return "—";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let amount = value, index = 0;
  while (amount >= 1024 && index < units.length - 1) { amount /= 1024; index++; }
  return amount.toFixed(index > 1 ? 1 : 0) + " " + units[index];
}
function duration(seconds: number) {
  const days = Math.floor(seconds / 86400), hours = Math.floor(seconds % 86400 / 3600);
  const minutes = Math.floor(seconds % 3600 / 60);
  return days ? `${days}d ${hours}h` : `${hours}h ${minutes}m`;
}

export default function SystemPanel() {
  const [system, setSystem] = useState<SystemInfo | null>(null);
  const [apps, setApps] = useState<AppItem[]>([]);
  const [appQuery, setAppQuery] = useState("");
  const [files, setFiles] = useState<FileItem[]>([]);
  const [fileQuery, setFileQuery] = useState("");
  const [windows, setWindows] = useState<WindowItem[]>([]);
  const [clipboardEnabled, setClipboardEnabled] = useState(false);
  const [clipboardText, setClipboardText] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const refreshSystem = useCallback(async () => {
    try { setSystem(await readJson(await fetch(`${API}/windows/system`))); }
    catch (error) { setMessage(errorText(error)); }
  }, []);
  const refreshApps = useCallback(async (query = "") => {
    try { const data = await readJson(await fetch(`${API}/windows/apps?q=${encodeURIComponent(query)}`)); setApps(data.items || []); }
    catch (error) { setMessage(errorText(error)); }
  }, []);
  const refreshWindows = useCallback(async () => {
    try { const data = await readJson(await fetch(`${API}/windows/windows`)); setWindows(data.items || []); }
    catch (error) { setMessage(errorText(error)); }
  }, []);

  useEffect(() => {
    void refreshSystem(); void refreshApps(); void refreshWindows();
    const timer = window.setInterval(() => void refreshSystem(), 5000);
    return () => window.clearInterval(timer);
  }, [refreshSystem, refreshApps, refreshWindows]);

  async function searchFiles() {
    if (!fileQuery.trim()) { setFiles([]); return; }
    setBusy(true);
    try {
      const data = await readJson(await fetch(`${API}/windows/files?q=${encodeURIComponent(fileQuery)}&limit=50`));
      setFiles(data.items || []);
      setMessage(`Found ${data.items?.length || 0} matching files.`);
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
  }

  async function confirmWindowsAction(body: object) {
    setBusy(true);
    try {
      const proposal = await readJson(await fetch(`${API}/windows/actions/propose`, {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
      }));
      if (!window.confirm(proposal.description + "\\n\\nThis action requires your confirmation.")) {
        setMessage("Action cancelled."); return;
      }
      const result = await readJson(await fetch(`${API}/windows/actions/${proposal.id}/confirm`, { method: "POST" }));
      setMessage(result.message);
      await refreshApps(appQuery); await refreshWindows();
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
  }

  async function setClipboardPermission(enabled: boolean) {
    try {
      const result = await readJson(await fetch(`${API}/windows/permissions/clipboard`, {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ enabled }),
      }));
      setClipboardEnabled(result.enabled);
      setClipboardText("");
      setMessage(enabled ? "Clipboard access enabled for this session." : "Clipboard access disabled.");
    } catch (error) { setMessage(errorText(error)); }
  }

  async function readClipboard() {
    try {
      const data = await readJson(await fetch(`${API}/windows/clipboard`));
      setClipboardText(data.text || "");
      setMessage("Clipboard text loaded.");
    } catch (error) { setMessage(errorText(error)); }
  }
  async function writeClipboard() {
    try {
      await readJson(await fetch(`${API}/windows/clipboard`, {
        method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify({ text: clipboardText }),
      }));
      setMessage("Clipboard updated.");
    } catch (error) { setMessage(errorText(error)); }
  }

  return <section className="content-page">
    <div className="page-title"><div><span className="eyebrow">WINDOWS INTEGRATION</span><h1>System</h1>
      <p>Local Windows tools, with confirmation and privacy controls.</p></div>
      <button className="icon-button" onClick={() => { void refreshSystem(); void refreshApps(appQuery); void refreshWindows(); }} title="Refresh"><RefreshCw size={17}/></button>
    </div>

    <h2 className="group-title">System monitor</h2>
    <div className="preset-grid">
      <div className="settings-card"><div><strong><Cpu size={15}/> Processor</strong><p>{system?.processor || "Loading…"}</p><h2>{system ? `${system.cpu_percent.toFixed(0)}%` : "—"}</h2><small>CPU utilisation</small></div></div>
      <div className="settings-card"><div><strong><MemoryStick size={15}/> Memory</strong><p>{system ? `${bytes(system.memory.used)} / ${bytes(system.memory.total)}` : "Loading…"}</p><h2>{system ? `${system.memory.percent.toFixed(0)}%` : "—"}</h2><small>RAM in use</small></div></div>
      <div className="settings-card"><div><strong><HardDrive size={15}/> Storage</strong><p>{system?.disk ? `${bytes(system.disk.free)} free of ${bytes(system.disk.total)}` : "Unavailable"}</p><h2>{system?.disk ? `${system.disk.percent.toFixed(0)}%` : "—"}</h2><small>System drive used</small></div></div>
      <div className="settings-card"><div><strong><Battery size={15}/> Battery</strong><p>{system?.battery ? (system.battery.plugged_in ? "Plugged in" : "On battery") : "No battery detected"}</p><h2>{system?.battery ? `${system.battery.percent}%` : "—"}</h2><small>Uptime: {system ? duration(system.uptime_seconds) : "—"}</small></div></div>
    </div>

    <h2 className="group-title">Applications</h2>
    <div className="settings-card">
      <div><strong><AppWindow size={16}/> Start Menu apps</strong><p>Search installed Start Menu shortcuts. Launching always asks for confirmation.</p></div>
      <div className="integration-search"><input value={appQuery} onChange={e => { setAppQuery(e.target.value); void refreshApps(e.target.value); }} placeholder="Find an app…"/>
        <button className="secondary-button" onClick={() => void refreshApps(appQuery)}><Search size={15}/> Search</button></div>
      <div className="integration-list">{apps.slice(0, 30).map(app => <div className="integration-row" key={app.id}><span>{app.name}</span>
        <button className="secondary-button" disabled={busy} onClick={() => void confirmWindowsAction({ kind: "launch_app", app_id: app.id })}>Launch</button></div>)}
        {!apps.length && <p>No matching Start Menu apps found.</p>}</div>
    </div>

    <h2 className="group-title">File search</h2>
    <div className="settings-card">
      <div><strong><FileSearch size={16}/> Search your folders</strong><p>Filename-only search in Desktop, Documents, Downloads, Pictures, Music and Videos. Arcana does not read file contents.</p></div>
      <div className="integration-search"><input value={fileQuery} onChange={e => setFileQuery(e.target.value)} onKeyDown={e => { if (e.key === "Enter") void searchFiles(); }} placeholder="Search filenames…"/>
        <button className="secondary-button" disabled={busy || !fileQuery.trim()} onClick={() => void searchFiles()}><Search size={15}/> Search</button></div>
      <div className="integration-list">{files.map((file, i) => <div className="integration-row file-row" key={file.path + i}><span><strong>{file.name}</strong><small>{file.path}</small></span><small>{bytes(file.size)}</small></div>)}
        {!files.length && <p>Search results will appear here.</p>}</div>
    </div>

    <h2 className="group-title">Open windows</h2>
    <div className="settings-card">
      <div><strong><Activity size={16}/> Window manager</strong><p>See visible windows and control them only after confirmation.</p></div>
      <div className="integration-list">{windows.map(item => <div className="integration-row window-row" key={item.id}>
        <span>{item.title}{item.minimised ? " · minimised" : ""}</span>
        <div><button className="secondary-button" disabled={busy} onClick={() => void confirmWindowsAction({ kind: "window", window_id: item.id, action: "focus" })}>Focus</button>
        <button className="secondary-button" disabled={busy} onClick={() => void confirmWindowsAction({ kind: "window", window_id: item.id, action: "minimise" })}>Minimise</button>
        <button className="secondary-button" disabled={busy} onClick={() => void confirmWindowsAction({ kind: "window", window_id: item.id, action: "maximise" })}>Maximise</button></div>
      </div>)}{!windows.length && <p>No visible windows found.</p>}</div>
    </div>

    <h2 className="group-title">Clipboard</h2>
    <div className="settings-card">
      <div><strong><Clipboard size={16}/> Clipboard access</strong><p>Off by default. Permission lasts only until Arcana restarts. Reading and writing are separate, explicit button actions.</p></div>
      <div className="integration-row"><span><ShieldCheck size={15}/> Allow Arcana to access clipboard text</span>
        <button className={clipboardEnabled ? "primary-button" : "secondary-button"} onClick={() => void setClipboardPermission(!clipboardEnabled)}>{clipboardEnabled ? "Disable" : "Enable"}</button></div>
      {clipboardEnabled && <><textarea className="integration-clipboard" value={clipboardText} onChange={e => setClipboardText(e.target.value)} placeholder="Read clipboard or type text to copy…"/>
        <div className="integration-actions"><button className="secondary-button" onClick={() => void readClipboard()}>Read clipboard</button>
          <button className="primary-button" onClick={() => void writeClipboard()}>Copy text to clipboard</button></div></>}
    </div>
    {message && <p className="integration-status" role="status">{message}</p>}
  </section>;
}
