import { app, BrowserWindow, dialog, ipcMain, Menu, nativeImage, session, Tray } from "electron";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { isEvent } from "../../../contracts/validate.ts";
import { ownsFrame } from "./origin.ts";
import {
  DEFAULT_PREFERENCES,
  loadPreferences,
  removePreferences,
  savePreferences,
  type AppPreferences,
} from "./preferences.ts";
import { resolveQuit } from "./quit.ts";
import { operations, sidecar, SidecarError } from "./sidecar.ts";
import { buildLoginItemOptions, enforceSingleInstance, isUninstallArg, runStartup } from "./startup.ts";

const page = pathToFileURL(join(__dirname, "ui", "index.html")).href;
const prefsPath = () => join(app.getPath("userData"), "preferences.json");
const service = sidecar(resolve(__dirname, "../../.."), {
  onEvent: event => {
    if (isEvent(event)) {
      for (const win of BrowserWindow.getAllWindows()) {
        if (!win.isDestroyed()) win.webContents.send("job.event", event);
      }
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
let mainWindow: BrowserWindow | null = null;
let tray: Tray | null = null;
let prefs: AppPreferences = { ...DEFAULT_PREFERENCES };

function broadcastPreferences() {
  for (const win of BrowserWindow.getAllWindows()) {
    if (!win.isDestroyed()) win.webContents.send("prefs.changed", prefs);
  }
}

function updateTrayMenu() {
  if (!tray) return;
  const menu = Menu.buildFromTemplate([
    { label: "Open Polyspan", click: () => void openWindow() },
    {
      label: "Start with Windows",
      type: "checkbox",
      checked: prefs.startWithWindows,
      click: item => {
        void setStartWithWindows(item.checked).catch(() => {
          updateTrayMenu();
        });
      },
    },
    { type: "separator" },
    { label: "Quit", click: () => app.quit() },
  ]);
  tray.setContextMenu(menu);
}

function applyLoginItem(enabled: boolean) {
  app.setLoginItemSettings(buildLoginItemOptions(enabled, process.execPath, process.platform));
}

async function setStartWithWindows(enabled: boolean): Promise<AppPreferences> {
  const next: AppPreferences = {
    startWithWindows: Boolean(enabled),
    startupPromptShown: true,
  };
  applyLoginItem(next.startWithWindows);
  try {
    prefs = await savePreferences(prefsPath(), next);
  } catch (error) {
    applyLoginItem(prefs.startWithWindows);
    throw error;
  }
  updateTrayMenu();
  broadcastPreferences();
  return prefs;
}

async function dismissStartupPrompt(): Promise<AppPreferences> {
  if (prefs.startupPromptShown) return prefs;
  prefs = await savePreferences(prefsPath(), { ...prefs, startupPromptShown: true });
  broadcastPreferences();
  return prefs;
}

function createTray() {
  if (tray) return;
  const logoPath = join(__dirname, "ui", "assets", "polyspan-logo.png");
  const rawIcon = nativeImage.createFromPath(logoPath);
  const icon = rawIcon.isEmpty() ? rawIcon : rawIcon.resize({ width: 16, height: 16 });
  tray = new Tray(icon);
  tray.setToolTip("Polyspan");
  tray.on("click", () => void openWindow());
  tray.on("double-click", () => void openWindow());
  updateTrayMenu();
}

function registerHandlers(window: BrowserWindow) {
  const view = window.webContents;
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
  ipcMain.removeHandler("prefs.get");
  ipcMain.handle("prefs.get", async (event, ...args: unknown[]) => {
    if (!ownsFrame(view, event, page) || args.length !== 1) throw Error("Request denied");
    return prefs;
  });
  ipcMain.removeHandler("prefs.set_start_with_windows");
  ipcMain.handle("prefs.set_start_with_windows", async (event, ...args: unknown[]) => {
    if (!ownsFrame(view, event, page) || args.length !== 1) throw Error("Request denied");
    const payload = args[0] as { enabled?: unknown } | null;
    if (!payload || typeof payload !== "object" || typeof payload.enabled !== "boolean") {
      throw Error("Request denied");
    }
    try {
      return await setStartWithWindows(payload.enabled);
    } catch {
      throw Error("Preferences unavailable");
    }
  });
  ipcMain.removeHandler("prefs.dismiss_startup_prompt");
  ipcMain.handle("prefs.dismiss_startup_prompt", async (event, ...args: unknown[]) => {
    if (!ownsFrame(view, event, page) || args.length !== 1) throw Error("Request denied");
    try {
      return await dismissStartupPrompt();
    } catch {
      throw Error("Preferences unavailable");
    }
  });
}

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
  window.on("close", event => {
    if (readyToQuit) return;
    event.preventDefault();
    window.hide();
  });
  window.on("closed", () => {
    if (mainWindow === window) mainWindow = null;
  });
  registerHandlers(window);
  mainWindow = window;
  return window;
}

async function openWindow() {
  if (mainWindow && !mainWindow.isDestroyed()) {
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.show();
    mainWindow.focus();
    return;
  }
  await createWindow().loadURL(page);
}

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
      tray?.destroy();
      tray = null;
      app.quit();
    } finally {
      checkingQuit = false;
    }
  })();
});

app.on("window-all-closed", () => {
  // Closing or hiding windows keeps Polyspan running quietly in the tray until explicit Quit.
});

const hasLock = isUninstallArg(process.argv) || enforceSingleInstance(app, () => {
  void openWindow();
});

if (hasLock) {
  app.whenReady().then(async () => {
    prefs = await loadPreferences(prefsPath());
    await runStartup({
      argv: process.argv,
      onUninstall: async () => {
        applyLoginItem(false);
        await removePreferences(prefsPath());
        readyToQuit = true;
        app.exit(0);
      },
      onCreateTray: createTray,
      onCreateWindow: openWindow,
    });
    app.on("activate", () => {
      void openWindow();
    });
  }).catch(() => app.exit(1));
}
