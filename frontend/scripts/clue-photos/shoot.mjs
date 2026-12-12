// The case board's clue photos (public/pictures/detectives-office/), shown one per clue by the
// picture view when the board is looked at (assets/pictures.json, scene/detectives-office's case-board).
// Each is the clue as the game draws it, photographed from where the room's camera stands with
// nobody in the way (Renderer.photo), then cropped round the clue by crop.py:
//
//   npx vite --port 5199 &                          # in frontend/
//   node scripts/clue-photos/shoot.mjs <raw dir> [name...]  # one 4:3 jpg per clue
//   python3 scripts/clue-photos/crop.py <raw dir> public/pictures/detectives-office
//
// A clue's hotspot must be in the repo's copy of its room (made 2026-12-10 with Annie's bark-flat
// patched in, as its handcuffs and fridge-closed hotspots weren't synced yet).
import { mkdirSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright';

const SHOTS = [
  { name: 'print', room: 'flat', hotspot: 'beet-print', flags: {} },
  { name: 'page', room: 'flat', hotspot: 'crime-sheets', flags: {} },
  // Open: the fridge-closed hotspot (its shut door) is gone once the fridge is opened.
  { name: 'fridge', room: 'bark-flat', hotspot: 'fridge', flags: { 'clue-cheese': true } },
  { name: 'notepad', room: 'bark-flat', hotspot: 'notepad', flags: {} },
  { name: 'cuffs', room: 'bark-flat', hotspot: 'handcuffs', flags: {} },
  // Annie's crime-glass (2026-12-10), not in the repo's flat yet.
  {
    name: 'glass',
    room: 'flat',
    hotspot: 'crime-glass',
    flags: {},
    extra: [{ id: 'crime-glass', name: 'Broken glass', target: { entity: 'broken-glass', at: { x: 1.25, z: -0.7 } }, interactions: [] }],
  },
  // The suspect, for the middle of the case board: Bark in the music shop, where he first turns up.
  { name: 'bark', room: 'music-shop', hotspot: 'rival', flags: {}, act: '1', keep: 'rival' },
];
const only = process.argv.slice(3);

const out = process.argv[2];
if (!out) throw new Error('usage: node shoot.mjs <raw dir>');
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
page.on('pageerror', (e) => console.log('pageerror:', e.message));
await page.goto(process.env.URL ?? 'http://localhost:5199/scripts/clue-photos/index.html');
await page.waitForFunction(() => window.ready, null, { timeout: 120_000 });
for (const shot of SHOTS.filter((s) => only.length === 0 || only.includes(s.name))) {
  const url = await page.evaluate((s) => window.photo(s.room, s.flags, s.hotspot, { act: s.act, keep: s.keep, extra: s.extra }), shot);
  if (!url) throw new Error(`no photo of ${shot.hotspot} in ${shot.room}`);
  writeFileSync(`${out}/${shot.name}.jpg`, Buffer.from(url.split(',')[1], 'base64'));
  console.log('took', shot.name);
}
await browser.close();
