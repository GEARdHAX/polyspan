// Post-build fix for static exports built on Windows (runs after `next build`; does nothing on other systems).
//
// Next.js 16.5 names each route-segment prefetch file by replacing "/" with "." in the segment path, but on Windows
// the path it builds uses "\", so the file lands in nested folders (out/docs/__next.docs/__PAGE__.txt) instead of
// the flat name the browser requests (out/docs/__next.docs.__PAGE__.txt). The pages still work, but prefetching
// fails with 404s. This script moves those files to the names Next.js expects. Builds on Linux and macOS (including
// CI) are already correct. Remove this script once Next.js fixes the bug.
import { readdir, rename, rmdir, stat } from 'node:fs/promises';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

if (process.platform !== 'win32') process.exit(0);

const out = fileURLToPath(new URL('../out', import.meta.url));

async function listFiles(dir) {
  const entries = await readdir(dir, { withFileTypes: true });
  const files = await Promise.all(
    entries.map((e) => (e.isDirectory() ? listFiles(join(dir, e.name)) : [join(dir, e.name)])),
  );
  return files.flat();
}

async function removeEmptyDirs(dir) {
  for (const e of await readdir(dir, { withFileTypes: true })) {
    if (e.isDirectory()) await removeEmptyDirs(join(dir, e.name));
  }
  if ((await readdir(dir)).length === 0) await rmdir(dir);
}

let moved = 0;
async function walk(dir) {
  for (const e of await readdir(dir, { withFileTypes: true })) {
    if (!e.isDirectory() || e.name === '_next') continue;
    const full = join(dir, e.name);
    if (e.name.startsWith('__next.')) {
      for (const file of await listFiles(full)) {
        const flat = `${e.name}.${relative(full, file).split(sep).join('.')}`;
        await rename(file, join(dir, flat));
        moved++;
      }
      await removeEmptyDirs(full);
    } else {
      await walk(full);
    }
  }
}

if (!(await stat(out).catch(() => null))) process.exit(0);
await walk(out);
if (moved) console.log(`fix-windows-export: renamed ${moved} prefetch file(s) to the names Next.js requests.`);
