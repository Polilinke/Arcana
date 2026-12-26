import { useEffect, useState, type MutableRefObject } from "react";

// Measures the microphone's loudness (0..1) while `active` is true, and writes it to `level`.
// The stream is opened only while listening and always closed when `active` turns false,
// so the Windows microphone indicator doesn't stay on in the background.
export function useMicLevel(active: boolean, level: MutableRefObject<number>): string {
  const [error, setError] = useState("");

  useEffect(() => {
    level.current = 0;
    if (!active) { setError(""); return; }
    let cancelled = false;
    let frame = 0;
    let stream: MediaStream | undefined;
    let context: AudioContext | undefined;

    (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: { echoCancellation: true, noiseSuppression: true },
        });
        if (cancelled) { stream.getTracks().forEach(track => track.stop()); return; }
        const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext;
        context = new AudioContextClass();
        const analyser = context.createAnalyser();
        analyser.fftSize = 512;
        context.createMediaStreamSource(stream).connect(analyser);
        const samples = new Float32Array(analyser.fftSize);
        const tick = () => {
          analyser.getFloatTimeDomainData(samples);
          let sum = 0;
          for (const value of samples) sum += value * value;
          const loudness = Math.min(1, Math.sqrt(sum / samples.length) * 6);
          // Smooth the value so the HUD moves fluidly instead of flickering.
          level.current = level.current * 0.7 + loudness * 0.3;
          frame = requestAnimationFrame(tick);
        };
        tick();
      } catch {
        if (!cancelled) setError("Microphone is unavailable, so the HUD can't follow your voice.");
      }
    })();

    return () => {
      cancelled = true;
      cancelAnimationFrame(frame);
      stream?.getTracks().forEach(track => track.stop());
      void context?.close();
      level.current = 0;
    };
  }, [active, level]);

  return error;
}
