export const IDLE_TIMEOUT_MS = 5 * 60 * 1000;
export const RESTART_BACKOFF_MS = [1000, 2000, 4000] as const;
export const MAX_RESTART_ATTEMPTS = 5;

export interface Clock {
  setTimeout(callback: () => void, ms: number): unknown;
  clearTimeout(handle: unknown): void;
  now(): number;
}

export interface WorkerClient {
  readonly closed: boolean;
  request(method: string, params: unknown): Promise<unknown>;
  shutdown(cancelJobs: boolean): Promise<unknown>;
  close(): void;
  onExit?(listener: () => void): void;
  onEvent?(listener: (event: unknown) => void): void;
}

export interface SidecarLifecycleOptions {
  connect: () => WorkerClient;
  hasActiveJob: (client: WorkerClient) => Promise<boolean>;
  clock?: Clock;
  idleTimeoutMs?: number;
  onUnexpectedExit?: (attempt: number, delayMs: number) => void;
  onIdleShutdown?: () => void;
  onEvent?: (event: unknown) => void;
}

const systemClock: Clock = {
  setTimeout: (callback, ms) => setTimeout(callback, ms),
  clearTimeout: handle => clearTimeout(handle as ReturnType<typeof setTimeout>),
  now: () => Date.now(),
};

export function restartDelay(attempt: number): number {
  const index = Math.max(0, Math.min(attempt - 1, RESTART_BACKOFF_MS.length - 1));
  return RESTART_BACKOFF_MS[index];
}

export class SidecarLifecycle {
  private readonly connect: () => WorkerClient;
  private readonly hasActiveJob: (client: WorkerClient) => Promise<boolean>;
  private readonly clock: Clock;
  private readonly idleTimeoutMs: number;
  private readonly onUnexpectedExit?: (attempt: number, delayMs: number) => void;
  private readonly onIdleShutdown?: () => void;
  private client?: WorkerClient;
  private idleTimer: unknown;
  private activeRequests = 0;
  private expectedExit = false;
  private disposed = false;
  private crashAttemptsValue = 0;
  private idleShutdownsValue = 0;
  private restartAt = 0;

  constructor(options: SidecarLifecycleOptions) {
    this.connect = options.connect;
    this.hasActiveJob = options.hasActiveJob;
    this.clock = options.clock ?? systemClock;
    this.idleTimeoutMs = options.idleTimeoutMs ?? IDLE_TIMEOUT_MS;
    this.onUnexpectedExit = options.onUnexpectedExit;
    this.onIdleShutdown = options.onIdleShutdown;
    const onEvent = options.onEvent;
    if (onEvent) this.onEvent = onEvent;
  }

  private onEvent?: (event: unknown) => void;

  get crashAttempts(): number { return this.crashAttemptsValue; }
  get idleShutdowns(): number { return this.idleShutdownsValue; }
  get hasIdleTimer(): boolean { return this.idleTimer !== undefined; }
  get connected(): boolean { return !!this.client && !this.client.closed; }

  private clearIdleTimer() {
    if (this.idleTimer === undefined) return;
    this.clock.clearTimeout(this.idleTimer);
    this.idleTimer = undefined;
  }

  private armIdleTimer() {
    if (this.disposed || this.idleTimer !== undefined || this.activeRequests > 0) return;
    const client = this.client;
    if (!client || client.closed) return;
    this.idleTimer = this.clock.setTimeout(() => {
      this.idleTimer = undefined;
      void this.checkIdle();
    }, this.idleTimeoutMs);
  }

  private async checkIdle() {
    if (this.disposed || this.activeRequests > 0) return;
    const client = this.client;
    if (!client || client.closed) return;
    let busy: boolean;
    try {
      busy = await this.hasActiveJob(client);
    } catch {
      return;
    }
    if (this.disposed || this.activeRequests > 0) return;
    if (this.client !== client || client.closed) return;
    if (busy) {
      this.armIdleTimer();
      return;
    }
    this.expectedExit = true;
    try {
      await client.shutdown(false);
    } catch {
      // Closing the pipe still lets the sidecar exit on end of input.
    } finally {
      client.close();
      if (this.client === client) this.client = undefined;
    }
    this.idleShutdownsValue += 1;
    this.onIdleShutdown?.();
  }

  private handleUnexpectedExit() {
    this.clearIdleTimer();
    this.crashAttemptsValue += 1;
    if (this.crashAttemptsValue > MAX_RESTART_ATTEMPTS) return;
    const delayMs = restartDelay(this.crashAttemptsValue);
    this.restartAt = this.clock.now() + delayMs;
    this.onUnexpectedExit?.(this.crashAttemptsValue, delayMs);
  }

  private ensureClient(): WorkerClient {
    if (this.disposed) throw Error("Unavailable");
    if (this.client && !this.client.closed) return this.client;
    if (this.crashAttemptsValue > MAX_RESTART_ATTEMPTS) throw Error("Unavailable");
    if (this.crashAttemptsValue > 0 && this.clock.now() < this.restartAt) {
      throw Error("Unavailable");
    }
    this.expectedExit = false;
    const client = this.connect();
    this.client = client;
    client.onExit?.(() => {
      if (this.client !== client) return;
      this.client = undefined;
      if (this.expectedExit || this.disposed) return;
      this.handleUnexpectedExit();
    });
    client.onEvent?.((event) => this.onEvent?.(event));
    return client;
  }

  async request(method: string, params: unknown): Promise<unknown> {
    if (this.disposed) throw Error("Unavailable");
    this.clearIdleTimer();
    this.activeRequests += 1;
    try {
      const client = this.ensureClient();
      const result = await client.request(method, params);
      this.crashAttemptsValue = 0;
      this.restartAt = 0;
      return result;
    } finally {
      this.activeRequests -= 1;
      if (this.activeRequests === 0) this.armIdleTimer();
    }
  }

  async shutdown(cancelJobs = true): Promise<void> {
    this.disposed = true;
    this.expectedExit = true;
    this.clearIdleTimer();
    const client = this.client;
    this.client = undefined;
    if (!client || client.closed) return;
    try {
      await client.shutdown(cancelJobs);
    } catch {
      // The close below still stops the sidecar.
    } finally {
      client.close();
    }
  }

  close() {
    this.disposed = true;
    this.expectedExit = true;
    this.clearIdleTimer();
    const client = this.client;
    this.client = undefined;
    client?.close();
  }
}
