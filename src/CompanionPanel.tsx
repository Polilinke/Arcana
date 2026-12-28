import { useEffect, useRef, useState, type CSSProperties, type MutableRefObject } from "react";
import { invoke } from "@tauri-apps/api/core";
import { API } from "./service";
import CompanionCharacter, { type CompanionAppearance } from "./CompanionCharacter";
import { COMPANION_EMOTIONS, COMPANION_PARTS, type CompanionEmotion } from "./companion/characterPack";

type Props = {
  listening: boolean;
  thinking: boolean;
  micLevel: MutableRefObject<number>;
  floating?: boolean;
};

type CompanionPreferences = {
  accent: string;
  scale: number;
  appearance: CompanionAppearance;
};

const STORAGE_KEY = "arcana.companion.preferences.v1";
const DEFAULT_PREFERENCES: CompanionPreferences = {
  accent: "#57d8f4",
  scale: 1,
  appearance: {
    "hair.front": "hair-front-bangs",
    "hair.back": "hair-back-bob",
    eye: "eye-round",
    outfit: "outfit-hoodie",
    glasses: "glasses-none",
    "hair.accessory": "hair-accessory-none",
  },
};
const PART_LABELS: Record<keyof CompanionAppearance, string> = {
  "hair.front": "Front hair",
  "hair.back": "Back hair",
  eye: "Eyes",
  outfit: "Outfit",
  glasses: "Glasses",
  "hair.accessory": "Accessory",
};

function loadPreferences(): CompanionPreferences {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    if (!saved || typeof saved !== "object") return DEFAULT_PREFERENCES;
    return {
      ...DEFAULT_PREFERENCES,
      ...saved,
      appearance: { ...DEFAULT_PREFERENCES.appearance, ...(saved.appearance || {}) },
    };
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

export default function CompanionPanel({ listening, thinking, micLevel, floating = false }: Props) {
  const [speaking, setSpeaking] = useState(false);
  const [speechPhase, setSpeechPhase] = useState("idle");
  const [voiceListening, setVoiceListening] = useState(false);
  const [emotion, setEmotion] = useState<CompanionEmotion>("neutral");
  const [intensity, setIntensity] = useState(() => { try { const saved=JSON.parse(localStorage.getItem(STORAGE_KEY) || "null"); return typeof saved?.intensity === "number" ? Math.max(0.2, Math.min(1, saved.intensity)) : 0.9; } catch { return 0.9; } });
  const [gesture, setGesture] = useState("");
  const [gestureSequence, setGestureSequence] = useState(0);
  const [viseme, setViseme] = useState("sil");
  const [visemeDuration, setVisemeDuration] = useState(100);
  const [visemeSequence, setVisemeSequence] = useState(0);
  const [preferences, setPreferences] = useState<CompanionPreferences>(loadPreferences);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [notice, setNotice] = useState("");
  const stageRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let stopped = false;
    let requestInFlight = false;
    const poll = async () => {
      if (requestInFlight) return;
      requestInFlight = true;
      try {
        const response = await fetch(`${API}/voice/state`, { cache: "no-store" });
        if (!response.ok || stopped) return;
        const data = await response.json();
        setSpeaking(Boolean(data.speaking));
        setSpeechPhase(String(data.speech_phase || (data.speaking ? "speaking" : "idle")));
        setVoiceListening(Boolean(data.listening));
        if (data.emotion) setEmotion(data.emotion as CompanionEmotion);
        if (typeof data.emotion_intensity === "number") setIntensity(data.emotion_intensity);
        if (typeof data.gesture_sequence === "number") {
          setGestureSequence(current => current === data.gesture_sequence ? current : data.gesture_sequence);
          setGesture(String(data.gesture || ""));
        }
        if (typeof data.viseme_sequence === "number") {
          setVisemeSequence(current => current === data.viseme_sequence ? current : data.viseme_sequence);
          setViseme(String(data.viseme || "sil"));
          setVisemeDuration(Number(data.viseme_duration_ms || 100));
        }
      } catch { /* the local service may be starting */ }
      finally { requestInFlight = false; }
    };
    void poll();
    const timer = window.setInterval(() => { void poll(); }, 60);
    return () => { stopped = true; window.clearInterval(timer); };
  }, []);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...preferences, intensity }));
  }, [preferences, intensity]);

  useEffect(() => {
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReducedMotion(query.matches);
    update();
    query.addEventListener?.("change", update);
    return () => query.removeEventListener?.("change", update);
  }, []);

  useEffect(() => {
    const stage = stageRef.current;
    if (!stage) return;
    if (!listening || reducedMotion) {
      stage.style.setProperty("--character-mic-level", "0");
      return;
    }
    let frame = 0;
    const paint = () => {
      const level = Math.max(0, Math.min(1, micLevel.current));
      stage.style.setProperty("--character-mic-level", String(level));
      frame = window.requestAnimationFrame(paint);
    };
    frame = window.requestAnimationFrame(paint);
    return () => window.cancelAnimationFrame(frame);
  }, [micLevel, listening, reducedMotion]);

  const activeState = speaking ? "speaking" : thinking ? "thinking" : (listening || voiceListening) ? "listening" : "idle";
  const label = activeState === "listening" ? "LISTENING" : activeState === "speaking" ? "SPEAKING" : activeState === "thinking" ? "THINKING" : "STANDBY";
  const description = activeState === "listening"
    ? "I'm listening. Your words are shaping the conversation."
    : activeState === "thinking"
      ? "I'm working through that. Give me a moment."
      : activeState === "speaking"
        ? "My expressions and mouth movements follow the spoken voice."
        : "I'm here, alert and ready for the next conversation.";

  async function chooseEmotion(value: string) {
    const next = value as CompanionEmotion;
    setEmotion(next);
    try {
      await fetch(`${API}/companion/state`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ emotion: next, intensity }),
      });
    } catch { setNotice("Couldn't update the companion right now."); }
  }

  async function playGesture(value: string) {
    try {
      await fetch(`${API}/companion/state`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ emotion, intensity, gesture: value }),
      });
      setNotice(`Playing ${value.replace("-", " ")}.`);
    } catch { setNotice("Couldn't play that gesture."); }
  }

  async function openFloatingCompanion() {
    try {
      await invoke("open_companion_window");
      setNotice("Floating companion opened. Drag its title strip to move it.");
    } catch {
      setNotice("The floating companion is available in the installed Windows app.");
    }
  }

  async function closeFloatingCompanion() {
    try { await invoke("close_companion_window"); }
    catch { setNotice("Couldn't close the companion window."); }
  }

  function updatePart(slot: keyof CompanionAppearance, value: string) {
    setPreferences(current => ({
      ...current,
      appearance: { ...current.appearance, [slot]: value },
    }));
  }

  const character = (
    <CompanionCharacter
      emotion={emotion}
      intensity={intensity}
      gesture={gesture}
      gestureSequence={gestureSequence}
      viseme={viseme}
      visemeDuration={visemeDuration}
      visemeSequence={visemeSequence}
      appearance={preferences.appearance}
      accent={preferences.accent}
      scale={preferences.scale}
    />
  );

  if (floating) {
    return (
      <section className="companion-window-mode">
        <header className="companion-window-titlebar" data-tauri-drag-region>
          <span className="companion-window-dot" />
          <strong data-tauri-drag-region>ARCANA COMPANION</strong>
          <span className="companion-window-status">{label}</span>
          <button className="companion-window-close" onClick={() => void closeFloatingCompanion()} aria-label="Close companion">×</button>
        </header>
        <div className={`companion-window-stage state-${activeState}`}>
          <div className="companion-window-glow" />
          {character}
          <div className="companion-window-caption">
            <strong>{emotion.toUpperCase()}</strong>
            <span>{speechPhase === "speaking" ? "LIVE VOICE SYNC" : label}</span>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className={`content-page companion-page ${reducedMotion ? "reduced-motion" : ""}`}>
      <div className="page-title">
        <div>
          <span className="eyebrow">ARCANA / COMPANION</span>
          <h1>Your AI companion.</h1>
          <p>A separate character with expressive moods, gestures and mouth movements driven by Windows speech events.</p>
        </div>
        <button className="primary-button" onClick={() => void openFloatingCompanion()}>Open floating companion</button>
      </div>

      <div ref={stageRef} className={`companion-character-panel character-panel-${activeState}`} data-speech-phase={speechPhase}>
        <div className="character-panel-grid" />
        <div className="character-panel-copy">
          <span className="eyebrow">PERSONAL COMPANION / 02</span>
          <h2>More than a speaking indicator.</h2>
          <p>{description}</p>
          <div className="character-state-pill"><i />{label}{speechPhase === "starting" ? " · PREPARING VOICE" : speechPhase === "speaking" ? " · LIVE VISEMES" : ""}</div>
          <div className="character-state-legend"><span><i className="legend-listening" />Listen</span><span><i className="legend-thinking" />Think</span><span><i className="legend-speaking" />Speak</span></div>
          <div className="companion-current-mood"><span>Current expression</span><strong>{emotion.replace("-", " ").toUpperCase()}</strong></div>
        </div>
        <div className="character-panel-visual" style={{ "--companion-accent": preferences.accent } as CSSProperties}>
          {character}
        </div>
      </div>

      <div className="companion-customizer">
        <div className="companion-customizer-heading">
          <div><span className="eyebrow">PERSONALISATION</span><h2>Make the companion yours</h2></div>
          <button className="text-button" onClick={() => setPreferences(DEFAULT_PREFERENCES)}>Reset appearance</button>
        </div>
        <div className="companion-customizer-grid">
          <div className="companion-control-card">
            <label htmlFor="companion-mood">Expression</label>
            <select id="companion-mood" value={emotion} onChange={event => void chooseEmotion(event.target.value)}>
              {COMPANION_EMOTIONS.map(value => <option key={value} value={value}>{value.charAt(0).toUpperCase() + value.slice(1)}</option>)}
            </select>
            <p>20 expression states, including curious, skeptical, relieved, empathetic and determined.</p>
            <label htmlFor="companion-intensity">Expression intensity · {Math.round(intensity * 100)}%</label>
            <input id="companion-intensity" type="range" min="0.2" max="1" step="0.05" value={intensity} onChange={event => { const value=Number(event.target.value); setIntensity(value); void fetch(`${API}/companion/state`, { method:"POST", headers:{"content-type":"application/json"}, body:JSON.stringify({emotion,intensity:value}) }); }}/>
            <p>Adjust how strongly expressions and gestures are animated.</p>
            <div className="companion-gesture-row">
              {["wave", "nod", "bounce", "shrug", "cheer", "thank-you"].map(value => (
                <button key={value} className="secondary-button" onClick={() => void playGesture(value)}>{value.replace("-", " ")}</button>
              ))}
            </div>
          </div>
          <div className="companion-control-card">
            <label htmlFor="companion-accent">Accent colour</label>
            <div className="companion-colour-control"><input id="companion-accent" type="color" value={preferences.accent} onChange={event => setPreferences(current => ({ ...current, accent: event.target.value }))}/><span>{preferences.accent.toUpperCase()}</span></div>
            <label htmlFor="companion-scale">Character scale</label>
            <input id="companion-scale" type="range" min="0.7" max="1.35" step="0.05" value={preferences.scale} onChange={event => setPreferences(current => ({ ...current, scale: Number(event.target.value) }))}/>
            <p>Resize the character independently of the Arcana workspace.</p>
          </div>
          <div className="companion-control-card companion-parts-card">
            <label>Character parts</label>
            <div className="companion-parts-grid">
              {(Object.entries(COMPANION_PARTS) as [keyof CompanionAppearance, readonly string[]][]).map(([slot, options]) => (
                <div key={slot}>
                  <label htmlFor={`companion-part-${slot}`}>{PART_LABELS[slot]}</label>
                  <select id={`companion-part-${slot}`} value={preferences.appearance[slot]} onChange={event => updatePart(slot, event.target.value)}>
                    {options.map(value => <option key={value} value={value}>{value.replace(/^(hair-front-|hair-back-|hair-accessory-|outfit-|glasses-)/, "").replaceAll("-", " ")}</option>)}
                  </select>
                </div>
              ))}
            </div>
            <p>Swap hair, eyes, clothing, accessories and glasses. Changes save locally.</p>
          </div>
        </div>
        {notice && <p className="companion-notice" role="status">{notice}</p>}
        <p className="companion-footnote">{reducedMotion ? "Reduced-motion preference detected." : "The companion animates locally. Floating mode stays above other windows and can be dragged anywhere on your desktop."} No camera tracking or voice upload is required.</p>
      </div>
    </section>
  );
}
