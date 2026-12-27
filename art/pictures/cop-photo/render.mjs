// Renders stage.ts, the photo of the beet cop that Starchy takes at the coach station, as a
// 2048 x 1536 WebP (the item photo-cop's `photo`).
//
//   node art/pictures/cop-photo/render.mjs frontend/public/pictures/coach-station/beet-cop.webp  # from the repo root, frontend/ npm ci'd
import { mkdirSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../../..');
const frontend = resolve(root, 'frontend');
const require = createRequire(resolve(frontend, 'package.json'));
const { chromium } = require('playwright');
const { createServer } = await import(pathToFileURL(resolve(frontend, 'node_modules/vite/dist/node/index.js')));

const out = process.argv[2];
if (!out) throw new Error('usage: node render.mjs <out.webp>');
const server = await createServer({
  root: frontend,
  configFile: resolve(frontend, 'vite.config.ts'),
  logLevel: 'warn',
  resolve: { alias: { three: resolve(frontend, 'node_modules/three') } },
  server: { port: 5199, fs: { allow: [root] } },
});
await server.listen();
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
try {
  const page = await browser.newPage();
  page.on('pageerror', (error) => console.error(error));
  // A blank page at the site's root, where the model files' paths start.
  await page.route('**/blank', (route) => route.fulfill({ contentType: 'text/html', body: '<!doctype html>' }));
  await page.goto('http://localhost:5199/blank');
  const bytes = await page.evaluate(async (module) => {
    const { stage } = await import(module);
    const image = new Image();
    image.src = await stage();
    await image.decode();
    const canvas = new OffscreenCanvas(image.width, image.height);
    canvas.getContext('2d').drawImage(image, 0, 0);
    const blob = await canvas.convertToBlob({ type: 'image/webp', quality: 0.82 });
    return Array.from(new Uint8Array(await blob.arrayBuffer()));
  }, `/@fs${resolve(here, 'stage.ts')}`);
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, Buffer.from(bytes));
  console.log('wrote', out);
} finally {
  await browser.close();
  await server.close();
}
