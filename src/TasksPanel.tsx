import { useEffect, useState } from "react";
import { Play, Plus, RefreshCw, X, ListTodo, ShieldCheck, UserCheck } from "lucide-react";
import { API, errorText, readJson } from "./service";
import ArcanaCore from "./ArcanaCore";

type Step = {
  position: number; tool: string; title: string; arguments: Record<string, unknown>;
  status: string; result?: any; error?: string | null;
};
type Task = {
  id: string; task: string; status: string; planner?: string;
  memory_context_items?: number; steps: Step[]; created_at?: string; error?: string | null;
};

export default function TasksPanel() {
  const [taskText, setTaskText] = useState("");
  const [items, setItems] = useState<Task[]>([]);
  const [selected, setSelected] = useState<Task | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function refresh() {
    try {
      const data = await readJson(await fetch(`${API}/intelligence/tasks`));
      setItems(data.items || []);
      if (selected) {
        const current = (data.items || []).find((item: Task) => item.id === selected.id);
        if (current) setSelected(current);
      }
    } catch (error) { setMessage(errorText(error)); }
  }

  useEffect(() => { void refresh(); }, []);

  async function create() {
    if (!taskText.trim() || busy) return;
    setBusy(true); setMessage("");
    try {
      const data = await readJson(await fetch(`${API}/intelligence/tasks`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ task: taskText.trim() })
      }));
      setSelected(data); setTaskText(""); setMessage(`Plan created using ${data.planner || "local"} reasoning.`);
      await refresh();
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
  }

  async function run(id: string) {
    setBusy(true); setMessage("");
    try {
      const data = await readJson(await fetch(`${API}/intelligence/tasks/${id}/execute`, { method: "POST" }));
      setSelected(data); setMessage(data.status === "completed" ? "Task steps completed." : `Task status: ${data.status}`);
      await refresh();
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
  }

  async function cancel(id: string) {
    try {
      await readJson(await fetch(`${API}/intelligence/tasks/${id}/cancel`, { method: "POST" }));
      const data = await readJson(await fetch(`${API}/intelligence/tasks/${id}`));
      setSelected(data); setMessage("Task cancelled."); await refresh();
    } catch (error) { setMessage(errorText(error)); }
  }

  async function confirm(id: string, token: string) {
    setBusy(true);
    try {
      const data = await readJson(await fetch(`${API}/intelligence/tasks/${id}/actions/${token}/confirm`, { method: "POST" }));
      setMessage(data.message || "Confirmed action completed.");
      const current = await readJson(await fetch(`${API}/intelligence/tasks/${id}`));
      setSelected(current); await refresh();
    } catch (error) { setMessage(errorText(error)); }
    finally { setBusy(false); }
  }

  return <section className="content-page task-page">
    <div className="task-hero">
      <div className="task-hero-copy">
        <span className="eyebrow">AUTOMATION WORKSPACE</span>
        <h1>Tasks</h1>
        <p>Turn a goal into a saved plan. Arcana only runs registered tools; Windows changes need confirmation.</p>
        <button className="secondary-button" onClick={() => void refresh()}><RefreshCw size={15}/> Refresh</button>
      </div>
      <div className="task-hero-core" aria-hidden="true">
        <ArcanaCore state={busy ? "thinking" : "idle"} label={busy ? "PLANNING TASK" : "TASK CONTROL"}/>
      </div>
    </div>
    <div className="settings-card task-create">
      <label htmlFor="task-goal"><strong>What should Arcana do?</strong></label>
      <textarea id="task-goal" value={taskText} maxLength={500} rows={3}
        placeholder="e.g. Find my biology notes and check my laptop battery status"
        onChange={event => setTaskText(event.target.value)}/>
      <div className="inline-actions">
        <button className="primary-button" disabled={!taskText.trim() || busy} onClick={() => void create()}>
          <Plus size={15}/> {busy ? "Working…" : "Create plan"}
        </button>
        <span className="muted small">Plans are saved locally. Cloud planning follows your Settings policy.</span>
      </div>
    </div>
    {message && <p className="music-status" role="status">{message}</p>}
    <div className="task-layout">
      <div className="task-list">
        <div className="task-section-head"><strong>Saved tasks</strong><span>{items.length}</span></div>
        {items.map(item => <button key={item.id} className={`task-list-item ${selected?.id === item.id ? "selected" : ""}`}
          onClick={() => setSelected(item)}>
          <ListTodo size={16}/><span><strong>{item.task}</strong><small>{item.status} · {item.steps.length} steps</small></span>
        </button>)}
        {items.length === 0 && <p className="muted small">Your plans will appear here.</p>}
      </div>
      <div className="task-detail">
        {selected ? <>
          <div className="task-section-head"><strong>{selected.task}</strong><span>{selected.status}</span></div>
          <p className="muted small">Planner: {selected.planner || "saved plan"} · Local context items: {selected.memory_context_items ?? "—"}</p>
          <ol className="task-steps">
            {selected.steps.map(step => {
              const proposal = step.result?.id;
              const isConfirmation = selected.status !== "cancelled" && step.result?.requires_confirmation && !step.result?.confirmed && proposal;
              return <li key={step.position} className={`task-step ${step.status}`}>
                <div className="task-step-top"><span>{step.position + 1}. {step.title}</span><small>{step.status}</small></div>
                {step.error && <p className="task-error">{step.error}</p>}
                {step.result?.summary && <div className="task-document-summary">
                  <div className="task-document-heading">Document summary · {step.result.method === "cloud" ? "AI-assisted" : "local"}</div>
                  <div className="task-document-text">{step.result.summary}</div>
                  {step.result.note && <p className="muted small">{step.result.note}</p>}
                  {step.result.source_refs?.length > 0 && <small>Sources: {step.result.source_refs.join(", ")}</small>}
                </div>}
                {step.result?.content && <details className="task-document-read">
                  <summary>Read {step.result.document} · {step.result.characters?.toLocaleString?.() || "—"} characters</summary>
                  <pre>{step.result.content}</pre>
                  {step.result.truncated && <small className="muted">The displayed text is truncated to keep task results manageable.</small>}
                  {step.result.source_refs?.length > 0 && <small>Sources: {step.result.source_refs.join(", ")}</small>}
                </details>}
                {step.result && !step.result.summary && !step.result.content && <pre>{JSON.stringify(step.result, null, 2)}</pre>}
                {isConfirmation && <button className="primary-button" disabled={busy}
                  onClick={() => void confirm(selected.id, proposal)}><ShieldCheck size={14}/> Confirm Windows action</button>}
                {selected.status !== "cancelled" && step.tool === "task.manual_step" && step.result?.requires_user && step.status !== "completed" && <button className="secondary-button"
                  onClick={async () => {
                    setBusy(true);
                    try {
                      const url = API + "/intelligence/tasks/" + selected.id + "/steps/" + step.position + "/complete";
                      const data = await readJson(await fetch(url, { method: "POST" }));
                      setSelected(data); setMessage("Manual step marked complete."); await refresh();
                    } catch (error) { setMessage(errorText(error)); }
                    finally { setBusy(false); }
                  }}><UserCheck size={14}/> Mark manual step complete</button>}
              </li>;
            })}
          </ol>
          <div className="inline-actions">
            <button className="primary-button" disabled={busy || selected.status === "completed" || selected.status === "cancelled"}
              onClick={() => void run(selected.id)}><Play size={14}/> {selected.status === "running" ? "Continue task" : "Run task"}</button>
            <button className="secondary-button" disabled={selected.status === "completed" || selected.status === "cancelled"}
              onClick={() => void cancel(selected.id)}><X size={14}/> Cancel</button>
          </div>
        </> : <div className="empty-state">Create a plan or select a saved task.</div>}
      </div>
    </div>
  </section>;
}
