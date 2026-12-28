import { useEffect, useRef, useState, type CSSProperties, type MutableRefObject } from "react";
import { invoke } from "@tauri-apps/api/core";
import { API } from "./service";
import CompanionCharacter, { type CompanionAppearance } from "./CompanionCharacter";
import { COMPANION_EMOTIONS, COMPANION_PARTS, COMPANION_PRESETS, type CompanionEmotion, type CompanionPreset } from "./companion/characterPack";

type Props = {
  listening: boolean;
  thinking: boolean;
  micLevel: MutableRefObject<number>;
  floating?: boolean;
};

type CompanionPreferences = {
  accent: string;
  hairColor: string;
  eyeColor: string;
  scale: number;
  preset: CompanionPreset;
  appearance: CompanionAppearance;
};

const STORAGE_KEY = "arcana.companion.preferences.v1";
const DEFAULT_PREFERENCES: CompanionPreferences = {
  accent: "#57d8f4",
  hairColor: "#263b55",
  eyeColor: "#75dfff",
  scale: 1,
  preset: "friendly-guide",
  appearance: {
    "hair.front": "hair-front-bangs",
    "hair.back": "hair-back-bob",
    eye: "eye-round",
    outfit: "outfit-hoodie",
    glasses: "glasses-none",
    "hair.accessory": "hair-accessory-none",
    beard: "beard-none",
  },
};
const PART_LABELS: Record<keyof CompanionAppearance, string> = {
  "hair.front": "Front hair",
  "hair.back": "Back hair",
  eye: "Eyes",
  outfit: "Outfit",
  glasses: "Glasses",
  "hair.accessory": "Accessory",
  beard: "Facial hair",
};

function loadPreferences(): CompanionPreferences {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    if (!saved || typeof saved !== "object") return DEFAULT_PREFERENCES;
    const appearance = { ...DEFAULT_PREFERENCES.appearance };
    for (const slot of Object.keys(COMPANION_PARTS) as (keyof CompanionAppearance)[]) {
      const candidate = saved.appearance?.[slot];
      if (typeof candidate === "string" && (COMPANION_PARTS[slot] as readonly string[]).includes(candidate)) {
        appearance[slot] = candidate;
      }
    }
    const accent = typeof saved.accent === "string" && /^#[0-9a-fA-F]{6}$/.test(saved.accent)
      ? saved.accent : DEFAULT_PREFERENCES.accent;
    const hairColor = typeof saved.hairColor === "string" && /^#[0-9a-fA-F]{6}$/.test(saved.hairColor) ? saved.hairColor : DEFAULT_PREFERENCES.hairColor;
    const eyeColor = typeof saved.eyeColor === "string" && /^#[0-9a-fA-F]{6}$/.test(saved.eyeColor) ? saved.eyeColor : DEFAULT_PREFERENCES.eyeColor;
    const scale = typeof saved.scale === "number" && Number.isFinite(saved.scale)
      ? Math.max(0.7, Math.min(1.35, saved.scale)) : DEFAULT_PREFERENCES.scale;
    const preset = (COMPANION_PRESETS as readonly string[]).includes(saved.preset)
      ? saved.preset as CompanionPreset : DEFAULT_PREFERENCES.preset;
    return { accent, hairColor, eyeColor, scale, preset, appearance };
  } catch { return DEFAULT_PREFERENCES; }
}

function loadIntensity(): number {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    return typeof saved?.intensity === "number" && Number.isFinite(saved.intensity)
      ? Math.max(0.2, Math.min(1, saved.intensity)) : 0.9;
  } catch { return 0.9; }
}

export default function CompanionPanel({ listening, thinking, micLevel, floating = false }: Props) {
  const [speaking, setSpeaking] = useState(false);
  const [speechPhase, setSpeechPhase] = useState("idle");
  const [voiceListening, setVoiceListening] = useState(false);
  const [voiceThinking, setVoiceThinking] = useState(false);
  const [emotion, setEmotion] = useState<CompanionEmotion>("neutral");
  const [intensity, setIntensity] = useState(loadIntensity);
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
    let fallbackTimer = 0;
    const applyState = (data: any) => {
      setSpeaking(Boolean(data.speaking));
      setSpeechPhase(String(data.speech_phase || (data.speaking ? "speaking" : "idle")));
      setVoiceListening(Boolean(data.listening));
      setVoiceThinking(Boolean(data.thinking));
      if (data.emotion) setEmotion(data.emotion as CompanionEmotion);
      if (data.last_error) setNotice(String(data.last_error));
      if (typeof data.emotion_intensity === "number") setIntensity(Math.max(0.2, Math.min(1, data.emotion_intensity)));
      if (typeof data.gesture_sequence === "number") {
        setGestureSequence(current => current === data.gesture_sequence ? current : data.gesture_sequence);
        const gestureAge = Number(data.gesture_age_ms || 0);
        setGesture(gestureAge < 2500 ? String(data.gesture || "") : "");
      }
      if (typeof data.viseme_sequence === "number") {
        setVisemeSequence(current => current === data.viseme_sequence ? current : data.viseme_sequence);
        const totalDuration = Number(data.viseme_duration_ms || 100);
        const remainingDuration = totalDuration - Math.max(0, Number(data.viseme_age_ms || 0));
        setViseme(remainingDuration > 0 ? String(data.viseme || "sil") : "sil");
        setVisemeDuration(Math.max(40, Math.min(650, remainingDuration > 0 ? remainingDuration : 40)));
      }
    };
    let source: EventSource | null = null;
    if (typeof EventSource !== "undefined") {
      source = new EventSource(`${API}/companion/events`);
      source.addEventListener("state", event => {
        try { applyState(JSON.parse((event as MessageEvent).data)); } catch { /* ignore malformed local event */ }
      });
    } else {
      const poll = async () => {
        try {
          const response = await fetch(`${API}/voice/state`, { cache: "no-store" });
          if (response.ok) applyState(await response.json());
        } catch { /* local service may still be starting */ }
      };
      void poll();
      fallbackTimer = window.setInterval(() => { void poll(); }, 500);
    }
    return () => {
      source?.close();
      if (fallbackTimer) window.clearInterval(fallbackTimer);
    };
  }, []);

  useEffect(() => {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...preferences, intensity })); } catch { setNotice("Companion preferences could not be saved in this WebView profile."); }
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

  const activeState = speaking ? "speaking" : (thinking || voiceThinking || speechPhase === "starting") ? "thinking" : (listening || voiceListening) ? "listening" : "idle";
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
      hairColor={preferences.hairColor}
      eyeColor={preferences.eyeColor}
      scale={preferences.scale}
      preset={preferences.preset}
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
            <p>32 expression states with animated eyes, brows, head poses and gestures.</p>
            <label htmlFor="companion-intensity">Expression intensity · {Math.round(intensity * 100)}%</label>
            <input id="companion-intensity" type="range" min="0.2" max="1" step="0.05" value={intensity} onChange={event => { const value=Number(event.target.value); setIntensity(value); void fetch(`${API}/companion/state`, { method:"POST", headers:{"content-type":"application/json"}, body:JSON.stringify({emotion,intensity:value}) }); }}/>
            <p>Adjust how strongly expressions and gestures are animated.</p>
            <div className="companion-gesture-row">
              {["wave", "wave-left", "raise-hand", "raise-hand-left", "point", "point-left", "cheer", "shrug", "ok", "ok-left", "ng", "thank-you", "nod", "shake", "bounce"].map(value => (
                <button key={value} className="secondary-button" onClick={() => void playGesture(value)}>{value.replace("-", " ")}</button>
              ))}
            </div>
          </div>
          <div className="companion-control-card">
            <label htmlFor="companion-preset">Character style</label>
            <select id="companion-preset" value={preferences.preset} onChange={event => setPreferences(current => ({ ...current, preset: event.target.value as CompanionPreset }))}>
              {COMPANION_PRESETS.map(value => <option key={value} value={value}>{value.replaceAll("-", " ")}</option>)}
            </select>
            <p>Choose a complete character style, then customise individual features below.</p>
            <label htmlFor="companion-accent">Accent colour</label>
            <div className="companion-colour-control"><input id="companion-accent" type="color" value={preferences.accent} onChange={event => setPreferences(current => ({ ...current, accent: event.target.value }))}/><span>Outfit · {preferences.accent.toUpperCase()}</span></div>
            <label htmlFor="companion-hair-colour">Hair and facial hair</label>
            <div className="companion-colour-control"><input id="companion-hair-colour" type="color" value={preferences.hairColor} onChange={event => setPreferences(current => ({ ...current, hairColor: event.target.value }))}/><span>{preferences.hairColor.toUpperCase()}</span></div>
            <label htmlFor="companion-eye-colour">Eye colour</label>
            <div className="companion-colour-control"><input id="companion-eye-colour" type="color" value={preferences.eyeColor} onChange={event => setPreferences(current => ({ ...current, eyeColor: event.target.value }))}/><span>{preferences.eyeColor.toUpperCase()}</span></div>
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
                    {options.map(value => <option key={value} value={value}>{value.replace(/^(hair-front-|hair-back-|hair-accessory-|outfit-|glasses-|beard-)/, "").replaceAll("-", " ")}</option>)}
                  </select>
                </div>
              ))}
            </div>
            <p>Swap hair, eyes, clothing, accessories, glasses and facial hair. Changes save locally.</p>
          </div>
        </div>
        {notice && <p className="companion-notice" role="status">{notice}</p>}
        <p className="companion-footnote">{reducedMotion ? "Reduced-motion preference detected." : "The companion animates locally. Floating mode stays above other windows and can be dragged anywhere on your desktop."} No camera tracking or voice upload is required.</p>
      </div>
    </section>
  );
}
