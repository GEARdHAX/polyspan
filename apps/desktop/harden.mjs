// Apply only to a staged Windows executable before signing, never to the development runtime.
import { flipFuses, getCurrentFuseWire, FuseVersion, FuseV1Options as option, FuseState } from "@electron/fuses";
import { resolve, dirname, join } from "node:path";
import { access } from "node:fs/promises";

const target = resolve(process.argv[2] ?? "");
if (!target.toLowerCase().endsWith(".exe")) throw Error("Expected a staged Windows executable");
await access(join(dirname(target), "resources", "app.asar"));
const settings = {
  [option.RunAsNode]: false,
  [option.EnableNodeOptionsEnvironmentVariable]: false,
  [option.EnableNodeCliInspectArguments]: false,
  [option.EnableEmbeddedAsarIntegrityValidation]: true,
  [option.OnlyLoadAppFromAsar]: true,
};
await flipFuses(target, { version: FuseVersion.V1, ...settings });
const wire = await getCurrentFuseWire(target);
for (const [key, enabled] of Object.entries(settings)) {
  if (wire[key] !== (enabled ? FuseState.ENABLE : FuseState.DISABLE)) throw Error("Fuse verification failed");
}
