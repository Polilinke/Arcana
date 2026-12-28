import { useEffect, useMemo, useState } from "react";
import { Activity, Check, ChevronDown, Circle, Clock3, ListTodo, Loader2, Play, Plus, RefreshCw, ShieldCheck, Sparkles, UserCheck, X } from "lucide-react";
import { API, errorText, readJson } from "./service";

type Step = {
  position: number; tool: string; title: string; arguments: Record<string, unknown>;
  status: string; result?: any; error?: string | null;
};
type TaskEvent = { event: string; detail: string; created_at: string };
type Task = {
  id: string; task: string; status: string; planner?: string;
  memory_context_items?: number; steps: Step[]; events?: TaskEvent[];
  created_at?: string; updated_at?: string; error?: string | null;
};

const statusLabel: Record<string, string> = {
  planned: "Ready", queued: "Queued", running: "In progress", completed: "Completed",
  needs_input: "Needs your input", failed: "Needs attention",
  cancelled: "Cancelled", paused: "Paused", interrupted: "Interrupted"
};
const statusTone = (status: string) =>
  ["completed"].includes(status) ? "success" :
  ["failed", "interrupted"].includes(status) ? "danger" :
  ["queued", "running"].includes(status) ? "active" :
  ["needs_input", "paused"].includes(status) ? "warning" : "quiet";

function timeLabel(value?: string) {
  if (!value) return "Just created";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export default function TasksPanel() {
  const [taskText, setTaskText] = useState("");
  const [items, setItems] = useState<Task[]>([]);
  const [selected, setSelected] = useState<Task | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [filter, setFilter] = useState("all");
  const [projects, setProjects] = useState<{id:string;name:string}[]>([]);
  const [projectId, setProjectId] = useState("");

  async function refresh() {
    try {
      const data = await readJson(await fetch(`${API}/intelligence/tasks`));
      const next: Task[] = data.items || [];
      setItems(next);
      setSelected(current => current ? next.find(item => item.id === current.id) || current : null);
    } catch (error) { setMessage(errorText(error)); }
  }

  useEffect(() => {
    void refresh();
    void fetch(`${API}/projects`).then(readJson).then(data => setProjects(data.items || [])).catch(() => {});
    const handler = () => { void refresh(); };
    window.addEventListener("arcana:tasks:refresh", handler);
    return () => window.removeEventListener("arcana:tasks:refresh", handler);
  }, []);
  const hasRunning = items.some(item => ["queued", "running"].includes(item.status));
  useEffect(() => {
    if (!hasRunning) return;
    const timer = window.setInterval(() => { void refresh(); }, 1400);
    return () => window.clearInterval(timer);
  }, [hasRunning, selected?.id]);

  const visibleItems = useMemo(() => filter === "all" ? items : items.filter(item =>
    filter === "active" ? ["planned", "queued", "running", "needs_input", "paused", "interrupted", "failed"].includes(item.status) : item.status === filter
  ), [items, filter]);
  const activeCount = items.filter(item => ["planned", "queued", "running", "needs_input", "paused", "interrupted", "failed"].includes(item.status)).length;
  const completedCount = items.filter(item => item.status === "completed").length;
  const completedSteps = selected?.steps.filter(step => step.status === "completed").length || 0;
  const progress = selected?.steps.length ? Math.round(completedSteps / selected.steps.length * 100) : 0;

  async function create() {
    if (!taskText.trim() || busy) return;
    setBusy(true); setMessage("");
    try {
      const data = await readJson(await fetch(`${API}/intelligence/tasks`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ task: taskText.trim(), ...(projectId ? { project_id: projectId } : {}) })
      }));
      setSelected(data); setTaskText(""); setMessage(`Plan created with ${data.steps.length} steps.`);
      await refresh();
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
  }

  async function run(id: string) {
    setBusy(true); setMessage("Arcana is working through this plan. You can keep using other workspaces.");
    try {
      const data = await readJson(await fetch(`${API}/intelligence/tasks/${id}/queue`, { method: "POST" }));
      setSelected(data);
      setMessage("Task queued. Arcana will continue it in the background while its worker is running.");
      await refresh();
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
  }

  async function cancel(id: string) {
    try {
      await readJson(await fetch(`${API}/intelligence/tasks/${id}/cancel`, { method: "POST" }));
      setMessage("Cancellation requested."); await refresh();
    } catch (error) { setMessage(errorText(error)); }
  }

  async function pause(id: string) {
    try {
      await readJson(await fetch(`${API}/intelligence/tasks/${id}/pause`, { method: "POST" }));
      setMessage("Pause requested. Arcana will stop after the current step."); await refresh();
    } catch (error) { setMessage(errorText(error)); }
  }

  async function retryInterrupted(id: string, position: number) {
    setBusy(true);
    let approved = false;
    try {
      await readJson(await fetch(`${API}/intelligence/tasks/${id}/steps/${position}/retry`, { method: "POST" }));
      setMessage("Recovery approved. Resuming the interrupted step.");
      await refresh();
      approved = true;
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
    if (approved) void run(id);
  }

  async function undo(id: string) {
    setBusy(true);
    try {
      const data = await readJson(await fetch(`${API}/intelligence/tasks/${id}/undo`, { method: "POST" }));
      setMessage([data.message, ...(data.undone || []), ...(data.skipped || [])].join(" "));
      await refresh();
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
  }

  async function confirm(id: string, token: string) {
    setBusy(true);
    try {
      const data = await readJson(await fetch(`${API}/intelligence/tasks/${id}/actions/${token}/confirm`, { method: "POST" }));
      setMessage(data.message || "Confirmed action completed."); await refresh();
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
  }

  async function completeManual(id: string, position: number) {
    setBusy(true);
    try {
      await readJson(await fetch(`${API}/intelligence/tasks/${id}/steps/${position}/complete`, { method: "POST" }));
      setMessage("Step marked complete."); await refresh();
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
  }

  return <section className="content-page task-page task-page-clean">
    <header className="task-topbar">
      <div>
        <span className="eyebrow">ARCANA / TASK ENGINE</span>
        <h1>Tasks</h1>
        <p>Describe the outcome. Arcana will plan the steps and keep you in control.</p>
      </div>
      <button className="task-refresh" onClick={() => void refresh()} aria-label="Refresh tasks"><RefreshCw size={15}/></button>
    </header>

    <section className="task-composer">
      <div className="task-composer-icon"><Sparkles size={18}/></div>
      <div className="task-composer-main">
        <label htmlFor="task-goal">What would you like to get done?</label>
        <textarea id="task-goal" value={taskText} maxLength={500} rows={2}
          placeholder="e.g. Find my biology notes, summarise them, and add a revision task"
          onChange={event => setTaskText(event.target.value)}
          onKeyDown={event => { if ((event.ctrlKey || event.metaKey) && event.key === "Enter") void create(); }}/>
        <div className="task-composer-foot">
          <span>Voice: “create task to…” · “pause latest task” · Ctrl + Enter</span>
          <select className="task-project-select" value={projectId} onChange={event => setProjectId(event.target.value)} aria-label="Planning context">
            <option value="">General memory</option>
            {projects.map(project => <option key={project.id} value={project.id}>Project: {project.name}</option>)}
          </select>
          <small className="task-project-note">Project context is isolated; cloud planning still follows your Settings policy.</small>
          <button className="primary-button" disabled={!taskText.trim() || busy} onClick={() => void create()}>
            {busy ? <Loader2 size={15} className="task-spin"/> : <Plus size={15}/>} Create plan
          </button>
        </div>
      </div>
    </section>

    {message && <div className="task-feedback" role="status"><Activity size={14}/>{message}</div>}

    <div className="task-stats">
      <div><span>Saved plans</span><strong>{items.length}</strong></div>
      <div><span>Needs attention</span><strong>{activeCount}</strong></div>
      <div><span>Completed</span><strong>{completedCount}</strong></div>
      <span className="task-runtime-note"><span className="task-runtime-dot"/> Runs in background when the worker is active</span>
    </div>

    <div className="task-workspace">
      <aside className="task-sidebar">
        <div className="task-sidebar-head">
          <strong>Your plans</strong>
          <select value={filter} onChange={event => setFilter(event.target.value)} aria-label="Filter tasks">
            <option value="all">All</option><option value="active">Active</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option>
          </select>
        </div>
        <div className="task-list-clean">
          {visibleItems.map(item => <button key={item.id} className={`task-row-clean ${selected?.id === item.id ? "selected" : ""}`}
            onClick={() => setSelected(item)}>
            <span className={`task-row-icon ${statusTone(item.status)}`}>
              {item.status === "running" ? <Loader2 size={15} className="task-spin"/> : item.status === "completed" ? <Check size={15}/> : <ListTodo size={15}/>}
            </span>
            <span className="task-row-copy"><strong>{item.task}</strong><small>{statusLabel[item.status] || item.status} · {item.steps.length} steps</small></span>
            <span className="task-row-time">{timeLabel(item.updated_at || item.created_at)}</span>
          </button>)}
          {visibleItems.length === 0 && <div className="task-empty-list"><Circle size={18}/><span>No plans here yet.</span></div>}
        </div>
      </aside>

      <main className="task-detail-clean">
        {selected ? <>
          <div className="task-detail-heading">
            <div><span className="eyebrow">PLAN OVERVIEW</span><h2>{selected.task}</h2></div>
            <span className={`task-status-pill ${statusTone(selected.status)}`}>{statusLabel[selected.status] || selected.status}</span>
          </div>
          <div className="task-progress-wrap">
            <div className="task-progress-label"><span>{completedSteps} of {selected.steps.length} steps complete</span><strong>{progress}%</strong></div>
            <div className="task-progress-track"><i style={{ width: `${progress}%` }}/></div>
          </div>

          <div className="task-steps-clean">
            {selected.steps.map(step => {
              const proposal = step.result?.id;
              const isConfirmation = selected.status !== "cancelled" && step.result?.requires_confirmation && !step.result?.confirmed && proposal;
              return <article key={step.position} className={`task-step-clean ${step.status}`}>
                <span className={`task-step-marker ${statusTone(step.status)}`}>
                  {step.status === "completed" ? <Check size={14}/> : step.status === "running" ? <Loader2 size={14} className="task-spin"/> : <span>{step.position + 1}</span>}
                </span>
                <div className="task-step-content">
                  <div className="task-step-heading"><strong>{step.title}</strong><small>{statusLabel[step.status] || step.status}</small></div>
                  {step.error && <p className="task-error">{step.error}</p>}
                  {step.result?.summary && <div className="task-result-clean">
                    <strong>Summary · {step.result.method === "cloud" ? "AI-assisted" : "local"}</strong>
                    <p>{step.result.summary}</p>
                    {step.result.source_refs?.length > 0 && <small>Sources: {step.result.source_refs.join(", ")}</small>}
                  </div>}
                  {step.result?.content && <details className="task-result-details"><summary>Read {step.result.document} <ChevronDown size={13}/></summary><pre>{step.result.content}</pre></details>}
                  {step.result && !step.result.summary && !step.result.content && <details className="task-result-details"><summary>View result <ChevronDown size={13}/></summary><pre>{JSON.stringify(step.result, null, 2)}</pre></details>}
                  {step.result?.interrupted && selected.status === "interrupted" &&
                    <button className="secondary-button task-step-action" disabled={busy} onClick={() => void retryInterrupted(selected.id, step.position)}>
                      <RefreshCw size={14}/> Review and retry this step
                    </button>}
                  {isConfirmation && <button className="primary-button task-step-action" disabled={busy} onClick={() => void confirm(selected.id, proposal)}><ShieldCheck size={14}/> Confirm this action</button>}
                  {selected.status !== "cancelled" && step.tool === "task.manual_step" && step.result?.requires_user && step.status !== "completed" &&
                    <button className="secondary-button task-step-action" disabled={busy} onClick={() => void completeManual(selected.id, step.position)}><UserCheck size={14}/> Mark step complete</button>}
                </div>
              </article>;
            })}
          </div>

          <div className="task-detail-actions">
            <div className="task-planner-note">Planned with {selected.planner || "local"} reasoning · Saved locally</div>
            <div>
              <button className="primary-button" disabled={busy || ["completed", "cancelled", "running"].includes(selected.status)}
                onClick={() => void run(selected.id)}><Play size={14}/> {selected.status === "planned" ? "Run plan" : "Continue"}</button>
              {selected.status === "running" && <button className="secondary-button" onClick={() => void pause(selected.id)}><Clock3 size={14}/> Pause</button>}
              <button className="secondary-button" disabled={["completed", "cancelled"].includes(selected.status)} onClick={() => void cancel(selected.id)}><X size={14}/> Cancel</button>
              {selected.status === "completed" && selected.steps.some(step => ["productivity.create_todo", "productivity.create_note", "productivity.create_reminder"].includes(step.tool) && step.result?.id) &&
                <button className="secondary-button" disabled={busy} onClick={() => void undo(selected.id)}>Undo local changes</button>}
            </div>
          </div>

          {selected.events?.length ? <details className="task-activity">
            <summary><Clock3 size={14}/> Activity history <span>{selected.events.length}</span></summary>
            <div>{selected.events.map((event, index) => <p key={index}><i /><span><strong>{event.event.replaceAll("_", " ")}</strong>{event.detail && ` · ${event.detail}`}</span><time>{timeLabel(event.created_at)}</time></p>)}</div>
          </details> : null}
        </> : <div className="task-detail-empty"><div><Sparkles size={22}/></div><h2>Your next task starts here.</h2><p>Create a plan above or choose one from your saved plans.</p></div>}
      </main>
    </div>
    <p className="task-safety-note"><ShieldCheck size={13}/> Arcana only runs registered capabilities. Windows actions still require your confirmation. Keep Arcana open while a plan is running.</p>
  </section>;
}
