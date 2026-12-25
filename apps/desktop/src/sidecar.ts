import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import { isEvent, isRequest, isResponse } from "../../../contracts/validate.ts";
import { SidecarLifecycle, type Clock, type WorkerClient } from "./lifecycle.ts";

export const operations = ["app.status", "templates.list", "templates.get"] as const;
export const setupJobKinds = ["setup.prepare_database", "setup.import_installation"] as const;
type ReadMethod = typeof operations[number];
type SetupJobKind = typeof setupJobKinds[number];
type Method = ReadMethod | "hello" | "jobs.start" | "jobs.get" | "jobs.list" | "shutdown";

export class SidecarError extends Error {
  readonly code: string;
  constructor(code: string, message: string) {
    super(message);
    this.code = code;
  }
}

function buildRequest(method: Method, params: unknown) {
  const message = { protocol_version: 1, request_id: randomUUID(), method, params };
  if (!isRequest(message)) throw Error("Invalid request");
  return message;
}

function connect(root: string, options: { readOnly: boolean }): WorkerClient {
  const args = ["-B", "-m", "backend.ipc"];
  if (options.readOnly) args.push("--read-only");
  const child = spawn("python", args, {
    cwd: root, windowsHide: true, shell: false, stdio: ["pipe", "pipe", "ignore"],
  });
  const pending = new Map<string, { receive: (value: unknown) => void; fail: () => void }>();
  const exitListeners = new Set<() => void>();
  const eventListeners = new Set<(event: unknown) => void>();
  let closed = false;
  let buffer = Buffer.alloc(0);
  let ready: Promise<unknown>;

  function close() {
    if (closed) return;
    closed = true;
    for (const entry of pending.values()) entry.fail();
    pending.clear();
    child.stdin.end();
    child.kill();
    for (const listener of exitListeners) listener();
  }
  child.on("error", close).on("exit", close);
  child.stdin.on("error", close);
  child.stdout.on("error", close).on("end", close).on("data", (chunk: Buffer) => {
    buffer = Buffer.concat([buffer, chunk]);
    while (!closed) {
      const end = buffer.indexOf(10);
      if (end < 0) {
        if (buffer.length > 1048577) close();
        return;
      }
      const length = buffer[end - 1] === 13 ? end - 1 : end;
      if (length > 1048576) return close();
      try {
        const reply = JSON.parse(buffer.subarray(0, length).toString("utf8"));
        buffer = buffer.subarray(end + 1);
        if (isEvent(reply)) {
          for (const listener of eventListeners) listener(reply);
          continue;
        }
        const entry = pending.get(reply.request_id);
        if (!entry) return close();
        pending.delete(reply.request_id);
        entry.receive(reply);
      } catch {
        return close();
      }
    }
  });

  function send(message: ReturnType<typeof buildRequest>) {
    return new Promise<unknown>((resolve, reject) => {
      if (closed || pending.size >= 16) return reject(Error("Unavailable"));
      const timer = setTimeout(close, 15000);
      const fail = () => { clearTimeout(timer); reject(Error("Unavailable")); };
      pending.set(message.request_id, {
        fail,
        receive(value) {
          clearTimeout(timer);
          if (!isResponse(message.method, value)) return fail();
          if (!value.ok) {
            return reject(new SidecarError(value.error.code, value.error.message));
          }
          resolve(value.result);
        },
      });
      child.stdin.write(JSON.stringify(message) + "\n");
    });
  }

  async function call(method: Method, params: unknown) {
    const message = buildRequest(method, params);
    await ready;
    return send(message);
  }

  const hello = buildRequest("hello", {});
  ready = send(hello).catch(error => { close(); throw error; });

  return {
    get closed() { return closed; },
    request: call,
    async shutdown(cancelJobs: boolean) {
      await call("shutdown", { cancel_jobs: cancelJobs });
    },
    close,
    onExit(listener) { exitListeners.add(listener); },
    onEvent(listener) { eventListeners.add(listener); },
  };
}

export interface SidecarOptions {
  readOnly?: boolean;
  clock?: Clock;
  idleTimeoutMs?: number;
  onUnexpectedExit?: (attempt: number, delayMs: number) => void;
  onIdleShutdown?: () => void;
  onEvent?: (event: unknown) => void;
}

function hasActive(jobs: unknown): boolean {
  const list = (jobs as { jobs?: Array<{ status?: string }> })?.jobs ?? [];
  return list.some(job => job.status === "queued" || job.status === "running");
}

export function sidecar(root: string, options: SidecarOptions = {}) {
  const readOnly = options.readOnly ?? false;
  const lifecycle = new SidecarLifecycle({
    connect: () => connect(root, { readOnly }),
    hasActiveJob: async client => {
      try {
        return hasActive(await client.request("jobs.list", { limit: 100 }));
      } catch {
        return false;
      }
    },
    clock: options.clock,
    idleTimeoutMs: options.idleTimeoutMs,
    onUnexpectedExit: options.onUnexpectedExit,
    onIdleShutdown: options.onIdleShutdown,
    onEvent: options.onEvent,
  });

  return {
    async read(method: ReadMethod, params: unknown) {
      if (!operations.includes(method)) throw Error("Unknown operation");
      const message = buildRequest(method, params);
      return lifecycle.request(message.method, message.params);
    },
    async startJob(kind: SetupJobKind, params: Record<string, unknown> = {}) {
      if (!setupJobKinds.includes(kind)) throw Error("Unknown operation");
      const message = buildRequest("jobs.start", { kind, params });
      return lifecycle.request(message.method, message.params);
    },
    async getJob(params: unknown) {
      const message = buildRequest("jobs.get", params);
      return lifecycle.request(message.method, message.params);
    },
    async listJobs(params: unknown = {}) {
      const message = buildRequest("jobs.list", params);
      return lifecycle.request(message.method, message.params);
    },
    async hasActiveJob() {
      if (!lifecycle.connected) return false;
      try {
        return hasActive(await this.listJobs({ limit: 100 }));
      } catch {
        return false;
      }
    },
    shutdown(cancelJobs = true) { return lifecycle.shutdown(cancelJobs); },
    close() { lifecycle.close(); },
    get stats() {
      return { crashAttempts: lifecycle.crashAttempts, idleShutdowns: lifecycle.idleShutdowns };
    },
  };
}
