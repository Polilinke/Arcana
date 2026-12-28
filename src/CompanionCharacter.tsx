import { type CSSProperties, type PointerEvent } from "react";

export type CompanionAppearance = {
  "hair.front": string; "hair.back": string; eye: string; outfit: string;
  glasses: string; "hair.accessory": string; beard: string;
};
type Props = {
  emotion: string; intensity?: number; gesture?: string; gestureSequence?: number;
  viseme?: string; visemeDuration?: number; visemeSequence?: number;
  appearance: CompanionAppearance; accent: string; hairColor: string; eyeColor: string;
  scale: number; preset: string;
};

export default function CompanionCharacter({
  emotion, intensity = 0.9, gesture = "", gestureSequence = 0,
  viseme = "sil", visemeDuration = 100, visemeSequence = 0, accent, eyeColor, scale,
}: Props) {
  function followPointer(event: PointerEvent<HTMLDivElement>) {
    const bounds = event.currentTarget.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    const x = Math.max(-1, Math.min(1, ((event.clientX - bounds.left) / bounds.width - 0.5) * 2));
    const y = Math.max(-1, Math.min(1, ((event.clientY - bounds.top) / bounds.height - 0.5) * 2));
    event.currentTarget.style.setProperty("--look-x", `${x * 5}px`);
    event.currentTarget.style.setProperty("--look-y", `${y * 3}px`);
  }
  return (
    <div className="kugutu-companion arcana-robot-companion"
      data-emotion={emotion} data-gesture={gesture} data-gesture-sequence={gestureSequence}
      data-viseme={viseme} data-viseme-sequence={visemeSequence} data-viseme-duration={visemeDuration}
      style={{ "--companion-accent": accent, "--companion-eye": eyeColor,
        "--companion-scale": scale, "--emotion-intensity": intensity,
        "--look-x": "0px", "--look-y": "0px" } as CSSProperties}
      onPointerMove={followPointer}
      onPointerLeave={event => { event.currentTarget.style.setProperty("--look-x", "0px"); event.currentTarget.style.setProperty("--look-y", "0px"); }}
      role="img" aria-label={`Arcana robotic companion, ${emotion} expression`}>
      <div className="robot-companion-aura"/>
      <div className="robot-companion-shell">
        <div className="robot-companion-inner">
          <div className="robot-companion-brow robot-companion-brow-left"/>
          <div className="robot-companion-brow robot-companion-brow-right"/>
          <div className="robot-companion-eyes"><span className="robot-companion-eye"><i/></span><span className="robot-companion-eye"><i/></span></div>
          <div className="robot-companion-mouth"><i/></div><div className="robot-companion-chin"/><div className="robot-companion-glint"/>
        </div>
        <div className="robot-companion-side robot-companion-side-left"/><div className="robot-companion-side robot-companion-side-right"/>
      </div>
      <div className="robot-companion-orbit robot-companion-orbit-one"/><div className="robot-companion-orbit robot-companion-orbit-two"/>
      <div className="robot-companion-status"><i/> ARCANA INTELLIGENCE</div>
    </div>
  );
}
