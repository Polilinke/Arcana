import { useState } from "react";
import { NotebookPen, ListTodo, FileText, Search, Activity } from "lucide-react";
import ProductivityPanel from "./ProductivityPanel";
import TasksPanel from "./TasksPanel";
import BrainPanel from "./BrainPanel";
import AdvancedPanel from "./AdvancedPanel";
import SystemPanel from "./SystemPanel";

type Module="Notes"|"Planner"|"Files"|"Research"|"Monitor";
const modules:{id:Module;label:string;description:string;icon:any}[]=[
 {id:"Notes",label:"Notes",description:"Write and organise local notes.",icon:NotebookPen},
 {id:"Planner",label:"Planner",description:"Plan, execute and review tasks.",icon:ListTodo},
 {id:"Files",label:"Files",description:"Browse your local knowledge library.",icon:FileText},
 {id:"Research",label:"Research",description:"Search sources and build cited reports.",icon:Search},
 {id:"Monitor",label:"Monitor",description:"Review system health and activity.",icon:Activity}
];
export default function ModulesPanel(){
 const [active,setActive]=useState<Module>("Notes");
 return <section className="modules-shell">
  <header className="modules-header"><div><span className="eyebrow">ARCANA / MODULES</span><h1>Workspaces</h1><p>Focused tools connected to Arcana's shared memory and task systems.</p></div></header>
  <nav className="modules-nav" aria-label="Arcana modules">{modules.map(item=>{const Icon=item.icon;return <button key={item.id} className={active===item.id?"module-tab active":"module-tab"} onClick={()=>setActive(item.id)}><Icon size={16}/><span>{item.label}</span><small>{item.description}</small></button>;})}</nav>
  <div className="modules-content">
   {active==="Notes"&&<ProductivityPanel initialTab="Notes"/>}
   {active==="Planner"&&<TasksPanel/>}
   {active==="Files"&&<BrainPanel initialSection="Knowledge"/>}
   {active==="Research"&&<AdvancedPanel/>}
   {active==="Monitor"&&<SystemPanel/>}
  </div>
 </section>;
}
