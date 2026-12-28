import { useCallback, useEffect, useMemo, useState, useRef } from "react";
import { API, errorText, readJson } from "./service";
import { CalendarDays, Check, ChevronRight, Clock3, LayoutDashboard, ListTodo, NotebookPen, Plus, Plug, Play, Search, Settings2, Sparkles, Trash2, Calculator, Bell, GripVertical } from "lucide-react";

type Tab="Dashboard"|"Tasks"|"Calendar"|"Reminders"|"Notes"|"Routines"|"Integrations"|"Tools";
const request=async(path:string,init?:RequestInit)=>readJson(await fetch(API+path,{...init,headers:{"content-type":"application/json",...(init?.headers||{})}}));
const send=(method:string,body?:unknown):RequestInit=>({method,...(body===undefined?{}:{body:JSON.stringify(body)})});
const dateInput=(date=new Date())=>new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16);
const tabs:{id:Tab;label:string;icon:any}[]=[
 {id:"Dashboard",label:"Overview",icon:LayoutDashboard},{id:"Tasks",label:"To-do",icon:ListTodo},
 {id:"Calendar",label:"Calendar",icon:CalendarDays},{id:"Reminders",label:"Reminders",icon:Bell},
 {id:"Notes",label:"Notes",icon:NotebookPen},{id:"Routines",label:"Routines",icon:Sparkles},
 {id:"Integrations",label:"Integrations",icon:Plug},{id:"Tools",label:"Quick tools",icon:Calculator}
];
export default function ProductivityPanel({ initialTab = "Dashboard" }: { initialTab?: Tab } = {}){
 const [tab,setTab]=useState<Tab>(initialTab),[overview,setOverview]=useState<any>(null),[items,setItems]=useState<any[]>([]),[markdownItems,setMarkdownItems]=useState<any[]>([]);
 const [message,setMessage]=useState(""),[busy,setBusy]=useState(false),[query,setQuery]=useState("");
 const [integrationCredentials,setIntegrationCredentials]=useState<Record<string,string>>({}),[integrationMessage,setIntegrationMessage]=useState(""),[microsoftPending,setMicrosoftPending]=useState(false),[microsoftVerificationUri,setMicrosoftVerificationUri]=useState(""),[microsoftUserCode,setMicrosoftUserCode]=useState("");
 const [title,setTitle]=useState(""),[details,setDetails]=useState(""),[due,setDue]=useState(dateInput(new Date(Date.now()+3600000)));
 const [priority,setPriority]=useState("normal"),[noteBody,setNoteBody]=useState(""),[noteId,setNoteId]=useState<string|null>(null);
 const [eventStart,setEventStart]=useState(dateInput()),[eventEnd,setEventEnd]=useState(""),[eventRecurrence,setEventRecurrence]=useState("none");
 const [routineRecurrence,setRoutineRecurrence]=useState("none");
 const [routineWeekdays,setRoutineWeekdays]=useState<number[]>([]);
 const [routineStart,setRoutineStart]=useState("");
 const [routineEnd,setRoutineEnd]=useState("");
 const [routineMinTasks,setRoutineMinTasks]=useState(0);
 const [routineNeedsReminder,setRoutineNeedsReminder]=useState(false);
 const [routineSteps,setRoutineSteps]=useState<any[]>([{action:"open_workspace",arguments:{workspace:"Tasks"}}]);
 const [calc,setCalc]=useState("12 * (8 + 4)"),[calcResult,setCalcResult]=useState<any>(null);
 const [translateText,setTranslateText]=useState(""),[language,setLanguage]=useState("English"),[translation,setTranslation]=useState("");
 const [researchQuery,setResearchQuery]=useState(""),[researchResults,setResearchResults]=useState<any[]>([]),[toolMode,setToolMode]=useState("calculator"),[searchSummary,setSearchSummary]=useState("");
 const notified=useRef(new Set<string>());
 const [widgets,setWidgets]=useState<any[]>([]),[studySeconds,setStudySeconds]=useState(0),[schedules,setSchedules]=useState<any[]>([]);
 const [studySubject,setStudySubject]=useState("General study"),[studySessionId,setStudySessionId]=useState<string|null>(null),[studyPlannedSeconds,setStudyPlannedSeconds]=useState(0);
 const [widgetTitle,setWidgetTitle]=useState(""),[widgetContent,setWidgetContent]=useState("");
 const [systemStatus,setSystemStatus]=useState<any>(null),[weatherInfo,setWeatherInfo]=useState<any>(null),[draggedWidget,setDraggedWidget]=useState<string|null>(null);
 const refresh=useCallback(async()=>{
   try{const data=await request("/productivity/overview");setOverview(data);setWidgets(data.widgets||[]);
     if(tab==="Dashboard"){try{setSystemStatus(await request("/windows/system"));}catch{/* telemetry can be unavailable on unsupported systems */}}
     if(tab==="Tasks"){
       setItems((await request("/productivity/todos")).items);
       try{setMarkdownItems((await request("/productivity/todos/markdown")).items||[]);}catch{setMarkdownItems([]);}
     }
     else if(tab==="Calendar")setItems((await request("/productivity/calendar")).items);
     else if(tab==="Reminders")setItems((await request("/productivity/reminders")).items);
     else if(tab==="Notes")setItems((await request("/productivity/notes?q="+encodeURIComponent(query))).items);
     else if(tab==="Routines"){const [routines,scheduled]=await Promise.all([request("/productivity/routines"),request("/productivity/schedules")]);setItems(routines.items);setSchedules(scheduled.items||[]);}
     else if(tab==="Integrations"){const [catalog,status]=await Promise.all([request("/productivity/integrations"),request("/productivity/integrations/status")]);setItems((catalog.items||[]).map((item:any)=>({...item,...(status.items?.[item.id]||{})})));}
     else if(tab==="Tools")setItems((await request("/productivity/runs")).items);
   }catch(e){setMessage(errorText(e));}
 },[tab,query]);
 useEffect(()=>{void refresh();},[refresh]);
 useEffect(()=>{if(studySeconds<=0)return;const timer=window.setInterval(()=>setStudySeconds(value=>Math.max(0,value-1)),1000);return()=>window.clearInterval(timer);},[studySeconds>0]);
 async function finishStudySession(completed:boolean){
   const id=studySessionId;if(!id)return;
   setStudySessionId(null);
   const elapsed=Math.max(0,studyPlannedSeconds-studySeconds);
   try{await request("/productivity/study-sessions/"+id,send("PATCH",{actual_seconds:elapsed,completed}));}
   catch(e){setMessage(errorText(e));}
 }
 useEffect(()=>{if(studySeconds===0&&studySessionId)void finishStudySession(true);},[studySeconds,studySessionId]);

 useEffect(()=>{
   if(tab!=="Dashboard")return;
   let stopped=false;
   const update=async()=>{try{const value=await request("/windows/system");if(!stopped)setSystemStatus(value);}catch{/* system telemetry is optional */}};
   void update();const timer=window.setInterval(()=>void update(),15000);
   return()=>{stopped=true;window.clearInterval(timer);};
 },[tab]);
 useEffect(()=>{
   if(tab!=="Dashboard")return;
   let stopped=false;
   const update=async()=>{
     try{
       const raw=localStorage.getItem("arcana.weather.location");
       if(!raw)return;
       const location=JSON.parse(raw);
       const data=await request("/productivity/weather?lat="+encodeURIComponent(location.lat)+"&lon="+encodeURIComponent(location.lon));
       if(!stopped)setWeatherInfo(data);
     }catch{/* weather is opt-in and network-dependent */}
   };
   void update();const timer=window.setInterval(()=>void update(),900000);
   return()=>{stopped=true;window.clearInterval(timer);};
 },[tab]);
 useEffect(()=>{if(tab!=="Reminders")return;let stopped=false;const check=async()=>{try{const data=await request("/productivity/reminders");if(stopped||typeof Notification==="undefined"||Notification.permission!=="granted")return;for(const item of data.due||[]){if(!notified.current.has(item.id)){notified.current.add(item.id);new Notification("Arcana reminder",{body:item.title});void request("/productivity/reminders/"+item.id+"/notified",send("POST")).catch(()=>undefined);}}}catch{/* service may be starting */}};void check();const timer=window.setInterval(()=>void check(),30000);return()=>{stopped=true;window.clearInterval(timer);};},[tab]);
 const visibleWidgets=useMemo(()=>widgets.filter(w=>w.visible),[widgets]);
 async function act(fn:()=>Promise<any>,success:string){setBusy(true);setMessage("");try{const result=await fn();setMessage(result?.skipped?`Routine skipped: ${(result.reasons||[]).join(" ")}`:success);await refresh();}catch(e){setMessage(errorText(e));}finally{setBusy(false);}}
 async function connectOfficialIntegration(id:string){
   setIntegrationMessage("");
   try{
     if(id.startsWith("google.")){await request("/google/connect",send("POST"));setIntegrationMessage("Google account connected.");}
     else if(id.startsWith("microsoft.")){const result=await request("/microsoft/connect",send("POST"));setMicrosoftPending(true);setMicrosoftVerificationUri(result.verification_uri);setMicrosoftUserCode(result.user_code);setIntegrationMessage(result.message);}
     else {setIntegrationMessage("This integration uses its provider-specific connection flow.");}
     await refresh();
   }catch(e){setIntegrationMessage(errorText(e));}
 }
 async function completeMicrosoftConnection(){
   try{await request("/microsoft/complete",send("POST"));setMicrosoftPending(false);setMicrosoftVerificationUri("");setMicrosoftUserCode("");setIntegrationMessage("Microsoft account connected.");await refresh();}
   catch(e){setIntegrationMessage(errorText(e));}
 }
 async function disconnectOfficialAccount(id:string){
   try{
     if(id.startsWith("google."))await request("/google/disconnect",send("POST"));
     else if(id.startsWith("microsoft."))await request("/microsoft/disconnect",send("POST"));
     else if(id==="lastfm")await request("/music/lastfm/disconnect",{method:"DELETE"});
     setIntegrationMessage("Account disconnected.");await refresh();
   }catch(e){setIntegrationMessage(errorText(e));}
 }
 async function saveIntegrationCredential(id:string){
   const credential=integrationCredentials[id]||"";
   if(!credential.trim())return;
   try{const result=await request("/productivity/integrations/credentials/"+id,send("POST",{credential}));setIntegrationCredentials(value=>({...value,[id]:""}));setIntegrationMessage((result.account?result.account+" · ":"")+"Connected successfully.");await refresh();}
   catch(e){setIntegrationMessage(errorText(e));}
 }
 async function disconnectIntegrationCredential(id:string){
   try{await request("/productivity/integrations/credentials/"+id,{method:"DELETE"});setIntegrationMessage("Disconnected.");await refresh();}
   catch(e){setIntegrationMessage(errorText(e));}
 }
 async function importLocalFile(file:File|undefined,endpoint:string,kind:string){
  if(!file)return;
  setBusy(true);setMessage("");
  try{
    const form=new FormData();form.append("file",file);
    const response=await fetch(API+endpoint,{method:"POST",body:form});
    const result=await readJson(response);
    setMessage(kind==="ics"?`Imported ${result.events_imported} calendar event(s).`:`Imported ${result.filename}.`);
    await refresh();
  }catch(error){setMessage(errorText(error));}
  finally{setBusy(false);}
 }
 async function addTodo(){if(!title.trim())return;await act(async()=>{await request("/productivity/todos",send("POST",{title,details,priority,due_at:due?new Date(due).toISOString():null}));setTitle("");setDetails("");},"Task added.");}
 async function addEvent(){if(!title.trim())return;await act(async()=>{await request("/productivity/calendar",send("POST",{title,details,start_at:new Date(eventStart).toISOString(),end_at:eventEnd?new Date(eventEnd).toISOString():null,recurrence:eventRecurrence}));setTitle("");setDetails("");},"Event saved.");}
 async function addReminder(){if(!title.trim())return;await act(async()=>{await request("/productivity/reminders",send("POST",{title,details,due_at:new Date(due).toISOString()}));setTitle("");setDetails("");},"Reminder created.");}
 async function saveNote(){if(!title.trim())return;await act(async()=>{const body={title,body:noteBody,tags:[]};if(noteId)await request("/productivity/notes/"+noteId,send("PUT",body));else await request("/productivity/notes",send("POST",body));setTitle("");setNoteBody("");setNoteId(null);},"Note saved.");}
 async function saveRoutine(){
  if(!title.trim())return;
  const conditions:any[]=[];
  if(routineWeekdays.length)conditions.push({type:"weekday",days:routineWeekdays});
  if(routineStart&&routineEnd)conditions.push({type:"time_between",start:routineStart,end:routineEnd});
  if(routineMinTasks>0)conditions.push({type:"open_todos_at_least",count:routineMinTasks});
  if(routineNeedsReminder)conditions.push({type:"reminder_due"});
  await act(async()=>{
    await request("/productivity/routines",send("POST",{name:title,description:details,steps:routineSteps,conditions}));
    setTitle("");setDetails("");setRoutineWeekdays([]);setRoutineStart("");setRoutineEnd("");setRoutineMinTasks(0);setRoutineNeedsReminder(false);
  },"Routine saved.");
}
 async function runRoutine(id:string){
  await act(async()=>{
    const result=await request("/productivity/routines/"+id+"/run",send("POST"));
    for(const action of result.results||[]){
      if(action.action==="open_workspace")window.dispatchEvent(new CustomEvent("arcana:workspace",{detail:action.arguments.workspace}));
      if(action.action==="show_notification")setMessage(action.arguments.message||"Routine complete.");
      if(action.action==="start_study_timer"){
        const minutes=Math.max(1,Number(action.arguments.minutes||25));
        if(studySessionId)await finishStudySession(false);
        const session=await request("/productivity/study-sessions",send("POST",{subject:studySubject,planned_minutes:minutes}));
        setStudyPlannedSeconds(minutes*60);setStudySeconds(minutes*60);setStudySessionId(session.id);
      }
    }
    return result;
  },"Routine executed.");
}
 async function saveWidgets(next:any[]){setWidgets(next);try{await request("/productivity/widgets",send("PUT",next.map(w=>({id:w.id,visible:!!w.visible,position:w.position,title:w.title}))));setMessage("Dashboard layout saved.");}catch(e){setMessage(errorText(e));}}
 async function calculate(){try{setCalcResult(await request("/productivity/calculate?expression="+encodeURIComponent(calc)));}catch(e){setCalcResult({error:errorText(e)});}}
 async function translate(){setBusy(true);try{const data=await request("/productivity/translate",send("POST",{text:translateText,target_language:language}));setTranslation(data.translation);setMessage("Translation complete. Text was sent to your configured AI provider.");}catch(e){setMessage(errorText(e));}finally{setBusy(false);}}
 async function searchWeb(){setBusy(true);try{const data=await request("/productivity/search?query="+encodeURIComponent(researchQuery));setResearchResults(data.items||[]);setMessage("Search results loaded from "+data.provider+".");}catch(e){setMessage(errorText(e));}finally{setBusy(false);}}
 async function summariseSearch(){setBusy(true);try{const data=await request("/productivity/search/summarise",send("POST",{query:researchQuery,items:researchResults}));setSearchSummary(data.summary);}catch(e){setMessage(errorText(e));}finally{setBusy(false);}}
 async function scheduleRoutine(id:string){await act(()=>request("/productivity/routines/"+id+"/schedule",send("POST",{run_at:new Date(due).toISOString(),recurrence:routineRecurrence})),"Routine scheduled.");}
 const heading=tab==="Dashboard"?"Your day, at a glance":tab==="Tools"?"Quick tools":tab;
 return <section className="content-page productivity-page">
  <div className="page-title"><div><span className="eyebrow">ARCANA WORKSPACE</span><h1>{heading}</h1><p>Your personal workspace. Local data stays on this device unless you connect an external provider.</p></div>
   <button className="secondary-button" onClick={()=>void refresh()}><Clock3 size={15}/> Refresh</button></div>
  <div className="productivity-tabs">{tabs.map(t=>{const Icon=t.icon;return <button key={t.id} className={tab===t.id?"selected":""} onClick={()=>{setTab(t.id);setTitle("");setDetails("");}}><Icon size={15}/>{t.label}</button>;})}</div>
  {message&&<div className="productivity-message" role="status">{message}</div>}
  {studySeconds>0&&<div className="productivity-message study-timer"><strong>Study session</strong><span>{Math.floor(studySeconds/60).toString().padStart(2,"0")}:{(studySeconds%60).toString().padStart(2,"0")}</span><button className="text-button" onClick={()=>{void finishStudySession(false);setStudySeconds(0);}}>End timer</button></div>}

  {tab==="Dashboard"&&<div className="productivity-dashboard">
    <div className="productivity-welcome"><div><span className="eyebrow">PERSONAL COMMAND CENTRE</span><h2>Good {new Date().getHours()<12?"morning":new Date().getHours()<18?"afternoon":"evening"}.</h2><p>Here's what's happening across your workspace.</p></div><div className="productivity-clock">{new Date().toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"})}<small>{new Date().toLocaleDateString([],{weekday:"long",day:"numeric",month:"long"})}</small></div></div>
    <div className="productivity-widget-grid">{visibleWidgets.map(w=><article className="productivity-widget" key={w.id} draggable onDragStart={()=>setDraggedWidget(w.id)} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(!draggedWidget||draggedWidget===w.id)return;setWidgets(old=>{const ordered=[...old].sort((a,b)=>a.position-b.position);const from=ordered.findIndex(x=>x.id===draggedWidget),to=ordered.findIndex(x=>x.id===w.id);if(from<0||to<0)return old;const [moved]=ordered.splice(from,1);ordered.splice(to,0,moved);return ordered.map((x,i)=>({...x,position:i}));});setDraggedWidget(null);}} onDragEnd={()=>setDraggedWidget(null)}><div className="productivity-widget-head"><strong>{w.title}</strong><button className="icon-button" onClick={()=>{if(w.kind==="weather")window.dispatchEvent(new CustomEvent("arcana:workspace",{detail:"Advanced"}));else if(w.kind==="system")window.dispatchEvent(new CustomEvent("arcana:workspace",{detail:"System"}));else setTab(w.kind==="todos"?"Tasks":w.kind==="calendar"?"Calendar":w.kind==="reminders"?"Reminders":"Notes");}}><ChevronRight size={15}/></button></div>
      {w.kind==="clock"?<div className="widget-clock">{new Date().toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"})}</div>
      :w.kind==="todos"?overview?.todos?.slice(0,4).map((x:any)=><div className="widget-line" key={x.id}>{x.title}<small>{x.priority}</small></div>)
      :w.kind==="calendar"?overview?.events?.slice(0,3).map((x:any)=><div className="widget-line" key={x.id}>{x.title}<small>{new Date(x.start_at).toLocaleString()}</small></div>)
      :w.kind==="reminders"?overview?.reminders?.slice(0,3).map((x:any)=><div className="widget-line" key={x.id}>{x.title}<small>{new Date(x.due_at).toLocaleString()}</small></div>)
      :w.kind==="notes"?overview?.notes?.slice(0,3).map((x:any)=><div className="widget-line" key={x.id}>{x.title}<small>{new Date(x.updated_at).toLocaleDateString()}</small></div>)
      :w.kind==="weather"?weatherInfo?.current?<div className="widget-weather"><strong>{weatherInfo.current.temperature_2m}{weatherInfo.units?.temperature_2m}</strong><small>Feels like {weatherInfo.current.apparent_temperature}{weatherInfo.units?.apparent_temperature} · Humidity {weatherInfo.current.relative_humidity_2m}%</small></div>:<div className="widget-line">Set coordinates in Advanced to enable local weather.</div>
      :w.kind==="custom"?<div className="widget-line">{JSON.parse(w.config||"{}").content||"Your custom widget."}</div>
      :<div className="widget-system"><span>CPU <strong>{systemStatus?.cpu_percent??"—"}%</strong></span><span>RAM <strong>{systemStatus?.memory?.percent??"—"}%</strong></span><span>Battery <strong>{systemStatus?.battery?.percent??"—"}%</strong></span></div>}
      </article>)}</div>
    <details className="productivity-customise"><summary><Settings2 size={15}/> Customise dashboard</summary><p>Drag widgets to reorder them, or use the position controls below. Weather uses the coordinates set in Advanced.</p>
      {widgets.map((w,i)=><div className="widget-config" key={w.id}><GripVertical size={14}/><input value={w.title} aria-label="Widget title" onChange={e=>setWidgets(old=>old.map(x=>x.id===w.id?{...x,title:e.target.value}:x))}/><label><input type="checkbox" checked={!!w.visible} onChange={e=>setWidgets(old=>old.map(x=>x.id===w.id?{...x,visible:e.target.checked}:x))}/> Visible</label><button className="icon-button" onClick={()=>setWidgets(old=>old.map(x=>x.id===w.id?{...x,position:Math.max(0,x.position-1)}:x))}>↑</button><button className="icon-button" onClick={()=>setWidgets(old=>old.map(x=>x.id===w.id?{...x,position:x.position+1}:x))}>↓</button></div>)}
      <div className="widget-config widget-add"><input value={widgetTitle} onChange={e=>setWidgetTitle(e.target.value)} placeholder="New widget title"/><input value={widgetContent} onChange={e=>setWidgetContent(e.target.value)} placeholder="Widget text"/><button className="secondary-button" disabled={!widgetTitle.trim()||!widgetContent.trim()} onClick={()=>void act(async()=>{await request("/productivity/widgets",send("POST",{title:widgetTitle,content:widgetContent}));setWidgetTitle("");setWidgetContent("");},"Custom widget added.")}><Plus size={14}/> Add widget</button></div><button className="primary-button" onClick={()=>void saveWidgets([...widgets].sort((a,b)=>a.position-b.position))}>Save layout</button>
    </details>
  </div>}
  {tab==="Tasks"&&<><div className="productivity-form"><h3><Plus size={17}/> Add a task</h3><input value={title} onChange={e=>setTitle(e.target.value)} placeholder="What needs doing?"/><textarea value={details} onChange={e=>setDetails(e.target.value)} placeholder="Details (optional)"/><div className="productivity-form-row"><select value={priority} onChange={e=>setPriority(e.target.value)}><option value="low">Low priority</option><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option></select><input type="datetime-local" value={due} onChange={e=>setDue(e.target.value)}/><button className="primary-button" disabled={busy||!title.trim()} onClick={()=>void addTodo()}>Add task</button></div></div><div className="productivity-list">{items.map(x=><article className="productivity-item" key={x.id}><button className={"todo-check "+(x.status==="done"?"checked":"")} onClick={()=>void act(()=>request("/productivity/todos/"+x.id,send("PATCH",{status:x.status==="done"?"open":"done"})),"Task updated.")}><Check size={14}/></button><div><strong className={x.status==="done"?"done-text":""}>{x.title}</strong><p>{x.details||"No details"} · {x.priority}{x.due_at?" · "+new Date(x.due_at).toLocaleString():""}</p></div><button className="icon-button danger-hover" onClick={()=>void act(()=>request("/productivity/todos/"+x.id,{method:"DELETE"}),"Task deleted.")}><Trash2 size={15}/></button></article>)}{!items.length&&<p className="muted">No tasks yet. Add one above.</p>}</div><div className="productivity-form"><h3>Markdown task list plugin</h3><p className="muted small">Import a .md checklist. Tasks are read-only here; edit the source file to change them.</p><label className="secondary-button">Import Markdown file<input type="file" accept=".md,text/markdown" hidden onChange={e=>{void importLocalFile(e.target.files?.[0],"/productivity/todos/markdown/import","md");e.currentTarget.value="";}}/></label></div>{markdownItems.length>0&&<div className="productivity-list"><h3 className="group-title">Imported Markdown tasks</h3>{markdownItems.map((x,i)=><article className="productivity-item" key={x.source+":"+i}><Check size={16}/><div><strong className={x.done?"done-text":""}>{x.title}</strong><p>{x.source}{x.due_at?" · Due "+x.due_at:""}</p></div></article>)}</div>}</>}
  {tab==="Calendar"&&<><div className="productivity-form"><h3><Plus size={17}/> Add calendar event</h3><input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Event title"/><textarea value={details} onChange={e=>setDetails(e.target.value)} placeholder="Details (optional)"/><div className="productivity-form-row"><label>Starts <input type="datetime-local" value={eventStart} onChange={e=>setEventStart(e.target.value)}/></label><label>Ends <input type="datetime-local" value={eventEnd} onChange={e=>setEventEnd(e.target.value)}/></label><label>Repeat <select value={eventRecurrence} onChange={e=>setEventRecurrence(e.target.value)}><option value="none">Never</option><option value="daily">Daily</option><option value="weekdays">Weekdays</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option></select></label><button className="primary-button" onClick={()=>void addEvent()} disabled={!title.trim()}>Save event</button></div></div><div className="inline-actions"><label className="secondary-button">Import .ics file<input type="file" accept=".ics,text/calendar" hidden onChange={e=>{void importLocalFile(e.target.files?.[0],"/productivity/calendar/import-ics","ics");e.currentTarget.value="";}}/></label><span className="muted small">Imported events are stored locally.</span></div><div className="productivity-list">{items.map(x=><article className="productivity-item" key={x.id}><CalendarDays size={18}/><div><strong>{x.title}</strong><p>{new Date(x.start_at).toLocaleString()} {x.end_at?" – "+new Date(x.end_at).toLocaleTimeString():""} · {x.details}{x.recurrence&&x.recurrence!=="none"?" · Repeats "+x.recurrence:""}{x.source==="ics"?" · Imported from ICS":""}</p></div><button className="icon-button" onClick={()=>void act(()=>request("/productivity/calendar/"+(x.series_id||x.id),{method:"DELETE"}),"Event series deleted.")}><Trash2 size={15}/></button></article>)}</div><p className="muted small">This is Arcana's private local calendar. Google Calendar sync is a separate authorised plugin and needs an authorised account connection.</p></>}
  {tab==="Reminders"&&<><div className="inline-actions"><button className="secondary-button" onClick={()=>{if(typeof Notification!=="undefined")void Notification.requestPermission().then(p=>setMessage(p==="granted"?"Desktop reminders enabled while Arcana is open.":"Notification permission was not granted."));}}>Enable desktop notifications</button><span className="muted small">Due reminders are checked every 30 seconds while this workspace is open.</span></div><div className="productivity-form"><h3><Plus size={17}/> Create reminder</h3><input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Reminder"/><input type="datetime-local" value={due} onChange={e=>setDue(e.target.value)}/><textarea value={details} onChange={e=>setDetails(e.target.value)} placeholder="Additional details"/><button className="primary-button" onClick={()=>void addReminder()} disabled={!title.trim()}>Save reminder</button></div><div className="productivity-list">{items.map(x=><article className="productivity-item" key={x.id}><Bell size={17}/><div><strong>{x.title}</strong><p>{new Date(x.due_at).toLocaleString()} · {x.status}</p></div>{x.status==="pending"&&<button className="secondary-button" onClick={()=>void act(()=>request("/productivity/reminders/"+x.id+"/dismiss",send("POST")),"Reminder dismissed.")}>Dismiss</button>}</article>)}</div><p className="muted small">Reminder records are saved locally. Notifications currently surface while Arcana is running; system-level background delivery when the app is closed still needs a native Windows notification/scheduler integration.</p></>}
  {tab==="Notes"&&<><div className="productivity-form"><h3><NotebookPen size={17}/> {noteId?"Edit note":"New note"}</h3><input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Note title"/><textarea rows={7} value={noteBody} onChange={e=>setNoteBody(e.target.value)} placeholder="Write something…"/><div className="inline-actions"><button className="primary-button" onClick={()=>void saveNote()} disabled={!title.trim()}>Save note</button>{noteId&&<button className="secondary-button" onClick={()=>{setNoteId(null);setTitle("");setNoteBody("");}}>Cancel edit</button>}<input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search notes"/></div></div><div className="productivity-list">{items.map(x=><article className="productivity-item" key={x.id}><NotebookPen size={17}/><div><strong>{x.title}</strong><p>{x.body.slice(0,180)}</p></div><button className="secondary-button" onClick={()=>{setNoteId(x.id);setTitle(x.title);setNoteBody(x.body);}}>Edit</button><button className="icon-button" onClick={()=>void act(()=>request("/productivity/notes/"+x.id,{method:"DELETE"}),"Note deleted.")}><Trash2 size={15}/></button></article>)}</div></>}
  {tab==="Routines"&&<><div className="productivity-form"><h3><Sparkles size={17}/> Build a reusable routine</h3><input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Routine name"/><textarea value={details} onChange={e=>setDetails(e.target.value)} placeholder="What does this routine do?"/><div className="routine-builder">{routineSteps.map((step,i)=><div className="routine-step" key={i}><select value={step.action} onChange={e=>setRoutineSteps(old=>old.map((x,j)=>j===i?{action:e.target.value,arguments:{}}:x))}><option value="open_workspace">Open workspace</option><option value="create_todo">Create a to-do</option><option value="start_study_timer">Start study timer</option><option value="show_notification">Show message</option></select>{step.action==="open_workspace"?<select value={step.arguments.workspace||"Tasks"} onChange={e=>setRoutineSteps(old=>old.map((x,j)=>j===i?{...x,arguments:{workspace:e.target.value}}:x))}>{["Chat","Brain","System","Tasks","Music","Voice","Productivity"].map(x=><option>{x}</option>)}</select>:step.action==="create_todo"?<input placeholder="Task title" value={step.arguments.title||""} onChange={e=>setRoutineSteps(old=>old.map((x,j)=>j===i?{...x,arguments:{title:e.target.value}}:x))}/>:step.action==="start_study_timer"?<input type="number" min="1" max="180" value={step.arguments.minutes||25} onChange={e=>setRoutineSteps(old=>old.map((x,j)=>j===i?{...x,arguments:{minutes:Number(e.target.value)}}:x))}/>:<input placeholder="Message" value={step.arguments.message||""} onChange={e=>setRoutineSteps(old=>old.map((x,j)=>j===i?{...x,arguments:{message:e.target.value}}:x))}/>}<button className="icon-button" onClick={()=>setRoutineSteps(old=>old.filter((_,j)=>j!==i))}><Trash2 size={14}/></button></div>)}</div><div className="routine-conditions">
 <strong>Only run when these conditions are met</strong>
 <label>Allowed weekdays <select multiple value={routineWeekdays.map(String)} onChange={e=>setRoutineWeekdays(Array.from(e.target.selectedOptions).map(o=>Number(o.value)))} aria-label="Allowed weekdays">
  {["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"].map((day,i)=><option key={day} value={i}>{day}</option>)}
 </select><small>Leave empty to allow every day.</small></label>
 <label>Time window <span><input type="time" value={routineStart} onChange={e=>setRoutineStart(e.target.value)}/> to <input type="time" value={routineEnd} onChange={e=>setRoutineEnd(e.target.value)}/></span><small>Set both times, or leave both empty.</small></label>
 <label>Minimum open tasks <input type="number" min="0" max="100" value={routineMinTasks} onChange={e=>setRoutineMinTasks(Math.max(0,Math.min(100,Number(e.target.value))))}/></label>
 <label className="inline-check"><input type="checkbox" checked={routineNeedsReminder} onChange={e=>setRoutineNeedsReminder(e.target.checked)}/> Require a due reminder</label>
 </div>
 <div className="inline-actions"><button className="secondary-button" onClick={()=>setRoutineSteps(old=>[...old,{action:"create_todo",arguments:{title:""}}])}><Plus size={14}/> Add step</button><button className="primary-button" disabled={!title.trim()||!routineSteps.length} onClick={()=>void saveRoutine()}>Save routine</button></div></div><label className="productivity-schedule-picker">Study subject <input value={studySubject} maxLength={100} onChange={e=>setStudySubject(e.target.value)} placeholder="e.g. Biology"/></label><label className="productivity-schedule-picker">Schedule selected routines for <input type="datetime-local" value={due} onChange={e=>setDue(e.target.value)}/> Repeat <select value={routineRecurrence} onChange={e=>setRoutineRecurrence(e.target.value)}><option value="none">Once</option><option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option></select></label><div className="productivity-list">{items.map(x=><article className="productivity-item" key={x.id}><Sparkles size={17}/><div><strong>{x.name}</strong><p>{x.description} · {JSON.parse(x.steps).length} steps{JSON.parse(x.conditions||"[]").length?` · ${JSON.parse(x.conditions||"[]").length} conditions`:""}</p></div><button className="secondary-button" onClick={()=>void scheduleRoutine(x.id)} title="Schedule this task-creation routine for the selected time"><Clock3 size={14}/> Schedule</button><button className="primary-button" onClick={()=>void runRoutine(x.id)}><Play size={14}/> Run</button><button className="icon-button" onClick={()=>void act(()=>request("/productivity/routines/"+x.id,{method:"DELETE"}),"Routine deleted.")}><Trash2 size={15}/></button></article>)}</div><p className="muted small">Routine actions are allow-listed. Creating tasks writes to your local task list; workspace and timer actions are returned to the UI. No shell commands or arbitrary scripts can be stored.</p><h3 className="group-title">Scheduled routine runs</h3><div className="productivity-list">{schedules.map(x=><article className="productivity-item" key={x.id}><Clock3 size={16}/><div><strong>{x.status}</strong><p>{new Date(x.run_at).toLocaleString()}</p></div>{x.status==="scheduled"&&<button className="secondary-button" onClick={()=>void act(()=>request("/productivity/schedules/"+x.id,{method:"DELETE"}),"Schedule cancelled.")}>Cancel</button>}</article>)}{!schedules.length&&<p className="muted small">No scheduled runs.</p>}</div></>}
  {tab==="Integrations"&&<div className="plugin-grid">{integrationMessage&&<p className="muted small">{integrationMessage}</p>}{microsoftPending&&<div className="productivity-item"><a href={microsoftVerificationUri} target="_blank" rel="noreferrer">Open Microsoft sign-in page</a><strong>Enter code: {microsoftUserCode}</strong></div>}{items.map(x=><article className="plugin-card" key={x.id}><div className="plugin-card-icon"><Plug size={18}/></div><div><strong>{x.name}</strong><p>{x.description}</p><small>{x.group} · {x.auth}</small><p className="muted small">{x.free_access}</p>{["notion","discord","github","listenbrainz"].includes(x.id)&&<div className="productivity-form-row"><input type="password" autoComplete="off" placeholder={"Enter "+x.name+" token"} value={integrationCredentials[x.id]||""} onChange={e=>setIntegrationCredentials(value=>({...value,[x.id]:e.target.value}))}/><button className="secondary-button" onClick={()=>void saveIntegrationCredential(x.id)}>Validate & connect</button>{x.connected&&<button className="secondary-button" onClick={()=>void disconnectIntegrationCredential(x.id)}>Disconnect</button>}</div>}{(x.id.startsWith("google.")||x.id.startsWith("microsoft."))&&<div className="productivity-form-row"><button className="secondary-button" onClick={()=>void connectOfficialIntegration(x.id)}>{x.connected?"Reconnect account":"Connect account"}</button>{x.connected&&<button className="secondary-button" onClick={()=>void disconnectOfficialAccount(x.id)}>Disconnect</button>}{x.id.startsWith("microsoft.")&&microsoftPending&&<button className="secondary-button" onClick={()=>void completeMicrosoftConnection()}>I have authorised</button>}</div>}</div><span className={"integration-status "+(x.connected?"available":"planned")}>{x.public?"Public API":x.connected?"Connected":x.configured?"Ready to connect":x.status==="partial"?"Implemented · setup needed":x.status==="existing"?"Existing · setup needed":"Planned"}</span></article>)}<p className="muted small">Public APIs work without an account where supported. Account-based services require provider authorisation. API quotas, free-plan restrictions and provider permissions still apply.</p></div>}
  {tab==="Tools"&&<div className="productivity-form"><div className="productivity-form-row"><button className={toolMode==="calculator"?"primary-button":"secondary-button"} onClick={()=>setToolMode("calculator")}><Calculator size={14}/> Calculator</button><button className={toolMode==="translate"?"primary-button":"secondary-button"} onClick={()=>setToolMode("translate")}>Translate</button><button className={toolMode==="search"?"primary-button":"secondary-button"} onClick={()=>setToolMode("search")}><Search size={14}/> Web search</button></div>
  {toolMode==="calculator"&&<><h3><Calculator size={17}/> Safe calculator</h3><input value={calc} onChange={e=>setCalc(e.target.value)} onKeyDown={e=>{if(e.key==="Enter")void calculate();}} placeholder="e.g. (125 * 4) / 5"/><button className="primary-button" onClick={()=>void calculate()}>Calculate</button>{calcResult&&<div className="calculator-result"><small>{calcResult.expression||calc}</small><strong>{calcResult.error||String(calcResult.result)}</strong></div>}<p className="muted small">Supports basic arithmetic, brackets, powers and modulo. Expressions are parsed safely; arbitrary code is never evaluated.</p></>}
  {toolMode==="translate"&&<><h3>Translate with Arcana's configured AI provider</h3><select value={language} onChange={e=>setLanguage(e.target.value)}>{["English","Hindi","Kannada","Tamil","Telugu","French","German","Spanish","Japanese","Russian","Arabic"].map(x=><option key={x}>{x}</option>)}</select><textarea rows={5} value={translateText} onChange={e=>setTranslateText(e.target.value)} placeholder="Text to translate…"/><button className="primary-button" disabled={!translateText.trim()||busy} onClick={()=>void translate()}>Translate</button>{translation&&<div className="calculator-result"><strong>Translation</strong><p>{translation}</p></div>}<p className="muted small">Translation sends the text to your configured AI provider. Avoid entering private information.</p></>}
  {toolMode==="search"&&<><h3><Search size={17}/> Search the web</h3><input value={researchQuery} onChange={e=>setResearchQuery(e.target.value)} onKeyDown={e=>{if(e.key==="Enter")void searchWeb();}} placeholder="What would you like to find?"/><button className="primary-button" disabled={!researchQuery.trim()||busy} onClick={()=>void searchWeb()}>Search web</button><div className="productivity-list">{researchResults.map((x,i)=><article className="productivity-item" key={i}><div><strong>{x.title}</strong><p>{x.snippet}</p><a href={x.url} target="_blank" rel="noreferrer">{x.url}</a></div></article>)}</div>{researchResults.length>0&&<button className="secondary-button" disabled={busy} onClick={()=>void summariseSearch()}>Summarise search results with AI</button>}{searchSummary&&<div className="calculator-result"><strong>Search summary</strong><p>{searchSummary}</p></div>}<p className="muted small">Search queries are sent to DuckDuckGo. AI summarisation sends the returned snippets and links to your configured provider. Open results in your browser to read full pages.</p></>}
 </div>}
 </section>;
}
