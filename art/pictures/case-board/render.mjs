// Renders pictures.html's photos for the case board's string puzzle (the `connect` pins in Annie's
// detectives-office room): each 1024 x 768 frame at twice the pixels, 2048 x 1536 PNG, which
// encode.py turns into WebP under frontend/public/pictures/detectives-office/.
//
//   node art/pictures/case-board/render.mjs /tmp/case-board [shot...]  # from the repo root, frontend/ npm ci'd
//   python3 art/pictures/case-board/encode.py /tmp/case-board frontend/public/pictures/detectives-office
import { mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';

const here = dirname(fileURLToPath(import.meta.url));
const require = createRequire(resolve(here, '../../../frontend/package.json'));
const { chromium } = require('playwright');
const out = process.argv[2];
if (!out) throw new Error('usage: node render.mjs <out dir>');
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
const page = await browser.newPage({ viewport: { width: 1024, height: 768 }, deviceScaleFactor: 2 });
for (const shot of process.argv.slice(3).length > 0 ? process.argv.slice(3) : ['beet-it', 'cheese-song', 'charts', 'backstage-pass', 'broken-glass', 'notepad', 'launch-flyer', 'bark-print', 'notepad-rubbing']) {
  await page.goto(`${pathToFileURL(resolve(here, 'pictures.html'))}?shot=${shot}`);
  await page.waitForFunction(() => window.ready);
  await page.screenshot({ path: `${out}/${shot}.png`, clip: { x: 0, y: 0, width: 1024, height: 768 } });
  console.log('drew', shot);
}
await browser.close();
