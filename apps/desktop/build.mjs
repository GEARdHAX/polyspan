import { build } from "esbuild";
import { copyFile, rm } from "node:fs/promises";

await rm("dist", { recursive: true, force: true });
await build({
  entryPoints: ["src/main.ts", "src/preload.ts"], bundle: true, platform: "node",
  external: ["electron"], outdir: "dist", outExtension: { ".js": ".cjs" },
});
await build({
  entryPoints: ["src/app.tsx"], bundle: true, splitting: true, format: "esm",
  platform: "browser", minify: true, outdir: "dist/ui", jsx: "automatic",
});
await copyFile("src/index.html", "dist/ui/index.html");
