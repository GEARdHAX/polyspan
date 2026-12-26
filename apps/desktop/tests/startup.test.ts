import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  DEFAULT_PREFERENCES,
  loadPreferences,
  normalizePreferences,
  removePreferences,
  savePreferences,
} from "../src/preferences.ts";
import {
  buildLoginItemOptions,
  enforceSingleInstance,
  isHiddenStart,
  isUninstallArg,
  runStartup,
  shouldCreateWindowOnReady,
} from "../src/startup.ts";

test("hidden and uninstall flags control startup cleanly", () => {
  assert.equal(isHiddenStart(["Polyspan.exe", "--hidden"]), true);
  assert.equal(isHiddenStart(["Polyspan.exe"]), false);
  assert.equal(shouldCreateWindowOnReady(["Polyspan.exe", "--hidden"]), false);
  assert.equal(shouldCreateWindowOnReady(["Polyspan.exe"]), true);
  assert.equal(isUninstallArg(["Polyspan.exe", "--uninstall"]), true);
  assert.equal(isUninstallArg(["Polyspan.exe", "--remove-login-item"]), true);
  assert.equal(shouldCreateWindowOnReady(["Polyspan.exe", "--uninstall"]), false);
});

test("hidden start creates only the tray and never creates a window", async () => {
  const events: string[] = [];
  const mode = await runStartup({
    argv: ["Polyspan.exe", "--hidden"],
    onUninstall: () => { events.push("uninstall"); },
    onCreateTray: () => { events.push("tray"); },
    onCreateWindow: () => { events.push("window"); },
  });
  assert.equal(mode, "hidden");
  assert.deepEqual(events, ["tray"]);
});

test("normal start creates tray and window; uninstall only runs cleanup", async () => {
  const normal: string[] = [];
  assert.equal(
    await runStartup({
      argv: ["Polyspan.exe"],
      onUninstall: () => { normal.push("uninstall"); },
      onCreateTray: () => { normal.push("tray"); },
      onCreateWindow: () => { normal.push("window"); },
    }),
    "window",
  );
  assert.deepEqual(normal, ["tray", "window"]);

  const uninstall: string[] = [];
  assert.equal(
    await runStartup({
      argv: ["Polyspan.exe", "--uninstall"],
      onUninstall: () => { uninstall.push("uninstall"); },
      onCreateTray: () => { uninstall.push("tray"); },
      onCreateWindow: () => { uninstall.push("window"); },
    }),
    "uninstalled",
  );
  assert.deepEqual(uninstall, ["uninstall"]);
});

test("single-instance lock opens existing window on second launch and quits duplicate", () => {
  let secondInstanceListener: (() => void) | undefined;
  let opened = 0;
  let quitCount = 0;
  const primary = enforceSingleInstance(
    {
      requestSingleInstanceLock: () => true,
      quit: () => { quitCount += 1; },
      on: (_event, listener) => { secondInstanceListener = listener; },
    },
    () => { opened += 1; },
  );
  assert.equal(primary, true);
  assert.equal(quitCount, 0);
  secondInstanceListener?.();
  assert.equal(opened, 1);

  let duplicateQuit = 0;
  let duplicateRegistered = false;
  const secondary = enforceSingleInstance(
    {
      requestSingleInstanceLock: () => false,
      quit: () => { duplicateQuit += 1; },
      on: () => { duplicateRegistered = true; },
    },
    () => { opened += 1; },
  );
  assert.equal(secondary, false);
  assert.equal(duplicateQuit, 1);
  assert.equal(duplicateRegistered, false);
});

test("Windows login item uses per-user options with --hidden and removes cleanly", () => {
  assert.deepEqual(
    buildLoginItemOptions(true, "C:\\Polyspan\\Polyspan.exe", "win32"),
    { openAtLogin: true, path: "C:\\Polyspan\\Polyspan.exe", args: ["--hidden"] },
  );
  assert.deepEqual(
    buildLoginItemOptions(false, "C:\\Polyspan\\Polyspan.exe", "win32"),
    { openAtLogin: false },
  );
});

test("preferences default to off, persist atomically, handle corruption, and delete cleanly", async () => {
  const dir = await mkdtemp(join(tmpdir(), "polyspan-prefs-"));
  const filePath = join(dir, "preferences.json");
  try {
    assert.deepEqual(await loadPreferences(filePath), DEFAULT_PREFERENCES);
    assert.deepEqual(normalizePreferences("bad"), DEFAULT_PREFERENCES);

    await savePreferences(filePath, { startWithWindows: true, startupPromptShown: true });
    assert.deepEqual(await loadPreferences(filePath), { startWithWindows: true, startupPromptShown: true });
    const raw = JSON.parse(await readFile(filePath, "utf8"));
    assert.deepEqual(raw, { startWithWindows: true, startupPromptShown: true });

    await writeFile(filePath, "{not valid json", "utf8");
    assert.deepEqual(await loadPreferences(filePath), DEFAULT_PREFERENCES);

    await removePreferences(filePath);
    assert.deepEqual(await loadPreferences(filePath), DEFAULT_PREFERENCES);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
