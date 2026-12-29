import { useEffect, useState } from "react";
import { API, errorText, readJson } from "./service";
import { CloudSun, FileSearch, FolderSync, Link2, Brain, BellRing, Plug, RefreshCw, ShieldCheck } from "lucide-react";

async function call(path:string, init:RequestInit={}) {
  return readJson(await fetch(API+path,init));
}
function post(body:unknown):RequestInit {
  return {method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(body)};
}

export default function AdvancedPanel() {
  const [message,setMessage]=useState("");
  const [semantic,setSemantic]=useState<any>(null);
  const [google,setGoogle]=useState<any>(null);
  const [sources,setSources]=useState<any[]>([]);
  const [routines,setRoutines]=useState<any[]>([]);
  const [triggers,setTriggers]=useState<any[]>([]);
  const [plugins,setPlugins]=useState<any[]>([]);
  const [insights,setInsights]=useState<any>(null);
  const [documents,setDocuments]=useState<any[]>([]);
  const [docTitle,setDocTitle]=useState("");
  const [docContent,setDocContent]=useState("");
  const [docFormat,setDocFormat]=useState("md");
  const [editingDoc,setEditingDoc]=useState<string|null>(null);
  const [folder,setFolder]=useState("");
  const [question,setQuestion]=useState("");
  const [memoryQuery,setMemoryQuery]=useState("");
  const [memoryResults,setMemoryResults]=useState<any[]>([]);
  const [answer,setAnswer]=useState<any>(null);
  const [researchQuery,setResearchQuery]=useState("");
  const [report,setReport]=useState<any>(null);
  const [pageUrl,setPageUrl]=useState("");
  const [page,setPage]=useState<any>(null);
  const [routineId,setRoutineId]=useState("");
  const [triggerKind,setTriggerKind]=useState("app_running");
  const [triggerValue,setTriggerValue]=useState("notepad.exe");
  const [lat,setLat]=useState("");
  const [lon,setLon]=useState("");
  const [weather,setWeather]=useState<any>(null);
  const [busy,setBusy]=useState(false);

  async function refresh() {
    try {
      const safe=async(path:string,fallback:any)=>{try{return await call(path);}catch{return fallback;}};
      const [s,g,f,r,t,p,i,d]=await Promise.all([
        safe("/knowledge/semantic/status",{}),safe("/productivity/google/status",{}),
        safe("/knowledge/sources",{items:[]}),safe("/productivity/routines",{items:[]}),
        safe("/productivity/triggers",{items:[]}),safe("/productivity/plugins/external",{items:[]}),
        safe("/productivity/insights",{}),safe("/productivity/documents",{items:[]})
      ]);
      setSemantic(s);setGoogle(g);setSources(f.items||[]);setRoutines(r.items||[]);
      setTriggers(t.items||[]);setPlugins(p.items||[]);setInsights(i);setDocuments(d.items||[]);
      if(!routineId&&r.items?.length)setRoutineId(r.items[0].id);
    } catch(e) { setMessage(errorText(e)); }
  }
  useEffect(()=>{void refresh();},[]);

  async function run(label:string,fn:()=>Promise<any>) {
    if(busy)return;setBusy(true);setMessage("");
    try {const result=await fn();setMessage(label);return result;}
    catch(e){setMessage(errorText(e));}
    finally{setBusy(false);}
  }
  async function addFolder() {
    const result=await run("Folder source added and scanned.",()=>call("/knowledge/sources",post({path:folder})));
    if(result){setFolder("");await refresh();}
  }
  async function askDocuments() {
    const result=await run("Document answer generated.",()=>call("/knowledge/answer",post({question})));
    if(result)setAnswer(result);
  }
  async function searchSemanticMemory() {
    const result=await run("Semantic memory search complete.",()=>call("/memories/semantic?q="+encodeURIComponent(memoryQuery)));
    if(result)setMemoryResults(result.items||[]);
  }
  async function research() {
    const result=await run("Live research report generated.",()=>call("/research/search",post({query:researchQuery})));
    if(result)setReport(result);
  }
  async function extractPage() {
    const result=await run("Webpage extracted.",()=>call("/productivity/research/extract",post({url:pageUrl})));
    if(result)setPage(result);
  }
  async function connectGoogle() {
    const result=await run("Google Calendar connected.",()=>call("/productivity/google/connect",post({})));
    if(result)await refresh();
  }
  async function syncGoogle() {
    const result=await run("Google Calendar synchronised.",()=>call("/productivity/google/sync",post({})));
    if(result)setMessage("Google Calendar synchronised: "+JSON.stringify(result));
  }
  async function createTrigger() {
    let config:any={};
    if(triggerKind==="app_running")config={process:triggerValue};
    if(triggerKind==="battery_below")config={percent:Number(triggerValue)};
    if(triggerKind==="idle_minutes")config={minutes:Number(triggerValue)};
    const result=await run("Automation trigger created.",()=>call("/productivity/triggers",post({routine_id:routineId,kind:triggerKind,config})));
    if(result)await refresh();
  }
  async function installPlugin(file:File) {
    const form=new FormData();form.append("file",file);
    const result=await run("Plugin manifest installed (disabled by default).",()=>call("/productivity/plugins/external/install",{method:"POST",body:form}));
    if(result)await refresh();
  }
  async function togglePlugin(plugin:any) {
    const grant={enabled:!plugin.enabled,permissions:!plugin.enabled?(plugin.manifest?.permissions||[]):[]};
    const result=await run("Plugin permissions updated.",()=>call("/productivity/plugins/external/"+encodeURIComponent(plugin.id),{...post(grant),method:"PATCH"}));
    if(result)await refresh();
  }
  async function getWeather() {
    if(!lat.trim()||!lon.trim())return;
    const result=await run("Weather updated.",()=>call("/productivity/weather?lat="+encodeURIComponent(lat)+"&lon="+encodeURIComponent(lon)));
    if(result){setWeather(result);localStorage.setItem("arcana.weather.location",JSON.stringify({lat:Number(lat),lon:Number(lon)}));}
  }
  async function uploadOcr(file:File) {
    const form=new FormData();form.append("file",file);
    await run("OCR document imported into Brain → Knowledge.",()=>call("/knowledge/ocr",{method:"POST",body:form}));
  }
  async function saveDocument() {
    const payload={title:docTitle,content:docContent,format:docFormat};
    const init={...post(payload),method:editingDoc?"PUT":"POST"};
    const result=await run(editingDoc?"Document updated in Documents/Arcana.":"Document created in Documents/Arcana.",()=>call(editingDoc?"/productivity/documents/"+editingDoc:"/productivity/documents",init));
    if(result){setEditingDoc(null);setDocTitle("");setDocContent("");await refresh();}
  }
  async function editDocument(id:string) {
    const result=await run("Document loaded for editing.",()=>call("/productivity/documents/"+id));
    if(result){setEditingDoc(id);setDocTitle(result.title);setDocContent(result.content);setDocFormat(result.format);}
  }

  return <section className="content-page advanced-page">
    <div className="page-title"><div><span className="eyebrow">EXTENDED CAPABILITIES</span><h1>Advanced</h1><p>Knowledge intelligence, research, automations, integrations and background services.</p></div><button className="secondary-button" onClick={()=>void refresh()}><RefreshCw size={15}/> Refresh</button></div>
    {message&&<p className="music-status" role="status">{message}</p>}
    <div className="advanced-grid">
      <article className="settings-card advanced-card">
        <h2><Brain size={18}/> Learning and activity insights</h2>
        <p className="muted small">A local-only summary of study sessions, task completion and note tags from the last 30 days.</p>
        <div className="advanced-status"><strong>Recorded study time</strong><span>{insights?.study_minutes??0} minutes</span></div>
        <div className="advanced-status"><strong>Study sessions</strong><span>{insights?.completed_sessions??0} / {insights?.study_sessions??0} completed</span></div>
        {insights?.most_active_hour!==null&&insights?.most_active_hour!==undefined&&<p className="muted small">Most active study start: {String(insights.most_active_hour).padStart(2,"0")}:00 local time.</p>}
        {(insights?.subjects||[]).map((x:any)=><div className="advanced-status" key={x.subject}><strong>{x.subject}</strong><span>{x.minutes} min</span></div>)}
        <p className="muted small">Task totals: {Object.entries(insights?.task_counts||{}).map(([k,v])=>k+": "+String(v)).join(" · ")||"No tasks yet"}</p>
      </article>

      <article className="settings-card advanced-card">
        <h2><Brain size={18}/> Knowledge intelligence</h2>
        <p className="muted small">Local semantic embeddings are optional. Arcana loads a model only from the local cache; it never silently downloads one.</p>
        <div className="advanced-status"><strong>Embedding engine</strong><span>{semantic?.available?"Ready":semantic?.package_available?"Model not cached":"Not installed"}</span></div>
        <p className="muted small">{semantic?.message||"Checking local embedding support…"}</p>
        <textarea rows={3} value={question} onChange={e=>setQuestion(e.target.value)} placeholder="Ask a question across your imported documents…"/>
        <button className="primary-button" disabled={busy||!question.trim()} onClick={()=>void askDocuments()}>Ask knowledge library</button>
        {answer&&<div className="advanced-result"><strong>Answer</strong><p>{answer.answer}</p><strong>Sources</strong>{(answer.citations||[]).map((c:any)=><small key={c.number}>[{c.number}] {c.citation}</small>)}</div>}
      </article>

      <article className="settings-card advanced-card">
        <h2><Brain size={18}/> Semantic memory search</h2>
        <p className="muted small">Search saved memories by meaning using the optional local embedding model. No memory text is sent for indexing.</p>
        <input value={memoryQuery} onChange={e=>setMemoryQuery(e.target.value)} placeholder="Search saved memories…"/>
        <button className="primary-button" disabled={busy||!memoryQuery.trim()||!semantic?.available} onClick={()=>void searchSemanticMemory()}>Search memories</button>
        {memoryResults.map((x:any)=><div className="advanced-result" key={x.id}><strong>{x.content}</strong><small>{x.source} · similarity {x.score}</small></div>)}
      </article>

      <article className="settings-card advanced-card">
        <h2><FolderSync size={18}/> Automatic knowledge updates</h2>
        <p className="muted small">Register a folder inside your Windows user profile. Arcana scans it on registration and checks for changes every two minutes while the service is running.</p>
        <input value={folder} onChange={e=>setFolder(e.target.value)} placeholder="C:\Users\You\Documents\Study"/>
        <button className="primary-button" disabled={busy||!folder.trim()} onClick={()=>void addFolder()}>Add and scan folder</button>
        <div className="advanced-list">{sources.map((x:any)=><div key={x.id}><span>{x.path}<small>{x.last_scan?"Last scan: "+new Date(x.last_scan+"Z").toLocaleString():"Not scanned yet"}</small></span><button className="icon-button" onClick={()=>void run("Folder rescanned.",()=>call("/knowledge/sources/"+x.id+"/scan",post({})))}>↻</button><button className="icon-button danger-hover" onClick={()=>void run("Folder source removed.",()=>call("/knowledge/sources/"+x.id,{method:"DELETE"})).then(refresh)}>×</button></div>)}</div>
      </article>

      <article className="settings-card advanced-card">
        <h2><FileSearch size={18}/> Document editor and creator</h2>
        <p className="muted small">Create and edit Markdown, plain-text and CSV files in your user Documents/Arcana folder. Files are stored locally.</p>
        <input value={docTitle} onChange={e=>setDocTitle(e.target.value)} maxLength={120} placeholder="Document title"/>
        <select value={docFormat} onChange={e=>setDocFormat(e.target.value)}><option value="md">Markdown</option><option value="txt">Plain text</option><option value="csv">CSV</option></select>
        <textarea rows={8} maxLength={100000} value={docContent} onChange={e=>setDocContent(e.target.value)} placeholder="Write your document…"/>
        <div className="inline-actions"><button className="primary-button" disabled={busy||!docTitle.trim()} onClick={()=>void saveDocument()}>{editingDoc?"Save changes":"Create document"}</button>{editingDoc&&<button className="secondary-button" onClick={()=>{setEditingDoc(null);setDocTitle("");setDocContent("");}}>Cancel edit</button>}</div>
        <div className="advanced-list">{documents.map((x:any)=><div key={x.id}><span><strong>{x.title}</strong><small>{x.filename} · {x.format}</small></span><button className="icon-button" onClick={()=>void editDocument(x.id)}>Edit</button><button className="icon-button danger-hover" onClick={()=>void run("Document deleted.",()=>call("/productivity/documents/"+x.id,{method:"DELETE"})).then(refresh)}>×</button></div>)}</div>
      </article>

      <article className="settings-card advanced-card">
        <h2><FileSearch size={18}/> OCR for scanned documents</h2>
        <p className="muted small">OCR supports PDF, PNG, JPG, TIFF and BMP when the optional packages and Tesseract engine are installed.</p>
        <label className="secondary-button file-pick">Choose scanned file<input type="file" accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp" onChange={e=>{const file=e.target.files?.[0];if(file)void uploadOcr(file);e.currentTarget.value="";}}/></label>
        <button className="secondary-button" onClick={()=>void run("OCR capability checked.",()=>call("/knowledge/ocr/status"))}>Check OCR availability</button>
      </article>

      <article className="settings-card advanced-card">
        <h2><Link2 size={18}/> Google Calendar</h2>
        <div className="advanced-status"><strong>Connection</strong><span>{google?.connected?"Connected":google?.configured?"Ready to connect":"OAuth setup required"}</span></div>
        <p className="muted small">{google?.message}</p>
        {!google?.connected?<button className="primary-button" disabled={busy||!google?.configured} onClick={()=>void connectGoogle()}>Connect Google account</button>:<div className="inline-actions"><button className="primary-button" disabled={busy} onClick={()=>void syncGoogle()}>Sync calendars</button><button className="secondary-button" onClick={()=>void run("Google Calendar disconnected.",()=>call("/productivity/google/disconnect",post({}))).then(refresh)}>Disconnect</button></div>}
        <p className="muted small">Requires a Google OAuth Desktop client JSON file in Arcana's data folder. Sync is explicit and user-authorised.</p>
      </article>

      <article className="settings-card advanced-card">
        <h2><CloudSun size={18}/> Live weather</h2>
        <p className="muted small">Powered by Open-Meteo. Enter coordinates for the location you want; Arcana does not infer your address.</p>
        <div className="productivity-form-row"><input value={lat} onChange={e=>setLat(e.target.value)} placeholder="Latitude"/><input value={lon} onChange={e=>setLon(e.target.value)} placeholder="Longitude"/></div>
        <button className="primary-button" disabled={busy||!lat.trim()||!lon.trim()} onClick={()=>void getWeather()}>Get weather</button>
        {weather?.current&&<div className="advanced-result"><strong>{weather.current.temperature_2m}{weather.units?.temperature_2m} · Feels like {weather.current.apparent_temperature}{weather.units?.apparent_temperature}</strong><p>Humidity {weather.current.relative_humidity_2m}% · Wind {weather.current.wind_speed_10m} {weather.units?.wind_speed_10m}</p></div>}
      </article>

      <article className="settings-card advanced-card">
        <h2><FileSearch size={18}/> Web research</h2>
        <p className="muted small">Arcana searches multiple live public sources, extracts readable pages and builds a cited synthesis. Chat also searches automatically when a question needs current information.</p>
        <input value={researchQuery} onChange={e=>setResearchQuery(e.target.value)} placeholder="Research question…"/>
        <button className="primary-button" disabled={busy||!researchQuery.trim()} onClick={()=>void research()}>Create cited research report</button>
        {report&&<div className="advanced-result"><strong>Research report</strong><small>{report.count||0} sources · {report.searched_at?new Date(report.searched_at).toLocaleString():"Search complete"}</small><p className="pre-wrap">{report.report||report.warning||"No report was returned."}</p>{report.warning&&<small>{report.warning}</small>}{(report.sources||[]).map((x:any)=><div key={x.number}><a href={x.url} target="_blank" rel="noreferrer">[{x.number}] {x.title||x.url}</a>{x.published_at&&<small>Published: {x.published_at}</small>}{x.snippet&&<small>{x.snippet}</small>}</div>)}</div>}
        <details><summary>Extract one webpage</summary><input value={pageUrl} onChange={e=>setPageUrl(e.target.value)} placeholder="https://example.com/article"/><button className="secondary-button" disabled={busy||!pageUrl.trim()} onClick={()=>void extractPage()}>Extract page</button>{page&&<div className="advanced-result"><strong>{page.title}</strong><p>{page.text?.slice(0,2500)}</p></div>}</details>
      </article>

      <article className="settings-card advanced-card">
        <h2><BellRing size={18}/> Event-driven routines</h2>
        <p className="muted small">Triggers run routines containing local task-creation actions only. They are monitored while the Arcana background worker is running.</p>
        <select value={routineId} onChange={e=>setRoutineId(e.target.value)}><option value="">Choose routine</option>{routines.map((x:any)=><option key={x.id} value={x.id}>{x.name}</option>)}</select>
        <select value={triggerKind} onChange={e=>{setTriggerKind(e.target.value);setTriggerValue(e.target.value==="app_running"?"notepad.exe":e.target.value==="battery_below"?"25":"15");}}>
          <option value="app_running">When an app is running</option><option value="headphones_connected">When headphones connect</option><option value="network_connected">When network connects</option><option value="battery_below">When battery falls below %</option><option value="idle_minutes">After inactivity (minutes)</option>
        </select>
        {triggerKind!=="headphones_connected"&&triggerKind!=="network_connected"&&<input type={triggerKind==="app_running"?"text":"number"} min={triggerKind==="battery_below"?5:1} max={triggerKind==="battery_below"?95:240} step={1} value={triggerValue} onChange={e=>setTriggerValue(e.target.value)} placeholder={triggerKind==="app_running"?"Process name":triggerKind==="battery_below"?"Battery percentage":"Idle minutes"}/>}
        <button className="primary-button" disabled={busy||!routineId} onClick={()=>void createTrigger()}>Add trigger</button>
        <div className="advanced-list">{triggers.map((x:any)=><div key={x.id}><span>{x.kind}<small>{x.config}</small></span><button className="icon-button danger-hover" onClick={()=>void run("Trigger removed.",()=>call("/productivity/triggers/"+x.id,{method:"DELETE"})).then(refresh)}>×</button></div>)}</div>
      </article>

      <article className="settings-card advanced-card">
        <h2><Plug size={18}/> External plugins</h2>
        <p className="muted small">Install declarative ZIP packages. Code and executable files are rejected; manifests stay disabled until you explicitly grant all requested permissions.</p>
        <label className="secondary-button file-pick">Install plugin ZIP<input type="file" accept=".zip" onChange={e=>{const file=e.target.files?.[0];if(file)void installPlugin(file);e.currentTarget.value="";}}/></label>
        <div className="advanced-list">{plugins.map((x:any)=><div key={x.id}><span><strong>{x.name}</strong><small>{x.id} · v{x.version} · Requests: {(x.manifest?.permissions||[]).join(", ")||"none"}</small></span><button className={x.enabled?"secondary-button":"primary-button"} onClick={()=>void togglePlugin(x)}>{x.enabled?"Revoke":"Grant & enable"}</button><button className="icon-button danger-hover" onClick={()=>void run("Plugin removed.",()=>call("/productivity/plugins/external/"+encodeURIComponent(x.id),{method:"DELETE"})).then(refresh)}>×</button></div>)}</div>
        <p className="muted small"><ShieldCheck size={13}/> Installed manifests are not executable plugins. A sandboxed code runtime is not enabled.</p>
      </article>
    </div>
    <article className="settings-card advanced-card background-info">
      <h2>Background assistant</h2>
      <p>To keep scheduled routines and native reminders running after the main window closes, install the optional user-level Windows task from the repository's <code>scripts/install_background_task.ps1</code>. Remove it with <code>scripts/uninstall_background_task.ps1</code>. The worker uses the same local database and does not run arbitrary commands.</p>
    </article>
  </section>;
}
