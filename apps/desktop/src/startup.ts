import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

interface Host {
  lock(): boolean;
  onSecond(callback: () => void): void;
  onReady(callback: () => void): void;
  tray(): void;
  open(): void;
  quit(): void;
  uninstall(): void;
}

export function launch(host: Host, args: string[]) {
  if (args.includes("--squirrel-uninstall") || args.includes("--remove-login-item")) {
    host.uninstall();
    host.quit();
    return;
  }
  if (!host.lock()) {
    host.quit();
    return;
  }
  let ready = false;
  let show = !args.includes("--hidden");
  host.onSecond(() => {
    if (ready) host.open();
    else show = true;
  });
  host.onReady(() => {
    host.tray();
    ready = true;
    if (show) host.open();
  });
}

export function loginItem(openAtLogin: boolean, path: string, devApp?: string) {
  return { name: "Polyspan", openAtLogin, path, args: devApp ? ['"' + devApp + '"', "--hidden"] : ["--hidden"] };
}

export function preferences(directory: string, register: (enabled: boolean) => void) {
  const file = join(directory, "startup.json");
  let enabled = false;
  let offered = false;
  if (existsSync(file)) {
    try {
      const saved = JSON.parse(readFileSync(file, "utf8"));
      enabled = saved?.enabled === true;
      offered = saved?.offered === true || enabled;
    } catch {
      // A damaged preference file must never opt a user in.
    }
  }

  function save(value: boolean) {
    mkdirSync(directory, { recursive: true });
    const temp = file + ".tmp";
    writeFileSync(temp, JSON.stringify({ enabled: value, offered: true }), "utf8");
    renameSync(temp, file);
    enabled = value;
    offered = true;
  }

  return {
    get enabled() { return enabled; },
    claimOffer() {
      if (offered) return false;
      save(enabled);
      return true;
    },
    set(value: boolean) {
      register(value);
      try {
        save(value);
      } catch (error) {
        register(enabled);
        throw error;
      }
    },
    uninstall() {
      register(false);
      rmSync(file, { force: true });
    },
  };
}
