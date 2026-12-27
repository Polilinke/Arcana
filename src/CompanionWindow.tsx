import { useEffect, useRef } from "react";
import CompanionPanel from "./CompanionPanel";

export default function CompanionWindow() {
  const micLevel = useRef(0);
  useEffect(() => {
    document.body.classList.add("companion-window-body");
    return () => document.body.classList.remove("companion-window-body");
  }, []);
  return <CompanionPanel listening={false} thinking={false} micLevel={micLevel} floating />;
}
