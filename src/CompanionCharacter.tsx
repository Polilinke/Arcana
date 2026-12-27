import type { CoreState } from "./ArcanaCore";

type Props = { state: CoreState; label: string };

export default function CompanionCharacter({ state, label }: Props) {
  return (
    <div className={`companion-character-stage character-${state}`} role="img" aria-label={`Arcana companion, currently ${state}`}>
      <div className="character-backlight" />
      <div className="character-orbit character-orbit-a" />
      <div className="character-orbit character-orbit-b" />
      <div className="character-spark character-spark-a" />
      <div className="character-spark character-spark-b" />
      <div className="character-shadow" />
      <div className="character-figure">
        <div className="character-aerial"><i /><i /><b /></div>
        <div className="character-arm character-arm-left"><i /></div>
        <div className="character-arm character-arm-right"><i /></div>
        <div className="character-body">
          <div className="character-chest-mark">A</div>
          <div className="character-chest-light" />
          <div className="character-body-seam" />
        </div>
        <div className="character-neck" />
        <div className="character-head">
          <div className="character-ear character-ear-left" />
          <div className="character-ear character-ear-right" />
          <div className="character-face">
            <div className="character-brow character-brow-left" />
            <div className="character-brow character-brow-right" />
            <div className="character-eyes"><i /><i /></div>
            <div className="character-cheek character-cheek-left" />
            <div className="character-cheek character-cheek-right" />
            <div className="character-mouth" />
            <div className="character-face-glint" />
          </div>
          <div className="character-head-fin" />
        </div>
        <div className="character-leg character-leg-left" />
        <div className="character-leg character-leg-right" />
        <div className="character-foot character-foot-left" />
        <div className="character-foot character-foot-right" />
      </div>
      <div className="character-nameplate"><span className="character-live-dot" /><span>ARCANA</span><b>{label}</b></div>
    </div>
  );
}
