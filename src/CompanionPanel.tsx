import { useEffect, useState } from "react";
import { API } from "./service";
import ArcanaCore from "./ArcanaCore";

type Props = { listening: boolean; thinking: boolean };

export default function CompanionPanel({ listening, thinking }: Props) {
  const [speaking, setSpeaking] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);
  useEffect(() => {
    let stopped = false;
    const poll = async () => {
      try {
        const response = await fetch(`${API}/voice/state`, { cache: "no-store" });
        if (!response.ok || stopped) return;
        const data = await response.json();
        setSpeaking(Boolean(data.speaking));
      } catch { /* voice service may be starting */ }
    };
    void poll();
    const timer = window.setInterval(poll, 500);
    return () => { stopped = true; window.clearInterval(timer); };
  }, []);
  useEffect(() => {
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReducedMotion(query.matches);
    update();
    query.addEventListener?.("change", update);
    return () => query.removeEventListener?.("change", update);
  }, []);
  const state = speaking ? "speaking" : thinking ? "thinking" : listening ? "listening" : "idle";
  const label = state === "listening" ? "Listening for your voice" : state === "speaking" ? "Voice response active" : state === "thinking" ? "Processing your request" : "All systems standing by";
  return <section className={`content-page companion-page ${reducedMotion ? "reduced-motion" : ""}`}>
    <div className="page-title"><div><span className="eyebrow">ARCANA / AVATAR INTERFACE</span><h1>The intelligence core.</h1><p>A live visual layer for Arcana's voice and reasoning states. The core reacts while you speak, think and listen.</p></div></div>
    <div className={`companion-command-stage companion-${state}`}>
      <div className="companion-grid-glow"/>
      <ArcanaCore state={state} label={label.toUpperCase()}/>
      <div className="companion-side-readout left"><span>01 / INPUT</span><b>{listening ? "MICROPHONE ACTIVE" : "AWAITING INPUT"}</b><small>Voice interface</small></div>
      <div className="companion-side-readout right"><span>02 / PROCESS</span><b>{thinking ? "NEURAL PROCESSING" : speaking ? "RESPONSE OUTPUT" : "CORE STANDBY"}</b><small>Assistant state</small></div>
      <div className="companion-status-line"><i/>{label}</div>
    </div>
    <div className="companion-info-grid">
      <article className="settings-card"><span className="eyebrow">VISUAL SYSTEM</span><h2>Adaptive reactor</h2><p>The rings accelerate and the core brightens with activity. Listening, thinking and speech each have their own motion profile.</p></article>
      <article className="settings-card"><span className="eyebrow">PRIVACY</span><h2>Local interface</h2><p>The avatar is rendered locally in the app. It does not upload your camera, face or voice to an avatar service.</p></article>
      <article className="settings-card"><span className="eyebrow">ACCESSIBILITY</span><h2>Motion aware</h2><p>{reducedMotion ? "Reduced motion is enabled; the core animation is minimised." : "The interface follows your system reduced-motion preference."}</p></article>
    </div>
  </section>;
}
