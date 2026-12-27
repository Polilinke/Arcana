import { createRoot } from "react-dom/client";
import App from "./App";
import CompanionWindow from "./CompanionWindow";

const rootElement = document.getElementById("root");

if (!rootElement) {
  throw new Error("Arcana could not find its root element.");
}

const isCompanionWindow = new URLSearchParams(window.location.search).get("companion") === "1";
createRoot(rootElement).render(isCompanionWindow ? <CompanionWindow /> : <App />);
