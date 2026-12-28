import { useEffect, useState } from "react";
import { Brain, FileText, RefreshCw, Search, Trash2, Upload, Zap } from "lucide-react";
import { API, errorText, readJson } from "./service";

type MemoryItem = { id:number; content:string; source:string; created_at:string; category:string; importance:number; tags:string };
type Doc = { id:number; name:string; mime:string; characters:number; chunks:number; created_at:string };
type Providers = { configured:string[]; primary:string; fallback_enabled:boolean; models:Record<string,string>; routing?:any };

export default function BrainPanel({ initialSection = "Memory" }: { initialSection?: string } = {}) {
 const [section,setSection] = useState(initialSection);
 const [memories,setMemories] = useState<MemoryItem[]>([]);
 const [docs,setDocs] = useState<Doc[]>([]);
 const [providers,setProviders] = useState<Providers>({configured:[],primary:"gemini",fallback_enabled:true,models:{}});
 const [query,setQuery] = useState("");
 const [results,setResults] = useState<any[]>([]);
 const [notice,setNotice] = useState("");
 const [primary,setPrimary] = useState("gemini");
 const [fallback,setFallback] = useState(true);
 const [geminiModel,setGeminiModel] = useState("gemini-3.5-flash-lite");
 const [groqModel,setGroqModel] = useState("llama-3.3-70b-versatile");
 const [summaryId,setSummaryId] = useState("");
 const [summary,setSummary] = useState("");
 const [busy,setBusy] = useState(false);
 async function load() {
  try {
   const [m,d,p] = await Promise.all([fetch(`${API}/brain/memories`),fetch(`${API}/knowledge/documents`),fetch(`${API}/ai/providers`)]);
   if(m.ok) setMemories(await m.json());
   if(d.ok) setDocs(await d.json());
   if(p.ok) { const value=await p.json(); setProviders(value); setPrimary(value.primary||"gemini"); setFallback(value.fallback_enabled??true); setGeminiModel(value.models?.gemini||"gemini-3.5-flash-lite"); setGroqModel(value.models?.groq||"llama-3.3-70b-versatile"); }
  } catch(e) { setNotice(errorText(e)); }
 }
 useEffect(()=>{ void load(); },[]);
 async function search() {
  if(!query.trim()) return;
  setBusy(true); setNotice("");
  try { setResults(await readJson(await fetch(`${API}/brain/search?q=${encodeURIComponent(query)}`))); }
  catch(e) { setNotice(errorText(e)); } finally { setBusy(false); }
 }
 async function updateMetadata(id:number,category:string,importance:number) {
  try { await readJson(await fetch(`${API}/brain/memories/${id}/metadata`,{method:"PATCH",headers:{"content-type":"application/json"},body:JSON.stringify({category,importance})})); await load(); } catch(e) { setNotice(errorText(e)); }
 }
 async function makeSummary() {
  if(!summaryId.trim()) return; setBusy(true);
  try { const value=await readJson(await fetch(`${API}/brain/conversations/${Number(summaryId)}/summarise`,{method:"POST"})); setSummary(value.summary); setNotice("Conversation summary saved."); } catch(e) { setNotice(errorText(e)); } finally { setBusy(false); }
 }
 async function saveProvider() {
  setBusy(true);
  try { const value=await readJson(await fetch(`${API}/ai/providers/select`,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({primary,fallback})})); setProviders(value); await readJson(await fetch(`${API}/settings`,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({primary_provider:primary,fallback_enabled:fallback,gemini_model:geminiModel,groq_model:groqModel})})); setNotice("Provider routing and model settings saved."); }
  catch(e) { setNotice(errorText(e)); } finally { setBusy(false); }
 }
 async function importFiles(files:FileList|null) {
  if(!files?.length) return;
  setBusy(true); setNotice("Importing and indexing documents…");
  try { for(const file of Array.from(files)) { const form=new FormData(); form.append("file",file); await readJson(await fetch(`${API}/knowledge/documents`,{method:"POST",body:form})); } setNotice("Document import complete."); await load(); }
  catch(e) { setNotice(errorText(e)); } finally { setBusy(false); }
 }
 async function deleteDoc(id:number) {
  if(!confirm("Remove this document and its indexed passages?")) return;
  try { await readJson(await fetch(`${API}/knowledge/documents/${id}`,{method:"DELETE"})); await load(); }
  catch(e) { setNotice(errorText(e)); }
 }
 async function merge(keep_id:number,duplicate_id:number) {
  try { await readJson(await fetch(`${API}/brain/memories/merge`,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({keep_id,duplicate_id})})); setNotice("Duplicate memory merged."); await load(); }
  catch(e) { setNotice(errorText(e)); }
 }
 async function findDuplicates() {
  try { setResults(await readJson(await fetch(`${API}/brain/memories/duplicates`))); setSection("Recall"); }
  catch(e) { setNotice(errorText(e)); }
 }
 return <section className="content-page brain-page">
  <div className="page-title"><div><span className="eyebrow">PHASE 1 · INTELLIGENCE</span><h1>Brain</h1><p>Manage Arcana's memories, knowledge library and AI providers.</p></div><button className="secondary-button" onClick={()=>void load()}><RefreshCw size={14}/> Refresh</button></div>
  <div className="brain-tabs">{["Memory","Knowledge","Recall","Providers"].map(name=><button key={name} className={section===name?"active":""} onClick={()=>setSection(name)}>{name}</button>)}</div>
  {notice&&<p className="music-status" role="status">{notice}</p>}
  {section==="Memory"&&<>
   <div className="brain-toolbar"><span>{memories.length} memories · automatic categories</span><button className="secondary-button" onClick={()=>void findDuplicates()}>Find duplicates</button></div>
   <div className="brain-memory-grid">{memories.map(m=><article className="memory-card" key={m.id}><span>{(m.category||"general").toUpperCase()} · {m.source} · importance {m.importance||3}/5</span><p>{m.content}</p><div className="brain-memory-controls"><label>Category<select value={m.category||"general"} onChange={e=>void updateMetadata(m.id,e.target.value,m.importance||3)}>{["general","preferences","learning","projects","music","workflows"].map(c=><option key={c}>{c}</option>)}</select></label><label>Importance<select value={m.importance||3} onChange={e=>void updateMetadata(m.id,m.category||"general",Number(e.target.value))}>{[1,2,3,4,5].map(n=><option key={n} value={n}>{n}/5</option>)}</select></label></div><small>{m.created_at?.slice(0,10)}</small></article>)}{!memories.length&&<div className="empty-state">No saved memories yet.</div>}</div>
  </>}
  {section==="Knowledge"&&<>
   <div className="settings-card"><strong>Local knowledge library</strong><p>Import PDF, DOCX, TXT, Markdown, CSV or LOG files. Arcana extracts and indexes text locally; document contents are not uploaded during import.</p><label className="primary-button"><Upload size={14}/> Import documents<input hidden type="file" multiple accept=".pdf,.docx,.txt,.md,.markdown,.csv,.log" onChange={e=>void importFiles(e.target.files)}/></label><p className="muted small">15 MB per file · PDF extraction is text-based; scanned image-only PDFs need OCR, which is not included yet.</p></div>
   <div className="brain-doc-list">{docs.map(d=><article className="memory-card" key={d.id}><span>{d.mime.toUpperCase()} · {d.chunks} PASSAGES</span><p><FileText size={15}/> {d.name}</p><small>{d.characters.toLocaleString()} characters · {d.created_at?.slice(0,10)}</small><button className="delete-button" onClick={()=>void deleteDoc(d.id)} aria-label={`Remove ${d.name}`}><Trash2 size={15}/></button></article>)}{!docs.length&&<div className="empty-state">Your document library is empty.</div>}</div>
  </>}
  {section==="Recall"&&<>
   <div className="settings-card"><strong>Search across chats and documents</strong><p>Find relevant messages from older conversations and passages from your imported documents.</p><div className="brain-search"><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search a topic or phrase" onKeyDown={e=>{if(e.key==="Enter")void search();}}/><button className="primary-button" onClick={()=>void search()} disabled={busy}><Search size={14}/> Search</button></div></div>
   <div className="settings-card brain-summary"><strong>Conversation summaries</strong><p>Generate and save a concise summary. Find the conversation ID in History.</p><div className="brain-search"><input value={summaryId} onChange={e=>setSummaryId(e.target.value)} placeholder="Conversation ID" inputMode="numeric"/><button className="secondary-button" onClick={()=>void makeSummary()} disabled={busy}>Summarise</button></div>{summary&&<p>{summary}</p>}</div><div className="brain-results">{results.map((r,i)=><article className="memory-card" key={`${r.kind||"match"}-${r.id||r.chunk_id||i}`}><span>{r.kind==="conversation"?"PREVIOUS CONVERSATION":r.kind==="document"?"DOCUMENT PASSAGE":"POSSIBLE DUPLICATE"} · {r.title||r.document||""}</span><p>{r.content||r.text||r.duplicate}</p>{r.duplicate_id&&<button className="secondary-button" onClick={()=>void merge(r.keep_id,r.duplicate_id)}>Merge duplicate</button>}</article>)}{!results.length&&<div className="empty-state">Search to retrieve related context, or find duplicate memories.</div>}</div>
  </>}
  {section==="Providers"&&<>
   <div className="settings-card"><div className="brain-provider-head"><Brain size={20}/><strong>AI provider routing</strong></div><p>API keys remain in your local .env file. This changes the active provider and fallback order without exposing credentials.</p><div className="voice-fields"><label>Primary provider<select value={primary} onChange={e=>setPrimary(e.target.value)}>{["gemini","groq"].map(name=><option key={name} value={name} disabled={!providers.configured.includes(name)}>{name==="gemini"?"Google Gemini":"Groq"}{providers.configured.includes(name)?"":" · key missing"}</option>)}</select></label><label>Fallback<select value={fallback?"on":"off"} onChange={e=>setFallback(e.target.value==="on")}><option value="on">Other configured provider</option><option value="off">Disabled</option></select></label></div><label className="brain-model-field">Gemini model<input value={geminiModel} onChange={e=>setGeminiModel(e.target.value)}/></label><label className="brain-model-field">Groq model<input value={groqModel} onChange={e=>setGroqModel(e.target.value)}/></label><div className="inline-actions"><button className="primary-button" onClick={()=>void saveProvider()} disabled={busy||!providers.configured.includes(primary)}><Zap size={14}/> Apply routing</button></div></div>
   <div className="brain-doc-list">{["gemini","groq"].map(name=><article className="memory-card" key={name}><span>{name.toUpperCase()}</span><p>{providers.configured.includes(name)?"API key configured":"API key not configured"}</p><small>{providers.models?.[name]||"Model configured in environment"}</small>{providers.routing?.metrics?.[name]&&<small>{providers.routing.metrics[name].requests} requests · ~{providers.routing.metrics[name].estimated_input_tokens} input tokens estimated · {providers.routing.metrics[name].failures} failures</small>}</article>)}</div>
  </>}
 </section>;
}
