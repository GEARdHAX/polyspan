# Polyspan website (`apps/web`)

The public website for Polyspan: what it is, how to start with the command-line tool, and how to contribute.
It is a separate application from the Python tool. It needs Node.js, never Python, and the Python tool never needs
Node.js.

- **Stack:** Next.js (App Router), React, TypeScript (strict), Tailwind CSS.
- **Output:** a fully static export in `out/`. No server, API routes, database, accounts, cookies, analytics, forms or
  third-party scripts.
- **Not decided yet:** hosting, domain and deployment. Nothing here deploys anything.

## Run it

Requirements: Node.js 20.9 or newer (CI uses Node 22) and npm.

```bash
cd apps/web
npm ci              # install the exact versions in package-lock.json
npm run dev         # development server at http://localhost:3000
npm run typecheck   # TypeScript
npm run lint        # ESLint
npm run build       # static export to out/
npm run preview     # serve out/ at http://127.0.0.1:4173 (after a build)
npm run check       # typecheck + lint + build, as CI does
```

`npm run preview` uses `scripts/serve-static.mjs`, a small server built only from Node's standard library.
`next start` does **not** work with a static export.

Next.js collects anonymous build telemetry unless it is turned off. CI turns it off; locally, run
`npx next telemetry disable` once, or set `NEXT_TELEMETRY_DISABLED=1`.

## Configuration

| Variable | Purpose | When unset |
|---|---|---|
| `NEXT_PUBLIC_SITE_URL` | The public address of the site, for example `https://example.org`. Read at build time. | No canonical URLs, no absolute social-preview URLs, an empty sitemap and no `Sitemap:` line in `robots.txt`. The site still works. |

Set it in the environment of the build, or copy `.env.example` to `.env.local` (git-ignored). An invalid value stops
the build with an error. Never put secrets in `NEXT_PUBLIC_` variables: they are copied into the public site.

## Structure

```text
apps/web/
├── public/
│   ├── brand/          optimised copies of assets/brand.png (do not edit; regenerate with `npm run logo`)
│   └── licenses/       font licences, published with the site
├── scripts/
│   ├── serve-static.mjs        local preview of out/
│   └── fix-windows-export.mjs  works around a Next.js 16.5 export bug on Windows (no effect elsewhere)
└── src/
    ├── app/            routes: /, /docs, /docs/getting-started, /contributing, /roadmap, /security,
    │                   plus sitemap.xml, robots.txt and the 404 page
    ├── components/     shared UI (buttons, cards, code blocks, header, footer, mobile menu)
    ├── sections/       the home page sections
    ├── lib/            site settings, page metadata, fonts, routes and the product facts
    └── styles/         Tailwind theme: colours, fonts, borders and shadows
```

Every page is a Server Component and is rendered at build time. The only client component is the navigation
(`src/components/NavLinks.tsx`), for the mobile menu and the current-page marker.

When you add a page, add it to `src/lib/routes.ts` so it appears in the sitemap.

## Keeping claims honest

The website describes the product as it is **today**. Before you change any product claim:

- check it against the code and the root `README.md`;
- keep product facts in `src/lib/content.ts`, so they are reviewed in one place;
- do not describe planned work (the desktop app, the campaign manager) as available;
- no invented screenshots, testimonials, user numbers or metrics.

The Markdown files in the repository are the authoritative documentation. The website links to them on GitHub
rather than copying them; only the getting-started guide is adapted, from the root README.

## Design

Colours, fonts, borders and shadows are defined once, in `src/styles/globals.css`:

- paper `#F8F7F2`, ink `#171717`, lime `#C7F464`, lavender `#B9A5FF`;
- lime and lavender are only ever fills behind ink text, never text on paper (contrast too low);
- the green, orange and red state colours mark real states only, always with a text label.

Keyboard focus must stay visible, motion must respect `prefers-reduced-motion`, and text must meet WCAG 2.2 AA
contrast.

The logo files in `public/brand/` are resized copies of `assets/brand.png`, with the same artwork:

- `polyspan-logo.webp` keeps the transparent background and is used on the page;
- `polyspan-logo.png` sits on the paper colour and is used for social previews.

The logo's cat face is transparent too, so show it on light backgrounds only. Do not create other logo variants.

## Licences

The website code is MIT, like the rest of Polyspan. The fonts are under the SIL Open Font License; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
