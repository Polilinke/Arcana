import {createRoot} from "react-dom/client";
import BrowserWindow from "./BrowserWindow";
const root=document.getElementById("root");
if(!root)throw new Error("Arcana Browser could not find its root element.");
createRoot(root).render(<BrowserWindow/>);
