import { lazy, Suspense, useEffect, useRef, useState } from "react";
import {
  Activity, AudioLines, Bot, CalendarDays, Check, ChevronDown, Clock3, Copy, Mic, MicOff, MessageCircle, ListTodo, FolderOpen, LayoutDashboard,
  Palette, Pencil, Plus, RotateCcw, Search, Send, Settings2, Sparkles, Trash2, Volume2, VolumeX, Waves, X, Music, KeyRound, Globe
} from "lucide-react";
import "./style.css";
import { API, errorText, readJson } from "./service";
import MusicPanel from "./MusicPanel";
import BrainPanel from "./BrainPanel";
import SystemPanel from "./SystemPanel";
import TasksPanel from "./TasksPanel";
import ProductivityPanel from "./ProductivityPanel";
import AdvancedPanel from "./AdvancedPanel";
import CompanionPanel from "./CompanionPanel";
import LiveWidgetsPanel from "./LiveWidgetsPanel";
import BrowserPanel from "./BrowserPanel";
import SetupWizard from "./SetupWizard";
import { KONAMI, matchEgg } from "./eggs";
import HudCanvas from "./hud/HudCanvas";
import { PRESETS, PRESET_NAMES, TOKENS, effectiveColors, themeVariables, type ThemePreset, type TokenKey } from "./theme";
import { useMicLevel } from "./voice/useMicLevel";
import { useVoiceState } from "./voice/useVoiceState";
import ArcanaCore from "./ArcanaCore";

const ProjectsPanel = lazy(() => import("./ProjectsPanel"));
const ModulesPanel = lazy(() => import("./ModulesPanel"));

type Message = { id?: number; role: "you" | "arcana"; text: string; streaming?: boolean;
  action?: { id: string; label: string; state: "pending" | "done" | "cancelled"; result?: string; scope?: "quick" | "windows" } };
type Conversation = { id: number; title: string; preview?: string; updated_at?: string };
type Memory = { id: number; text: string; created_at?: string; tags?: string[] };
type Settings = {
  accent: string; voice_profile: string; voice_style: string;
  response_style: string; voice_enabled: boolean; hud_enabled: boolean;
  theme_preset: ThemePreset; theme_overrides: Partial<Record<TokenKey, string>>;
  voice_rate: number; voice_volume: number; auto_memory: boolean;
  cloud_ai_policy: "disabled" | "selective" | "always";
  local_memory_planning: boolean; cloud_document_processing: boolean; fallback_enabled: boolean;
};
const DEFAULT_SETTINGS: Settings = {
  accent: "#b49aff", voice_profile: "British Male", voice_style: "Natural",
  response_style: "Balanced", voice_enabled: true, hud_enabled: true,
  theme_preset: "jarvis", theme_overrides: {},
  voice_rate: 0, voice_volume: 100, auto_memory: true,
  cloud_ai_policy: "selective", local_memory_planning: true, cloud_document_processing: false, fallback_enabled: false
};

const TABS = [
  { id: "Chat", icon: MessageCircle, label: "Chat" },
  { id: "History", icon: Clock3, label: "History" },
  { id: "Memory", icon: Bot, label: "Memory" },
  { id: "Projects", icon: FolderOpen, label: "Projects" },
  { id: "Brain", icon: Sparkles, label: "Brain" },
  { id: "System", icon: Activity, label: "System" },
  { id: "Tasks", icon: ListTodo, label: "Tasks" },
  { id: "Productivity", icon: CalendarDays, label: "Productivity" },
  { id: "Modules", icon: LayoutDashboard, label: "Modules" },
  { id: "Advanced", icon: Sparkles, label: "Advanced" },
  { id: "Companion", icon: Bot, label: "Companion" },
  { id: "Widgets", icon: Activity, label: "Widgets" },
  { id: "Music", icon: Music, label: "Music" },
  { id: "Browser", icon: Globe, label: "Browser" },
  { id: "Voice", icon: AudioLines, label: "Voice" },
  { id: "Settings", icon: Settings2, label: "Settings" },
  { id: "Appearance", icon: Palette, label: "Appearance" },
];

// Wraps each word of the query in the text in <mark>, so matches are easy to spot.
function highlightMatches(text: string, query: string) {
  const terms = query.trim().split(/\s+/).filter(term => term.length >= 2);
  if (terms.length === 0) return text;
  const escaped = terms.map(term => term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const pattern = new RegExp(`(${escaped.join("|")})`, "gi");
  return text.split(pattern).map((part, index) =>
    index % 2 === 1 ? <mark key={index}>{part}</mark> : part);
}

function inferCompanionMood(text: string): { emotion: string; gesture?: string } {
  const value = text.toLowerCase();
  const has = (...terms: string[]) => terms.some(term => value.includes(term));
  if (has("welcome back", "good morning", "good afternoon", "good evening", "hello there", "hi there")) return { emotion: "happy", gesture: "wave" };
  if (has("thank you", "thanks for", "i appreciate", "grateful")) return { emotion: "grateful", gesture: "thank-you" };
  if (has("congratulations", "well done", "excellent work", "you nailed", "great job", "proud of")) return { emotion: "proud", gesture: "cheer" };
  if (has("that's exciting", "how exciting", "fantastic", "wonderful news", "brilliant", "absolutely amazing")) return { emotion: "excited", gesture: "bounce" };
  if (has("i'm sorry", "that sounds difficult", "i understand how", "you're not alone")) return { emotion: "empathetic" };
  if (has("that's frustrating", "frustrating situation", "annoying to deal with")) return { emotion: "frustrated" };
  if (has("be careful", "important safety", "potential risk", "warning:", "please take care")) return { emotion: "concerned", gesture: "nod" };
  if (has("not entirely certain", "there isn't enough evidence", "hard to determine", "it depends", "could be either")) return { emotion: "uncertain", gesture: "shrug" };
  if (has("doesn't add up", "potentially misleading", "suspicious pattern")) return { emotion: "suspicious", gesture: "point" };
  if (has("let's investigate", "let's explore", "interesting question", "here's why", "what makes this interesting")) return { emotion: "curious", gesture: "point" };
  if (has("not quite", "that's incorrect", "the correction is", "the mistake is", "actually, the")) return { emotion: "focused", gesture: "nod" };
  if (has("surprisingly", "unexpectedly", "believe it or not", "what a surprise")) return { emotion: "surprised" };
  if (has("successfully completed", "mission accomplished", "you finished", "all tasks completed")) return { emotion: "triumphant", gesture: "cheer" };
  if (has("my mistake", "i got that wrong", "i made an error")) return { emotion: "embarrassed", gesture: "shrug" };
  if (has("let's think this through", "consider this carefully", "reason through")) return { emotion: "thoughtful" };
  if (has("confidently", "i'm certain", "the answer is clear")) return { emotion: "confident", gesture: "nod" };
  if (has("i'm worried", "cause for concern", "this is concerning")) return { emotion: "worried" };
  if (has("that is funny", "that's hilarious", "made me laugh", "a little amusing")) return { emotion: "amused" };
  if (has("you can do this", "keep going", "you've got this", "one step at a time")) return { emotion: "playful", gesture: "bounce" };
  if (has("confusing", "easy to mix up", "two different ideas", "this is ambiguous")) return { emotion: "confused" };
  if (has("frustrating", "annoying", "understand the frustration")) return { emotion: "empathetic" };
  if (has("good news", "fortunately", "the issue is resolved", "you're all set")) return { emotion: "delighted", gesture: "cheer" };
  if (has("step by step", "the key idea", "focus on", "the main point")) return { emotion: "focused" };
  if (has("you have a choice", "your decision", "you can choose")) return { emotion: "calm" };
  if (text.includes("?")) return { emotion: "curious" };
  return { emotion: "calm" };
}

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [editing, setEditing] = useState<{ index: number; text: string } | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [memories, setMemories] = useState<Memory[]>([]);
  const [memoryQuery, setMemoryQuery] = useState("");
  const [memoryEditing, setMemoryEditing] = useState<{ id: number; text: string; tags: string } | null>(null);
  const [memoryTag, setMemoryTag] = useState("");
  const [tagList, setTagList] = useState<{ tag: string; count: number }[]>([]);
  const [liveText, setLiveText] = useState("");
  const [keys, setKeys] = useState<any>(null);
  const [setupOpen, setSetupOpen] = useState(false);
  const composerRef = useRef<HTMLTextAreaElement | null>(null);
  const [pulse, setPulse] = useState(false);
  const [reportInfo, setReportInfo] = useState<{ count: number; size_bytes: number } | null>(null);
  const [reportText, setReportText] = useState<string | null>(null);
  const [memoryMessage, setMemoryMessage] = useState("");
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const [voiceInfo, setVoiceInfo] = useState<any>(null);
  const [voiceChecks, setVoiceChecks] = useState<{ name: string; ok: boolean; detail: string }[] | null>(null);
  const [checking, setChecking] = useState(false);
  const [status, setStatus] = useState("Connecting…");
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [voiceSessionActive, setVoiceSessionActive] = useState(false);
  // Microphone loudness and Arcana's speaking state feed the HUD without re-rendering the app.
  const micLevel = useRef(0);
  const speakingRef = useRef(false);
  useVoiceState(speakingRef);
  useMicLevel(listening && settings.hud_enabled, micLevel);

  useEffect(() => {
    void fetch(`${API}/companion/state`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ thinking: busy, listening }),
    }).catch(() => undefined);
  }, [busy, listening]);
  const [draft, setDraft] = useState("");
  const [activeTab, setActiveTab] = useState("Chat");
  const [hoveredTab, setHoveredTab] = useState<number | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [historyOpen, setHistoryOpen] = useState(false);
  const messagesEnd = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<any>(null);
  // Tracks the offline (Vosk) capture so Stop can cancel it and browser events don't clobber it.
  const offlineListenRef = useRef<{ cancelled: boolean } | null>(null);

  async function loadConversations(): Promise<Conversation[]> {
    try {
      const response = await fetch(`${API}/conversations`);
      const list: Conversation[] = response.ok ? await response.json() : [];
      setConversations(list);
      return list;
    } catch { setStatus("Arcana service unavailable"); return []; }
  }

  async function loadConversation(id: number) {
    const response = await fetch(`${API}/conversations/${id}/messages`);
    if (!response.ok) throw new Error("Couldn't load this conversation.");
    const rows = await response.json();
    setConversationId(id);
    setMessages(rows.map((m: any) => ({
      id: m.id, role: m.role === "user" ? "you" : "arcana", text: m.text
    })));
    setActiveTab("Chat");
  }

  async function createConversation() {
    // Reuse the open chat if it is still empty, so repeated clicks don't pile up blank chats.
    if (conversationId !== null && messages.length === 0) {
      setActiveTab("Chat");
      setDraft("");
      return;
    }
    try {
      const response = await fetch(`${API}/conversations`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ title: "New chat" })
      });
      if (!response.ok) throw new Error("Couldn't create a new chat.");
      const data = await response.json();
      setConversationId(data.id);
      setMessages([]);
      setDraft("");
      setActiveTab("Chat");
      await loadConversations();
    } catch (error) { setStatus(errorText(error)); }
  }

  useEffect(() => {
    let cancelled = false;
    async function connect() {
      for (let attempt = 0; attempt < 24 && !cancelled; attempt++) {
        try {
          const healthResponse = await fetch(`${API}/health`, { cache: "no-store" });
          if (!healthResponse.ok) throw new Error("Service is starting");
          const health = await healthResponse.json();
          const [settingsResponse, voicesResponse] = await Promise.all([
            fetch(`${API}/settings`), fetch(`${API}/voices`)
          ]);
          if (cancelled) return;
          if (settingsResponse.ok) {
            const loaded = await settingsResponse.json();
            const normalized = {
              ...DEFAULT_SETTINGS, ...loaded,
              voice_profile: loaded.voice_profile?.includes("Russian") ? "Russian Male" : "British Male"
            };
            setSettings(normalized);
          }
          if (voicesResponse.ok) setVoiceInfo(await voicesResponse.json());
          setStatus(health.ready ? "Arcana ready" : health.message);
          const setupResponse = await fetch(`${API}/setup/status`, { cache: "no-store" });
          if (setupResponse.ok) {
            const setup = await setupResponse.json();
            if (setup.needs_setup) setSetupOpen(true);
          }

          // Open the most recent empty chat if there is one; only create a new chat when none is empty.
          const list = await loadConversations();
          if (cancelled) return;
          const empty = list.find(item => !item.preview);
          if (empty) {
            setConversationId(empty.id);
          } else {
            const created = await fetch(`${API}/conversations`, {
              method: "POST", headers: { "content-type": "application/json" },
              body: JSON.stringify({ title: "New chat" })
            });
            if (created.ok) {
              const data = await created.json();
              if (!cancelled) setConversationId(data.id);
            }
            await loadConversations();
          }
          return;
        } catch {
          setStatus("Starting Arcana service…");
          await new Promise(resolve => setTimeout(resolve, 350));
        }
      }
      if (!cancelled) setStatus("Arcana service couldn't start. Check the service log.");
    }
    void connect();
    return () => { cancelled = true; recognitionRef.current?.stop?.(); };
  }, []);

  useEffect(() => {
    messagesEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  // Reads a streamed reply. Each piece of text goes to onDelta as soon as it arrives.
  async function streamChat(body: Record<string, unknown>, onDelta: (text: string) => void): Promise<any> {
    const response = await fetch(`${API}/chat/stream`, {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
    if (!response.ok) await readJson(response);
    if (!response.body) throw new Error("This window can't receive streamed replies.");
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finished: any = null;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let boundary = buffer.indexOf("\n\n");
      while (boundary !== -1) {
        const frame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        const line = frame.split("\n").find(item => item.startsWith("data: "));
        if (line) {
          const event = JSON.parse(line.slice(6));
          if (event.type === "delta") onDelta(event.text);
          else if (event.type === "error") throw new Error(event.message);
          else if (event.type === "done") finished = event;
        }
        boundary = buffer.indexOf("\n\n");
      }
    }
    if (!finished) throw new Error("The reply was interrupted. Try again.");
    return finished;
  }

  // Shows Arcana's reply as it streams, then replaces the live text with the saved messages (which carry IDs).
  async function runTurn(body: Record<string, unknown>) {
    const spokenOrTyped = String(body.text || "").trim();
    const createTaskMatch = spokenOrTyped.match(/^(?:create|add|plan)\s+(?:a\s+)?task(?:\s+to)?\s+(.+)$/i);
    const latestTaskCommand = /^(?:run|start|resume|continue|cancel|stop|pause|undo)\s+(?:my\s+)?(?:latest|last|most recent)\s+task$/i.test(spokenOrTyped);
    const listTasksCommand = /^(?:(?:show|list)\s+(?:my\s+)?tasks|what\s+(?:are|is)\s+(?:my\s+)?tasks|any\s+pending\s+tasks)$/i.test(spokenOrTyped);
    if (createTaskMatch?.[1]?.trim()) {
      try {
        const task = await readJson(await fetch(`${API}/intelligence/tasks`, {
          method: "POST", headers: { "content-type": "application/json" },
          body: JSON.stringify({ task: createTaskMatch[1].trim() })
        }));
        setActiveTab("Tasks");
        setMessages(current => [...current, { role: "arcana", text: `I've created a plan for “${task.task}” with ${task.steps.length} steps. Open Tasks to review it and start execution.` }]);
      } catch (error) {
        setMessages(current => [...current, { role: "arcana", text: `I couldn't create that task: ${errorText(error)}` }]);
      }
      return;
    }
    if (listTasksCommand || latestTaskCommand) {
      try {
        const data = await readJson(await fetch(`${API}/intelligence/tasks`));
        const tasks = data.items || [];
        if (listTasksCommand) {
          setActiveTab("Tasks");
          const summary = tasks.slice(0, 6).map((task: any) => `• ${task.task} — ${task.status} (${task.steps.length} steps)`).join("\n");
          setMessages(current => [...current, { role: "arcana", text: tasks.length ? `Here are your recent plans:\n${summary}\nI've opened the Tasks workspace.` : "You don't have any saved plans yet. Say “create task to…” and I'll make one." }]);
          return;
        }
        const action = spokenOrTyped.match(/^(run|start|resume|continue|cancel|stop|pause|undo)/i)?.[1]?.toLowerCase();
        const target = action === "undo"
          ? tasks.find((task: any) => task.status === "completed")
          : action === "pause"
            ? tasks.find((task: any) => task.status === "running")
            : action === "cancel" || action === "stop"
              ? tasks.find((task: any) => !["completed", "cancelled"].includes(task.status))
              : tasks.find((task: any) => ["planned", "failed", "paused", "interrupted"].includes(task.status));
        if (!target) {
          setMessages(current => [...current, { role: "arcana", text: "I couldn't find a recent task in a state that supports that action. Open Tasks to review your plans." }]);
          setActiveTab("Tasks");
          return;
        }
        setActiveTab("Tasks");
        if (action === "cancel" || action === "stop") {
          await readJson(await fetch(`${API}/intelligence/tasks/${target.id}/cancel`, { method: "POST" }));
          setMessages(current => [...current, { role: "arcana", text: `I've cancelled “${target.task}”.` }]);
        } else if (action === "pause") {
          await readJson(await fetch(`${API}/intelligence/tasks/${target.id}/pause`, { method: "POST" }));
          setMessages(current => [...current, { role: "arcana", text: `I've requested a pause for “${target.task}”. It will stop after its current step.` }]);
        } else if (action === "undo") {
          const result = await readJson(await fetch(`${API}/intelligence/tasks/${target.id}/undo`, { method: "POST" }));
          setMessages(current => [...current, { role: "arcana", text: result.message }]);
        } else {
          setMessages(current => [...current, { role: "arcana", text: `Starting “${target.task}”. I'll show its progress in Tasks.` }]);
          void fetch(`${API}/intelligence/tasks/${target.id}/execute`, { method: "POST" })
            .then(response => readJson(response))
            .then(() => window.dispatchEvent(new CustomEvent("arcana:tasks:refresh")))
            .catch(error => setMessages(current => [...current, { role: "arcana", text: `That task couldn't continue: ${errorText(error)}` }]));
        }
      } catch (error) {
        setMessages(current => [...current, { role: "arcana", text: `I couldn't access your task list: ${errorText(error)}` }]);
      }
      return;
    }
    const playMatch = spokenOrTyped.match(/^(?:play|put on) (?:music|song)?\s*(.+)$/i);
    const searchMatch = spokenOrTyped.match(/^search music for (.+)$/i);
    if (/^(pause|stop) music$/i.test(spokenOrTyped)) {
      window.dispatchEvent(new CustomEvent("arcana:music", { detail: { action: "pause" } }));
      setMessages(current => [...current, { role: "arcana", text: "Pausing music." }]);
      return;
    }
    if (/^(next|skip)( song| track)?$/i.test(spokenOrTyped)) {
      window.dispatchEvent(new CustomEvent("arcana:music", { detail: { action: "next" } }));
      setMessages(current => [...current, { role: "arcana", text: "Skipping to the next track." }]);
      return;
    }
    if (playMatch && playMatch[1].trim()) {
      window.dispatchEvent(new CustomEvent("arcana:music", { detail: { action: "play", query: playMatch[1].trim() } }));
      setMessages(current => [...current, { role: "arcana", text: `Searching for “${playMatch[1].trim()}” in Music.` }]);
      return;
    }
    if (searchMatch && searchMatch[1].trim()) {
      window.dispatchEvent(new CustomEvent("arcana:music", { detail: { action: "search", query: searchMatch[1].trim() } }));
      setMessages(current => [...current, { role: "arcana", text: `Searching Music for “${searchMatch[1].trim()}”.` }]);
      return;
    }
    setBusy(true);
    setMessages(current => [...current, { role: "arcana", text: "", streaming: true }]);
    try {
      let replyText = "";
      const result = await streamChat(body, piece => {
        replyText += piece;
        setMessages(current => {
          const copy = [...current];
          const last = copy[copy.length - 1];
          if (last && last.streaming) copy[copy.length - 1] = { ...last, text: last.text + piece };
          return copy;
        });
      });
      if (replyText) {
        const mood = inferCompanionMood(replyText);
        void fetch(`${API}/companion/state`, {
          method: "POST", headers: { "content-type": "application/json" },
          body: JSON.stringify({ emotion: mood.emotion, intensity: 0.92, gesture: mood.gesture || "" }),
        }).catch(() => undefined);
      }
      if (result.should_exit) setStatus("Arcana has ended this session.");
      await loadConversations();
      if (typeof result.conversation_id === "number") {
        setConversationId(result.conversation_id);
        await refreshMessages(result.conversation_id);
      }
    } catch (error) {
      void fetch(`${API}/companion/state`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ emotion: "concerned", intensity: 0.82, gesture: "shrug" }),
      }).catch(() => undefined);
      const text = `Arcana couldn't answer: ${errorText(error)}`;
      setMessages(current => {
        const copy = [...current];
        const last = copy[copy.length - 1];
        if (last && last.streaming) copy[copy.length - 1] = { role: "arcana", text };
        else copy.push({ role: "arcana", text });
        return copy;
      });
    } finally { setBusy(false); }
  }

  async function refreshMessages(id: number) {
    try {
      const response = await fetch(`${API}/conversations/${id}/messages`);
      if (!response.ok) return;
      const rows = await response.json();
      setMessages(rows.map((m: any) => ({ id: m.id, role: m.role === "user" ? "you" : "arcana", text: m.text })));
    } catch { /* keep what is already on screen */ }
  }

  // Brings the window forward when the global shortcut is pressed. Only works inside the Tauri app.
  useEffect(() => {
    let unlisten: (() => void) | undefined;
    (async () => {
      try {
        const { listen } = await import("@tauri-apps/api/event");
        unlisten = await listen("arcana://summon", () => {
          setActiveTab("Chat");
          window.setTimeout(() => composerRef.current?.focus(), 80);
        });
      } catch { /* running in a plain browser: no shortcut */ }
    })();
    return () => unlisten?.();
  }, []);

  useEffect(() => {
    const handler = (event: Event) => { const target = (event as CustomEvent<string>).detail; if (target) setActiveTab(target); };
    window.addEventListener("arcana:workspace", handler);
    return () => window.removeEventListener("arcana:workspace", handler);
  }, []);

  // Voice session events arrive from the local Vosk wake-word listener. Poll only while opted in.
  useEffect(() => {
    if (!voiceSessionActive) return;
    let stopped = false;
    const poll = async () => {
      if (stopped || busy || conversationId === null) return;
      try {
        const response = await fetch(`${API}/voice/session/events`, { cache: "no-store" });
        if (!response.ok) return;
        const data = await response.json();
        for (const event of data.events || []) {
          if (stopped) return;
          if (event.type === "wake") setStatus("Arcana heard you. Go ahead.");
          else if (event.type === "ready") setStatus("Wake word active — say “Arcana” to begin.");
          else if (event.type === "starting") setStatus("Loading offline voice recognition…");
          else if (event.type === "session_end") setStatus("Voice session paused. Say “Arcana” to resume.");
          else if (event.type === "interrupted") setStatus("Speech interrupted.");
          else if (event.type === "stopped") { setVoiceSessionActive(false); setStatus("Wake word disabled."); }
          else if (event.type === "error") { setStatus(event.text || "Voice session error."); setVoiceSessionActive(false); }
          else if (event.type === "transcript" && event.text) {
            setMessages(current => [...current, { role: "you", text: event.text }]);
            await runTurn({ text: event.text, conversation_id: conversationId });
          }
        }
      } catch { /* the local service may be restarting */ }
    };
    void poll();
    const timer = window.setInterval(() => { void poll(); }, 450);
    return () => { stopped = true; window.clearInterval(timer); };
  }, [voiceSessionActive, busy, conversationId]);

  async function toggleVoiceSession() {
    try {
      if (voiceSessionActive) {
        await readJson(await fetch(`${API}/voice/session/stop`, { method: "POST" }));
        setVoiceSessionActive(false);
        setStatus("Wake word disabled.");
      } else {
        const data = await readJson(await fetch(`${API}/voice/session/start`, { method: "POST" }));
        setVoiceSessionActive(true);
        setStatus(data.status?.error || "Starting offline wake-word listener…");
      }
    } catch (error) {
      setVoiceSessionActive(false);
      setStatus(errorText(error));
    }
  }

  async function send() {
    const value = draft.trim();
    if (!value || busy || conversationId === null) return;
    setMessages(current => [...current, { role: "you", text: value }]);
    setDraft("");
    const egg = matchEgg(value);
    if (egg) {
      // Easter eggs are shown only in this window, and are not saved to the conversation.
      setMessages(current => [...current, { role: "arcana", text: egg.reply }]);
      flashReactor();
      return;
    }
    // Phase 4: route supported natural-language Windows requests through the typed action engine.
    // Unknown requests continue to the normal AI conversation without being blocked.
    if (value.length <= 160) {
      try {
        const routed = await readJson(await fetch(`${API}/windows/intelligence/route`, {
          method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text: value }),
        }));
        if (routed.matched) {
          if (routed.type === "action") {
            setMessages(current => [...current, { role: "arcana", text: routed.description,
              action: { id: routed.id, label: routed.label, state: "pending", scope: "windows" } }]);
          } else if (routed.type === "status") {
            setMessages(current => [...current, { role: "arcana", text: `${routed.summary}\\n${JSON.stringify(routed.result, null, 2)}` }]);
          } else if (routed.type === "search") {
            const lines = (routed.items || []).map((item: any) => `${item.kind}: ${item.name} — ${item.path}`);
            setMessages(current => [...current, { role: "arcana", text: lines.length
              ? `${routed.summary}\\n${lines.join("\\n")}\\nSelect a result in the System workspace to open it.`
              : `${routed.summary}\\nNo matching files or folders were found.` }]);
          } else {
            setMessages(current => [...current, { role: "arcana", text: routed.message || "I could not complete that request." }]);
          }
          return;
        }
      } catch { /* unsupported or unavailable intent routing falls through to normal chat */ }
    }
    // Existing quick actions remain available for their original fixed command patterns.
    if (value.length <= 120) {
      try {
        const proposal = await readJson(await fetch(`${API}/actions/propose`, {
          method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text: value }),
        }));
        if (proposal.matched) {
          setMessages(current => [...current, proposal.invalid
            ? { role: "arcana", text: proposal.message }
            : { role: "arcana", text: proposal.description, action: { id: proposal.id, label: proposal.label, state: "pending" } }]);
          return;
        }
      } catch { /* fall through to a normal reply */ }
    }
    await runTurn({ text: value, conversation_id: conversationId });
  }

  function setActionState(index: number, state: "done" | "cancelled", result?: string) {
    setMessages(current => current.map((item, position) => position === index && item.action
      ? { ...item, action: { ...item.action, state, result } } : item));
  }

  async function confirmAction(index: number) {
    const action = messages[index]?.action;
    if (!action) return;
    try {
      const endpoint = action.scope === "windows" ? `${API}/windows/actions/${action.id}/confirm` : `${API}/actions/${action.id}/confirm`;
      const data = await readJson(await fetch(endpoint, { method: "POST" }));
      setActionState(index, "done", data.message);
    } catch (error) { setActionState(index, "done", errorText(error)); }
  }

  async function cancelAction(index: number) {
    const action = messages[index]?.action;
    if (!action) return;
    try {
      const endpoint = action.scope === "windows" ? `${API}/windows/actions/${action.id}/cancel` : `${API}/actions/${action.id}/cancel`;
      await fetch(endpoint, { method: "POST" });
    } catch { /* local UI still marks the proposal cancelled */ }
    setActionState(index, "cancelled");
  }

  async function copyMessage(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setStatus("Copied to clipboard");
    } catch { setStatus("Couldn't copy. Select the text and copy it instead."); }
  }

  // Regenerate removes the reply and asks again to the same question.
  async function regenerate(index: number) {
    const message = messages[index];
    if (!message?.id || busy || conversationId === null) return;
    setMessages(current => current.slice(0, index));
    await runTurn({ conversation_id: conversationId, regenerate: true, truncate_from: message.id });
  }

  function startEdit(index: number) {
    setEditing({ index, text: messages[index].text });
  }

  // Editing a message removes it and everything after it, then sends the corrected text.
  async function saveEdit() {
    if (!editing || busy || conversationId === null) return;
    const text = editing.text.trim();
    const message = messages[editing.index];
    setEditing(null);
    if (!text) return;
    if (!message?.id) { setStatus("Wait a moment for this message to save, then edit it."); return; }
    setMessages(current => [...current.slice(0, editing.index), { role: "you", text }]);
    await runTurn({ text, conversation_id: conversationId, truncate_from: message.id });
  }

  async function listenOffline() {
    // The offline model is English-only, so refuse rather than produce garbage for Russian.
    if (settings.voice_profile === "Russian Male") {
      setStatus("Offline dictation supports English only. Use browser speech, or switch to British Male.");
      setListening(false);
      return;
    }
    const token = { cancelled: false };
    offlineListenRef.current = token;
    try {
      const response = await fetch(`${API}/listen`, { method: "POST" });
      const data = await readJson(response);
      if (token.cancelled) return;
      setDraft(data.text);
      setStatus("Voice captured");
    } catch (error) {
      if (!token.cancelled) setStatus(errorText(error));
    } finally {
      if (offlineListenRef.current === token) {
        offlineListenRef.current = null;
        setListening(false);
      }
    }
  }

  function startListening() {
    if (listening) {
      recognitionRef.current?.stop?.();
      // Cancelling stops the UI from using the result. The service finishes its current capture in the background.
      if (offlineListenRef.current) offlineListenRef.current.cancelled = true;
      offlineListenRef.current = null;
      setListening(false);
      setStatus("Ready");
      return;
    }
    setLiveText("");
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setListening(true);
      void listenOffline();
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.lang = settings.voice_profile === "Russian Male" ? "ru-RU" : "en-GB";
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.onstart = () => { setListening(true); setStatus("Listening…"); };
    recognition.onresult = (event: any) => {
      let transcript = "";
      for (let i = event.resultIndex; i < event.results.length; i++) transcript += event.results[i][0].transcript;
      setDraft(transcript);
      setLiveText(transcript);
    };
    recognition.onerror = (event: any) => {
      const error = event.error || "recognition failed";
      if (error !== "not-allowed") {
        setStatus("Browser speech recognition unavailable; trying offline microphone…");
        setListening(true);
        void listenOffline();
      } else {
        setStatus("Microphone permission was denied. Allow microphone access for Arcana in Windows settings.");
        setListening(false);
      }
    };
    recognition.onend = () => {
      // Don't clear the indicator while an offline capture is still running.
      if (!offlineListenRef.current) { setListening(false); setStatus("Ready"); }
    };
    recognitionRef.current = recognition;
    try { recognition.start(); }
    catch { setListening(false); void listenOffline(); }
  }

  async function saveSettings(next = settings) {
    try {
      const response = await fetch(`${API}/settings`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify(next)
      });
      const data = await readJson(response);
      setSettings(data);
      setStatus("Settings saved");
    } catch (error) { setStatus(errorText(error)); }
  }

  useEffect(() => {
    if (activeTab !== "Memory") return;
    const timer = window.setTimeout(() => void refreshMemories(memoryQuery), 220);
    return () => window.clearTimeout(timer);
    // refreshMemories reads the latest query and tag, so these inputs are what should re-run it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [memoryQuery, memoryTag, activeTab]);

  useEffect(() => {
    if (activeTab === "Settings") { void loadKeys(); void loadReports(); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab]);

  // Errors from the window itself are saved locally. Repeats are throttled so one fault can't flood the log.
  useEffect(() => {
    let last = 0;
    const save = (message: string, trace = "") => {
      const now = Date.now();
      if (now - last < 2000) return;
      last = now;
      void fetch(`${API}/reports/client`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ message: message.slice(0, 2000), trace: trace.slice(0, 6000) }),
      }).catch(() => undefined);
    };
    const onError = (event: ErrorEvent) => save(event.message || "Unknown window error", event.error?.stack || "");
    const onRejection = (event: PromiseRejectionEvent) =>
      save(String(event.reason?.message ?? event.reason ?? "Unhandled promise rejection"), event.reason?.stack || "");
    window.addEventListener("error", onError);
    window.addEventListener("unhandledrejection", onRejection);
    return () => {
      window.removeEventListener("error", onError);
      window.removeEventListener("unhandledrejection", onRejection);
    };
  }, []);

  // Easter egg: the Konami code flashes the reactor.
  useEffect(() => {
    let progress: string[] = [];
    const onKey = (event: KeyboardEvent) => {
      const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
      progress = [...progress, key].slice(-KONAMI.length);
      if (progress.join(",") === KONAMI.join(",")) {
        progress = [];
        flashReactor();
        setStatus("Reactor override accepted. Enjoy the view.");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function flashReactor() {
    setPulse(true);
    window.setTimeout(() => setPulse(false), 1400);
  }

  async function loadReports() {
    try { setReportInfo(await readJson(await fetch(`${API}/reports`))); }
    catch { setReportInfo(null); }
  }

  async function showReports() {
    try {
      const response = await fetch(`${API}/reports/text`);
      if (!response.ok) await readJson(response);
      setReportText(await response.text());
    } catch (error) { setStatus(errorText(error)); }
  }

  async function exportReports() {
    try {
      const response = await fetch(`${API}/reports/text`);
      if (!response.ok) await readJson(response);
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "arcana-error-reports.txt";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setStatus("Error reports exported.");
    } catch (error) { setStatus(errorText(error)); }
  }

  async function clearReports() {
    try {
      await readJson(await fetch(`${API}/reports`, { method: "DELETE" }));
      setReportText(null);
      await loadReports();
      setStatus("Error reports cleared.");
    } catch (error) { setStatus(errorText(error)); }
  }

  async function loadKeys() {
    try { setKeys(await readJson(await fetch(`${API}/keys`))); }
    catch (error) { setStatus(errorText(error)); }
  }

  async function refreshTags() {
    try {
      const response = await fetch(`${API}/memories/tags`);
      if (response.ok) setTagList(await response.json());
    } catch { /* tags are optional */ }
  }

  async function exportData() {
    try {
      const response = await fetch(`${API}/export`);
      if (!response.ok) await readJson(response);
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = `arcana-export-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setStatus("Export ready. Check your Downloads folder.");
    } catch (error) { setStatus(errorText(error)); }
  }

  async function refreshMemories(query: string = memoryQuery) {
    try {
      const tagPart = memoryTag ? `&tag=${encodeURIComponent(memoryTag)}` : "";
      const response = await fetch(`${API}/memories?q=${encodeURIComponent(query)}&limit=300${tagPart}`);
      if (response.ok) setMemories(await response.json());
      void refreshTags();
    } catch (error) { setStatus(errorText(error)); }
  }

  async function saveMemoryEdit() {
    if (!memoryEditing) return;
    const text = memoryEditing.text.trim();
    if (!text) { setMemoryMessage("A memory can't be empty."); return; }
    const tags = memoryEditing.tags.split(",").map(tag => tag.trim()).filter(Boolean);
    try {
      const data = await readJson(await fetch(`${API}/memories/${memoryEditing.id}`, {
        method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify({ text, tags }),
      }));
      setMemories(current => current.map(memory => memory.id === data.id ? { ...memory, text: data.text, tags: data.tags } : memory));
      void refreshTags();
      setMemoryEditing(null);
      setMemoryMessage("Memory updated.");
    } catch (error) { setMemoryMessage(errorText(error)); }
  }

  async function deleteMemory(id: number) {
    try {
      const data = await readJson(await fetch(`${API}/memories/${id}`, { method: "DELETE" }));
      if (data.deleted) setMemories(current => current.filter(memory => memory.id !== id));
      else setStatus("That memory was already removed.");
    } catch (error) { setStatus(errorText(error)); }
  }

  async function renameConversation(item: Conversation) {
    const title = window.prompt("Rename chat", item.title || "New chat");
    if (title === null || !title.trim()) return;
    try {
      await readJson(await fetch(`${API}/conversations/${item.id}`, {
        method: "PATCH", headers: { "content-type": "application/json" },
        body: JSON.stringify({ title: title.trim() })
      }));
      await loadConversations();
    } catch (error) { setStatus(errorText(error)); }
  }

  async function deleteConversation(id: number) {
    try {
      await readJson(await fetch(`${API}/conversations/${id}`, { method: "DELETE" }));
      if (conversationId === id) await createConversation();
      await loadConversations();
    } catch (error) { setStatus(errorText(error)); }
  }

  async function runVoiceCheck() {
    setChecking(true);
    try {
      const data = await readJson(await fetch(`${API}/voice/diagnostics?profile=${encodeURIComponent(settings.voice_profile)}`));
      setVoiceChecks(data.checks);
    } catch (error) { setStatus(errorText(error)); }
    finally { setChecking(false); }
  }

  async function stopSpeaking() {
    try { await readJson(await fetch(`${API}/voice/stop`, { method: "POST" })); }
    catch (error) { setStatus(errorText(error)); }
  }

  async function testVoice() {
    try {
      await saveSettings();
      await readJson(await fetch(`${API}/speak`, { method: "POST" }));
      setStatus("Playing voice test");
    } catch (error) { setStatus(errorText(error)); }
  }

  function setPreference<K extends keyof Settings>(key: K, value: Settings[K]) {
    setSettings(current => ({ ...current, [key]: value }));
  }

  // Changes one colour token. The accent is also kept in the backend's accent setting.
  function setThemeColor(key: TokenKey, value: string) {
    setSettings(current => ({
      ...current,
      theme_overrides: { ...current.theme_overrides, [key]: value },
      ...(key === "accent" ? { accent: value } : {}),
    }));
  }

  function resetThemeColor(key: TokenKey) {
    setSettings(current => {
      const overrides = { ...current.theme_overrides };
      delete overrides[key];
      return { ...current, theme_overrides: overrides };
    });
  }

  // Applying a preset clears colour overrides and sets that preset's HUD default. Saved immediately.
  function applyPreset(name: ThemePreset) {
    const next: Settings = {
      ...settings,
      theme_preset: name,
      theme_overrides: {},
      accent: PRESETS[name].colors.accent,
      hud_enabled: PRESETS[name].hudDefault,
    };
    setSettings(next);
    void saveSettings(next);
  }

  return (
    <main className={`app theme-${settings.theme_preset} ${settings.hud_enabled ? "hud-on" : ""} ${pulse ? "egg-pulse" : ""}`}
      style={themeVariables(settings.theme_preset, settings.theme_overrides) as React.CSSProperties}>
      <SetupWizard open={setupOpen} onClose={() => setSetupOpen(false)} onSaved={() => { void loadKeys(); setStatus("Arcana ready"); }} />
      <HudCanvas enabled={settings.hud_enabled} quiet={activeTab !== "Chat"} userLevel={micLevel} speaking={speakingRef}
        listening={listening} thinking={busy}
        palette={(() => { const c = effectiveColors(settings.theme_preset, settings.theme_overrides); return { hud: c.hud, hudBg: c.hudBg, bg: c.bg }; })()} />
      <aside className={`rail ${sidebarOpen ? "open" : ""}`} aria-label="Navigation">
        <div className="rail-brand">
          <div className="rail-core"><Sparkles size={18}/></div>
          <span className="rail-wordmark">Arcana</span>
        </div>
        <nav className="rail-nav" aria-label="Main navigation">
          <span className="rail-indicator" style={{ transform: `translateY(${Math.max(0, TABS.findIndex(tab => tab.id === activeTab)) * 49}px)` }}/>
          {TABS.map(tab => {
            const Icon = tab.icon;
            return (
              <button key={tab.id} className={`rail-item ${activeTab === tab.id ? "active" : ""}`}
                onClick={() => { setActiveTab(tab.id); if (tab.id === "Memory") void refreshMemories(memoryQuery); }}
                title={tab.label} aria-label={tab.label} aria-current={activeTab === tab.id ? "page" : undefined}>
                <Icon size={19}/><span>{tab.label}</span>
              </button>
            );
          })}
        </nav>
        <div className="rail-foot">
          <button className="rail-item" onClick={createConversation} title="New chat"><Plus size={19}/><span>New chat</span></button>
          <button className={`rail-item ${historyOpen ? "active" : ""}`} onClick={() => setHistoryOpen(open => !open)} title="Chats"><MessageCircle size={19}/><span>Chats</span></button>
        </div>
        {historyOpen && (
          <div className="history-drawer" role="dialog" aria-label="Recent chats">
            <div className="history-drawer-head"><strong>Recent chats</strong><button className="icon-button" onClick={() => setHistoryOpen(false)} aria-label="Close chats"><X size={16}/></button></div>
            <div className="side-history">
              {conversations.slice(0, 40).map((item, index) => (
                <button key={item.id} className={`history-link ${conversationId === item.id ? "selected" : ""}`}
                  style={{ animationDelay: `${index * 25}ms` }}
                  onClick={() => { void loadConversation(item.id); setHistoryOpen(false); }} title={item.title}>
                  <MessageCircle size={15}/><span>{item.title || "New chat"}</span>
                </button>
              ))}
              {conversations.length === 0 && <p className="side-empty">Your chats will appear here.</p>}
            </div>
          </div>
        )}
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div className="top-brand">
            <button className="icon-button mobile-menu" onClick={() => setSidebarOpen(value => !value)} title="Toggle menu" aria-label="Toggle menu"><Waves size={18}/></button>
            <span className={`status-led ${listening ? "listening" : ""}`} aria-hidden="true"/>
            <span className="status-pill">{status}</span>
          </div>
          <div className="top-actions">
            <button className="icon-button" title={settings.voice_enabled ? "Mute spoken replies" : "Enable spoken replies"}
              onClick={() => { const next = { ...settings, voice_enabled: !settings.voice_enabled }; setSettings(next); void saveSettings(next); }}>
              {settings.voice_enabled ? <Volume2 size={18}/> : <VolumeX size={18}/>}
            </button>
          </div>
        </header>

        {activeTab === "Chat" && <section className="chat-screen">
          <div className="chat-scroll">
            {messages.length === 0 ? (
              <div className="welcome welcome-command">
                <div className="welcome-copy">
                  <span className="eyebrow">PERSONAL AI SYSTEM · BENGALURU NODE</span>
                  <h1>Intelligence,<br/><em>at your command.</em></h1>
                  <p>I'm Arcana. Your assistant for ideas, research, music, productivity and the things you want to get done.</p>
                  <div className="welcome-actions">
                    <button onClick={() => setDraft("Help me plan my day.")}>Plan my day <span>↗</span></button>
                    <button onClick={() => setDraft("Explain a topic to me.")}>Explain something <span>↗</span></button>
                    <button onClick={() => setDraft("Play something I might like.")}>Discover music <span>↗</span></button>
                  </div>
                  <div className="welcome-foot"><span className="core-live-dot"/> LOCAL INTERFACE <i/> ENCRYPTED MEMORY <i/> VOICE READY</div>
                </div>
                <div className="welcome-core"><ArcanaCore state={busy ? "thinking" : listening ? "listening" : "idle"} label={busy ? "PROCESSING REQUEST" : listening ? "LISTENING FOR INPUT" : "SYSTEM STANDING BY"}/></div>
              </div>
            ) : (
              <div className="message-list">
                {messages.map((message, index) => {
                  const isLast = index === messages.length - 1;
                  const editHere = editing && editing.index === index ? editing : null;
                  return (
                    <article className={`message-row ${message.role}`} key={message.id ?? `local-${index}`}>
                      {message.role === "arcana" && <div className="assistant-avatar"><Sparkles size={15}/></div>}
                      <div className="message-bubble">
                        <div className="message-author">{message.role === "you" ? "You" : "Arcana"}</div>
                        {editHere ? (
                          <div className="message-edit">
                            <textarea value={editHere.text} rows={3} autoFocus aria-label="Edit message"
                              onChange={event => setEditing({ index, text: event.target.value })}
                              onKeyDown={event => {
                                if (event.key === "Escape") setEditing(null);
                                if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void saveEdit(); }
                              }}/>
                            <div className="inline-actions">
                              <button className="primary-button" onClick={() => void saveEdit()}><Check size={14}/> Save and resend</button>
                              <button className="secondary-button" onClick={() => setEditing(null)}>Cancel</button>
                            </div>
                          </div>
                        ) : message.action ? (
                          <div className="action-card">
                            <p>{message.text}</p>
                            {message.action.state === "pending" && (
                              <div className="inline-actions">
                                <button className="primary-button" onClick={() => void confirmAction(index)}><Check size={14}/> {message.action.label}</button>
                                <button className="secondary-button" onClick={() => void cancelAction(index)}>Cancel</button>
                              </div>
                            )}
                            {message.action.state === "done" && <p className="action-result">{message.action.result}</p>}
                            {message.action.state === "cancelled" && <p className="action-result muted">Cancelled. Nothing was run.</p>}
                          </div>
                        ) : message.streaming && message.text === "" ? (
                          <div className="thinking"><span/><span/><span/> Arcana is thinking</div>
                        ) : (
                          <p className={message.streaming ? "streaming" : ""}>{message.text}{message.streaming && <i className="caret" aria-hidden="true"/>}</p>
                        )}
                        {!editHere && !message.streaming && (
                          <div className="message-actions">
                            <button className="text-button" onClick={() => void copyMessage(message.text)}><Copy size={13}/> Copy</button>
                            {message.role === "you" && message.id && !busy && (
                              <button className="text-button" onClick={() => startEdit(index)}><Pencil size={13}/> Edit</button>
                            )}
                            {message.role === "arcana" && message.id && isLast && !busy && (
                              <button className="text-button" onClick={() => void regenerate(index)}><RotateCcw size={13}/> Regenerate</button>
                            )}
                          </div>
                        )}
                      </div>
                    </article>
                  );
                })}
                <div ref={messagesEnd}/>
              </div>
            )}
          </div>
          <div className="composer-wrap">
            <div className="composer">
              <textarea ref={composerRef} value={draft} onChange={event => setDraft(event.target.value)}
                onKeyDown={event => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void send(); } }}
                placeholder="Message Arcana…" rows={1} aria-label="Message Arcana"/>
              <div className="composer-actions">
                <span className="composer-hint">Enter to send · Shift + Enter for a new line</span>
                <button className={`mic-button ${listening ? "listening" : ""}`} onClick={startListening}
                  title={voiceSessionActive ? "Turn off wake word mode before using one-shot dictation" : (listening ? "Stop listening" : "Start voice input")} disabled={voiceSessionActive}>{listening ? <MicOff size={18}/> : <Mic size={18}/>}</button>
                <button className="send-button" onClick={() => void send()} disabled={busy || !draft.trim()}>
                  <Send size={17}/>
                </button>
              </div>
            </div>
            <p className="privacy-note">Arcana can make mistakes. Check important information.</p>
          </div>
        </section>}

        {activeTab === "History" && <section className="content-page">
          <div className="page-title"><div><span className="eyebrow">YOUR WORKSPACE</span><h1>Conversation history</h1><p>Pick up where you left off.</p></div><button className="primary-button" onClick={createConversation}><Plus size={16}/> New chat</button></div>
          <div className="conversation-grid stagger">
            {conversations.map(item => (
              <article className="conversation-card" key={item.id}>
                <button className="conversation-open" onClick={() => void loadConversation(item.id)}>
                  <MessageCircle size={17}/><strong>{item.title || "New chat"}</strong>
                  <span>{item.preview || "No messages yet"}</span>
                  <small>{item.updated_at || ""}</small>
                </button>
                <button className="delete-button" onClick={() => void renameConversation(item)} title="Rename chat"><Pencil size={15}/></button>
                <button className="delete-button" onClick={() => void deleteConversation(item.id)} title="Delete conversation"><Trash2 size={15}/></button>
              </article>
            ))}
            {conversations.length === 0 && <div className="empty-state">No conversations yet. Start a new chat.</div>}
          </div>
        </section>}

        {activeTab === "Memory" && <section className="content-page memory-page">
          <div className="page-title">
            <div><span className="eyebrow">LOCAL KNOWLEDGE</span><h1>Memory</h1><p>Everything Arcana remembers, stored on this device. Search it, tag it, edit it, or delete what you don't want kept.</p></div>
            <button className="secondary-button" onClick={() => void refreshMemories(memoryQuery)}>Refresh</button>
          </div>
          <div className="memory-toolbar">
            <div className="memory-search">
              <Search size={16}/>
              <input value={memoryQuery} maxLength={200} placeholder="Search memories" aria-label="Search memories"
                onChange={event => setMemoryQuery(event.target.value)}/>
              {memoryQuery && <button className="icon-button" onClick={() => setMemoryQuery("")} aria-label="Clear search"><X size={14}/></button>}
            </div>
            <span className="memory-count">
              {memories.length} {memories.length === 1 ? "memory" : "memories"}{memoryQuery ? ` matching "${memoryQuery}"` : ""}{memoryTag ? ` tagged "${memoryTag}"` : ""}
            </span>
          </div>
          {tagList.length > 0 && (
            <div className="tag-filter" role="toolbar" aria-label="Filter by tag">
              <button className={`tag-chip ${memoryTag === "" ? "active" : ""}`} onClick={() => setMemoryTag("")}>All</button>
              {tagList.map(item => (
                <button key={item.tag} className={`tag-chip ${memoryTag === item.tag ? "active" : ""}`}
                  onClick={() => setMemoryTag(memoryTag === item.tag ? "" : item.tag)} aria-pressed={memoryTag === item.tag}>
                  {item.tag}<small>{item.count}</small>
                </button>
              ))}
            </div>
          )}
          {memoryMessage && <p className="music-status" role="status">{memoryMessage}</p>}
          <div className="memory-grid stagger">
            {memories.map(memory => memoryEditing && memoryEditing.id === memory.id ? (
              <article className="memory-card editing" key={memory.id}>
                <span>EDITING #{memory.id}</span>
                <textarea value={memoryEditing.text} maxLength={500} rows={3} aria-label="Edit memory"
                  onChange={event => setMemoryEditing({ ...memoryEditing, text: event.target.value })}
                  onKeyDown={event => { if (event.key === "Escape") setMemoryEditing(null); }}/>
                <input className="tag-input" value={memoryEditing.tags} maxLength={200} aria-label="Tags, separated by commas"
                  placeholder="Tags, separated by commas" onChange={event => setMemoryEditing({ ...memoryEditing, tags: event.target.value })}/>
                <div className="inline-actions">
                  <button className="primary-button" onClick={() => void saveMemoryEdit()}><Check size={15}/> Save</button>
                  <button className="secondary-button" onClick={() => setMemoryEditing(null)}>Cancel</button>
                </div>
              </article>
            ) : (
              <article className="memory-card" key={memory.id}>
                <span>MEMORY #{memory.id}</span>
                <p>{highlightMatches(memory.text, memoryQuery)}</p>
                {memory.tags && memory.tags.length > 0 && (
                  <div className="tag-row">
                    {memory.tags.map(tag => (
                      <button key={tag} className="tag-pill" onClick={() => setMemoryTag(tag)} title={`Show memories tagged ${tag}`}>{tag}</button>
                    ))}
                  </div>
                )}
                <div className="memory-actions">
                  <small className="memory-date">{memory.created_at ? memory.created_at.slice(0, 10) : ""}</small>
                  <button className="text-button" onClick={() => { setMemoryEditing({ id: memory.id, text: memory.text, tags: (memory.tags || []).join(", ") }); setMemoryMessage(""); }}><Pencil size={13}/> Edit</button>
                  <button className="delete-button" onClick={() => void deleteMemory(memory.id)} title="Delete memory" aria-label="Delete memory"><Trash2 size={15}/></button>
                </div>
              </article>
            ))}
            {memories.length === 0 && (
              <div className="empty-state">
                {memoryQuery || memoryTag ? "Nothing matches these filters." : "No saved memories yet. Type /remember followed by a fact in chat."}
              </div>
            )}
          </div>
        </section>}

        {activeTab === "Projects" && <Suspense fallback={<div className="content-page"><p className="muted">Loading project workspaces…</p></div>}><ProjectsPanel /></Suspense>}
        {activeTab === "Modules" && <Suspense fallback={<div className="content-page"><p className="muted">Loading modules…</p></div>}><ModulesPanel /></Suspense>}
        {activeTab === "Brain" && <BrainPanel />}
        {activeTab === "System" && <SystemPanel />}
        {activeTab === "Productivity" && <ProductivityPanel />}
        {activeTab === "Advanced" && <AdvancedPanel />}
        {activeTab === "Companion" && <CompanionPanel listening={listening || voiceSessionActive} thinking={busy} micLevel={micLevel} />}
        {activeTab === "Widgets" && <LiveWidgetsPanel />}
        {activeTab === "Tasks" && <TasksPanel />}
        {activeTab === "Music" && <MusicPanel />}
        {activeTab === "Browser" && <BrowserPanel />}
        {activeTab === "Voice" && <section className="content-page">
          <div className="page-title"><div><span className="eyebrow">SPEECH & LISTENING</span><h1>Voice</h1><p>Choose how Arcana sounds and how you speak to it.</p></div></div>
          <div className="settings-card voice-card">
            <div className="voice-preview-icon"><AudioLines size={25}/></div>
            <div className="voice-fields">
              <label>Voice profile
                <select value={settings.voice_profile} onChange={event => setPreference("voice_profile", event.target.value)}>
                  <option value="British Male">British male · English (UK)</option>
                  <option value="Russian Male">Russian male · Русский</option>
                </select>
              </label>
              <label>Speaking style
                <select value={settings.voice_style} onChange={event => setPreference("voice_style", event.target.value)}>
                  <option>Natural</option><option>Warm & relaxed</option><option>Bright & expressive</option>
                </select>
              </label>
              <label className="range-field">Speaking speed: {settings.voice_rate > 0 ? "+" : ""}{settings.voice_rate}
                <input type="range" min={-10} max={10} step={1} value={settings.voice_rate}
                  onChange={event => setPreference("voice_rate", Number(event.target.value))}/>
              </label>
              <label className="range-field">Volume: {settings.voice_volume}%
                <input type="range" min={0} max={100} step={5} value={settings.voice_volume}
                  onChange={event => setPreference("voice_volume", Number(event.target.value))}/>
              </label>
              <div className="voice-availability">
                {voiceInfo?.profiles?.[settings.voice_profile]?.available
                  ? <><Check size={15}/> Installed voice: {voiceInfo.profiles[settings.voice_profile].voice_name}</>
                  : <><X size={15}/> Matching Windows voice not detected. Install the language voice in Windows Settings.</>}
              </div>
              <div className="inline-actions"><button className="primary-button" onClick={() => void saveSettings()}><Check size={16}/> Save voice</button><button className="secondary-button" onClick={() => void testVoice()}><AudioLines size={16}/> Test voice</button><button className="secondary-button" onClick={() => void stopSpeaking()}><VolumeX size={16}/> Stop speaking</button></div>
            </div>
          </div>
          <div className="settings-card live-transcript">
            <div className="live-head"><strong>Live transcript</strong><span className={`live-dot ${listening ? "on" : ""}`} aria-hidden="true"/></div>
            <p className={liveText ? "" : "muted"}>
              {liveText || (listening ? "Listening… start speaking." : "Press the mic in Chat and your words will appear here as you speak.")}
            </p>
          </div>
          <div className="settings-card voice-check">
            <div>
              <strong>Voice check</strong>
              <p>Finds the exact step that isn't working: Windows speech, the installed voice, the offline recogniser, the speech model, or the microphone.</p>
            </div>
            <button className="secondary-button" onClick={() => void runVoiceCheck()} disabled={checking}>
              {checking ? "Checking..." : "Run voice check"}
            </button>
            {voiceChecks && (
              <ul className="voice-check-list">
                {voiceChecks.map(check => (
                  <li key={check.name} className={check.ok ? "ok" : "fail"}>
                    {check.ok ? <Check size={15}/> : <X size={15}/>}
                    <span><strong>{check.name}</strong> {check.detail}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div className="settings-card voice-toggle">
            <div><strong>Spoken AI replies</strong><p>Read Arcana's replies aloud using your selected Windows voice. No extra Gemini speech request.</p></div>
            <button className={`switch ${settings.voice_enabled ? "on" : ""}`} onClick={() => { const next = { ...settings, voice_enabled: !settings.voice_enabled }; setSettings(next); void saveSettings(next); }} aria-label="Toggle spoken replies"><span/></button>
          </div>
          <div className="settings-card voice-toggle">
            <div><strong>Wake word & continuous conversation</strong><p>When enabled, Arcana listens locally for “Arcana” using a restricted Vosk wake grammar and a second full-model confirmation. This reduces accidental activations. After activation, it handles multiple spoken turns and pauses after 30 seconds of silence. The microphone stays active until you switch this off.</p></div>
            <button className={`switch ${voiceSessionActive ? "on" : ""}`} onClick={() => void toggleVoiceSession()} aria-label="Toggle wake word listening"><span/></button>
          </div>
          <div className="settings-card voice-toggle">
            <div><strong>Microphone input</strong><p>Use your microphone to dictate a message. Recognition uses the selected language when supported.</p></div>
            <button className="secondary-button" onClick={startListening} disabled={listening || voiceSessionActive}>{voiceSessionActive ? "Wake word mode is active" : (listening ? "Listening…" : "Try microphone")}</button>
          </div>
        </section>}

        {activeTab === "Settings" && <section className="content-page settings-page">
          <div className="page-title"><div><span className="eyebrow">CONTROL CENTRE</span><h1>Settings</h1><p>Your keys, privacy and data. Everything stays on this computer.</p></div></div>

          <h2 className="group-title">Keys</h2>
          <div className="settings-card key-card">
            {[["Gemini", "Powers chat, streamed replies and speech.", keys?.gemini], ["Groq", "Optional AI provider or fallback.", keys?.groq], ["YouTube", "Powers YouTube search in the Music tab.", keys?.youtube], ["Last.fm", "Enables Last.fm account connection and scrobbling.", keys?.lastfm]].map(([name, purpose, info]: any) => (
              <div key={name} className="key-row">
                <div><strong>{name}</strong><p>{purpose}</p></div>
                <span className={`key-status ${info?.configured ? "ok" : "fail"}`}>
                  {!keys ? "Checking…" : info?.configured ? <><Check size={14}/> Set, ends in {info.hint}</> : <><X size={14}/> Not set</>}
                </span>
              </div>
            ))}
            <p className="muted small">Credentials are encrypted for your Windows account and stored locally. Arcana never writes keys entered here to .env or displays them in full.</p>
            <div className="inline-actions">
              <button className="secondary-button" onClick={() => void loadKeys()}>Check again</button>
              <button className="primary-button" onClick={() => setSetupOpen(true)}><KeyRound size={15}/> Manage API keys</button>
            </div>
          </div>

          <h2 className="group-title">Shortcuts</h2>
          <div className="settings-card appearance-card">
            <div><strong>Bring Arcana to the front</strong><p>Press Ctrl + Shift + Space from anywhere. Arcana opens with the message box ready for you.</p></div>
            <kbd className="shortcut-key">Ctrl + Shift + Space</kbd>
          </div>

          <h2 className="group-title">Error reports</h2>
          <div className="settings-card reports-card">
            <div className="key-row">
              <div><strong>Saved on this computer</strong><p>Problems Arcana ran into. API keys are removed before saving, and nothing is sent anywhere.</p></div>
              <span className="key-status">{reportInfo ? `${reportInfo.count} report${reportInfo.count === 1 ? "" : "s"}` : "Checking…"}</span>
            </div>
            <div className="inline-actions">
              <button className="secondary-button" onClick={() => void showReports()}>View</button>
              <button className="secondary-button" onClick={() => void exportReports()}>Export</button>
              <button className="text-button" onClick={() => void clearReports()}>Clear</button>
            </div>
            {reportText !== null && <pre className="report-text">{reportText}</pre>}
          </div>

          <h2 className="group-title">Intelligence & API usage</h2>
          <div className="settings-card appearance-card">
            <div><strong>Cloud policy for task planning</strong><p>These preferences control cloud reasoning when Arcana creates task plans. Simple tasks can use the local planner; ordinary AI chat still uses your configured provider.</p></div>
            <select value={settings.cloud_ai_policy} onChange={event => { const next = { ...settings, cloud_ai_policy: event.target.value as Settings["cloud_ai_policy"] }; setSettings(next); void saveSettings(next); }} aria-label="Cloud reasoning policy">
              <option value="disabled">Disabled for tool execution</option>
              <option value="selective">Selective (recommended)</option>
              <option value="always">Always use cloud planning</option>
            </select>
          </div>
          <div className="settings-card appearance-card">
            <div><strong>Include local memories in task planning</strong><p>When the multi-step planner is enabled, it will retrieve relevant saved memories locally without a separate Gemini or Groq request.</p></div>
            <button className={`switch ${settings.local_memory_planning ? "on" : ""}`} onClick={() => { const next = { ...settings, local_memory_planning: !settings.local_memory_planning }; setSettings(next); void saveSettings(next); }} aria-label="Toggle local memory planning"><span/></button>
          </div>
          <div className="settings-card appearance-card">
            <div><strong>Allow cloud document summarisation</strong><p>When enabled, Arcana may send the text of a selected knowledge-library document to your configured AI provider to create a higher-quality summary. Off by default; local extractive summaries still work.</p></div>
            <button className={"switch " + (settings.cloud_document_processing ? "on" : "")} onClick={() => { const next = { ...settings, cloud_document_processing: !settings.cloud_document_processing }; setSettings(next); void saveSettings(next); }} aria-label="Toggle cloud document summarisation"><span/></button>
          </div>
          <div className="settings-card appearance-card">
            <div><strong>Automatic Groq fallback</strong><p>When disabled, Arcana will not contact Groq automatically if Gemini fails. This also applies to ordinary AI chat.</p></div>
            <button className={`switch ${settings.fallback_enabled ? "on" : ""}`} onClick={() => { const next = { ...settings, fallback_enabled: !settings.fallback_enabled }; setSettings(next); void saveSettings(next); }} aria-label="Toggle Groq fallback"><span/></button>
          </div>

          <h2 className="group-title">Privacy</h2>
          <div className="settings-card appearance-card">
            <div><strong>Remember facts automatically</strong><p>When off, Arcana only saves memories you add yourself with /remember.</p></div>
            <button className={`switch ${settings.auto_memory ? "on" : ""}`}
              onClick={() => { const next = { ...settings, auto_memory: !settings.auto_memory }; setSettings(next); void saveSettings(next); }}
              aria-label="Toggle automatic memory"><span/></button>
          </div>

          <h2 className="group-title">Your data</h2>
          <div className="settings-card appearance-card">
            <div><strong>Export everything</strong><p>Downloads all chats and memories as one JSON file.</p></div>
            <button className="primary-button" onClick={() => void exportData()}>Export</button>
          </div>
        </section>}

        {activeTab === "Appearance" && <section className="content-page appearance-page">
          <div className="page-title"><div><span className="eyebrow">MAKE IT YOURS</span><h1>Appearance</h1><p>Pick a theme, then change any colour you like. Each change applies straight away.</p></div></div>

          <h2 className="group-title">Themes</h2>
          <div className="preset-grid">
            {PRESET_NAMES.map(name => {
              const preset = PRESETS[name];
              const chosen = settings.theme_preset === name;
              return (
                <button key={name} className={`preset-card ${chosen ? "chosen" : ""}`} onClick={() => applyPreset(name)} aria-pressed={chosen}>
                  <span className="preset-swatch" style={{ background: preset.colors.bg, borderColor: preset.colors.line }}>
                    <i style={{ background: preset.colors.accent }}/><i style={{ background: preset.colors.text }}/><i style={{ background: preset.colors.surface2 }}/>
                  </span>
                  <strong>{preset.name}</strong>
                  <small>{preset.description}</small>
                </button>
              );
            })}
          </div>

          <h2 className="group-title">Colours</h2>
          <div className="colour-grid">
            {TOKENS.map(token => {
              const current = effectiveColors(settings.theme_preset, settings.theme_overrides)[token.key];
              const overridden = Boolean(settings.theme_overrides[token.key]);
              return (
                <div key={token.key} className="colour-row">
                  <div className="colour-label"><strong>{token.label}</strong><small>{token.hint}</small></div>
                  <input type="color" value={current} onChange={event => setThemeColor(token.key, event.target.value)} aria-label={token.label}/>
                  <button className="text-button" onClick={() => resetThemeColor(token.key)} disabled={!overridden} title="Use the theme's colour">Reset</button>
                </div>
              );
            })}
          </div>

          <div className="settings-card appearance-card">
            <div><strong>HUD background</strong><p>An animated HUD that reacts to your voice and to Arcana's speech. Turn it off to save power.</p></div>
            <button className={`switch ${settings.hud_enabled ? "on" : ""}`}
              onClick={() => { const next = { ...settings, hud_enabled: !settings.hud_enabled }; setSettings(next); void saveSettings(next); }}
              aria-label="Toggle HUD background"><span/></button>
          </div>
          <div className="settings-card appearance-card">
            <div><strong>Save appearance</strong><p>Keeps your theme, colours and HUD choice for next time.</p></div>
            <button className="primary-button" onClick={() => void saveSettings()}><Check size={16}/> Save changes</button>
          </div>
        </section>}
      </section>
    </main>
  );
}
