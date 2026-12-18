import { app, BrowserWindow, dialog, ipcMain, Menu, nativeImage, session, Tray } from "electron";
import type { MenuItemConstructorOptions } from "electron";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { ownsFrame } from "./origin.ts";
import { operations, sidecar } from "./sidecar.ts";
import { launch, loginItem, preferences } from "./startup.ts";

const page = pathToFileURL(join(__dirname, "ui", "index.html")).href;
const windows = process.platform === "win32";
let tray: Tray | undefined;
let current: BrowserWindow | undefined;
let service: ReturnType<typeof sidecar> | undefined;
let quitting = false;

function startupPreferences() {
  return preferences(app.getPath("userData"), enabled => {
    if (!windows) return;
    const item = loginItem(enabled, process.execPath, app.isPackaged ? undefined : app.getAppPath());
    app.setLoginItemSettings(item);
    if (app.getLoginItemSettings({ path: item.path, args: item.args }).openAtLogin !== enabled) {
      throw Error("Windows login item could not be updated");
    }
  });
}

let startup: ReturnType<typeof startupPreferences>;

function changeStartup(value: boolean) {
  try {
    startup.set(value);
  } catch {
    dialog.showErrorBox("Polyspan", "Could not save Start with Windows. Check your Windows startup settings.");
  }
  refreshMenus();
}

function startupCheckbox(): MenuItemConstructorOptions {
  return {
    label: "Start with Windows", type: "checkbox", checked: startup.enabled,
    enabled: windows, click: item => changeStartup(item.checked),
  };
}

function refreshMenus() {
  tray?.setContextMenu(Menu.buildFromTemplate([
    { label: "Open Polyspan", click: openWindow },
    startupCheckbox(),
    { type: "separator" },
    { label: "Quit", click: () => app.quit() },
  ]));
  if (windows) {
    current?.setMenu(Menu.buildFromTemplate([
      { label: "Settings", submenu: [startupCheckbox()] },
    ]));
  }
}

async function offerStartup(win: BrowserWindow) {
  if (!windows || quitting || !win.isVisible() || !startup.claimOffer()) return;
  const { response } = await dialog.showMessageBox(win, {
    type: "question", title: "Polyspan", message: "Start Polyspan with Windows?",
    detail: "Polyspan will start quietly in the tray. You can change this later in Settings.",
    buttons: ["No thanks", "Start with Windows"], defaultId: 0, cancelId: 0,
  });
  if (!quitting && response === 1) changeStartup(true);
}

// Draw the sidebar P at tray size without loading a renderer or a packaged asset.
function createTray() {
  startup = startupPreferences();
  const bitmap = Buffer.alloc(16 * 16 * 4);
  for (let y = 0; y < 16; y++) {
    for (let x = 0; x < 16; x++) {
      if ((x < 2 || x > 13) && (y < 2 || y > 13)) continue;
      const stem = x >= 4 && x <= 5 && y >= 3 && y <= 12;
      const bowl = x >= 6 && x <= 11 && y >= 3 && y <= 9 && (y <= 4 || y >= 8 || x >= 10);
      bitmap.writeUInt32LE(stem || bowl ? 0xff142a38 : 0xff74e3ce, (y * 16 + x) * 4);
    }
  }
  tray = new Tray(nativeImage.createFromBitmap(bitmap, { width: 16, height: 16 }));
  tray.setToolTip("Polyspan");
  tray.on("double-click", openWindow);
  refreshMenus();
}

function openWindow() {
  if (quitting) return;
  if (current) {
    if (current.isMinimized()) current.restore();
    current.show();
    current.focus();
    return;
  }
  const client = service ??= sidecar(resolve(__dirname, "../../.."));
  const isolated = session.fromPartition("polyspan");
  isolated.setPermissionRequestHandler((_contents, _permission, answer) => answer(false));
  isolated.setPermissionCheckHandler(() => false);
  const base = new URL(".", page).href;
  isolated.webRequest.onBeforeRequest(({ url }, done) => {
  const relativePath = url.startsWith(base) ? url.slice(base.length) : "";

    done({
      cancel:!relativePath ||!/^(?:[\w-]+\/)*[\w-]+\.(js|html|css|png|woff2)$/.test(relativePath),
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
  current = window;
  if (!windows) window.removeMenu();
  refreshMenus();
  window.on("close", event => {
    if (!quitting) {
      event.preventDefault();
      window.hide();
    }
  });
  window.on("closed", () => {
    current = undefined;
    for (const method of operations) ipcMain.removeHandler(method);
  });
  const view = window.webContents;
  view.setWindowOpenHandler(() => ({ action: "deny" }));
  view.on("will-navigate", event => event.preventDefault());
  view.on("will-frame-navigate", event => event.preventDefault());
  for (const method of operations) {
    ipcMain.handle(method, async (event, ...args: unknown[]) => {
      if (!ownsFrame(view, event, page) || args.length !== 1) throw Error("Request denied");
      try {
        const result = await client.read(method, args[0]);
        if (method === "app.status" && typeof result === "object" && result !== null && "ready" in result && result.ready === true) {
          void offerStartup(window).catch(() => {
            dialog.showErrorBox("Polyspan", "Could not offer Windows startup. Use Settings to change it.");
          });
        }
        return result;
      } catch {
        throw Error("Data unavailable");
      }
    });
  }
  void window.loadURL(page).catch(() => app.quit());
}

app.enableSandbox();
app.on("before-quit", () => {
  quitting = true;
  tray?.destroy();
  service?.close();
});

launch({
  lock: () => app.requestSingleInstanceLock(),
  onSecond: callback => app.on("second-instance", callback),
  onReady: callback => { void app.whenReady().then(callback).catch(() => app.exit(1)); },
  tray: createTray,
  open: openWindow,
  quit: () => app.quit(),
  uninstall: () => startupPreferences().uninstall(),
}, process.argv.slice(1));
