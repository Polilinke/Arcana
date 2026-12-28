import { useEffect, useState } from "react";
import { FolderOpen, Plus, Trash2, Link2, RefreshCw, X, Tags, Network } from "lucide-react";
import { API, errorText, readJson } from "./service";

type Resource = { id:string; resource_type:string; resource_id:string; label:string; tags:string[]; created_at:string };
type Project = { id:string; name:string; description:string; instructions:string; colour:string; updated_at:string; resources:Resource[] };
const TYPES=["conversation","document","note","task","browser_research","url"];

export default function ProjectsPanel() {
  const [items,setItems]=useState<Project[]>([]);
  const [selected,setSelected]=useState<string>("");
  const [name,setName]=useState("");
  const [description,setDescription]=useState("");
  const [newDescription,setNewDescription]=useState("");
  const [instructions,setInstructions]=useState("");
  const [resourceType,setResourceType]=useState("document");
  const [resourceId,setResourceId]=useState("");
  const [resourceLabel,setResourceLabel]=useState("");
  const [resourceTags,setResourceTags]=useState("");
  const [graph,setGraph]=useState<any>(null);
  const [context,setContext]=useState<any>(null);
  const [message,setMessage]=useState("");
  const [busy,setBusy]=useState(false);
  const active=items.find(item=>item.id===selected)||null;
  async function request(path:string,init?:RequestInit){return readJson(await fetch(API+path,{...init,headers:{"content-type":"application/json",...(init?.headers||{})}}));}
  async function refresh(chooseFirst=true){
    try{const data=await request("/projects");const next:Project[]=data.items||[];setItems(next);if(chooseFirst&&next.length&&!selected){setSelected(next[0].id);setDescription(next[0].description);setInstructions(next[0].instructions);}if(selected&&!next.some(x=>x.id===selected)){const fallback=next[0];setSelected(fallback?.id||"");setDescription(fallback?.description||"");setInstructions(fallback?.instructions||"");}}
    catch(e){setMessage(errorText(e));}
  }
  useEffect(()=>{void refresh();},[]);
  async function create(){
    if(!name.trim()||busy)return;setBusy(true);setMessage("");
    try{const p=await request("/projects",{method:"POST",body:JSON.stringify({name,description:newDescription})});setName("");setNewDescription("");setDescription(p.description);setInstructions(p.instructions);setSelected(p.id);setContext(null);await refresh(false);setMessage("Project workspace created.");}
    catch(e){setMessage(errorText(e));}finally{setBusy(false);}
  }
  async function save(){
    if(!active||busy)return;setBusy(true);
    try{await request("/projects/"+active.id,{method:"PATCH",body:JSON.stringify({name:active.name,description,instructions,colour:active.colour})});await refresh(false);setMessage("Project details saved.");}
    catch(e){setMessage(errorText(e));}finally{setBusy(false);}
  }
  async function linkResource(){
    if(!active||!resourceId.trim())return;setBusy(true);
    try{await request("/projects/"+active.id+"/resources",{method:"POST",body:JSON.stringify({resource_type:resourceType,resource_id:resourceId,label:resourceLabel,tags:resourceTags.split(",").map(tag=>tag.trim()).filter(Boolean)})});setResourceId("");setResourceLabel("");setResourceTags("");await refresh(false);setMessage("Resource linked. Its contents remain in their original workspace.");}
    catch(e){setMessage(errorText(e));}finally{setBusy(false);}
  }
  async function unlink(id:string){
    if(!active)return;try{await request("/projects/"+active.id+"/resources/"+id,{method:"DELETE"});await refresh(false);}catch(e){setMessage(errorText(e));}
  }
  async function loadContext(){
    if(!active)return;try{setContext(await request("/projects/"+active.id+"/context"));}catch(e){setMessage(errorText(e));}
  }
  async function loadGraph(){
    if(!active)return;try{setGraph(await request("/projects/"+active.id+"/knowledge-graph"));}catch(e){setMessage(errorText(e));}
  }
  async function editTags(item:Resource){
    if(!active)return;
    const value=window.prompt("Comma-separated tags for this resource:",(item.tags||[]).join(", "));
    if(value===null)return;
    try{
      await request("/projects/"+active.id+"/resources/"+item.id,{method:"PATCH",body:JSON.stringify({tags:value.split(",").map(tag=>tag.trim()).filter(Boolean)})});
      await refresh(false);setMessage("Resource tags updated.");
    }catch(e){setMessage(errorText(e));}
  }
  async function remove(){
    if(!active||!window.confirm("Delete this project and its resource links? Original files, notes and conversations will not be deleted."))return;
    try{await request("/projects/"+active.id,{method:"DELETE"});setSelected("");setContext(null);await refresh(false);setMessage("Project workspace deleted. Linked source items were left untouched.");}catch(e){setMessage(errorText(e));}
  }
  return <section className="content-page projects-page">
    <div className="page-title"><div><span className="eyebrow">MEMORY / PROJECTS</span><h1>Project workspaces</h1><p>Keep instructions, conversations, files, notes and research organised by project. Nothing is silently shared between projects.</p></div><button className="secondary-button" onClick={()=>void refresh(false)}><RefreshCw size={15}/> Refresh</button></div>
    <div className="projects-layout">
      <aside className="settings-card projects-list">
        <h2><FolderOpen size={18}/> Your projects</h2>
        {items.map(item=><button key={item.id} className={selected===item.id?"project-choice selected":"project-choice"} onClick={()=>{setSelected(item.id);setInstructions(item.instructions);setDescription(item.description);setContext(null);setGraph(null);}}><i style={{background:item.colour}}/><span><strong>{item.name}</strong><small>{item.resources.length} linked resources</small></span></button>)}
        {!items.length&&<p className="muted small">No projects yet. Create one to establish a dedicated context boundary.</p>}
        <div className="project-create">
          <input value={name} maxLength={100} onChange={e=>setName(e.target.value)} placeholder="New project name"/>
          <textarea value={newDescription} maxLength={1200} onChange={e=>setNewDescription(e.target.value)} rows={2} placeholder="What is this project about?"/>
          <button className="primary-button" disabled={busy||!name.trim()} onClick={()=>void create()}><Plus size={15}/> Create project</button>
        </div>
      </aside>
      <div className="projects-detail">
        {active?<>
          <article className="settings-card">
            <div className="projects-heading"><div><span className="eyebrow">PROJECT SPACE</span><h2>{active.name}</h2></div><button className="icon-button danger-hover" onClick={()=>void remove()} aria-label="Delete project"><Trash2 size={16}/></button></div>
            <label>Project description</label><textarea rows={3} value={description} onChange={e=>setDescription(e.target.value)} maxLength={1200}/>
            <label>Project-specific AI instructions</label><textarea rows={4} value={instructions} onChange={e=>setInstructions(e.target.value)} maxLength={3000} placeholder="How should Arcana approach work in this project? These instructions apply only when this project is explicitly selected."/>
            <div className="inline-actions"><button className="primary-button" disabled={busy} onClick={()=>void save()}>Save project</button><button className="secondary-button" onClick={()=>void loadContext()}>Preview project context</button></div>
          </article>
          <article className="settings-card">
            <h2><Link2 size={17}/> Linked resources</h2><p className="muted small">Links reference existing items. They do not duplicate files or automatically expose their contents to AI.</p>
            <div className="project-resource-form"><select value={resourceType} onChange={e=>setResourceType(e.target.value)}>{TYPES.map(x=><option key={x} value={x}>{x.replaceAll("_"," ")}</option>)}</select><input value={resourceId} onChange={e=>setResourceId(e.target.value)} placeholder="Existing resource ID or URL"/><input value={resourceLabel} onChange={e=>setResourceLabel(e.target.value)} placeholder="Label (optional)"/><input value={resourceTags} onChange={e=>setResourceTags(e.target.value)} placeholder="Tags, comma-separated"/><button className="primary-button" disabled={!resourceId.trim()||busy} onClick={()=>void linkResource()}><Plus size={15}/> Link</button></div>
            {active.resources.map(item=><div className="project-resource" key={item.id}><span><strong>{item.label||item.resource_id}</strong><small>{item.resource_type.replaceAll("_"," ")} · {item.resource_id}</small>{item.tags?.length>0&&<small>Tags: {item.tags.join(" · ")}</small>}</span><div className="inline-actions"><button className="icon-button" onClick={()=>void editTags(item)} aria-label="Edit resource tags" title="Edit tags"><Tags size={14}/></button><button className="icon-button" onClick={()=>void unlink(item.id)} aria-label="Unlink resource"><X size={15}/></button></div></div>)}
            {!active.resources.length&&<p className="muted small">No linked resources yet.</p>}
            <div className="inline-actions"><button className="secondary-button" onClick={()=>void loadGraph()}><Network size={15}/> View knowledge graph</button></div>
            {graph&&<pre className="project-context-preview">{JSON.stringify(graph,null,2)}</pre>}
          </article>
          {context&&<article className="settings-card"><h2>Context boundary preview</h2><p className="muted small">This is the project metadata and resource-reference list returned to the caller. It does not contain linked document or conversation text.</p><pre className="project-context-preview">{JSON.stringify(context,null,2)}</pre></article>}
        </>:<article className="settings-card projects-empty"><FolderOpen size={30}/><h2>Start a project workspace</h2><p>Create a project to keep its instructions and references separate from your general memory.</p></article>}
      </div>
    </div>
    {message&&<p className="music-status" role="status">{message}</p>}
  </section>;
}
