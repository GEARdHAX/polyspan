// Run from apps/desktop. Exercise the built shell and real preload against isolated sample data.
const { app } = require("electron");
const { spawnSync } = require("node:child_process");
const { mkdtempSync, rmSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const assert = require("node:assert/strict");
const home = mkdtempSync(join(tmpdir(), "polyspan-test-"));
app.setPath("userData", home);
Object.assign(process.env, {
  POLYSPAN_HOME: home, POLYSPAN_ENV_FILE: join(home, ".env"), TRACKING_DB_PATH: "data/tracking.db",
  GOOGLE_CREDENTIALS_FILE: "missing.json", GMAIL_TOKEN_FILE: "missing-token.json",
});
const setup = spawnSync("python", ["-B", "-c", `
from backend.application.context import AppContext
from backend.infrastructure.database import migrate
from backend.application.db import open_db
db = AppContext.load().db_path
migrate(db)
conn = open_db(db, write=True)
conn.executemany("INSERT INTO templates(name,subject,body,created_at,updated_at) VALUES(?, 'Sample','Hidden body','2026','2026')", [(f'Sample {n:02}',) for n in range(51)])
conn.close()
`], { cwd: resolve("../.."), windowsHide: true, shell: false });
if (setup.status !== 0) throw Error("Fixture creation failed: " + setup.stderr);
app.on("quit", () => rmSync(home, { recursive: true, force: true }));
// Observe the actual Python spawn and first stdout chunk without logging payloads.
const childProcess = require("node:child_process");
const spawn = childProcess.spawn;
let handshakeMs, sidecar;
function pythonKiB() {
  if (!sidecar || sidecar.exitCode !== null || sidecar.signalCode !== null) return null;
  const pid = sidecar.pid;
  if (process.platform === "linux") {
    const status = require("node:fs").readFileSync("/proc/" + pid + "/status", "utf8");
    return Number(status.match(/^VmRSS:\s+(\d+)/m)?.[1]) || null;
  }
  if (process.platform === "win32") {
    const sample = spawnSync("powershell.exe", ["-NoProfile", "-NonInteractive", "-Command",
      "(Get-Process -Id " + pid + ").WorkingSet64"], { windowsHide: true, shell: false, encoding: "utf8" });
    return Math.round(Number(sample.stdout) / 1024) || null;
  }
  return null;
}
childProcess.spawn = function (command, args, options) {
  const start = performance.now();
  const proc = spawn(command, args, options);
  if (args.includes("backend.ipc")) {
    assert.equal(sidecar, undefined);
    sidecar = proc;
    assert.equal(options.windowsHide, true);
    assert.equal(options.shell, false);
    proc.stdout.once("data", () => { handshakeMs = performance.now() - start; });
  }
  return proc;
};
const started = performance.now();
app.disableHardwareAcceleration();
const timeout = setTimeout(() => app.exit(1), 30000);
app.once("browser-window-created", async (_, win) => {
  assert.equal(sidecar, undefined);
  const view = win.webContents;
  const run = expression => view.executeJavaScript(expression);
  const wait = text => run(`new Promise(resolve => {
    function check() {
      if (document.body.textContent.includes(${JSON.stringify(text)})) requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)));
      else requestAnimationFrame(check);
    }
    check();
  })`);
  try {
    await new Promise(resolve => view.once("did-finish-load", resolve));
    await wait("Database ready");
    const first = performance.now() - started;
    assert.deepEqual(await run("Object.keys(window.polyspan).sort()"), ["listTemplates", "status"]);
    assert.equal(await run('typeof require === "undefined" && typeof process === "undefined"'), true);
    assert.equal(await run('Object.isFrozen(window.polyspan)'), true);
    assert.equal(await run('window.polyspan.listTemplates({limit:51}).then(()=>false,()=>true)'), true);
    const route = performance.now();
    await run('document.querySelectorAll("nav button")[1].click()');
    await wait("1–50 of 51");
    const templates = performance.now() - route;
    await run('document.querySelector("footer button:last-child").click()');
    await wait("51–51 of 51");
    assert.equal(await run('document.body.textContent.includes("Hidden body")'), false);
    const memory = () => app.getAppMetrics().map(p => [p.type, p.memory.workingSetSize]);
    await run('document.querySelector("footer button:first-of-type").click()');
    await wait("1–50 of 51");
    await run('document.querySelector("input").value = "sample 50"; document.querySelector("form").requestSubmit()');
    await wait("1–1 of 1");
    assert.equal(await run('document.querySelector("tbody td").textContent'), "Sample 50");
    await run('document.querySelector("input").value = "missing"; document.querySelector("form").requestSubmit()');
    await wait("No matching templates");
    await run('document.querySelector("input").value = ""; document.querySelector("form").requestSubmit()');
    await wait("1–50 of 51");
    const page = view.getURL();
    assert.equal(await run('window.open("about:blank") === null'), true);
    const denied = new Promise(resolve => view.once("will-frame-navigate", event => resolve(event.defaultPrevented)));
    await run('setTimeout(() => location.assign("app.js"), 0)');
    assert.equal(await denied, true);
    assert.equal(view.getURL(), page);
    const open = memory();
    open.push(["Python", pythonKiB()]);
    win.hide();
    await new Promise(resolve => setTimeout(resolve, 500));
    const hidden = memory();
    hidden.push(["Python", pythonKiB()]);
    console.log(JSON.stringify({ handshakeMs, statusMs: first, templatesMs: templates, openKiB: open, hiddenKiB: hidden }));
    clearTimeout(timeout);
    if (process.argv.includes("--idle-sample")) {
      await new Promise(resolve => setTimeout(resolve, 360000));
      const electron = memory();
      console.log(JSON.stringify({ afterSixMinutes: electron.map(([name]) => name), pythonKiB: pythonKiB() }));
    }
    app.quit();
  } catch (error) { console.error(error); app.exit(1); }
});
require("../dist/main.cjs");
