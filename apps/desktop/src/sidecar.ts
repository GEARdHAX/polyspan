import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import { isRequest, isResponse } from "../../../contracts/validate.ts";

export const operations = ["app.status", "templates.list"] as const;
type Method = typeof operations[number] | "hello";

function request(method: Method, params: unknown) {
  const message = { protocol_version: 1, request_id: randomUUID(), method, params };
  if (!isRequest(message)) throw Error("Invalid request");
  return message;
}

function connect(root: string) {
  const child = spawn("python", ["-B", "-m", "backend.ipc", "--read-only"], {
    cwd: root, windowsHide: true, shell: false, stdio: ["pipe", "pipe", "ignore"],
  });
  const pending = new Map<string, { receive: (value: unknown) => void; fail: () => void }>();
  let closed = false;
  let buffer = Buffer.alloc(0);

  function close() {
    if (closed) return;
    closed = true;
    for (const entry of pending.values()) entry.fail();
    pending.clear();
    child.stdin.end();
    child.kill();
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
        const entry = pending.get(reply.request_id);
        if (!entry) return close();
        pending.delete(reply.request_id);
        entry.receive(reply);
      } catch {
        return close();
      }
    }
  });

  function send(message: ReturnType<typeof request>) {
    return new Promise<unknown>((resolve, reject) => {
      if (closed || pending.size >= 16) return reject(Error("Unavailable"));
      const timer = setTimeout(close, 15000);
      const fail = () => { clearTimeout(timer); reject(Error("Unavailable")); };
      pending.set(message.request_id, {
        fail,
        receive(value) {
          clearTimeout(timer);
          if (!isResponse(message.method, value) || !value.ok) return fail();
          resolve(value.result);
        },
      });
      child.stdin.write(JSON.stringify(message) + "\n");
    });
  }
  const ready = send(request("hello", {})).catch(error => { close(); throw error; });
  return { send, ready, close, get closed() { return closed; } };
}

export function sidecar(root: string) {
  let client: ReturnType<typeof connect> | undefined;
  return {
    async read(method: typeof operations[number], params: unknown) {
      if (!operations.includes(method)) throw Error("Unknown operation");
      const message = request(method, params);
      if (!client || client.closed) client = connect(root);
      const active = client;
      await active.ready;
      return active.send(message);
    },
    close() { client?.close(); },
  };
}
