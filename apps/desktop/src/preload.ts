import { contextBridge, ipcRenderer, type IpcRendererEvent } from "electron";
import { bridge } from "./bridge.ts";

contextBridge.exposeInMainWorld(
  "polyspan",
  bridge(
    (channel, params) => ipcRenderer.invoke(channel, params),
    (channel, listener) => {
      const wrapped = (_event: IpcRendererEvent, payload: unknown) => listener(payload);
      ipcRenderer.on(channel, wrapped);
      return () => {
        ipcRenderer.removeListener(channel, wrapped);
      };
    },
  ),
);
