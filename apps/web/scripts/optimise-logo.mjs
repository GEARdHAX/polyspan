// Regenerates the website's logo copies from the original, which is never modified: npm run logo
// Uses sharp, which Next.js already installs for image handling.
import sharp from 'sharp';

const source = new URL('../../../assets/brand.png', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');

// On-page logo: same artwork, transparent background, 1200px wide.
await sharp(source).resize({ width: 1200 }).webp({ quality: 90, alphaQuality: 100, effort: 6 })
  .toFile('public/brand/polyspan-logo.webp');

// Social-preview image: the same logo on the paper colour, because previews may be shown on dark backgrounds.
await sharp(source).resize({ width: 1200 }).flatten({ background: '#f8f7f2' })
  .png({ palette: true, quality: 90, effort: 10, compressionLevel: 9 })
  .toFile('public/brand/polyspan-logo.png');

console.log('Wrote public/brand/polyspan-logo.webp and public/brand/polyspan-logo.png');
