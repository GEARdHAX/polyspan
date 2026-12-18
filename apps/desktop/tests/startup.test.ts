import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { launch, preferences, loginItem } from "../src/startup.ts";

function desktop(lock = true) {
  const events: string[] = [];
  let second = () => {};
  let ready = () => {};
  const host = {
    lock: () => lock,
    quit: () => { events.push("quit"); },
    onSecond: (fn: () => void) => { second = fn; },
    onReady: (fn: () => void) => { ready = fn; },
    tray: () => { events.push("tray"); },
    open: () => { events.push("open"); },
    uninstall: () => { events.push("uninstall"); },
  };
  return { events, host, ready: () => ready(), second: () => second() };
}

test("hidden launch starts only the tray until the next launch", () => {
  const d = desktop();
  launch(d.host, ["--hidden"]);
  d.ready();
  assert.deepEqual(d.events, ["tray"]);
  d.second();
  assert.deepEqual(d.events, ["tray", "open"]);
});

test("the losing process exits without initializing anything", () => {
  const d = desktop(false);
  launch(d.host, []);
  d.ready();
  assert.deepEqual(d.events, ["quit"]);
});

test("a second launch during readiness opens the hidden instance once", () => {
  const d = desktop();
  launch(d.host, ["--hidden"]);
  d.second();
  d.ready();
  assert.deepEqual(d.events, ["tray", "open"]);
});

test("uninstall skips the lock and never starts the shell", () => {
  const d = desktop(false);
  launch(d.host, ["--squirrel-uninstall"]);
  d.ready();
  assert.deepEqual(d.events, ["uninstall", "quit"]);
});

test("Windows login command opens the correct app hidden", () => {
  assert.deepEqual(loginItem(true, "app.exe"), {
    name: "Polyspan", openAtLogin: true, path: "app.exe", args: ["--hidden"],
  });
  assert.deepEqual(loginItem(false, "electron.exe", "dev path").args, ['"dev path"', "--hidden"]);
});

test("preference survives restart, offers once and removes the login item", t => {
  const dir = mkdtempSync(join(tmpdir(), "polyspan-start-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const writes: boolean[] = [];
  const load = () => preferences(dir, value => { writes.push(value); });
  const settings = load();
  assert.equal(settings.enabled, false);
  assert.equal(settings.claimOffer(), true);
  assert.equal(load().claimOffer(), false);
  assert.deepEqual(writes, []);
  settings.set(true);
  assert.equal(load().enabled, true);
  load().set(false);
  assert.equal(load().enabled, false);
  assert.deepEqual(writes, [true, false]);
  load().set(true);
  load().uninstall();
  assert.equal(load().enabled, false);
  assert.equal(writes.at(-1), false);
});

test("a failed login update leaves the saved setting unchanged", t => {
  const dir = mkdtempSync(join(tmpdir(), "polyspan-start-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const settings = preferences(dir, () => { throw Error("denied"); });
  assert.throws(() => settings.set(true), /denied/);
  assert.equal(settings.enabled, false);
  assert.equal(preferences(dir, () => {}).enabled, false);
});
