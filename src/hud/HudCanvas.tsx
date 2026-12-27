import { useEffect, useRef, type MutableRefObject } from "react";
import { hexToRgbTriplet } from "../theme";

// A full-window HUD background drawn on a canvas. It is original work: concentric rotating
// rings, a radar sweep, a reactor core and status readouts, in a cool blue palette.
//
// Reactivity:
// - `userLevel` is the real microphone loudness (0..1). It drives the core and ring energy.
// - `speaking` is the real "Arcana is speaking" state. The AI's voice is produced by Windows
//   speech and never reaches the page, so its waveform is an estimate that animates while
//   speaking. It is not measured from the audio.

export type HudProps = {
  enabled: boolean;
  quiet?: boolean;
  userLevel: MutableRefObject<number>;
  speaking: MutableRefObject<boolean>;
  listening: boolean;
  thinking: boolean;
  palette: { hud: string; hudBg: string; bg: string };
};

const TICKS = 120;

export default function HudCanvas({ enabled, quiet = false, userLevel, speaking, listening, thinking, palette }: HudProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  // Keep the latest text inputs in refs so the animation loop never has to restart.
  const listeningRef = useRef(listening);
  const thinkingRef = useRef(thinking);
  const paletteRef = useRef(palette);
  listeningRef.current = listening;
  thinkingRef.current = thinking;
  paletteRef.current = palette;

  useEffect(() => {
    if (!enabled) return;
    const canvas = canvasRef.current;
    const context = canvas?.getContext("2d");
    if (!canvas || !context) return;

    const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
    const speed = reduceMotion ? 0.35 : 1;
    let width = 0;
    let height = 0;
    let frame = 0;
    let aiEnvelope = 0;
    let smoothUser = 0;
    let pulse = 0;
    let lastFrame = 0;

    const resize = () => {
      const ratio = window.devicePixelRatio || 1;
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
    };
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);

    const noise = (t: number) => {
      const value = Math.sin(t * 12.9898) * 43758.5453;
      return value - Math.floor(value);
    };

    const drawRing = (cx: number, cy: number, radius: number, color: string, width: number, dash: number[], offset: number, alpha: number) => {
      context.save();
      context.globalAlpha = alpha;
      context.strokeStyle = color;
      context.lineWidth = width;
      context.setLineDash(dash);
      context.lineDashOffset = offset;
      context.beginPath();
      context.arc(cx, cy, radius, 0, Math.PI * 2);
      context.stroke();
      context.restore();
    };

    const draw = (time: number) => {
      const delta = lastFrame ? Math.min(50, time - lastFrame) : 16.67;
      lastFrame = time;
      const t = time * speed;
      // Colours come from the active theme, read each frame so theme changes apply instantly.
      const { hud: BLUE, hudBg: DEEP, bg: EDGE } = paletteRef.current;
      const RGB = hexToRgbTriplet(BLUE);
      const cx = width / 2;
      const cy = height * 0.48;
      const radius = Math.min(width, height) * 0.34;

      // Smooth the inputs: the microphone is jittery, and the AI envelope should swell gently.
      smoothUser += (userLevel.current - smoothUser) * (1 - Math.exp(-0.18 * delta / 16.67));
      const aiTarget = speaking.current
        ? 0.35 + 0.3 * Math.sin(t * 0.011) + 0.2 * Math.sin(t * 0.027 + 1.3) + 0.15 * noise(Math.floor(t / 90))
        : thinkingRef.current ? 0.12 + 0.1 * Math.sin(t * 0.006) + 0.05 * noise(Math.floor(t / 180)) : 0;
      aiEnvelope += (Math.max(0, aiTarget) - aiEnvelope) * (1 - Math.exp(-0.12 * delta / 16.67));
      const energy = Math.min(1, smoothUser * 1.2 + aiEnvelope * 0.6);
      pulse += 0.02 * (delta / 16.67) * speed * (1 + energy * 2);

      context.clearRect(0, 0, width, height);

      // Background: deep navy with a soft centre glow.
      const backdrop = context.createRadialGradient(cx, cy, 0, cx, cy, Math.max(width, height) * 0.7);
      backdrop.addColorStop(0, DEEP);
      backdrop.addColorStop(0.5, DEEP);
      backdrop.addColorStop(1, EDGE);
      context.fillStyle = backdrop;
      context.fillRect(0, 0, width, height);

      // Radar sweep: a conic wedge that turns faster when you speak.
      const sweep = context.createConicGradient(t * 0.0005 * (1 + smoothUser * 2), cx, cy);
      sweep.addColorStop(0, `rgba(${RGB},0.16)`);
      sweep.addColorStop(0.08, `rgba(${RGB},0)`);
      sweep.addColorStop(1, `rgba(${RGB},0)`);
      context.fillStyle = sweep;
      context.beginPath();
      context.arc(cx, cy, radius * 1.9, 0, Math.PI * 2);
      context.fill();

      // Outer tick ring, rotating clockwise.
      context.save();
      context.translate(cx, cy);
      context.rotate(t * 0.00012 * (1 + smoothUser * 3));
      for (let i = 0; i < TICKS; i++) {
        const major = i % 10 === 0;
        const angle = (i / TICKS) * Math.PI * 2;
        const inner = radius * (major ? 1.1 : 1.13);
        const outer = radius * 1.18;
        context.strokeStyle = BLUE;
        context.globalAlpha = (major ? 0.85 : 0.35) * (0.6 + energy * 0.4);
        context.lineWidth = major ? 2 : 1;
        context.beginPath();
        context.moveTo(Math.cos(angle) * inner, Math.sin(angle) * inner);
        context.lineTo(Math.cos(angle) * outer, Math.sin(angle) * outer);
        context.stroke();
      }
      context.restore();

      // Counter-rotating dashed rings.
      drawRing(cx, cy, radius * 0.98, BLUE, 1.5, [14, 10], -t * 0.02 * speed, 0.55);
      drawRing(cx, cy, radius * 0.82, BLUE, 1, [2, 8], t * 0.03 * speed, 0.45);
      drawRing(cx, cy, radius * 0.62, BLUE, 3, [40, 16], t * 0.015 * speed, 0.35 + energy * 0.4);

      // Three broken arcs on the mid ring, spinning at different speeds.
      for (let i = 0; i < 3; i++) {
        const start = (i / 3) * Math.PI * 2 + t * (0.0009 + i * 0.0004) * speed;
        context.save();
        context.strokeStyle = BLUE;
        context.globalAlpha = 0.9;
        context.lineWidth = 4;
        context.lineCap = "round";
        context.beginPath();
        context.arc(cx, cy, radius * 0.72, start, start + Math.PI / 4.2);
        context.stroke();
        context.restore();
      }

      // Orbiting markers.
      for (let i = 0; i < 6; i++) {
        const angle = (i / 6) * Math.PI * 2 - t * 0.0016 * speed * (1 + smoothUser);
        context.fillStyle = BLUE;
        context.globalAlpha = 0.9;
        context.beginPath();
        context.arc(cx + Math.cos(angle) * radius * 0.9, cy + Math.sin(angle) * radius * 0.9, 3, 0, Math.PI * 2);
        context.fill();
      }

      // AI waveform around the core: an estimate that swells while the AI is speaking.
      context.save();
      context.strokeStyle = BLUE;
      context.globalAlpha = 0.25 + aiEnvelope * 0.7;
      context.lineWidth = 2;
      context.beginPath();
      const samples = 180;
      for (let i = 0; i <= samples; i++) {
        const angle = (i / samples) * Math.PI * 2;
        const wobble = Math.sin(angle * 5 + pulse * 3) * 0.6 + Math.sin(angle * 9 - pulse * 2) * 0.4;
        const r = radius * 0.36 + wobble * aiEnvelope * radius * 0.05;
        const x = cx + Math.cos(angle) * r;
        const y = cy + Math.sin(angle) * r;
        if (i === 0) context.moveTo(x, y); else context.lineTo(x, y);
      }
      context.closePath();
      context.stroke();
      context.restore();

      // Reactor core: brightens with your voice and with the AI's speech.
      const coreRadius = radius * (0.2 + energy * 0.04 + Math.sin(pulse) * 0.01);
      const glow = context.createRadialGradient(cx, cy, 0, cx, cy, coreRadius * 2.6);
      glow.addColorStop(0, `rgba(${RGB},${0.55 + energy * 0.35})`);
      glow.addColorStop(0.45, `rgba(${RGB},0.14)`);
      glow.addColorStop(1, `rgba(${RGB},0)`);
      context.fillStyle = glow;
      context.beginPath();
      context.arc(cx, cy, coreRadius * 2.6, 0, Math.PI * 2);
      context.fill();
      context.fillStyle = "#e6fbff";
      context.globalAlpha = 0.85 + energy * 0.15;
      context.beginPath();
      context.arc(cx, cy, coreRadius * 0.45, 0, Math.PI * 2);
      context.fill();
      context.globalAlpha = 1;

      // Corner brackets for the frame.
      context.strokeStyle = BLUE;
      context.globalAlpha = 0.5;
      context.lineWidth = 1.5;
      const corner = 28;
      const margin = 16;
      const corners: [number, number, number, number][] = [
        [margin, margin, 1, 1], [width - margin, margin, -1, 1],
        [margin, height - margin, 1, -1], [width - margin, height - margin, -1, -1],
      ];
      for (const [x, y, dx, dy] of corners) {
        context.beginPath();
        context.moveTo(x, y + dy * corner);
        context.lineTo(x, y);
        context.lineTo(x + dx * corner, y);
        context.stroke();
      }
      context.globalAlpha = 1;

      // Readouts: clock, state, and live meters for you and for the AI.
      context.fillStyle = BLUE;
      context.textBaseline = "top";
      context.font = "600 22px Consolas, 'Courier New', monospace";
      context.textAlign = "center";
      const now = new Date();
      context.fillText(now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }), cx, cy + radius * 1.3);
      context.font = "11px Consolas, 'Courier New', monospace";
      const state = listeningRef.current ? "LISTENING" : speaking.current ? "SPEAKING" : thinkingRef.current ? "THINKING" : "STANDBY";
      context.globalAlpha = 0.85;
      context.fillText(state, cx, cy + radius * 1.3 + 30);
      context.globalAlpha = 1;

      context.textAlign = "left";
      const meterX = margin + 14;
      const meterY = height - 96;
      const meters: [string, number][] = [["YOU", smoothUser], ["ARCANA (est.)", aiEnvelope]];
      meters.forEach(([label, value], row) => {
        const y = meterY + row * 30;
        context.globalAlpha = 0.8;
        context.fillText(label, meterX, y);
        context.globalAlpha = 0.25;
        context.fillRect(meterX + 110, y + 4, 140, 6);
        context.globalAlpha = 0.95;
        context.fillRect(meterX + 110, y + 4, 140 * Math.min(1, value), 6);
      });
      context.globalAlpha = 1;

      frame = requestAnimationFrame(draw);
    };

    frame = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, [enabled, userLevel, speaking]);

  if (!enabled) return null;
  return <canvas ref={canvasRef} className={`hud-canvas ${quiet ? "hud-canvas-quiet" : ""}`} aria-hidden="true" />;
}
