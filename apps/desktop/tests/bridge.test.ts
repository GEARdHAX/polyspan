import { test } from "node:test";
import assert from "node:assert/strict";
import { bridge } from "../src/bridge.ts";
import { sidecar } from "../src/sidecar.ts";

test("preload is frozen and callers cannot choose the channel", async () => {
  const calls: unknown[] = [];
  const api = bridge(async (...args) => { calls.push(args); });
  assert.equal(Object.isFrozen(api), true);
  assert.deepEqual(Object.keys(api).sort(), ["listTemplates", "status"]);
  await api.status();
  await api.listTemplates({ limit: 25 });
  assert.deepEqual(calls, [["app.status", {}], ["templates.list", { limit: 25 }]]);
});

test("unknown operations and invalid params fail before starting Python", async () => {
  const service = sidecar("does-not-exist");
  // @ts-expect-error simulate a caller outside the typed API
  await assert.rejects(service.read("jobs.start", {}), /Unknown operation/);
  await assert.rejects(service.read("app.status", { path: "private" }), /Invalid request/);
  await assert.rejects(service.read("templates.list", { limit: 51 }), /Invalid request/);
  await assert.rejects(service.read("templates.list", { search: 7 }), /Invalid request/);
  service.close();
});
