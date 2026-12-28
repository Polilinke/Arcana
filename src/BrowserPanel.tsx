import { useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { ArrowUpRight, Download, Globe, ShieldCheck, Sparkles, Bookmark, History } from "lucide-react";
export default function BrowserPanel() {
 const [message,setMessage]=useState(""),[opening,setOpening]=useState(false);
 async function openBrowser(){setOpening(true);setMessage("");try{await invoke("open_browser_window",{url:"https://www.bing.com"});setMessage("Arcana Browser opened.");}catch(error){setMessage(String(error));}finally{setOpening(false);}}
 return <section className="content-page browser-home">
  <div className="page-title"><div><span className="eyebrow">WEB WORKSPACE</span><h1>Arcana Browser</h1><p>A dedicated browser window built into Arcana, powered by Windows WebView2.</p></div><button className="primary-button" onClick={()=>void openBrowser()} disabled={opening}><Globe size={15}/>{opening?"Opening…":"Open browser"}<ArrowUpRight size={14}/></button></div>
  <div className="settings-card browser-intro"><div className="browser-intro-icon"><Globe size={26}/></div><div><span className="eyebrow">BROWSER WORKSPACE</span><h2>Your web, inside Arcana.</h2><p>Use independent tabs, save bookmarks, revisit browsing history and manage website downloads. Private tabs and clear-site-data controls are built into the browser.</p></div></div>
  <div className="browser-feature-grid">
   <article className="settings-card browser-feature"><Bookmark size={19}/><strong>Bookmarks & history</strong><p>Keep a local reading trail and save pages you want to return to. Private-tab visits are excluded from history.</p></article>
   <article className="settings-card browser-feature"><Download size={19}/><strong>Download manager</strong><p>See downloaded file names, status and save locations. Clearing the list does not delete your files.</p></article>
   <article className="settings-card browser-feature"><ShieldCheck size={19}/><strong>Privacy controls</strong><p>Open private tabs, clear history and reset persistent cookies, cache and site storage. Website permissions are denied by default.</p></article>
   <article className="settings-card browser-feature"><Sparkles size={19}/><strong>AI later</strong><p>AI page understanding and autonomous website actions are intentionally deferred until the browser foundation is reliable.</p></article>
  </div>
  {message&&<p className="muted small" role="status">{message}</p>}
 </section>;
}
