// Converts rooms' floor points from scene pixels to metres (issue #233), through each room's scene
// model's cam_main (src/assets/metres.ts):
//
//   node scripts/floor-to-metres.mjs <rooms dir> <out dir>
//
// <rooms dir> holds one <room id>.json per room: a game's content/rooms/, or Annie's room objects
// saved one per file. Each converted room is written to <out dir>/<room id>.json, with a report of
// every point (where it was, where it is, how many scene px it is drawn from where it was) and
// of anything that could not be converted. Content is authored in Annie: the converted rooms go
// back there (saved through Annie's tools), never straight into content/rooms/ here.
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const frontend = join(dirname(fileURLToPath(import.meta.url)), '..');
const [from, to] = process.argv.slice(2);
if (!from || !to) {
  console.error('usage: node scripts/floor-to-metres.mjs <rooms dir> <out dir>');
  process.exit(2);
}

const { createServer } = await import('vite');
const vite = await createServer({
  configFile: false,
  root: frontend,
  appType: 'custom',
  logLevel: 'silent',
  server: { middlewareMode: true, hmr: false, ws: false },
});
try {
  const [{ roomsToMetres }, { readGlb }] = await Promise.all([
    vite.ssrLoadModule('/src/assets/metres.ts'),
    vite.ssrLoadModule('/src/assets/glb.ts'),
  ]);
  const registry = JSON.parse(readFileSync(join(frontend, 'src/assets/models.json'), 'utf8'));
  const fileOf = Object.fromEntries(registry.models.map((m) => [m.id, m.model3d.file]));
  const rooms = Object.fromEntries(
    readdirSync(from)
      .filter((name) => name.endsWith('.json'))
      .map((name) => [name.replace(/\.json$/, ''), JSON.parse(readFileSync(join(from, name), 'utf8'))]),
  );
  const glbOf = (room) => {
    const file = fileOf[rooms[room]?.model];
    return file ? readGlb(new Uint8Array(readFileSync(join(frontend, 'public', file)))) : null;
  };
  const result = roomsToMetres(rooms, glbOf);
  mkdirSync(to, { recursive: true });
  for (const [id, room] of Object.entries(result.rooms)) writeFileSync(join(to, `${id}.json`), `${JSON.stringify(room, null, 2)}\n`);
  for (const p of result.points) {
    console.log(`${p.room} ${p.field}: (${p.from.x}, ${p.from.y}) -> {x: ${p.to.x}, z: ${p.to.z}}  ${p.error.toFixed(2)} px`);
  }
  const worst = Math.max(0, ...result.points.map((p) => p.error));
  console.log(`${result.points.length} points converted, drawn at most ${worst.toFixed(2)} px from where they were`);
  for (const problem of result.problems) console.error(`problem: ${problem}`);
  process.exitCode = result.problems.length > 0 ? 1 : 0;
} finally {
  await vite.close();
}
