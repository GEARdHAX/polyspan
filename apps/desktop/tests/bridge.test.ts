import { test } from "node:test";
import assert from "node:assert/strict";
import { ownsFrame } from "../src/origin.ts";
import { bridge } from "../src/bridge.ts";
import { sidecar } from "../src/sidecar.ts";

test("preload is frozen and callers cannot choose the channel", async () => {
  const calls: unknown[] = [];
  const unsubscribed = new Set<string>();
  const listeners = new Map<string, (event: unknown) => void>();
  const api = bridge(
    async (...args) => { calls.push(args); },
    (channel, listener) => {
      listeners.set(channel, listener);
      return () => { unsubscribed.add(channel); };
    },
  );
  assert.equal(Object.isFrozen(api), true);
  assert.deepEqual(
    Object.keys(api).sort(),
    [
      "dismissStartupPrompt",
      "getJob",
      "getPreferences",
      "getTemplate",
      "importInstallation",
      "listJobs",
      "listTemplates",
      "onJobEvent",
      "onPreferencesChanged",
      "prepareDatabase",
      "setStartWithWindows",
      "status",
    ],
  );
  await api.status();
  await api.listTemplates({ limit: 25 });
  await api.getTemplate({ id: 7 });
  await api.prepareDatabase();
  await api.importInstallation();
  await api.getJob({ job_id: 3 });
  await api.listJobs({ limit: 10 });
  await api.getPreferences();
  await api.setStartWithWindows(true);
  await api.dismissStartupPrompt();
  assert.deepEqual(calls, [
    ["app.status", {}],
    ["templates.list", { limit: 25 }],
    ["templates.get", { id: 7 }],
    ["setup.prepare_database", {}],
    ["setup.import_installation", {}],
    ["jobs.get", { job_id: 3 }],
    ["jobs.list", { limit: 10 }],
    ["prefs.get", {}],
    ["prefs.set_start_with_windows", { enabled: true }],
    ["prefs.dismiss_startup_prompt", {}],
  ]);

  const received: unknown[] = [];
  const off = api.onJobEvent(event => received.push(event));
  listeners.get("job.event")?.({ event: "job.progress", job_id: 3 });
  assert.equal(received.length, 1);
  off();
  assert.equal(unsubscribed.has("job.event"), true);

  const prefUpdates: unknown[] = [];
  const offPrefs = api.onPreferencesChanged(prefs => prefUpdates.push(prefs));
  listeners.get("prefs.changed")?.({ startWithWindows: true, startupPromptShown: true });
  assert.equal(prefUpdates.length, 1);
  offPrefs();
  assert.equal(unsubscribed.has("prefs.changed"), true);
});

test("unknown operations and invalid params fail before starting Python", async () => {
  const service = sidecar("does-not-exist");
  // @ts-expect-error simulate a caller outside the typed API
  await assert.rejects(service.read("jobs.start", {}), /Unknown operation/);
  await assert.rejects(service.read("app.status", { path: "private" }), /Invalid request/);
  await assert.rejects(service.read("templates.list", { limit: 51 }), /Invalid request/);
  await assert.rejects(service.read("templates.list", { search: 7 }), /Invalid request/);
  await assert.rejects(service.read("templates.get", { id: 0 }), /Invalid request/);
  // @ts-expect-error simulate a caller attempting an unapproved job kind
  await assert.rejects(service.startJob("campaign.send", {}), /Unknown operation/);
  await assert.rejects(service.startJob("setup.import_installation", { source: "" }), /Invalid request/);
  await assert.rejects(service.getJob({ job_id: 0 }), /Invalid request/);
  service.close();
});

test("only the exact application frame can request data", () => {
  const page = "file:///app/ui/index.html";
  const mainFrame = { url: page };
  const sender = { mainFrame };
  assert.equal(ownsFrame(sender, { sender, senderFrame: mainFrame }, page), true);
  assert.equal(ownsFrame(sender, { sender, senderFrame: null }, page), false);
  assert.equal(ownsFrame(sender, { sender, senderFrame: { url: page } }, page), false);
  assert.equal(ownsFrame(sender, { sender: {}, senderFrame: mainFrame }, page), false);
  mainFrame.url = "file:///app/ui/other.html";
  assert.equal(ownsFrame(sender, { sender, senderFrame: mainFrame }, page), false);
});
