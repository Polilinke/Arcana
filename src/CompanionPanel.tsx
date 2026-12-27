import { useEffect, useState } from "react";
import { API } from "./service";

type Props = { listening: boolean; thinking: boolean };

export default function CompanionPanel({ listening, thinking }: Props) {
  const [speaking, setSpeaking] = useState(false);
  const [mood, setMood] = useState<"calm" | "curious" | "focused">("calm");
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
    const timer = window.setInterval(poll, 400);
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
  const label = state === "listening" ? "Listening" : state === "speaking" ? "Speaking" : state === "thinking" ? "Thinking" : "Standing by";
  return <section className="content-page companion-page">
    <div className="page-title"><div><span className="eyebrow">ARCANA COMPANION</span><h1>Your AI companion</h1><p>A separate animated character that reacts to Arcana's live voice and chat state. It stays local and uses no external avatar service.</p></div></div>
    <div className={`companion-stage companion-${state} companion-${mood} ${reducedMotion ? "reduced-motion" : ""}`}>
      <div className="companion-stars" aria-hidden="true"><i/><i/><i/><i/><i/><i/></div>
      <div className="companion-shadow"/>
      <div className="companion-character" aria-label={`Arcana companion, ${label.toLowerCase()}`}>
        <div className="companion-aura"/>
        <div className="companion-ear left"/>
        <div className="companion-ear right"/>
        <div className="companion-head">
          <div className="companion-glass"/>
          <div className="companion-eyes"><i/><i/></div>
          <div className="companion-mouth"/>
          <div className="companion-cheek left"/><div className="companion-cheek right"/>
          <div className="companion-highlight"/>
        </div>
        <div className="companion-body"><span/><span/><span/></div>
        <div className="companion-arm left"/><div className="companion-arm right"/>
      </div>
      <div className="companion-state"><span className="companion-state-dot"/><strong>{label}</strong><small>{state === "listening" ? "I'm picking up your voice." : state === "thinking" ? "Working through your request." : state === "speaking" ? "Delivering a response." : "Ready whenever you need me."}</small></div>
    </div>
    <div className="settings-card companion-controls">
      <div><h2>Companion expression</h2><p className="muted small">Choose the companion's idle expression. Live listening, thinking and speaking states take priority.</p></div>
      <div className="companion-moods">
        {(["calm","curious","focused"] as const).map(item=><button key={item} className={mood===item?"active":""} onClick={()=>setMood(item)}>{item[0].toUpperCase()+item.slice(1)}</button>)}
      </div>
    </div>
    <p className="muted small companion-note">Animation respects Windows' reduced-motion preference. The companion is a visual interface, not a separate autonomous agent; its responses still come from Arcana's existing assistant.</p>
  </section>;
}
