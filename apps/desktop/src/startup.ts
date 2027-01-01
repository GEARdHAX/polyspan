export const HIDDEN_FLAG = "--hidden";
export const UNINSTALL_FLAGS = ["--uninstall", "--remove-login-item"] as const;

export function isHiddenStart(argv: readonly string[]): boolean {
  return argv.includes(HIDDEN_FLAG);
}

export function isUninstallArg(argv: readonly string[]): boolean {
  return argv.some(arg => (UNINSTALL_FLAGS as readonly string[]).includes(arg));
}

export function shouldCreateWindowOnReady(argv: readonly string[]): boolean {
  return !isHiddenStart(argv) && !isUninstallArg(argv);
}

export interface LoginItemOptions {
  openAtLogin: boolean;
  path?: string;
  args?: string[];
}

export function buildLoginItemOptions(
  enabled: boolean,
  execPath: string,
  platform: NodeJS.Platform = process.platform,
): LoginItemOptions {
  if (!enabled) return { openAtLogin: false };
  if (platform === "win32") {
    return { openAtLogin: true, path: execPath, args: [HIDDEN_FLAG] };
  }
  return { openAtLogin: true, args: [HIDDEN_FLAG] };
}

export interface SingleInstanceApp {
  requestSingleInstanceLock(): boolean;
  quit(): void;
  on(event: "second-instance", listener: () => void): unknown;
}

export function enforceSingleInstance(appLike: SingleInstanceApp, onOpenExisting: () => void): boolean {
  const acquired = appLike.requestSingleInstanceLock();
  if (!acquired) {
    appLike.quit();
    return false;
  }
  appLike.on("second-instance", onOpenExisting);
  return true;
}

export interface StartupActions {
  argv: readonly string[];
  onUninstall: () => Promise<void> | void;
  onCreateTray: () => void;
  onCreateWindow: () => Promise<void> | void;
}

export async function runStartup(actions: StartupActions): Promise<"uninstalled" | "hidden" | "window"> {
  if (isUninstallArg(actions.argv)) {
    await actions.onUninstall();
    return "uninstalled";
  }
  actions.onCreateTray();
  if (shouldCreateWindowOnReady(actions.argv)) {
    await actions.onCreateWindow();
    return "window";
  }
  return "hidden";
}
