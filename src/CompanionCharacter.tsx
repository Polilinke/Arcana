import { useEffect, useRef, type CSSProperties, type PointerEvent } from "react";
import { KugutuCharacterPack, type CharacterPlayer } from "@kugutu/react";
import type { PartSlotKey } from "@kugutu/schema";
import {
  ARCANA_COMPANION_PACK,
  type CompanionEmotion,
} from "./companion/characterPack";

export type CompanionAppearance = {
  "hair.front": string;
  "hair.back": string;
  eye: string;
  outfit: string;
  glasses: string;
  "hair.accessory": string;
  beard: string;
};

type Props = {
  emotion: CompanionEmotion;
  intensity?: number;
  gesture?: string;
  gestureSequence?: number;
  viseme?: string;
  visemeDuration?: number;
  visemeSequence?: number;
  appearance: CompanionAppearance;
  accent: string;
  hairColor: string;
  eyeColor: string;
  scale: number;
  preset: string;
  onPlayerReady?: (player: CharacterPlayer | null) => void;
};

export default function CompanionCharacter({
  emotion, intensity = 0.9, gesture, gestureSequence = 0,
  viseme = "sil", visemeDuration = 100, visemeSequence = 0,
  appearance, accent, hairColor, eyeColor, scale, preset, onPlayerReady,
}: Props) {
  const playerRef = useRef<CharacterPlayer | null>(null);
  const previousGesture = useRef(0);
  const previousViseme = useRef(0);

  useEffect(() => {
    const player = playerRef.current;
    if (!player) return;
    player.setEmotion(emotion, emotion === "neutral" ? 0 : intensity);
  }, [emotion, intensity]);

  useEffect(() => {
    const player = playerRef.current;
    if (!player) return;
    player.applyPreset(preset);
    (Object.entries(appearance) as [string, string][]).forEach(([slot, part]) => {
      if (part) player.setPart(slot as PartSlotKey, part);
    });
  }, [appearance, preset]);

  useEffect(() => {
    const player = playerRef.current;
    if (!player) return;
    player.tunePart("outfit", { color: accent });
    player.tunePart("hair.front", { color: hairColor });
    player.tunePart("hair.back", { color: hairColor });
    player.tunePart("eye", { color: eyeColor });
    player.tunePart("beard", { color: hairColor });
  }, [accent, hairColor, eyeColor]);

  useEffect(() => {
    const player = playerRef.current;
    if (!player || !gesture || gestureSequence === 0 || previousGesture.current === gestureSequence) return;
    previousGesture.current = gestureSequence;
    player.playGesture(gesture);
  }, [gesture, gestureSequence]);

  useEffect(() => {
    const player = playerRef.current;
    if (!player || visemeSequence === 0 || previousViseme.current === visemeSequence) return;
    previousViseme.current = visemeSequence;
    player.speak([{
      viseme: viseme || "sil",
      startMs: 0,
      endMs: Math.max(45, Math.min(650, visemeDuration || 100)),
    }]);
  }, [viseme, visemeDuration, visemeSequence]);

  useEffect(() => {
    if (visemeSequence === 0 && playerRef.current) playerRef.current.stopSpeaking();
  }, [visemeSequence]);

  function followPointer(event: PointerEvent<HTMLDivElement>) {
    const bounds = event.currentTarget.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    const x = Math.max(-1, Math.min(1, ((event.clientX - bounds.left) / bounds.width - 0.5) * 2));
    const y = Math.max(-1, Math.min(1, ((event.clientY - bounds.top) / bounds.height - 0.5) * 2));
    playerRef.current?.lookAt({ x, y });
  }

  return (
    <div className="kugutu-companion" onPointerMove={followPointer} onPointerLeave={() => playerRef.current?.lookAt({ x: 0, y: 0 })} style={{
      "--companion-accent": accent,
      "--companion-scale": scale,
    } as CSSProperties}>
      <KugutuCharacterPack
        pack={ARCANA_COMPANION_PACK}
        autoStart
        random={Math.random}
        onPlayerReady={(player) => {
          playerRef.current = player;
          onPlayerReady?.(player);
          if (player) {
            player.setEmotion(emotion, emotion === "neutral" ? 0 : intensity);
            player.applyPreset(preset);
            (Object.entries(appearance) as [string, string][]).forEach(([slot, part]) => {
              if (part) player.setPart(slot as PartSlotKey, part);
            });
            player.tunePart("outfit", { color: accent });
            player.tunePart("hair.front", { color: hairColor });
            player.tunePart("hair.back", { color: hairColor });
            player.tunePart("eye", { color: eyeColor });
            player.tunePart("beard", { color: hairColor });
            if (gesture && gestureSequence > 0) {
              previousGesture.current = gestureSequence;
              player.playGesture(gesture);
            }
            if (visemeSequence > 0) {
              previousViseme.current = visemeSequence;
              player.speak([{
                viseme: viseme || "sil",
                startMs: 0,
                endMs: Math.max(45, Math.min(650, visemeDuration || 100)),
              }]);
            }
          }
        }}
        className="kugutu-companion-svg"
      />
    </div>
  );
}
