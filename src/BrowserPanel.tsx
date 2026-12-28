import { useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { ArrowUpRight, Globe, ShieldCheck, Sparkles } from "lucide-react";
export default function BrowserPanel() {
 const [message,setMessage]=useState(""),[opening,setOpening]=useState(false);
 async function openBrowser(){setOpening(true);setMessage("");try{await invoke("open_browser_window",{url:"https://www.bing.com"});setMessage("Arcana Browser opened.");}catch(error){setMessage(String(error));}finally{setOpening(false);}}
 return <section className="content-page browser-home">
  <div className="page-title"><div><span className="eyebrow">WEB WORKSPACE</span><h1>Arcana Browser</h1><p>A dedicated browser window built into Arcana, powered by the Windows WebView2 runtime.</p></div><button className="primary-button" onClick={()=>void openBrowser()} disabled={opening}><Globe size={15}/>{opening?"Opening…":"Open browser"}<ArrowUpRight size={14}/></button></div>
  <div className="settings-card browser-intro"><div className="browser-intro-icon"><Globe size={26}/></div><div><span className="eyebrow">FIRST MILESTONE</span><h2>Your web, inside Arcana.</h2><p>Open a separate browser window, search the web, visit HTTPS websites and use familiar back, forward and reload controls. It uses the WebView2 runtime already present on supported Windows installations rather than bundling a second browser engine.</p></div></div>
  <div className="browser-feature-grid"><article className="settings-card browser-feature"><ShieldCheck size={19}/><strong>Native navigation checks</strong><p>Only ordinary HTTP and HTTPS website addresses are accepted by the native browser controller.</p></article><article className="settings-card browser-feature"><Sparkles size={19}/><strong>Designed for Arcana AI</strong><p>The browser is being built as a first-party subsystem so page understanding and research actions can be added safely.</p></article></div>
  <div className="browser-roadmap-note"><strong>What's next</strong><p>This first version is single-tab. Independent tabs, bookmarks, history, downloads, privacy controls and AI-assisted browsing are later milestones. Website actions will require clear user confirmation.</p></div>
  {message&&<p className="muted small" role="status">{message}</p>}
 </section>;
}
