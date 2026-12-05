// Serves the static export in `out/` for a local production preview: `npm run build`, then `npm run preview`.
// `next start` does not work with `output: "export"`, so this small server (Node built-ins only) is used instead.
// It listens on 127.0.0.1 only. Port: the PORT environment variable, default 4173.
import { createReadStream } from 'node:fs';
import { stat } from 'node:fs/promises';
import { createServer } from 'node:http';
import { extname, join, normalize, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(fileURLToPath(new URL('../out', import.meta.url)));
const port = Number(process.env.PORT ?? 4173);

const types = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.woff2': 'font/woff2',
};

async function isFile(path) {
  try {
    return (await stat(path)).isFile();
  } catch {
    return false;
  }
}

/** Maps a URL path to a file inside `out/`, or null. Never resolves outside `out/`. */
async function resolveFile(urlPath) {
  let decoded;
  try {
    decoded = decodeURIComponent(urlPath);
  } catch {
    return null;
  }
  const target = normalize(join(root, decoded));
  if (target !== root && !target.startsWith(root + sep)) return null;
  for (const candidate of [target, join(target, 'index.html'), `${target}.html`]) {
    if (await isFile(candidate)) return candidate;
  }
  return null;
}

function send(res, status, file) {
  res.writeHead(status, {
    'Content-Type': types[extname(file)] ?? 'application/octet-stream',
    'X-Content-Type-Options': 'nosniff',
  });
  createReadStream(file).pipe(res);
}

const server = createServer(async (req, res) => {
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    res.writeHead(405, { Allow: 'GET, HEAD' }).end();
    return;
  }
  const { pathname } = new URL(req.url ?? '/', 'http://localhost');
  // Match the export's trailing-slash URLs, as most static hosts do.
  if (!pathname.endsWith('/') && !extname(pathname) && (await isFile(join(root, pathname, 'index.html')))) {
    res.writeHead(308, { Location: `${pathname}/` }).end();
    return;
  }
  const file = await resolveFile(pathname);
  if (file) {
    send(res, 200, file);
    return;
  }
  const notFound = join(root, '404.html');
  if (await isFile(notFound)) send(res, 404, notFound);
  else res.writeHead(404).end('Not found');
});

if (!(await isFile(join(root, 'index.html')))) {
  console.error('No build found in out/. Run `npm run build` first.');
  process.exit(1);
}

server.listen(port, '127.0.0.1', () => {
  console.log(`Serving the static export from out/ at http://127.0.0.1:${port}/ (Ctrl+C to stop)`);
});
