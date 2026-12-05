# Third-party notices: website

The website code in `apps/web` is part of Polyspan and is released under the [MIT licence](../../LICENSE).
It redistributes the font files below. They are **not** under the MIT licence: each keeps its own licence, and a copy
of each licence is published with the site.

| Font | Used for | Copyright | Licence | Source package | Licence copy |
|---|---|---|---|---|---|
| Geist and Geist Mono | Body text and code | Copyright (c) 2023 Vercel, in collaboration with basement.studio | SIL Open Font License 1.1 | [`geist`](https://github.com/vercel/geist-font) 1.9.2 | [`public/licenses/geist-OFL.txt`](public/licenses/geist-OFL.txt) |
| Space Grotesk | Headings | Copyright 2020 The Space Grotesk Project Authors | SIL Open Font License 1.1 | [`@fontsource-variable/space-grotesk`](https://github.com/floriankarsten/space-grotesk) 5.3.0 | [`public/licenses/space-grotesk-OFL.txt`](public/licenses/space-grotesk-OFL.txt) |

The fonts are used unmodified. `next/font` copies them into the build output under generated file names; no font is
loaded from a third-party server.

When you upgrade either package, check that its licence is unchanged and update the copy in `public/licenses/`.

Other npm packages are build tools or are bundled under their own permissive licences; run `npm ls` and see each
package's licence in `node_modules`. No third-party script runs on the published site apart from the Next.js and
React runtime.
