// Screenshots every room of a deployed build that has an Annie location, and posts each with its
// hotspots to Annie's snapshot ingest, so Annie sees what is live (#130):
//
//   BUILD=<sha> ANNIE_URL=... ANNIE_API_TOKEN=... ANNIE_PROJECT_ID=... node scripts/annie-snapshots.mjs <site url>
//
// .github/workflows/annie-snapshots.yml runs it after each deploy of main. Each snapshot goes to the
// Annie location that holds the room, which Annie names by the room's id, so Annie's room editor
// draws it under the room's floor and hotspots.
//
// There is no capture mode: the script plays the public build as a player's browser could. It seeds
// a signed-in session (a made-up one: no request reaches the backend, which would refuse it) and
// that account's save in the room, aborts every request that leaves the site (so nothing reaches the backend),
// clicks Continue and waits for the room at rest: drawn (#game[data-scene]), past its cutscene
// (data-cue) and silent (data-say). The things are the hotspot buttons over the canvas, named by
// their data-hotspot.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

/**
 * Annie's `things` for the hotspots of the player's room that have a box on screen, in room order:
 * the key is the hotspot's id, the description what the player sees on looking at it in `state`.
 * `allHold` is the rules' condition check (src/rules).
 */
export function snapshotThings(content, allHold, state, boxes, protagonist) {
  const named = (text) => text.replaceAll('{protagonist}', protagonist);
  return content.rooms[state.room].hotspots.flatMap((h) => {
    const box = boxes.get(h.id);
    if (!box) return [];
    const look = h.interactions.find(
      (i) => i.verb === 'look' && i.item === undefined && allHold(content, state, i.when),
    );
    const lines = (look?.effects ?? []).flatMap((e) => (typeof e.say === 'string' && e.by === undefined ? [e.say] : []));
    return [{ key: h.id, name: named(h.name), description: named(lines.join(' ')), kind: kindOf(h.target, content), box }];
  });
}

function kindOf(target, { characters, objects }) {
  if (!('entity' in target)) return 'scene';
  if (Object.hasOwn(characters, target.entity)) return 'character';
  if (Object.hasOwn(objects, target.entity)) return 'object';
  throw new Error(`entity "${target.entity}" is neither a character nor an object`);
}

/** The game's own modules, loaded through Vite, since Node can't run the TypeScript sources as they are. */
async function loadGame(frontend) {
  const { createServer } = await import('vite');
  const vite = await createServer({
    configFile: false,
    root: frontend,
    appType: 'custom',
    logLevel: 'silent',
    server: { middlewareMode: true, hmr: false, ws: false },
  });
  try {
    const load = (path) => vite.ssrLoadModule(path);
    const [{ loadContent }, { fromSave }, { apply, allHold }, { SESSION_KEY, accountSaveKey }, theme, { PROTAGONIST }] = await Promise.all([
      load('/src/content/index.ts'),
      load('/src/domain/index.ts'),
      load('/src/rules/index.ts'),
      load('/src/services/auth.ts'),
      load('/src/presentation/theme.ts'),
      load('/src/content/protagonist.ts'),
    ]);
    return {
      content: loadContent(),
      fromSave,
      apply,
      allHold,
      saveKey: accountSaveKey(SNAPSHOT_SESSION.account),
      sessionKey: SESSION_KEY,
      viewport: { width: theme.SCENE_WIDTH, height: theme.SCENE_HEIGHT + theme.UI_BAR_HEIGHT },
      protagonist: PROTAGONIST.name,
    };
  } finally {
    await vite.close();
  }
}

/** The session the capture plays as. */
const SNAPSHOT_SESSION = {
  token: 'snapshot',
  expires_at: 4_102_444_800,
  name: 'Snapshot',
  email: '',
  site: 'prod',
  account: 'snapshot',
};

/** A save in the room, for Continue to resume. */
function saveIn(room) {
  return { version: 1, room, savedAt: new Date().toISOString(), visited: [room] };
}

/** The game the save resumes, as the capture shows it: past the room's cutscene. */
function atRest({ content, fromSave, apply }, save) {
  let { state } = apply(content, fromSave(save, content), { type: 'begin' });
  while (state.cue || state.walk) state = apply(content, state, { type: 'tick', dtMs: 1000 }).state;
  return state;
}

async function capture(browser, site, game, save) {
  const { room } = save;
  const context = await browser.newContext({ viewport: game.viewport, deviceScaleFactor: 1 });
  try {
    const page = await context.newPage();
    const origin = new URL(site).origin;
    await page.route('**/*', (route) =>
      new URL(route.request().url()).origin === origin ? route.continue() : route.abort(),
    );
    await page.addInitScript(
      ([key, value, sessionKey, session]) => {
        localStorage.setItem(sessionKey, session);
        localStorage.setItem(key, value);
      },
      [game.saveKey, JSON.stringify(save), game.sessionKey, JSON.stringify(SNAPSHOT_SESSION)],
    );
    await page.goto(site);
    await page.getByRole('button', { name: 'Continue' }).click();
    await page.locator(`#game[data-scene="${room}"][data-cue="off"][data-say=""]`).waitFor({ timeout: 90_000 });
    await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
    const canvas = await page.locator('#game canvas').boundingBox();
    if (!canvas) throw new Error('the game has no canvas');
    // Without the full-screen button, which is the player's, not part of the room.
    const png = await page.screenshot({ clip: canvas, type: 'png', style: '.fullscreen-toggle { visibility: hidden; }' });
    const buttons = await page
      .locator('#game .hotspots button[data-hotspot]')
      .evaluateAll((all) => all.map((b) => ({ id: b.dataset.hotspot, rect: b.getBoundingClientRect().toJSON() })));
    const boxes = new Map(
      buttons.map(({ id, rect }) => [
        id,
        {
          x: Math.round(rect.x - canvas.x),
          y: Math.round(rect.y - canvas.y),
          w: Math.round(rect.width),
          h: Math.round(rect.height),
        },
      ]),
    );
    return { png, boxes };
  } finally {
    await context.close();
  }
}

/** Short, since during an outage every room waits it out inside the workflow's 30 minutes. */
const RETRY_DELAY_MS = 5_000;

/** Posts a room's snapshot to Annie, once more if Annie's server fails; a room Annie has no location for yet is only a warning. */
export async function post({ url, token, project, build }, room, slug, png, things) {
  const form = new FormData();
  form.append('file', new Blob([png], { type: 'image/png' }), `${room}.png`);
  form.append('build', build);
  form.append('takenAt', new Date().toISOString());
  form.append('things', JSON.stringify(things));
  const send = () =>
    fetch(`${url}/api/projects/${encodeURIComponent(project)}/locations/${encodeURIComponent(slug)}/snapshots`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: form,
    });
  let response = await send();
  if (response.status >= 500) {
    console.log(`${room} -> ${slug}: Annie answered ${response.status}, trying once more`);
    await new Promise((done) => setTimeout(done, RETRY_DELAY_MS));
    response = await send();
  }
  const body = await response.text();
  if (response.status === 201) return console.log(`${room} -> ${slug}: new snapshot`);
  if (response.status === 200) return console.log(`${room} -> ${slug}: unchanged`);
  if (response.status === 404) {
    const { knownSlugs } = JSON.parse(body);
    // Only an unknown location lists them: a 404 for the project is still an error.
    if (knownSlugs) {
      return console.log(`::warning::Room "${room}": Annie has no location "${slug}" (known: ${knownSlugs.join(', ')}): not sent`);
    }
  }
  throw new Error(`Annie answered ${response.status}: ${body}`);
}

/** Every model in the game's registry, by id (`kind/name`). */
export function modelIds(frontend) {
  return JSON.parse(readFileSync(join(frontend, 'src/assets/models.json'), 'utf8')).models.map((m) => m.id);
}

/** The model on its own, as the game draws it (`?model=`, presentation/three3d/model-view.ts), or null when it has no file. */
async function captureModel(browser, site, id) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  try {
    const page = await context.newPage();
    const url = new URL(site);
    url.searchParams.set('model', id);
    await page.goto(url.href);
    const game = page.locator('#game[data-model]');
    await game.waitFor({ state: 'attached', timeout: 60_000 });
    if ((await game.getAttribute('data-model')) !== 'ready') return null;
    return await page.locator('#game canvas').screenshot({ type: 'png' });
  } finally {
    await context.close();
  }
}

/** Posts a model's render to Annie, where the author pins notes on it; a problem is only a warning. */
async function postModel({ url, token, project, build }, id, png) {
  const form = new FormData();
  form.append('file', new Blob([png], { type: 'image/png' }), `${id.replace('/', '-')}.png`);
  form.append('build', build);
  form.append('takenAt', new Date().toISOString());
  form.append('things', '[]');
  const path = id.split('/').map(encodeURIComponent).join('/');
  const response = await fetch(`${url}/api/projects/${encodeURIComponent(project)}/models/${path}/snapshots`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  if (response.status === 201) return console.log(`${id}: new render`);
  if (response.status === 200) return console.log(`${id}: unchanged`);
  console.log(`::warning::Model "${id}": Annie answered ${response.status}: ${(await response.text()).slice(0, 200)}`);
}

async function main() {
  const site = process.argv[2];
  const annie = {
    url: process.env.ANNIE_URL,
    token: process.env.ANNIE_API_TOKEN,
    project: process.env.ANNIE_PROJECT_ID,
    build: process.env.BUILD,
  };
  if (!site || Object.values(annie).some((value) => !value)) {
    throw new Error('usage: BUILD ANNIE_URL ANNIE_API_TOKEN ANNIE_PROJECT_ID node scripts/annie-snapshots.mjs <site url>');
  }
  const frontend = join(dirname(fileURLToPath(import.meta.url)), '..');
  const game = await loadGame(frontend);
  const { rooms } = game.content;

  const { chromium } = await import('@playwright/test');
  const browser = await chromium.launch();
  const failed = [];
  try {
    for (const room of Object.keys(rooms)) {
      const slug = room;
      try {
        let save = saveIn(room);
        // A room whose cutscene leaves it (the Holding Pen sends the cat to the bathroom) is
        // photographed as it stands after that cutscene: with the flags it sets, it doesn't play.
        const rested = atRest(game, save);
        if (rested.room !== room) save = { ...save, flags: rested.flags };
        const { png, boxes } = await capture(browser, site, game, save);
        const things = snapshotThings(game.content, game.allHold, atRest(game, save), boxes, game.protagonist);
        await post(annie, room, slug, png, things);
      } catch (error) {
        console.log(`::error::Room "${room}" (Annie location "${slug}"): ${error.message}`);
        failed.push(room);
      }
    }
    // Each model on its own, for notes on the models (characters and props as well as rooms).
    for (const id of modelIds(frontend)) {
      try {
        const png = await captureModel(browser, site, id);
        if (png) await postModel(annie, id, png);
        else console.log(`::warning::Model "${id}" has no file to draw`);
      } catch (error) {
        console.log(`::warning::Model "${id}": ${error.message}`);
      }
    }
  } finally {
    await browser.close();
  }
  if (failed.length > 0) process.exit(1);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) await main();
