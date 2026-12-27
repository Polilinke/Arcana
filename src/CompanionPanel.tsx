import { useEffect, useRef, useState, type MutableRefObject } from "react";
import { API } from "./service";
import CompanionCharacter from "./CompanionCharacter";
import type { CoreState } from "./ArcanaCore";

type Props = { listening: boolean; thinking: boolean; micLevel: MutableRefObject<number> };

export default function CompanionPanel({ listening, thinking, micLevel }: Props) {
  const [speaking, setSpeaking] = useState(false);
  const [speechPhase, setSpeechPhase] = useState("idle");
  const stageRef = useRef<HTMLDivElement>(null);
  const [reducedMotion, setReducedMotion] = useState(false);
  useEffect(() => {
    let stopped = false;
    const poll = async () => {
      try {
        const response = await fetch(`${API}/voice/state`, { cache: "no-store" });
        if (!response.ok || stopped) return;
        const data = await response.json();
        setSpeaking(Boolean(data.speaking));
        setSpeechPhase(String(data.speech_phase || (data.speaking ? "speaking" : "idle")));
      } catch { /* voice service may be starting */ }
    };
    void poll();
    const timer = window.setInterval(poll, 100);
    return () => { stopped = true; window.clearInterval(timer); };
  }, []);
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
  const state: CoreState = speaking ? "speaking" : thinking ? "thinking" : listening ? "listening" : "idle";
  const label = state === "listening" ? "LISTENING" : state === "speaking" ? "SPEAKING" : state === "thinking" ? "THINKING" : "STANDBY";
  const description = state === "listening"
    ? "I'm listening. Speak naturally and I'll follow along."
    : state === "thinking"
      ? "I'm working through that. Give me a moment."
      : state === "speaking"
        ? "Here's what I've got for you."
        : "Your companion is here whenever you need it.";
  return <section className={`content-page companion-page ${reducedMotion ? "reduced-motion" : ""}`}>
    <div className="page-title"><div><span className="eyebrow">ARCANA / COMPANION</span><h1>Your AI companion.</h1><p>A separate animated character that reacts to Arcana's listening, reasoning and speech in real time.</p></div></div>
    <div ref={stageRef} className={`companion-character-panel character-panel-${state}`} data-speech-phase={speechPhase}>
      <div className="character-panel-grid" />
      <div className="character-panel-copy">
        <span className="eyebrow">PERSONAL COMPANION / 01</span>
        <h2>Always in your corner.</h2>
        <p>{description}</p>
        <div className="character-state-pill"><i />{label}{speechPhase === "starting" ? " · PREPARING VOICE" : speechPhase === "speaking" ? " · LIVE AUDIO" : ""}</div>
        <div className="character-state-legend"><span><i className="legend-listening" />Listen</span><span><i className="legend-thinking" />Think</span><span><i className="legend-speaking" />Speak</span></div>
      </div>
      <div className="character-panel-visual"><CompanionCharacter state={state} label={label} /></div>
    </div>
    <div className="companion-info-grid">
      <article className="settings-card"><span className="eyebrow">EXPRESSIONS</span><h2>State-aware character</h2><p>The character changes posture, eye expression, glow and gestures when Arcana listens, thinks or speaks. Idle movement gives it a natural presence.</p></article>
      <article className="settings-card"><span className="eyebrow">PRIVACY</span><h2>Rendered locally</h2><p>The character is drawn entirely with local interface elements. It does not upload your camera, face or voice to an avatar service.</p></article>
      <article className="settings-card"><span className="eyebrow">ACCESSIBILITY</span><h2>Motion aware</h2><p>{reducedMotion ? "Reduced motion is enabled; character movement is minimised." : "Animations follow your system reduced-motion preference."}</p></article>
    </div>
  </section>;
}
