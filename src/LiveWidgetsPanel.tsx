import { useCallback, useEffect, useState } from "react";
import { CloudSun, Pencil, Plus, RefreshCw, Trash2 } from "lucide-react";
import { API, errorText, readJson } from "./service";

type Source="weather"|"air_quality"|"forecast"|"exchange"|"world_clock";
type Widget={id:string;title:string;source:Source;lat:number;lon:number;base:string;timezone:string;interval_seconds:number;size:"small"|"wide";position:number};
const call=async(path:string,init?:RequestInit)=>readJson(await fetch(API+path,init));
const sourceLabels:Record<Source,string>={weather:"Current weather",air_quality:"Air quality",forecast:"5-day forecast",exchange:"Exchange rates",world_clock:"World clock"};
const endpoint=(w:Widget)=>w.source==="weather"?`/productivity/weather?lat=${w.lat}&lon=${w.lon}`:w.source==="air_quality"?`/productivity/live/air-quality?lat=${w.lat}&lon=${w.lon}`:w.source==="forecast"?`/productivity/live/forecast?lat=${w.lat}&lon=${w.lon}`:w.source==="exchange"?`/productivity/live/exchange?base=${w.base}`:"";

export default function LiveWidgetsPanel(){
 const [widgets,setWidgets]=useState<Widget[]>([]),[data,setData]=useState<Record<string,any>>({});
 const [title,setTitle]=useState("Bengaluru weather"),[source,setSource]=useState<Source>("weather");
 const [lat,setLat]=useState("12.9716"),[lon,setLon]=useState("77.5946");
 const [base,setBase]=useState("INR"),[timezone,setTimezone]=useState("Asia/Kolkata");
 const [interval,setIntervalValue]=useState("300"),[size,setSize]=useState<"small"|"wide">("small");
 const [message,setMessage]=useState(""),[busy,setBusy]=useState(false),[now,setNow]=useState(Date.now()),[editingId,setEditingId]=useState<string|null>(null);

 const refreshOne=useCallback(async(w:Widget)=>{
   if(w.source==="world_clock"){setData(old=>({...old,[w.id]:{local:true}}));return;}
   try{const result=await call(endpoint(w));setData(old=>({...old,[w.id]:{...result,updated_at:Date.now()}}));}
   catch(e){setData(old=>({...old,[w.id]:{error:errorText(e)}}));}
 },[]);
 const refreshAll=useCallback(async()=>{await Promise.all(widgets.map(refreshOne));},[widgets,refreshOne]);

 useEffect(()=>{let stopped=false;call("/productivity/widgets/dynamic").then(result=>{if(!stopped)setWidgets(result.items||[]);}).catch(e=>setMessage(errorText(e)));return()=>{stopped=true;};},[]);
 useEffect(()=>{if(!widgets.length)return;let stopped=false;const run=async()=>{for(const w of widgets){if(stopped)break;await refreshOne(w);}};void run();const timers=widgets.filter(w=>w.source!=="world_clock").map(w=>window.setInterval(()=>void refreshOne(w),Math.max(60,w.interval_seconds||300)*1000));return()=>{stopped=true;timers.forEach(clearInterval);};},[widgets,refreshOne]);
 useEffect(()=>{const timer=window.setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(timer);},[]);

 async function addWidget(){
   if(!title.trim())return;setBusy(true);setMessage("");
   try{const payload={title,source,lat:Number(lat),lon:Number(lon),base,timezone,interval_seconds:Number(interval),size};
   const result=await call(editingId?"/productivity/widgets/dynamic/"+encodeURIComponent(editingId):"/productivity/widgets/dynamic",{method:editingId?"PUT":"POST",headers:{"content-type":"application/json"},body:JSON.stringify(payload)});
   setWidgets(old=>editingId?old.map(item=>item.id===editingId?{...item,...result}:item):[...old,result]);
   setEditingId(null);setTitle("");setMessage(editingId?"Live widget updated.":"Live widget added.");}
   catch(e){setMessage(errorText(e));}finally{setBusy(false);}
 }
 async function removeWidget(id:string){try{await call("/productivity/widgets/dynamic/"+encodeURIComponent(id),{method:"DELETE"});setWidgets(old=>old.filter(w=>w.id!==id));if(editingId===id)setEditingId(null);setData(old=>{const copy={...old};delete copy[id];return copy;});setMessage("Widget removed.");}catch(e){setMessage(errorText(e));}}
 function editWidget(w:Widget){
   setEditingId(w.id);setTitle(w.title);setSource(w.source);setLat(String(w.lat));setLon(String(w.lon));
   setBase(w.base);setTimezone(w.timezone);setIntervalValue(String(w.interval_seconds));setSize(w.size);
   setMessage("Editing "+w.title+". Save changes below.");
 }
 function render(w:Widget){
   const d=data[w.id];if(!d)return <p className="muted small">Loading live data…</p>;if(d.error)return <p className="muted small">{d.error}</p>;
   if(w.source==="weather")return <div className="live-weather"><strong>{d.current?.temperature_2m??"—"}{d.units?.temperature_2m||"°"}</strong><span>Feels like {d.current?.apparent_temperature??"—"}{d.units?.apparent_temperature||"°"} · Humidity {d.current?.relative_humidity_2m??"—"}%</span><span>Wind {d.current?.wind_speed_10m??"—"} {d.units?.wind_speed_10m||"km/h"}</span></div>;
   if(w.source==="air_quality")return <div className="live-metrics"><div><strong>{d.current?.us_aqi??"—"}</strong><small>US AQI</small></div><div><strong>{d.current?.pm2_5??"—"}</strong><small>PM2.5 {d.units?.pm2_5||"µg/m³"}</small></div><div><strong>{d.current?.pm10??"—"}</strong><small>PM10 {d.units?.pm10||"µg/m³"}</small></div></div>;
   if(w.source==="forecast")return <div className="live-forecast">{(d.daily?.time||[]).map((day:string,i:number)=><div key={day}><strong>{new Date(day+"T12:00:00").toLocaleDateString([],{weekday:"short"})}</strong><span>{d.daily.temperature_2m_max?.[i]}° / {d.daily.temperature_2m_min?.[i]}°</span><small>Rain {d.daily.precipitation_probability_max?.[i]??0}%</small></div>)}</div>;
   if(w.source==="exchange")return <div className="live-metrics">{Object.entries(d.rates||{}).map(([currency,value])=><div key={currency}><strong>{Number(value).toFixed(2)}</strong><small>{currency} per {d.base}</small></div>)}</div>;
   try{return <div className="live-clock"><strong>{new Intl.DateTimeFormat(undefined,{hour:"2-digit",minute:"2-digit",second:"2-digit",timeZone:w.timezone}).format(now)}</strong><span>{new Intl.DateTimeFormat(undefined,{weekday:"long",day:"numeric",month:"long",timeZone:w.timezone}).format(now)}</span><small>{w.timezone}</small></div>;}catch{return <p className="muted small">Invalid time zone. Edit the widget settings.</p>;}
 }

 return <section className="content-page live-widgets-page">
  <div className="page-title"><div><span className="eyebrow">LIVE DATA & WIDGET STUDIO</span><h1>Widgets</h1><p>Build a dashboard from safe, configurable data sources. Widgets refresh independently and never execute custom scripts.</p></div><button className="secondary-button" onClick={()=>void refreshAll()}><RefreshCw size={15}/> Refresh all</button></div>
  {message&&<p className="productivity-message" role="status">{message}</p>}
  <div className="live-widget-grid">{widgets.map(w=><article className={`live-widget-card ${w.size==="wide"?"wide":""}`} key={w.id}><header><div><span className="eyebrow">{sourceLabels[w.source]}</span><h2>{w.title}</h2></div><div className="live-widget-actions"><button className="icon-button" title="Edit widget" onClick={()=>editWidget(w)}><Pencil size={14}/></button><button className="icon-button" title="Refresh" onClick={()=>void refreshOne(w)}><RefreshCw size={14}/></button><button className="icon-button" title="Remove widget" onClick={()=>void removeWidget(w.id)}><Trash2 size={14}/></button></div></header>{render(w)}<footer>Updates every {w.source==="world_clock"?"second":Math.round(w.interval_seconds/60)+" min"}{data[w.id]?.updated_at? " · Updated "+new Date(data[w.id].updated_at).toLocaleTimeString(): ""}</footer></article>)}
    {!widgets.length&&<div className="empty-state">No live widgets yet. Add your first one below.</div>}
  </div>
  <div className="settings-card live-widget-builder"><h2><Plus size={17}/> Create a widget</h2><div className="live-widget-form">
    <label>Widget title<input value={title} onChange={e=>setTitle(e.target.value)} maxLength={80}/></label>
    <label>Data source<select value={source} onChange={e=>setSource(e.target.value as Source)}>{Object.entries(sourceLabels).map(([key,label])=><option value={key} key={key}>{label}</option>)}</select></label>
    {source!=="exchange"&&source!=="world_clock"&&<><label>Latitude<input value={lat} onChange={e=>setLat(e.target.value)} inputMode="decimal"/></label><label>Longitude<input value={lon} onChange={e=>setLon(e.target.value)} inputMode="decimal"/></label></>}
    {source==="exchange"&&<label>Base currency<select value={base} onChange={e=>setBase(e.target.value)}>{["INR","USD","EUR","GBP","JPY"].map(x=><option key={x}>{x}</option>)}</select></label>}
    {source==="world_clock"&&<label>Time zone<input value={timezone} onChange={e=>setTimezone(e.target.value)} placeholder="Asia/Kolkata"/></label>}
    {source!=="world_clock"&&<label>Refresh interval<select value={interval} onChange={e=>setIntervalValue(e.target.value)}><option value="60">1 minute</option><option value="300">5 minutes</option><option value="900">15 minutes</option><option value="3600">1 hour</option></select></label>}
    <label>Card size<select value={size} onChange={e=>setSize(e.target.value as "small"|"wide")}><option value="small">Compact</option><option value="wide">Wide</option></select></label>
  </div><div className="live-widget-form-actions"><button className="primary-button" disabled={busy||!title.trim()} onClick={()=>void addWidget()}>{busy?(editingId?"Saving…":"Adding…"):(editingId?"Save changes":"Add widget")}</button>{editingId&&<button className="secondary-button" onClick={()=>{setEditingId(null);setTitle("");setMessage("Edit cancelled.");}}>Cancel</button>}</div></div>
  <p className="muted small live-widget-disclaimer"><CloudSun size={13}/> Weather and air quality use Open-Meteo; exchange rates use Frankfurter. Data is informational and may be delayed or unavailable. Air-quality readings are not medical advice.</p>
 </section>;
}
