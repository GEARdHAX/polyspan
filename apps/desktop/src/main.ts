import { app, BrowserWindow, dialog, ipcMain, session } from "electron";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { isEvent } from "../../../contracts/validate.ts";
import { ownsFrame } from "./origin.ts";
import { resolveQuit, windowCloseAction } from "./quit.ts";
import { operations, sidecar, SidecarError } from "./sidecar.ts";

const page = pathToFileURL(join(__dirname, "ui", "index.html")).href;
const service = sidecar(resolve(__dirname, "../../.."), {
  onEvent: event => {
    if (isEvent(event)) {
      for (const win of BrowserWindow.getAllWindows()) {
        if (!win.isDestroyed()) win.webContents.send("job.event", event);
      }
    }
    const jobEvent = event as { event?: string } | null;
    if (jobEvent?.event === "job.finished" && BrowserWindow.getAllWindows().length === 0) {
      app.quit();
    }
  },
  onUnexpectedExit: (attempt, delayMs) => {
    if (attempt > 5) console.error("The Python sidecar stopped and could not be restarted.");
    else console.error(`The Python sidecar stopped. Retrying in ${delayMs} ms (attempt ${attempt}).`);
  },
});

function publicFailure(error: unknown): Error {
  if (error instanceof SidecarError) return Error(error.code);
  return Error("Data unavailable");
}
app.enableSandbox();

let readyToQuit = false;
let checkingQuit = false;

app.on("before-quit", event => {
  if (readyToQuit) return;
  event.preventDefault();
  if (checkingQuit) return;
  checkingQuit = true;
  void (async () => {
    try {
      const active = await service.hasActiveJob().catch(() => false);
      const decision = await resolveQuit(active, async () => {
        const answer = await dialog.showMessageBox({
          type: "question",
          buttons: ["Let it finish in the background", "Stop at the next safe point", "Cancel"],
          defaultId: 0,
          cancelId: 2,
          title: "Polyspan",
          message: "A job is still running.",
          detail: "Choose what to do before quitting.",
        });
        if (answer.response === 1) return "stop";
        if (answer.response === 2) return "cancel";
        return "background";
      });
      if (!decision.quit) return;
      await service.shutdown(decision.cancelJobs);
      readyToQuit = true;
      app.quit();
    } finally {
      checkingQuit = false;
    }
  })();
});

app.on("window-all-closed", () => {
  if (readyToQuit) return;
  void (async () => {
    const active = await service.hasActiveJob().catch(() => false);
    if (windowCloseAction(active) === "keep-alive") return;
    app.quit();
  })();
});

function createWindow() {
  const isolated = session.fromPartition("polyspan");
  isolated.setPermissionRequestHandler((_contents, _permission, answer) => answer(false));
  isolated.setPermissionCheckHandler(() => false);
  const base = new URL(".", page).href;
  isolated.webRequest.onBeforeRequest(({ url }, done) => {
    const relativePath = url.startsWith(base) ? url.slice(base.length) : "";

    done({
      cancel: !relativePath || !/^(?:[\w-]+\/)*[\w-]+\.(js|html|css|png|woff2)$/.test(relativePath),
    });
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
    ipcMain.removeHandler(method);
    ipcMain.handle(method, async (event, ...args: unknown[]) => {
      if (!ownsFrame(view, event, page) || args.length !== 1) throw Error("Request denied");
      try {
        return await service.read(method, args[0]);
      } catch (error) {
        throw publicFailure(error);
      }
    });
  }
  ipcMain.removeHandler("setup.prepare_database");
  ipcMain.handle("setup.prepare_database", async (event, ...args: unknown[]) => {
    if (!ownsFrame(view, event, page) || args.length !== 1) throw Error("Request denied");
    try {
      return await service.startJob("setup.prepare_database", {});
    } catch (error) {
      throw publicFailure(error);
    }
  });
  ipcMain.removeHandler("setup.import_installation");
  ipcMain.handle("setup.import_installation", async (event, ...args: unknown[]) => {
    if (!ownsFrame(view, event, page) || args.length !== 1) throw Error("Request denied");
    const picked = await dialog.showOpenDialog(window, {
      title: "Choose an existing Polyspan folder",
      properties: ["openDirectory"],
    });
    if (picked.canceled || !picked.filePaths[0]) return { cancelled: true };
    try {
      const started = await service.startJob("setup.import_installation", { source: picked.filePaths[0] });
      return { cancelled: false, ...(started as { job_id: number }) };
    } catch (error) {
      throw publicFailure(error);
    }
  });
  ipcMain.removeHandler("jobs.get");
  ipcMain.handle("jobs.get", async (event, ...args: unknown[]) => {
    if (!ownsFrame(view, event, page) || args.length !== 1) throw Error("Request denied");
    try {
      return await service.getJob(args[0]);
    } catch (error) {
      throw publicFailure(error);
    }
  });
  ipcMain.removeHandler("jobs.list");
  ipcMain.handle("jobs.list", async (event, ...args: unknown[]) => {
    if (!ownsFrame(view, event, page) || args.length !== 1) throw Error("Request denied");
    try {
      return await service.listJobs(args[0]);
    } catch (error) {
      throw publicFailure(error);
    }
  });
  return window;
}

app.whenReady().then(async () => {
  await createWindow().loadURL(page);
  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) void createWindow().loadURL(page);
  });
}).catch(() => app.exit(1));
