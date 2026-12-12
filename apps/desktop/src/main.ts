import { app, BrowserWindow, ipcMain, session } from "electron";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { operations, sidecar } from "./sidecar.ts";

const page = pathToFileURL(join(__dirname, "ui", "index.html")).href;
const service = sidecar(resolve(__dirname, "../../.."));
app.enableSandbox();
app.on("before-quit", () => service.close());
app.on("window-all-closed", () => app.quit());

app.whenReady().then(async () => {
  const isolated = session.fromPartition("polyspan");
  isolated.setPermissionRequestHandler((_contents, _permission, answer) => answer(false));
  isolated.setPermissionCheckHandler(() => false);
  isolated.webRequest.onBeforeRequest(({ url }, done) => {
    const base = new URL(".", page).href;
    done({ cancel: !url.startsWith(base) || !/^[\w-]+\.(js|html|css)$/.test(url.slice(base.length)) });
  });
  const window = new BrowserWindow({
    title: "Polyspan", width: 1080, height: 760, minWidth: 760, minHeight: 540,
    backgroundColor: "#f5f7fa",
    webPreferences: {
      session: isolated, preload: join(__dirname, "preload.cjs"), contextIsolation: true,
      sandbox: true, nodeIntegration: false, webSecurity: true, webviewTag: false,
    },
  });
  window.removeMenu();
  const view = window.webContents;
  view.setWindowOpenHandler(() => ({ action: "deny" }));
  view.on("will-navigate", event => event.preventDefault());
  view.on("will-frame-navigate", event => event.preventDefault());
  for (const method of operations) {
    ipcMain.handle(method, async (event, ...args: unknown[]) => {
      if (event.sender !== view || event.senderFrame !== view.mainFrame ||
          event.senderFrame.url !== page || args.length !== 1) throw Error("Request denied");
      try {
        return await service.read(method, args[0]);
      } catch {
        throw Error("Data unavailable");
      }
    });
  }
  await window.loadURL(page);
}).catch(() => app.exit(1));
