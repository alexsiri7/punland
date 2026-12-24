// Records a video of the game from a clip list, frame by frame, for the intro and the promo:
//
//   npm run video:intro             # the opening: the coach, the Arrival, the chat with the cop
//   npm run video:promo             # the montage of scripts/video/promo.json, with crossfades
//   node scripts/record-video.mjs <intro|promo|path/to/list.json> [options]
//
// Options:
//   --url <site>       record a deployed site instead of building and serving dist/ locally
//   --no-build         serve the dist/ already built
//   --real-model       the improv chats ask a real backend's model, not the clip list's scripted lines:
//                      a local backend (--api, default http://127.0.0.1:8000), run with
//                      PUNLAND_TEST_LOGIN=1 once sign-in is required, so the script signs in without Google
//   --api <url>        the backend --real-model asks
//   --fps <n>          frames per second (default 30)
//   --height <px>      the video's height, 16:9 (default 1080; 720 for a quicker take)
//   --hud              keep the HUD in a promo (its clips hide it)
//   --overlays         keep the full-screen button and dev tools (hidden by default; the cursor is never captured)
//   --gpu / --no-gpu   draw WebGL on the GPU (default: on, except under CI, which has none)
//   --only <clip,...>  record only these clips of the list
//
// Output: videos/<name>.mp4 at the repository's root (gitignored) and a timestamped copy beside it.
//
// How: the page's clock is Playwright's fake one, paused, and the script steps it one frame at a
// time (rAF, timers, Date and the CSS animations all follow it), screenshots each frame and pipes
// it to ffmpeg (H.264). So the video plays at full speed and smoothly however slowly the browser
// draws (seconds a frame in software WebGL), and the same list records the same video. Everything
// waits on the game's state as #game mirrors it (tests/e2e/play.ts): data-scene, data-cue,
// data-say, and the conversation panel, never on fixed sleeps. The backend is stubbed, as in the
// e2e tests: a made-up signed-in session, saves seeded in storage, and the improv chats answered
// with the clip list's lines. There is no audio in the game yet, so the videos are silent.
import { spawn, spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const FRONTEND = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const REPO = resolve(FRONTEND, '..');
const LISTS = join(FRONTEND, 'scripts', 'video');
/** The game's frame: the 1280 x 640 scene and the 160 px UI bar under it (presentation/theme.ts). */
const FRAME = { width: 1280, height: 800 };
/** The page's background, for the bars beside the 16:10 frame in a 16:9 video (index.html theme-color). */
const BARS = '0x1C1D22';
/** The scene's height in the frame: the UI bar is under it. */
const SCENE_HEIGHT = 640;
const videoWidth = (height) => Math.round((height * 16) / 9 / 2) * 2;
/**
 * How a clip is framed in the 16:9 video:
 *   full   the whole game frame, HUD and all, with bars at the sides (the intro)
 *   scene  only the scene, letterboxed (a promo's clips with lines said in the room)
 *   chat   the top 16:9 of the frame: the scene and the conversation panel's lines (a promo's chats, cards)
 */
const FRAMINGS = ['full', 'scene', 'chat'];
/** The session the recording plays as: made up, the backend is stubbed (tests/e2e/fixtures.ts). */
const SESSION = { token: 'video', expires_at: 4_102_444_800, name: 'Video', email: '', site: 'prod', account: 'video' };

// ---------------------------------------------------------------- options

function parseArgs(argv) {
  const opts = { list: null, url: null, build: true, realModel: false, api: 'http://127.0.0.1:8000', fps: 30, height: 1080, hud: false, overlays: false, gpu: !process.env.CI, only: null };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    const value = () => {
      const v = argv[++i];
      if (v === undefined) throw new Error(`${arg} needs a value`);
      return v;
    };
    if (arg === '--url') opts.url = value();
    else if (arg === '--no-build') opts.build = false;
    else if (arg === '--real-model') opts.realModel = true;
    else if (arg === '--api') opts.api = value();
    else if (arg === '--fps') opts.fps = Number(value());
    else if (arg === '--height') opts.height = Number(value());
    else if (arg === '--hud') opts.hud = true;
    else if (arg === '--overlays') opts.overlays = true;
    else if (arg === '--gpu') opts.gpu = true;
    else if (arg === '--no-gpu') opts.gpu = false;
    else if (arg === '--only') opts.only = value().split(',');
    else if (arg.startsWith('--')) throw new Error(`unknown option ${arg}`);
    else opts.list = arg;
  }
  if (!opts.list) throw new Error('which video? intro, promo, or a clip list .json');
  if (!(opts.fps >= 24 && opts.fps <= 60)) throw new Error('--fps is 24 to 60');
  if (!(opts.height >= 360 && opts.height % 2 === 0)) throw new Error('--height is even, 360 or more');
  return opts;
}

function readList(name) {
  const file = name.endsWith('.json') ? resolve(name) : join(LISTS, `${name}.json`);
  const list = JSON.parse(readFileSync(file, 'utf8'));
  if (!Array.isArray(list.clips) || list.clips.length === 0) throw new Error(`${file} has no clips`);
  return { name: list.name ?? name.replace(/\.json$/, '').split('/').at(-1), ...list };
}

// ---------------------------------------------------------------- the game's own modules

/** The keys the game keeps its session and save under, read from its sources through Vite (as annie-snapshots does). */
async function storageKeys() {
  const { createServer: viteServer } = await import('vite');
  const vite = await viteServer({ configFile: false, root: FRONTEND, appType: 'custom', logLevel: 'silent', server: { middlewareMode: true, hmr: false, ws: false } });
  try {
    try {
      // Sign-in (accounts spec): a session, and a save per account.
      const { SESSION_KEY, accountSaveKey } = await vite.ssrLoadModule('/src/services/auth.ts');
      return { session: SESSION_KEY, save: accountSaveKey(SESSION.account) };
    } catch {
      // Before sign-in: one save per browser, no session.
      const { SAVE_KEY } = await vite.ssrLoadModule('/src/services/save.ts');
      return { session: 'punland.session.v1', save: SAVE_KEY };
    }
  } finally {
    await vite.close();
  }
}

// ---------------------------------------------------------------- the site

function freePort() {
  return new Promise((done, fail) => {
    const server = createServer();
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      server.close(() => done(port));
    });
    server.on('error', fail);
  });
}

async function serveSite(opts) {
  if (opts.url) return { site: opts.url.replace(/\/$/, ''), stop() {} };
  if (opts.build || !existsSync(join(FRONTEND, 'dist', 'index.html'))) {
    console.log('building dist/ ...');
    const built = spawnSync('npm', ['run', 'build'], { cwd: FRONTEND, stdio: ['ignore', 'ignore', 'inherit'] });
    if (built.status !== 0) throw new Error('npm run build failed');
  }
  const port = await freePort();
  const server = spawn(process.execPath, [join(FRONTEND, 'tests', 'serve.mjs'), String(port)], { cwd: FRONTEND, stdio: 'ignore' });
  const site = `http://127.0.0.1:${port}`;
  for (let i = 0; ; i++) {
    try {
      if ((await fetch(`${site}/`)).ok) break;
    } catch {
      // not up yet
    }
    if (i > 100) throw new Error('the local server did not start');
    await new Promise((r) => setTimeout(r, 100));
  }
  return { site, stop: () => server.kill() };
}

/** A session from a local backend's test sign-in (PUNLAND_TEST_LOGIN=1), or the made-up one when it has none. */
async function realSession(api) {
  try {
    const res = await fetch(`${api}/auth/test`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ sub: 'video', name: 'Video' }) });
    if (res.ok) return await res.json();
  } catch {
    // no backend there, or no test sign-in: the backend may not ask for one
  }
  return SESSION;
}

// ---------------------------------------------------------------- the improv chats

/**
 * Answers /dialogue/ as the clip's script says: a character's first turn (reply null) is
 * `opening`, each later turn the next of `replies`; past the end, the last again. Shaped like the
 * backend's DialogueTurn (domain/dialogue.ts).
 */
function scriptedTurn(script, character, reply, asked) {
  const lines = script?.[character];
  const turn = (t) => ({ line: t.line ?? '', options: (t.options ?? []).map((text) => ({ text })), ended: t.ended ?? false });
  if (!lines) return turn({ line: '...', options: ['Right.', 'Fair enough.', 'Bye, then.'] });
  if (reply === null) {
    asked.set(character, 0);
    return turn(lines.opening ?? { line: '', options: ['Hello!', 'Nice place.', 'Bye.'] });
  }
  const n = asked.get(character) ?? 0;
  asked.set(character, n + 1);
  const replies = lines.replies ?? [];
  return turn(replies[Math.min(n, replies.length - 1)] ?? { line: '...', options: [] });
}

// ---------------------------------------------------------------- the capture

/** CSS for the recording: no full-screen button or dev tools, and in a promo no HUD, only the scene, its lines and the chats. */
function captureCss(opts, promo) {
  let css = opts.overlays ? '' : '.fullscreen-toggle, .dev { visibility: hidden !important; }\n';
  if (promo && !opts.hud) {
    // Hidden by opacity, not display, so the script can still click what a player would.
    css += `.goals, .goals-news, .stats, .worlds, .inventory, .inventory-bag, .ui-bar, .hotspots, .dialogue-own, .dialogue-leave, .dialogue-show, .reveal-toggle, .audio-settings-toggle, .mute-toggle, .skip-cutscene, .scroll-hints, .signed-in, .menu, .title-problem, .title-live { opacity: 0 !important; }\n`;
  }
  return css;
}

class Recorder {
  constructor(page, cdp, opts, promo) {
    this.page = page;
    this.cdp = cdp;
    this.opts = opts;
    this.promo = promo;
    this.frameMs = 1000 / opts.fps;
    this.virtual = 0; // ms the clock has run since the page was paused
    this.ffmpeg = null;
    this.frames = 0;
  }

  /** Starts writing frames to `file`, framed as `framing` says (FRAMINGS). */
  startClip(file, framing) {
    const { height } = this.opts;
    const width = videoWidth(height);
    const bars = this.promo ? 'black' : BARS;
    const fit =
      framing === 'full'
        ? `scale=-2:${height}:flags=lanczos,pad=${width}:${height}:(ow-iw)/2:0:color=${bars}`
        : framing === 'scene'
          ? `crop=iw:ih*${SCENE_HEIGHT}/${FRAME.height}:0:0,scale=${width}:-2:flags=lanczos,pad=${width}:${height}:0:(oh-ih)/2:color=black`
          : `crop=iw:iw*9/16:0:0,scale=${width}:${height}:flags=lanczos`;
    this.ffmpeg = spawn('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-f', 'image2pipe', '-framerate', String(this.opts.fps), '-c:v', 'mjpeg', '-i', '-',
      '-vf', `${fit},setsar=1,format=yuv420p`,
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-r', String(this.opts.fps), '-movflags', '+faststart', file], { stdio: ['pipe', 'inherit', 'inherit'] });
    this.done = new Promise((ok, fail) => this.ffmpeg.on('close', (code) => (code === 0 ? ok() : fail(new Error(`ffmpeg exited ${code} on ${file}`)))));
    this.frames = 0;
  }

  async endClip() {
    const ffmpeg = this.ffmpeg;
    this.ffmpeg = null;
    if (!ffmpeg) return 0;
    ffmpeg.stdin.end();
    await this.done;
    return this.frames;
  }

  get recording() {
    return this.ffmpeg !== null && !this.paused;
  }

  /**
   * One frame: the clock steps on by a frame (the game's rAF draws and ticks it), the page's CSS
   * animations are set to the same time, then the frame is captured if recording. Returns what
   * #game mirrors, for the waits.
   */
  async frame(ms = this.frameMs) {
    const target = this.virtual + ms;
    const step = Math.round(target) - Math.round(this.virtual);
    this.virtual = target;
    if (step > 0) await this.page.clock.runFor(step);
    const state = await this.page.evaluate(() => {
      // CSS animations run on the real clock: pin each to the fake one, from when it was first seen.
      const now = Date.now();
      const started = (window.__videoAnimations ??= new WeakMap());
      for (const a of document.getAnimations()) {
        if (!started.has(a)) {
          started.set(a, now - (Number(a.currentTime) || 0));
          a.pause();
        }
        a.currentTime = now - started.get(a);
      }
      const game = document.querySelector('#game');
      const panel = document.querySelector('#game .dialogue');
      const open = !!panel && !panel.hidden;
      return {
        ...(game?.dataset ?? {}),
        chat: open,
        chatLine: open ? (panel.querySelector('.dialogue-line')?.textContent ?? '') : '',
        chatOptions: open ? panel.querySelectorAll('.dialogue-options button').length : 0,
        title: !!document.querySelector('#title-screen:not([hidden])'),
      };
    });
    if (this.recording) {
      const { data } = await this.cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 95, captureBeyondViewport: false });
      this.frames += 1;
      if (!this.ffmpeg.stdin.write(Buffer.from(data, 'base64'))) await new Promise((r) => this.ffmpeg.stdin.once('drain', r));
    }
    return state;
  }

  /** Steps frames until `test(state)` holds; at most `seconds` of game time. */
  async until(what, test, seconds = 90) {
    const limit = (seconds * 1000) / this.frameMs;
    for (let i = 0; i < limit; i++) {
      const state = await this.frame();
      if (test(state)) return state;
    }
    throw new Error(`waited ${seconds}s of game time for ${what}`);
  }

  async hold(seconds) {
    const n = Math.round((seconds * 1000) / this.frameMs);
    for (let i = 0; i < n; i++) await this.frame();
  }
}

// ---------------------------------------------------------------- the steps of a clip

const busy = (s) => s.cue === 'on' || (s.say ?? '') !== '';

/** What a step's `until` waits for, by name. */
const CONDITIONS = {
  /** The room is drawn and takes input. */
  scene: (s, step) => (step.room ? s.scene === step.room : !!s.scene),
  /** No cutscene holds the input and nobody is speaking. */
  idle: (s) => !!s.scene && s.cue === 'off' && (s.say ?? '') === '' && !s.chat,
  /** No cutscene holds the input. */
  cueOff: (s) => s.cue === 'off',
  /** Nobody is speaking. */
  silent: (s) => (s.say ?? '') === '',
  /** A line containing `text` is up (exactly `text` with exact: true), or any line. */
  line: (s, step) => (s.say ?? '') !== '' && (!step.text || (step.exact ? s.say === step.text : s.say.includes(step.text))),
  /**
   * The improv chat is open and its turn has come back: options to pick, or a line (a real model's
   * canned answer can end the chat with no options). A cutscene's chat shows its lines in the same
   * panel, but holds the input (data-cue on) until it ends.
   */
  chat: (s) => s.chat && s.cue !== 'on' && (s.chatOptions > 0 || (s.chatLine !== '' && s.chatLine !== '…')),
  /** The improv chat's character has answered a reply, or the chat is over. */
  answered: (s) => !s.chat || (s.chatLine !== '' && s.chatLine !== '…'),
  /** The improv chat has closed. */
  chatClosed: (s) => !s.chat,
};

/** The box of `selector` on the page, and its accessible name; null while it is hidden. */
async function boxOf(page, selector) {
  return page.evaluate((sel) => {
    const el = document.querySelector(sel);
    if (!el || el.hidden) return null;
    const r = el.getBoundingClientRect();
    return r.width > 0 ? { x: r.x, y: r.y, width: r.width, height: r.height, name: el.getAttribute('aria-label') ?? '' } : null;
  }, selector);
}

/**
 * Clicks a hotspot where the room says the pointer is on it. Its button lies over its model, but
 * another hotspot (a doorway, say) can be in front at the button's centre, and the button follows
 * the model while the camera eases back from a close-up: so wait for the button to hold still,
 * then point at spots in it, centre first, until #game's data-hover names it.
 */
async function clickHotspot(rec, id) {
  const selector = `#game .hotspots button[data-hotspot="${id}"]`;
  let last = null;
  let still = 0;
  for (let i = 0; still < 4; i++) {
    if (i > rec.opts.fps * 30) throw new Error(`hotspot ${id} never showed`);
    const box = await boxOf(rec.page, selector);
    still = box && last && Math.abs(box.x - last.x) < 0.5 && Math.abs(box.y - last.y) < 0.5 ? still + 1 : 0;
    last = box;
    await rec.frame();
  }
  const spots = [[0.5, 0.5], [0.5, 0.3], [0.5, 0.7], [0.3, 0.5], [0.7, 0.5], [0.3, 0.3], [0.7, 0.3], [0.3, 0.7], [0.7, 0.7], [0.5, 0.15], [0.5, 0.85]];
  for (const [fx, fy] of spots) {
    const x = last.x + last.width * fx;
    const y = last.y + last.height * fy;
    await rec.page.mouse.move(x, y);
    const state = await rec.frame();
    if (state.hover === last.name) {
      await rec.page.mouse.click(x, y);
      return;
    }
  }
  throw new Error(`no spot of hotspot ${id} points at it`);
}

/** Clicks the centre of a DOM control (a title screen button, a reply) once it shows. */
async function clickWhenThere(rec, selector, what) {
  for (let i = 0; i < rec.opts.fps * 30; i++) {
    const box = await boxOf(rec.page, selector);
    if (box) {
      await rec.page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
      return;
    }
    await rec.frame();
  }
  throw new Error(`${what} never showed`);
}

/**
 * Waits until the room takes input: no cutscene, no line up and no chat, for a few frames running
 * (a cutscene can fall quiet between its lines, and a click then is ignored).
 */
async function settle(rec, frames = 8) {
  let quiet = 0;
  await rec.until('the room to take input', (s) => {
    quiet = s.cue === 'off' && (s.say ?? '') === '' && !s.chat && !s.closeUp ? quiet + 1 : 0;
    return quiet >= frames;
  });
}

async function runStep(rec, step, ctx) {
  const { page } = rec;
  if ('record' in step) {
    rec.paused = !step.record;
  } else if ('until' in step) {
    const test = CONDITIONS[step.until];
    if (!test) throw new Error(`unknown condition ${step.until}`);
    await rec.until(`${step.until}${step.text ? ` "${step.text}"` : ''}`, (s) => test(s, step), step.timeout);
  } else if ('hold' in step) {
    await rec.hold(step.hold);
  } else if ('click' in step) {
    // A cutscene ignores clicks: wait for it, as a player would.
    await settle(rec);
    await clickHotspot(rec, step.click);
    await rec.frame();
  } else if ('use' in step) {
    await settle(rec);
    // The items are in the bag's panel: open it, then click the item's "Use … on" button if it has
    // one (an item with a use of its own), else the item.
    const bag = page.getByRole('button', { name: /^Inventory/ });
    if ((await bag.getAttribute('aria-expanded')) !== 'true') {
      const box = await bag.boundingBox();
      if (!box) throw new Error('no bag on the UI bar');
      await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
    }
    let item = null;
    for (let i = 0; i < 60 && !item; i++) {
      await rec.frame();
      item = await page.evaluate((name) => {
        const named = (x) => (x.getAttribute('aria-label') ?? x.textContent ?? '').toLowerCase().includes(name.toLowerCase());
        const buttons = [...document.querySelectorAll('#game .inventory-items button:not(.inventory-use-on)')];
        const b = buttons.find((x) => named(x) && x.getBoundingClientRect().width > 0);
        if (!b) return null;
        const target = b.parentElement?.querySelector('.inventory-use-on') ?? b;
        const r = target.getBoundingClientRect();
        return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
      }, step.item ?? step.use);
    }
    if (!item) throw new Error(`no ${step.use} in the inventory`);
    await page.mouse.click(item.x, item.y);
    await rec.frame();
    await clickHotspot(rec, step.on);
    await rec.frame();
  } else if ('skip' in step) {
    // "." skips the line up, as a player can.
    for (let i = 0; i < step.skip; i++) {
      await page.keyboard.press('.');
      await rec.frame();
    }
  } else if ('skipTo' in step) {
    for (let i = 0; i < 300; i++) {
      const s = await rec.frame();
      if ((s.say ?? '').includes(step.skipTo)) return;
      if ((s.say ?? '') !== '') await page.keyboard.press('.');
    }
    throw new Error(`no line "${step.skipTo}"`);
  } else if ('skipAll' in step) {
    for (let i = 0; i < 400; i++) {
      const s = await rec.frame();
      if (!busy(s)) return;
      if ((s.say ?? '') !== '') await page.keyboard.press('.');
    }
    throw new Error('the lines never ended');
  } else if ('pick' in step) {
    const s = await rec.until('options to pick', (s) => CONDITIONS.chat(s) || !s.chat);
    if (s.chatOptions === 0) {
      // Only a real model's answer can end the chat with nothing to pick: the clip goes on without.
      console.warn(`  no options to pick (${rec.opts.realModel ? 'the model ended the chat' : 'the chat ended'})`);
      return;
    }
    await clickWhenThere(rec, `#game .dialogue-options li:nth-child(${step.pick}) button`, `option ${step.pick}`);
    await rec.frame();
  } else if ('reply' in step) {
    await rec.until('the reply box', (s) => CONDITIONS.chat(s));
    await page.evaluate((text) => {
      const field = document.querySelector('#game .dialogue-own textarea');
      field.value = text;
      field.closest('form').requestSubmit();
    }, step.reply);
    await rec.frame();
  } else if ('leave' in step) {
    await page.keyboard.press('Escape');
    await rec.frame();
  } else if ('caption' in step) {
    await setCaption(page, step.caption);
  } else {
    throw new Error(`unknown step ${JSON.stringify(step)}`);
  }
  void ctx;
}

/** A caption over the foot of the frame, in the game's sign face (Bebas Neue, self-hosted), or none. */
async function setCaption(page, text) {
  await page.evaluate((text) => {
    let el = document.querySelector('#video-caption');
    if (!text) {
      el?.remove();
      return;
    }
    if (!el) {
      el = document.createElement('div');
      el.id = 'video-caption';
      document.body.append(el);
    }
    el.textContent = text;
  }, text ?? null);
}

/** A title card between clips: the text alone, in the game's sign face, over black, fading in. */
async function showCard(page, text) {
  await page.evaluate((text) => {
    const card = document.createElement('div');
    card.id = 'video-card';
    const line = document.createElement('p');
    line.textContent = text;
    card.append(line);
    document.body.append(card);
  }, text);
}

const CARD_CSS = `#video-card { position: fixed; inset: 0; z-index: 100; display: grid; place-items: center; background: #0b0b0e; }
  #video-card p { margin: 0 8%; text-align: center; font: 400 76px/1.1 'Bebas Neue', var(--font-sign, sans-serif); letter-spacing: 6px;
  color: var(--sign-gold, #e8c06a); animation: video-card 1200ms ease-out both; }
  @keyframes video-card { from { opacity: 0; transform: translateY(12px); } 40% { opacity: 1; transform: none; } }`;

const CAPTION_CSS = `#video-caption { position: fixed; left: 0; right: 0; top: 68%; z-index: 99; text-align: center; pointer-events: none;
  font: 400 54px/1 'Bebas Neue', var(--font-sign, sans-serif); letter-spacing: 4px; color: var(--sign-gold, #e8c06a);
  text-shadow: 0 3px 0 rgba(0,0,0,.55), 0 0 24px rgba(0,0,0,.6); }`;

// ---------------------------------------------------------------- a clip

async function recordClip(browser, ctx, list, clip, file) {
  const { opts, keys, site, session } = ctx;
  const promo = list.mode === 'promo';
  const framing = clip.frame ?? (clip.card || clip.start?.title ? 'chat' : promo ? 'scene' : 'full');
  if (!FRAMINGS.includes(framing)) throw new Error(`clip ${clip.id}: frame is one of ${FRAMINGS.join(', ')}`);
  // Drawn at the video's own size: the frame's height fills it, or the frame's width when cropped.
  const scale = framing === 'full' ? opts.height / FRAME.height : videoWidth(opts.height) / FRAME.width;
  const context = await browser.newContext({ viewport: FRAME, deviceScaleFactor: scale, reducedMotion: 'no-preference', bypassCSP: true });
  try {
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    const origin = new URL(site).origin;
    const asked = new Map();
    const script = { ...(list.dialogue ?? {}), ...(clip.dialogue ?? {}) };
    await page.route('**/*', async (route) => {
      const url = new URL(route.request().url());
      if (url.origin === origin) return route.continue();
      if (url.pathname.startsWith('/dialogue/')) {
        if (opts.realModel) return route.fulfill({ response: await route.fetch({ url: `${opts.api}${url.pathname}${url.search}` }) });
        const body = route.request().postDataJSON() ?? {};
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(scriptedTurn(script, body.character, body.reply ?? null, asked)) });
      }
      if (url.pathname.startsWith('/saves')) return route.fulfill({ status: 204, body: '' });
      // The rest of the backend (health, player, limits): stubbed, as in the e2e fixture.
      return route.fulfill({ status: 200, contentType: 'application/json', body: '{"status":"ok"}' });
    });
    const save = clip.start?.save
      ? JSON.stringify({ version: 1, savedAt: '2026-12-01T12:00:00.000Z', act: '1', stats: { followers: 0, musicians: 0, practice: 0, instruments: 1 }, ...clip.start.save })
      : null;
    await page.addInitScript(
      ([keys, session, save]) => {
        try {
          localStorage.clear();
          localStorage.setItem(keys.session, session);
          if (save) localStorage.setItem(keys.save, save);
        } catch {
          // no storage: nothing to seed
        }
      },
      [keys, JSON.stringify(session), save],
    );
    await page.clock.install({ time: new Date('2026-12-01T12:00:00Z') });
    await page.goto(`${site}/`);
    await page.clock.pauseAt(new Date('2026-12-01T12:00:10Z'));
    await page.addStyleTag({ content: captureCss(opts, promo) + CAPTION_CSS + CARD_CSS });
    const cdp = await context.newCDPSession(page);
    const rec = new Recorder(page, cdp, opts, promo);
    // Begin: the title screen, a new game, or Continue from the seeded save. Getting there isn't recorded.
    rec.paused = true;
    rec.startClip(file, framing);
    await rec.until('the title screen', (s) => s.title, 30);
    if (clip.start?.newGame || clip.start?.save) {
      const id = clip.start.save ? '#continue' : '#new-game';
      await clickWhenThere(rec, id, id);
      // The room is drawn once its models load: the clock waits for them (real time, not game time).
      for (let i = 0; ; i++) {
        const state = await rec.frame(4);
        if (state.scene) break;
        if (i > 3000) throw new Error('the room never showed');
        await new Promise((r) => setTimeout(r, 20));
      }
    }
    rec.paused = false;
    if (clip.card) await showCard(page, clip.card);
    if (clip.caption) await setCaption(page, clip.caption);
    try {
      for (const step of clip.steps ?? []) await runStep(rec, step, ctx);
      if (clip.hold) await rec.hold(clip.hold);
    } catch (error) {
      // What the page showed when the clip went wrong, beside the videos.
      const shot = join(REPO, 'videos', `${list.name}-${clip.id}-failed.png`);
      mkdirSync(dirname(shot), { recursive: true });
      writeFileSync(shot, Buffer.from((await cdp.send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
      const state = await page.evaluate(() => JSON.stringify(document.querySelector('#game')?.dataset ?? {}));
      rec.ffmpeg?.kill();
      throw new Error(`clip ${clip.id}: ${error instanceof Error ? error.message : error}\n  #game: ${state}\n  screenshot: ${shot}`);
    }
    const frames = await rec.endClip();
    if (errors.length) console.warn(`  page errors in ${clip.id}: ${errors.join('; ')}`);
    return frames / opts.fps;
  } finally {
    await context.close();
  }
}

// ---------------------------------------------------------------- joining clips

function run(cmd, args) {
  const r = spawnSync(cmd, args, { stdio: ['ignore', 'inherit', 'inherit'] });
  if (r.status !== 0) throw new Error(`${cmd} failed`);
}

/** Joins the clips with crossfades (xfade), fading in from and out to black. */
function joinClips(clips, out, list, opts) {
  const fade = clips.length > 1 ? (list.crossfade ?? 0.5) : 0;
  const ends = list.fade ?? 0.6;
  const args = ['-hide_banner', '-loglevel', 'error', '-y'];
  for (const c of clips) args.push('-i', c.file);
  const filters = [];
  let last = '[0:v]';
  let length = clips[0].seconds;
  for (let i = 1; i < clips.length; i++) {
    const offset = Math.max(0, length - fade);
    const label = `[x${i}]`;
    filters.push(`${last}[${i}:v]xfade=transition=fade:duration=${fade}:offset=${offset.toFixed(3)}${label}`);
    last = label;
    length = offset + clips[i].seconds;
  }
  filters.push(`${last}fade=t=in:st=0:d=${ends},fade=t=out:st=${Math.max(0, length - ends).toFixed(3)}:d=${ends},format=yuv420p[v]`);
  args.push('-filter_complex', filters.join(';'), '-map', '[v]', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-r', String(opts.fps), '-movflags', '+faststart', out);
  run('ffmpeg', args);
  return length;
}

// ---------------------------------------------------------------- main

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const list = readList(opts.list);
  if (spawnSync('ffmpeg', ['-version']).status !== 0) throw new Error('ffmpeg is not installed (apt install ffmpeg)');
  const clips = list.clips.filter((c) => !opts.only || opts.only.includes(c.id));
  const keys = await storageKeys();
  const server = await serveSite(opts);
  const session = opts.realModel ? await realSession(opts.api) : SESSION;
  const { chromium } = await import('@playwright/test');
  const args = opts.gpu ? ['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=vulkan', '--enable-features=Vulkan'] : [];
  const browser = await chromium.launch({ args });
  const work = mkdtempSync(join(tmpdir(), 'punland-video-'));
  try {
    const done = [];
    for (const [i, clip] of clips.entries()) {
      const file = join(work, `${String(i).padStart(2, '0')}-${clip.id}.mp4`);
      const started = Date.now();
      process.stdout.write(`clip ${clip.id} ... `);
      const seconds = await recordClip(browser, { opts, keys, site: server.site, session }, list, clip, file);
      console.log(`${seconds.toFixed(1)}s of video in ${((Date.now() - started) / 1000).toFixed(0)}s`);
      done.push({ file, seconds });
    }
    const dir = join(REPO, 'videos');
    mkdirSync(dir, { recursive: true });
    const out = join(dir, `${list.name}.mp4`);
    const length = joinClips(done, out, list, opts);
    const stamp = new Date().toISOString().replace(/[:.]/g, '-').replace(/-\d\d\dZ$/, 'Z');
    const copy = join(dir, `${list.name}-${stamp}.mp4`);
    copyFileSync(out, copy);
    writeFileSync(join(dir, `${list.name}.txt`), clips.map((c, i) => `${c.id}\t${done[i].seconds.toFixed(2)}s`).join('\n') + '\n');
    console.log(`${out} (${length.toFixed(1)}s), and ${copy}`);
  } finally {
    await browser.close();
    server.stop();
    rmSync(work, { recursive: true, force: true });
  }
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : error);
  process.exit(1);
});
