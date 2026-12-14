// Exercise the built main process with an isolated profile and no real login item.
const { app, BrowserWindow } = require("electron");
const assert = require("node:assert/strict");
const childProcess = require("node:child_process");
const { mkdtempSync, rmSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join } = require("node:path");

const home = mkdtempSync(join(tmpdir(), "polyspan-hidden-"));
app.setPath("userData", home);
app.on("quit", () => rmSync(home, { recursive: true, force: true }));
let windows = 0;
let children = 0;
app.on("browser-window-created", () => windows++);
childProcess.spawn = () => {
  children++;
  throw Error("Unexpected subprocess on hidden launch");
};
process.argv.push("--hidden");
require("../dist/main.cjs");

app.whenReady().then(() => setTimeout(() => {
  try {
    assert.equal(app.hasSingleInstanceLock(), true);
    assert.equal(windows, 0);
    assert.equal(BrowserWindow.getAllWindows().length, 0);
    assert.equal(children, 0);
    console.log("Hidden launch acquired the lock without a window or Python process");
    app.quit();
  } catch (error) {
    console.error(error);
    app.exit(1);
  }
}, 500));
