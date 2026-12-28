import { useEffect, useState } from "react";
import { API, errorText, readJson } from "./service";
import { KeyRound, ExternalLink, ShieldCheck, Trash2 } from "lucide-react";

const request=async(path:string,init?:RequestInit)=>readJson(await fetch(API+path,{...init,headers:{"content-type":"application/json",...(init?.headers||{})}}));

export default function ExternalPluginCredentials(){
 const [plugins,setPlugins]=useState<any[]>([]);
 const [keys,setKeys]=useState<Record<string,string>>({});
 const [busy,setBusy]=useState<string|null>(null);\n const [installing,setInstalling]=useState(false);
 const [message,setMessage]=useState("");
 async function refresh(){
  try{const data=await request("/productivity/plugins/external");setPlugins(data.items||[]);}
  catch(error){setMessage(errorText(error));}
 }
 useEffect(()=>{void refresh();},[]);
 async function installPackage(file?:File){
  if(!file)return;
  setInstalling(true);setMessage("");
  try{
   const form=new FormData();form.append("file",file);
   await readJson(await fetch(API+"/productivity/plugins/external/install",{method:"POST",body:form}));
   setMessage("Plugin package installed. Review its requested permissions and configure any required API key below.");
   await refresh();
  }catch(error){setMessage(errorText(error));}
  finally{setInstalling(false);}
 }
 async function save(id:string){
  const apiKey=keys[id]||"";
  if(!apiKey.trim())return;
  setBusy(id);setMessage("");
  try{
   await request("/productivity/plugins/external/"+encodeURIComponent(id)+"/credentials",{method:"PUT",body:JSON.stringify({api_key:apiKey})});
   setKeys(old=>({...old,[id]:""}));
   setMessage("API key encrypted and saved for this Windows user.");
   await refresh();
  }catch(error){setMessage(errorText(error));}
  finally{setBusy(null);}
 }
 async function remove(id:string){
  setBusy(id);setMessage("");
  try{await request("/productivity/plugins/external/"+encodeURIComponent(id)+"/credentials",{method:"DELETE"});setMessage("Saved API key removed.");await refresh();}
  catch(error){setMessage(errorText(error));}
  finally{setBusy(null);}
 }
 return <section className="productivity-form">
  <div className="productivity-form-row" style={{justifyContent:"space-between",alignItems:"center"}}><h3><KeyRound size={17}/> Installed external plugins</h3><label className="secondary-button">{installing?"Installing…":"Install plugin ZIP"}<input type="file" accept=".zip,application/zip" hidden disabled={installing} onChange={event=>{void installPackage(event.target.files?.[0]);event.currentTarget.value="";}}/></label></div>
  <p className="muted small">External plugin packages are declarative at this stage. Add credentials only for plugins that request them; keys are encrypted with Windows DPAPI and are never shown again after saving.</p>
  {message&&<div className="productivity-message" role="status">{message}</div>}
  {!plugins.length&&<p className="muted small">No external plugins installed yet. Install a plugin package to configure its credentials here.</p>}
  <div className="productivity-list">{plugins.map(plugin=>{
   const auth=plugin.manifest?.authentication||{type:"none"};
   return <article className="productivity-item" key={plugin.id}>
    <div style={{flex:1,minWidth:0}}>
     <strong>{plugin.name}</strong>
     <p>{plugin.description}</p>
     <small>{plugin.publisher} · v{plugin.version} · {plugin.enabled?"Enabled":"Disabled"}</small>
     {auth.type==="api_key"&&<div className="productivity-form" style={{marginTop:12}}>
      <p><strong>{auth.provider}</strong> requires {auth.key_name||"an API key"}.</p>
      {auth.help_url&&<a href={auth.help_url} target="_blank" rel="noreferrer">Get an API key <ExternalLink size={12}/></a>}
      <input type="password" autoComplete="off" spellCheck={false} value={keys[plugin.id]||""} onChange={event=>setKeys(old=>({...old,[plugin.id]:event.target.value}))} placeholder={"Enter "+(auth.key_name||"API key")} aria-label={"API key for "+plugin.name}/>
      <div className="inline-actions">
       <button className="primary-button" disabled={busy===plugin.id||!(keys[plugin.id]||"").trim()} onClick={()=>void save(plugin.id)}><ShieldCheck size={14}/> Save securely</button>
       {plugin.credential_configured&&<button className="secondary-button" disabled={busy===plugin.id} onClick={()=>void remove(plugin.id)}><Trash2 size={14}/> Remove key</button>}
       {plugin.credential_configured&&<span className="muted small">Key saved</span>}
      </div>
     </div>}
     {auth.type==="none"&&<p className="muted small">This plugin does not require an API key.</p>}
     {auth.type==="oauth"&&<p className="muted small">This plugin requires account authorisation; OAuth setup is not available yet.</p>}
    </div>
   </article>;
  })}</div>
 </section>;
}
