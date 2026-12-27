import React from "react";

export type CoreState = "idle" | "listening" | "thinking" | "speaking";
type Props = { state?: CoreState; compact?: boolean; label?: string };

export default function ArcanaCore({ state = "idle", compact = false, label = "ARCANA SYSTEM ONLINE" }: Props) {
  return <div className={`arcana-core-visual core-${state} ${compact ? "core-compact" : ""}`} role="img" aria-label={`Arcana AI core: ${state}`}>
    <div className="core-halo core-halo-a"/><div className="core-halo core-halo-b"/>
    <div className="core-orbit orbit-one"><i/><i/><i/></div>
    <div className="core-orbit orbit-two"><i/><i/></div>
    <div className="core-orbit orbit-three"><i/></div>
    <div className="core-dial"><span/><span/><span/><span/><span/><span/><span/><span/></div>
    <div className="core-face">
      <div className="core-face-top"><i/><b> A </b><i/></div>
      <div className="core-eyes"><i/><i/></div>
      <div className="core-face-mouth"/>
      <div className="core-face-chin"/>
      <div className="core-face-glint"/>
    </div>
    <div className="core-readout readout-left"><small>NEURAL LINK</small><b>CONNECTED</b></div>
    <div className="core-readout readout-right"><small>CORE TEMP</small><b>OPTIMAL</b></div>
    <div className="core-caption"><span className="core-live-dot"/>{label}</div>
  </div>;
}
