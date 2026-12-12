import { contextBridge, ipcRenderer } from "electron";
import { bridge } from "./bridge.ts";

contextBridge.exposeInMainWorld("polyspan", bridge((channel, params) => ipcRenderer.invoke(channel, params)));
