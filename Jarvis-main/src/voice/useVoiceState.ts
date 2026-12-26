import { useEffect, useRef, useState, type MutableRefObject } from "react";
import { API } from "../service";

// Polls the sidecar for whether Arcana is speaking. The result is written to a ref,
// so the HUD can read it every frame without causing React re-renders.
export function useVoiceState(speaking: MutableRefObject<boolean>, intervalMs = 150): string {
  const [lastError, setLastError] = useState("");

  useEffect(() => {
    let stopped = false;
    const poll = async () => {
      try {
        const response = await fetch(`${API}/voice/state`, { cache: "no-store" });
        if (!response.ok || stopped) return;
        const data = await response.json();
        speaking.current = Boolean(data.speaking);
        setLastError(String(data.last_error || ""));
      } catch {
        // The service may be starting up; keep the last known state.
      }
    };
    void poll();
    const timer = window.setInterval(poll, intervalMs);
    return () => { stopped = true; window.clearInterval(timer); speaking.current = false; };
  }, [speaking, intervalMs]);

  return lastError;
}
