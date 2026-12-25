import { test } from "node:test";
import assert from "node:assert/strict";
import { ownsFrame } from "../src/origin.ts";
import { bridge } from "../src/bridge.ts";
import { sidecar } from "../src/sidecar.ts";

test("preload is frozen and callers cannot choose the channel", async () => {
  const calls: unknown[] = [];
  let unsubscribed = false;
  let capturedListener: ((event: unknown) => void) | undefined;
  const api = bridge(
    async (...args) => { calls.push(args); },
    (channel, listener) => {
      assert.equal(channel, "job.event");
      capturedListener = listener;
      return () => { unsubscribed = true; };
    },
  );
  assert.equal(Object.isFrozen(api), true);
  assert.deepEqual(
    Object.keys(api).sort(),
    ["getJob", "getTemplate", "importInstallation", "listJobs", "listTemplates", "onJobEvent", "prepareDatabase", "status"],
  );
  await api.status();
  await api.listTemplates({ limit: 25 });
  await api.getTemplate({ id: 7 });
  await api.prepareDatabase();
  await api.importInstallation();
  await api.getJob({ job_id: 3 });
  await api.listJobs({ limit: 10 });
  assert.deepEqual(calls, [
    ["app.status", {}],
    ["templates.list", { limit: 25 }],
    ["templates.get", { id: 7 }],
    ["setup.prepare_database", {}],
    ["setup.import_installation", {}],
    ["jobs.get", { job_id: 3 }],
    ["jobs.list", { limit: 10 }],
  ]);

  const received: unknown[] = [];
  const off = api.onJobEvent(event => received.push(event));
  capturedListener?.({ event: "job.progress", job_id: 3 });
  assert.equal(received.length, 1);
  off();
  assert.equal(unsubscribed, true);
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
