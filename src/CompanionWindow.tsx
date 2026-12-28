import { useEffect, useRef } from "react";
import { getCurrentWindow, PhysicalPosition, PhysicalSize } from "@tauri-apps/api/window";
import CompanionPanel from "./CompanionPanel";

const WINDOW_STORAGE_KEY = "arcana.companion.window.v1";

export default function CompanionWindow() {
  const micLevel = useRef(0);
  useEffect(() => {
    document.body.classList.add("companion-window-body");
    return () => document.body.classList.remove("companion-window-body");
  }, []);

  useEffect(() => {
    let cancelled = false;
    let moved: (() => void) | undefined;
    let resized: (() => void) | undefined;
    let saveTimer = 0;
    const companionWindow = getCurrentWindow();

    const persistBounds = async () => {
      try {
        const [position, size] = await Promise.all([
          companionWindow.outerPosition(),
          companionWindow.outerSize(),
        ]);
        localStorage.setItem(WINDOW_STORAGE_KEY, JSON.stringify({
          x: position.x, y: position.y,
          width: size.width, height: size.height,
        }));
      } catch { /* browser preview or unavailable storage */ }
    };
    const scheduleSave = () => {
      if (saveTimer) window.clearTimeout(saveTimer);
      saveTimer = window.setTimeout(() => { void persistBounds(); }, 180);
    };

    const restoreAndWatch = async () => {
      try {
        const saved = JSON.parse(localStorage.getItem(WINDOW_STORAGE_KEY) || "null");
        if (saved && Number.isFinite(saved.x) && Number.isFinite(saved.y)
          && Number.isFinite(saved.width) && Number.isFinite(saved.height)) {
          const width = Math.max(280, Math.min(720, Math.round(saved.width)));
          const height = Math.max(360, Math.min(900, Math.round(saved.height)));
          await companionWindow.setSize(new PhysicalSize(width, height));
          await companionWindow.setPosition(new PhysicalPosition(Math.round(saved.x), Math.round(saved.y)));
        }
      } catch { /* first launch or invalid saved window geometry */ }
      if (cancelled) return;
      try {
        moved = await companionWindow.onMoved(scheduleSave);
        resized = await companionWindow.onResized(scheduleSave);
      } catch { /* not running inside the native companion window */ }
    };
    void restoreAndWatch();
    return () => {
      cancelled = true;
      if (saveTimer) window.clearTimeout(saveTimer);
      moved?.();
      resized?.();
    };
  }, []);
  return <CompanionPanel listening={false} thinking={false} micLevel={micLevel} floating />;
}
