import { test } from "node:test";
import assert from "node:assert/strict";
import {
  IDLE_TIMEOUT_MS,
  MAX_RESTART_ATTEMPTS,
  RESTART_BACKOFF_MS,
  SidecarLifecycle,
  restartDelay,
  type Clock,
  type WorkerClient,
} from "../src/lifecycle.ts";
import { resolveQuit, windowCloseAction } from "../src/quit.ts";

const flush = () => new Promise<void>(resolve => setImmediate(resolve));

class FakeClock implements Clock {
  current = 0;
  private sequence = 0;
  private readonly timers = new Map<number, { at: number; callback: () => void }>();

  now() { return this.current; }

  setTimeout(callback: () => void, ms: number) {
    const id = ++this.sequence;
    this.timers.set(id, { at: this.current + ms, callback });
    return id;
  }

  clearTimeout(handle: unknown) { this.timers.delete(handle as number); }

  get pending() { return this.timers.size; }

  async advance(ms: number) {
    const target = this.current + ms;
    while (true) {
      let nextId: number | undefined;
      let nextAt = Infinity;
      for (const [id, timer] of this.timers) {
        if (timer.at <= target && timer.at < nextAt) {
          nextAt = timer.at;
          nextId = id;
        }
      }
      if (nextId === undefined) break;
      const timer = this.timers.get(nextId)!;
      this.timers.delete(nextId);
      this.current = timer.at;
      timer.callback();
      await flush();
    }
    this.current = target;
    await flush();
  }
}

class FakeClient implements WorkerClient {
  closed = false;
  calls: Array<{ method: string; params: unknown }> = [];
  shutdownCalls: boolean[] = [];
  private exitListener?: () => void;
  private eventListener?: (event: unknown) => void;
  onRequest?: (method: string, params: unknown) => Promise<unknown>;

  onExit(listener: () => void) { this.exitListener = listener; }
  onEvent(listener: (event: unknown) => void) { this.eventListener = listener; }

  async request(method: string, params: unknown) {
    this.calls.push({ method, params });
    if (this.onRequest) return this.onRequest(method, params);
    return {};
  }

  async shutdown(cancelJobs: boolean) {
    this.shutdownCalls.push(cancelJobs);
    this.closed = true;
    return {};
  }

  close() {
    if (this.closed) {
      this.exitListener?.();
      return;
    }
    this.closed = true;
    this.exitListener?.();
  }

  crash() {
    this.closed = true;
    this.exitListener?.();
  }

  emit(event: unknown) { this.eventListener?.(event); }
}

function setup(overrides: { active?: () => boolean } = {}) {
  const clock = new FakeClock();
  const clients: FakeClient[] = [];
  const unexpected: Array<{ attempt: number; delayMs: number }> = [];
  let idleShutdowns = 0;
  const lifecycle = new SidecarLifecycle({
    connect: () => {
      const client = new FakeClient();
      clients.push(client);
      return client;
    },
    hasActiveJob: async client => {
      await client.request("jobs.list", { limit: 100 });
      return overrides.active?.() ?? false;
    },
    clock,
    onUnexpectedExit: (attempt, delayMs) => unexpected.push({ attempt, delayMs }),
    onIdleShutdown: () => { idleShutdowns += 1; },
  });
  return { clock, clients, unexpected, lifecycle, idleShutdowns: () => idleShutdowns };
}

test("the sidecar starts lazily on the first request", async () => {
  const { lifecycle, clients, clock } = setup();
  assert.equal(clients.length, 0);
  assert.equal(lifecycle.connected, false);
  assert.equal(lifecycle.hasIdleTimer, false);

  await lifecycle.request("app.status", {});
  assert.equal(clients.length, 1);
  assert.deepEqual(clients[0].calls, [{ method: "app.status", params: {} }]);
  assert.equal(clock.pending, 1);
  assert.equal(lifecycle.hasIdleTimer, true);
  lifecycle.close();
});

test("idle timer is armed after a request finishes and cleared when a request starts", async () => {
  const { lifecycle, clients, clock, idleShutdowns } = setup();
  await lifecycle.request("app.status", {});
  assert.equal(lifecycle.hasIdleTimer, true);

  await clock.advance(IDLE_TIMEOUT_MS - 1);
  assert.equal(clients[0].shutdownCalls.length, 0);
  assert.equal(lifecycle.hasIdleTimer, true);

  let release!: () => void;
  const blocked = new Promise<void>(resolve => { release = resolve; });
  clients[0].onRequest = async () => {
    await blocked;
    return {};
  };
  const pending = lifecycle.request("templates.list", {});
  await flush();
  assert.equal(lifecycle.hasIdleTimer, false);
  await clock.advance(IDLE_TIMEOUT_MS * 2);
  assert.equal(clients[0].shutdownCalls.length, 0);
  assert.equal(idleShutdowns(), 0);

  release();
  await pending;
  assert.equal(lifecycle.hasIdleTimer, true);
  assert.equal(clock.pending, 1);
  await clock.advance(IDLE_TIMEOUT_MS);
  assert.deepEqual(clients[0].shutdownCalls, [false]);
  assert.equal(idleShutdowns(), 1);
  assert.equal(lifecycle.hasIdleTimer, false);
  assert.equal(clock.pending, 0);
});

test("idle shutdown waits while a job is running and re-arms one timer", async () => {
  let active = true;
  const { lifecycle, clients, clock, idleShutdowns } = setup({ active: () => active });
  await lifecycle.request("app.status", {});
  await clock.advance(IDLE_TIMEOUT_MS);
  assert.equal(clients[0].shutdownCalls.length, 0);
  assert.equal(lifecycle.hasIdleTimer, true);
  assert.equal(clock.pending, 1);

  await clock.advance(IDLE_TIMEOUT_MS);
  assert.equal(clients[0].shutdownCalls.length, 0);

  active = false;
  await clock.advance(IDLE_TIMEOUT_MS);
  assert.deepEqual(clients[0].shutdownCalls, [false]);
  assert.equal(idleShutdowns(), 1);
  assert.equal(clock.pending, 0);
});

test("idle shutdown is not counted as a crash and the next request starts a new sidecar", async () => {
  const { lifecycle, clients, clock, unexpected } = setup();
  await lifecycle.request("app.status", {});
  await clock.advance(IDLE_TIMEOUT_MS);
  assert.equal(clients[0].closed, true);
  assert.equal(lifecycle.crashAttempts, 0);
  assert.deepEqual(unexpected, []);
  assert.equal(lifecycle.connected, false);

  await lifecycle.request("app.status", {});
  assert.equal(clients.length, 2);
  assert.equal(lifecycle.connected, true);
  assert.equal(lifecycle.crashAttempts, 0);
  lifecycle.close();
});

test("unexpected exits back off and stop after the retry limit", async () => {
  const { lifecycle, clients, clock, unexpected } = setup();
  await lifecycle.request("app.status", {});
  clients[0].crash();
  assert.equal(lifecycle.crashAttempts, 1);
  assert.deepEqual(unexpected, [{ attempt: 1, delayMs: RESTART_BACKOFF_MS[0] }]);
  await assert.rejects(lifecycle.request("app.status", {}), /Unavailable/);
  await clock.advance(RESTART_BACKOFF_MS[0] - 1);
  await assert.rejects(lifecycle.request("app.status", {}), /Unavailable/);
  await clock.advance(1);
  await lifecycle.request("app.status", {});
  assert.equal(clients.length, 2);
  assert.equal(lifecycle.crashAttempts, 0);
  lifecycle.close();

  const crashClock = new FakeClock();
  const retries: Array<{ attempt: number; delayMs: number }> = [];
  const consecutiveClient = () => {
    const client = new FakeClient();
    client.onRequest = async () => {
      client.crash();
      throw Error("Unavailable");
    };
    return client;
  };
  const consecutive = new SidecarLifecycle({
    connect: consecutiveClient,
    hasActiveJob: async () => false,
    clock: crashClock,
    onUnexpectedExit: (attempt, delayMs) => retries.push({ attempt, delayMs }),
  });
  for (let attempt = 1; attempt <= MAX_RESTART_ATTEMPTS; attempt += 1) {
    await assert.rejects(consecutive.request("app.status", {}), /Unavailable/);
    assert.equal(consecutive.crashAttempts, attempt);
    await crashClock.advance(restartDelay(attempt));
  }
  await assert.rejects(consecutive.request("app.status", {}), /Unavailable/);
  assert.deepEqual(retries.map(item => item.delayMs), [1000, 2000, 4000, 4000, 4000]);
  assert.equal(restartDelay(2), 2000);
  assert.equal(restartDelay(9), 4000);
  consecutive.close();
});

test("explicit shutdown forwards cancel choice and accepts no later request", async () => {
  const { lifecycle, clients, clock } = setup();
  await lifecycle.request("app.status", {});
  await lifecycle.shutdown(true);
  assert.deepEqual(clients[0].shutdownCalls, [true]);
  assert.equal(lifecycle.hasIdleTimer, false);
  assert.equal(clock.pending, 0);
  await assert.rejects(lifecycle.request("app.status", {}), /Unavailable/);
});

test("window close keeps the app alive for a running job and quits when idle", () => {
  assert.equal(windowCloseAction(true), "keep-alive");
  assert.equal(windowCloseAction(false), "quit");
});

test("explicit Quit follows D-7 choices", async () => {
  let asked = false;
  assert.deepEqual(await resolveQuit(false, async () => { asked = true; return "cancel"; }),
    { quit: true, cancelJobs: false });
  assert.equal(asked, false);
  assert.deepEqual(await resolveQuit(true, async () => "background"), { quit: true, cancelJobs: false });
  assert.deepEqual(await resolveQuit(true, async () => "stop"), { quit: true, cancelJobs: true });
  assert.deepEqual(await resolveQuit(true, async () => "cancel"), { quit: false, cancelJobs: false });
});
