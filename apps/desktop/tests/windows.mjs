// Check the Windows Electron binary on a disposable copy. No signing or packaging.
import { copyFile, mkdir, mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { spawnSync } from "node:child_process";
import electron from "electron";

if (process.platform !== "win32") throw Error("Run this check on Windows.");

function run(exe, args) {
  const result = spawnSync(exe, args, { shell: false, windowsHide: true, stdio: "inherit", timeout: 420000 });
  if (result.error) throw result.error;
  if (result.status !== 0) throw Error("Desktop verification failed: " + args[0]);
}

const staging = await mkdtemp(join(tmpdir(), "polyspan-fuses-"));
try {
  const target = join(staging, "electron.exe");
  await mkdir(join(staging, "resources"));
  await copyFile(electron, target);
  await copyFile(join(dirname(electron), "resources", "default_app.asar"), join(staging, "resources", "app.asar"));
  run(process.execPath, ["harden.mjs", target]);
} finally {
  await rm(staging, { recursive: true, force: true });
}
run(electron, ["tests/hidden.cjs"]);
run(electron, ["tests/renderer.cjs"]);
run(electron, ["tests/benchmark.cjs", "--idle-sample"]);
