import { createRoot } from "react-dom/client";
import { getCurrentWindow } from "@tauri-apps/api/window";
import App from "./App";
import CompanionWindow from "./CompanionWindow";

const rootElement = document.getElementById("root");

if (!rootElement) {
  throw new Error("Arcana could not find its root element.");
}

let isCompanionWindow = new URLSearchParams(window.location.search).get("companion") === "1";
try { isCompanionWindow = isCompanionWindow || getCurrentWindow().label === "companion"; } catch { /* running outside the Tauri shell */ }
createRoot(rootElement).render(isCompanionWindow ? <CompanionWindow /> : <App />);
