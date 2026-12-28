import { useEffect,useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import { ArrowLeft,ArrowRight,Globe,Home,LockKeyhole,RotateCw,Search } from "lucide-react";
import "./browser.css";
const HOME="https://www.bing.com";
function resolveAddress(value:string){const input=value.trim();if(!input)return HOME;if(/\s/.test(input))return \`https://www.bing.com/search?q=\${encodeURIComponent(input)}\`;const candidate=/^[a-z][a-z0-9+.-]*:\/\//i.test(input)?input:\`https://\${input}\`;try{const parsed=new URL(candidate);if(parsed.protocol==="http:"||parsed.protocol==="https:")return parsed.href;}catch{/* Search malformed address text instead. */}return \`https://www.bing.com/search?q=\${encodeURIComponent(input)}\`;}
export default function BrowserWindow(){
 const [address,setAddress]=useState(HOME),[draft,setDraft]=useState(HOME),[loading,setLoading]=useState(false),[error,setError]=useState("");
 useEffect(()=>{let unlisten:(()=>void)|undefined,active=true;void listen<string>("arcana://browser-url",event=>{if(!active)return;setAddress(event.payload);setDraft(event.payload);setLoading(false);setError("");}).then(stop=>{if(active)unlisten=stop;else stop();});return()=>{active=false;unlisten?.();};},[]);
 async function run(action:()=>Promise<unknown>){setLoading(true);setError("");try{await action();}catch(reason){setError(String(reason));setLoading(false);}}
 function navigate(value=draft){const target=resolveAddress(value);setDraft(target);void run(()=>invoke("navigate_browser",{url:target}));}
 return <main className="arcana-browser"><header className="browser-chrome">
  <div className="browser-brand-row"><div className="browser-brand-mark"><Globe size={16}/></div><strong>ARCANA <span>BROWSER</span></strong><div className="browser-tab"><Globe size={13}/><span>New tab</span></div><span className="browser-runtime">WEBVIEW2</span></div>
  <form className="browser-toolbar" onSubmit={event=>{event.preventDefault();navigate();}}>
   <button type="button" className="browser-control" title="Back" aria-label="Back" onClick={()=>void run(()=>invoke("browser_back"))}><ArrowLeft size={17}/></button>
   <button type="button" className="browser-control" title="Forward" aria-label="Forward" onClick={()=>void run(()=>invoke("browser_forward"))}><ArrowRight size={17}/></button>
   <button type="button" className="browser-control" title="Reload" aria-label="Reload" onClick={()=>void run(()=>invoke("browser_reload"))}><RotateCw size={16}/></button>
   <button type="button" className="browser-control" title="Home" aria-label="Home" onClick={()=>navigate(HOME)}><Home size={16}/></button>
   <div className="browser-address-wrap"><LockKeyhole size={14} className="browser-address-lock"/><input value={draft} onChange={event=>setDraft(event.target.value)} onFocus={event=>event.currentTarget.select()} aria-label="Address or search" spellCheck={false} placeholder="Search or enter a website address"/><button type="submit" className="browser-go" aria-label="Go"><Search size={16}/></button></div>
  </form>
  <div className="browser-status-row"><span>{loading?"Loading page…":address.startsWith("https://")?"HTTPS website":"HTTP website"}</span><span className="browser-status-dot"/><span>Navigation protected</span>{error&&<span className="browser-error" role="status">{error}</span>}</div>
 </header><div className="browser-page-underlay" aria-hidden="true"><div className="browser-loading-line"/></div></main>;
}
