import { useEffect, useRef, useState, type MutableRefObject } from "react";
import { API } from "./service";
import ArcanaCore from "./ArcanaCore";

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
      stage.style.setProperty("--mic-level", "0");
      stage.style.setProperty("--mic-scale", "1");
      stage.style.setProperty("--mic-opacity", ".18");
      stage.querySelectorAll<HTMLElement>(".companion-waveform i").forEach((bar, index) => {
        bar.style.height = `${5 + (index % 7) * 2}px`;
      });
      return;
    }
    let frame = 0;
    const paint = () => {
      const level = Math.max(0, Math.min(1, micLevel.current));
      stage.style.setProperty("--mic-level", String(level));
      stage.style.setProperty("--mic-scale", String(1 + level * 0.09));
      stage.style.setProperty("--mic-opacity", String(0.18 + level * 0.5));
      stage.querySelectorAll<HTMLElement>(".companion-waveform i").forEach((bar, index) => {
        bar.style.height = `${5 + (index % 7) * 2 + level * 24}px`;
      });
      frame = window.requestAnimationFrame(paint);
    };
    frame = window.requestAnimationFrame(paint);
    return () => window.cancelAnimationFrame(frame);
  }, [micLevel, listening, reducedMotion]);
  const state = speaking ? "speaking" : thinking ? "thinking" : listening ? "listening" : "idle";
  const label = state === "listening" ? "Listening for your voice" : state === "speaking" ? "Voice response active" : state === "thinking" ? "Processing your request" : "All systems standing by";
  return <section className={`content-page companion-page ${reducedMotion ? "reduced-motion" : ""}`}>
    <div className="page-title"><div><span className="eyebrow">ARCANA / AVATAR INTERFACE</span><h1>The intelligence core.</h1><p>A live visual layer for Arcana's voice and reasoning states. The core reacts while you speak, think and listen.</p></div></div>
    <div ref={stageRef} className={`companion-command-stage companion-${state}`} data-speech-phase={speechPhase}>
      <div className="companion-grid-glow"/>
      <ArcanaCore state={state} label={label.toUpperCase()}/>
      <div className="companion-side-readout left"><span>01 / INPUT</span><b>{listening ? "MICROPHONE ACTIVE" : "AWAITING INPUT"}</b><small>Voice interface</small></div>
      <div className="companion-side-readout right"><span>02 / PROCESS</span><b>{thinking ? "NEURAL PROCESSING" : speaking ? "RESPONSE OUTPUT" : "CORE STANDBY"}</b><small>Assistant state</small></div>
      <div className="companion-waveform" aria-hidden="true">{Array.from({length: 28}, (_, index) => <i key={index} style={{ "--bar-index": index } as React.CSSProperties}/>)}</div>
      <div className="companion-status-line"><i/>{label}{speechPhase === "starting" ? " · preparing voice" : speechPhase === "speaking" ? " · live synthesis" : ""}</div>
    </div>
    <div className="companion-info-grid">
      <article className="settings-card"><span className="eyebrow">VISUAL SYSTEM</span><h2>Adaptive reactor</h2><p>The rings accelerate and the core brightens with activity. Listening follows microphone input, thinking follows assistant processing, and speaking follows Windows speech-synthesis events rather than a timer estimate.</p></article>
      <article className="settings-card"><span className="eyebrow">PRIVACY</span><h2>Local interface</h2><p>The avatar is rendered locally in the app. It does not upload your camera, face or voice to an avatar service.</p></article>
      <article className="settings-card"><span className="eyebrow">ACCESSIBILITY</span><h2>Motion aware</h2><p>{reducedMotion ? "Reduced motion is enabled; the core animation is minimised." : "The interface follows your system reduced-motion preference."}</p></article>
    </div>
  </section>;
}
