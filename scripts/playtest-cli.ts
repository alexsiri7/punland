/**
 * Punland CLI Playtest Harness
 *
 * Drives the real Punland rules engine (`frontend/src/rules`) and dialogue
 * pipeline (offline written chats or live AI backend) from the terminal for
 * fast, reproducible playtesting and adversarial QA.
 *
 * Usage (from repo root):
 *   npx tsx scripts/playtest-cli.ts [global flags] <command> [args...]
 *
 * Global flags (may appear before or after the command):
 *   --content <dir>   Content directory (default: frontend/src/content; also
 *                     accepts an Annie export directory containing content/)
 *   --state <file>    Path to persisted playtest state JSON
 *                     (default: $TMPDIR/punland-playtest-state.json)
 *   --api <url>       Backend API base URL for AI mode
 *                     (default: http://127.0.0.1:8787)
 *   --ai              Shorthand to start/run in AI mode (e.g. `reset --ai`)
 *
 * Environment overrides:
 *   PLAYTEST_CONTENT, PLAYTEST_STATE, PLAYTEST_API
 *
 * Examples:
 *   npx tsx scripts/playtest-cli.ts reset offline
 *   npx tsx scripts/playtest-cli.ts reset --ai 1
 *   npx tsx scripts/playtest-cli.ts --content /path/to/annie-export reset offline
 *   npx tsx scripts/playtest-cli.ts look
 *   npx tsx scripts/playtest-cli.ts act bartender
 *   npx tsx scripts/playtest-cli.ts pick 1
 */

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { readContent } from '../frontend/src/content/validate.ts';
import {
  type ChatTopic,
  type Command,
  DEAL_REVEAL_PREFIX,
  type DialogueTurn,
  type GameEvent,
  type GameState,
  type Offer,
  type WrittenChats,
  gameFacts,
  goalTree,
  heldOffers,
  isGoalOpen,
  isScenery,
  hotspotName,
  nameOf,
  newGame,
  promptPlan,
  withBandName,
} from '../frontend/src/domain/index.ts';
import {
  allHold,
  answers,
  apply,
  closedQuestions,
  helpsHere,
  helpsWith,
  isPresent,
  isUnlocked,
  offers,
  openGoals,
  openQuestions,
} from '../frontend/src/rules/index.ts';
import { GameSession } from '../frontend/src/app/session.ts';
import { startState } from '../frontend/src/app/draft.ts';
import { loadWrittenChats, overlayChats, writtenChats } from '../frontend/src/app/writtenChats.ts';
import { backendFiredId, offerText, suggested } from '../frontend/src/presentation/ui/dialogue.ts';
import { completedFinalAct, ENDINGS } from '../frontend/src/presentation/ui/credits.ts';
import { cableOf } from '../frontend/src/presentation/ui/cables.ts';
import { BackendDialogue } from '../frontend/src/services/dialogue.ts';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, '..');
const DEFAULT_CONTENT_DIR = path.join(REPO_ROOT, 'frontend', 'src', 'content');
const DEFAULT_STATE_FILE = path.join(os.tmpdir(), 'punland-playtest-state.json');
const DEFAULT_API_BASE = 'http://127.0.0.1:8787';

interface CliOptions {
  contentDir: string;
  stateFile: string;
  apiBase: string;
  aiFlag: boolean;
  positional: string[];
}

function parseArgs(argv: string[]): CliOptions {
  let contentDir = process.env.PLAYTEST_CONTENT || DEFAULT_CONTENT_DIR;
  let stateFile = process.env.PLAYTEST_STATE || DEFAULT_STATE_FILE;
  let apiBase = process.env.PLAYTEST_API || DEFAULT_API_BASE;
  let aiFlag = false;
  const positional: string[] = [];

  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i]!;
    if (arg === '--content' && argv[i + 1]) {
      contentDir = path.resolve(argv[++i]!);
    } else if (arg.startsWith('--content=')) {
      contentDir = path.resolve(arg.slice('--content='.length));
    } else if (arg === '--state' && argv[i + 1]) {
      stateFile = path.resolve(argv[++i]!);
    } else if (arg.startsWith('--state=')) {
      stateFile = path.resolve(arg.slice('--state='.length));
    } else if (arg === '--api' && argv[i + 1]) {
      apiBase = argv[++i]!;
    } else if (arg.startsWith('--api=')) {
      apiBase = arg.slice('--api='.length);
    } else if (arg === '--ai') {
      aiFlag = true;
    } else {
      positional.push(arg);
    }
  }

  return { contentDir, stateFile, apiBase, aiFlag, positional };
}

interface Persisted {
  mode: 'offline' | 'ai';
  token: string | null;
  state: GameState;
  lastTurn: DialogueTurn | null;
  chatLog: Array<{ speaker: string; text: string }>;
  askedOffline: Record<string, string[]>;
  /** The written questions on each character's buttons, which are answered even once the story moves on. */
  offeredOffline?: Record<string, readonly ChatTopic[]>;
}

function resolveContentRoot(dir: string): string {
  const nested = path.join(dir, 'content');
  if (fs.existsSync(path.join(nested, 'acts.json'))) {
    return nested;
  }
  return dir;
}

function readContentDir(dir: string) {
  const contentDir = resolveContentRoot(dir);
  if (!fs.existsSync(contentDir)) {
    throw new Error(`Content directory not found: ${contentDir}`);
  }
  const files: Record<string, unknown> = {};
  const walk = (current: string, prefix: string) => {
    for (const entry of fs.readdirSync(current, { withFileTypes: true })) {
      const full = path.join(current, entry.name);
      const rel = `${prefix}/${entry.name}`;
      if (entry.isDirectory()) walk(full, rel);
      else if (entry.name.endsWith('.json')) {
        // A sheet is read by the path a bundle has it at.
        files[rel.replace(/^content\/characters\//, 'characters/')] = JSON.parse(fs.readFileSync(full, 'utf8'));
      }
    }
  };
  walk(contentDir, 'content');
  const { content, issues } = readContent(files);
  if (!content) {
    throw new Error(`Invalid content: ${issues.map((i) => `${i.file}: ${i.message}`).join('; ')}`);
  }
  return content;
}

type LoadedContent = ReturnType<typeof readContentDir>;

/**
 * The content of `dir`, with this repo's character sheets and `says`: the backend talks from its own
 * copy of those, whatever story is played, so what applies in a chat is worked out on the same copy
 * (as frontend/src/app/games.ts `withBackendSheets` does for a draft).
 */
function loadContentFromDir(dir: string): LoadedContent {
  const content = readContentDir(dir);
  const { sheets, says } = readContentDir(DEFAULT_CONTENT_DIR);
  return { ...content, says, ...(sheets && { sheets }) };
}

function savePersisted(stateFile: string, p: Persisted) {
  fs.mkdirSync(path.dirname(stateFile), { recursive: true });
  fs.writeFileSync(stateFile, JSON.stringify(p, null, 2));
}

function loadPersisted(stateFile: string): Persisted {
  if (!fs.existsSync(stateFile)) {
    throw new Error('No active game. Run: reset offline  OR  reset ai (or reset --ai)');
  }
  return JSON.parse(fs.readFileSync(stateFile, 'utf8')) as Persisted;
}

async function getTestToken(apiBase: string, sub: string): Promise<string> {
  const res = await fetch(`${apiBase}/auth/test`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sub }),
  });
  if (!res.ok) throw new Error(`Auth failed (${res.status}) against ${apiBase}/auth/test`);
  const data = (await res.json()) as { token: string };
  return data.token;
}

/** Everything that has happened since the harness was started, for a conversation the player ends up in. */
const happened: GameEvent[] = [];
/** The game as the last command left it. */
let current: GameState | null = null;

/** A goal by the name the goals panel gives it. */
const goalName = (content: LoadedContent, id: string): string => {
  const placed = content.acts.flatMap((act) => goalTree(act)).find(({ goal }) => goal.id === id);
  return placed ? withBandName(placed.goal.name, current?.bandName) : id;
};

/** What the player calls a character: a stranger's description until its name is heard. */
const called = (content: LoadedContent, id: string): string => (current ? nameOf(content, current, id) : id);

function runCommand(
  content: LoadedContent,
  state: GameState,
  command: Command,
): { state: GameState; events: GameEvent[] } {
  const result = play(content, state, command);
  current = result.state;
  happened.push(...result.events);
  return result;
}

function play(
  content: LoadedContent,
  state: GameState,
  command: Command,
): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let step = apply(content, state, command);
  events.push(...step.events);
  let guard = 0;
  while (guard++ < 5000) {
    const reqWeek = step.events.find((e) => e.type === 'weekDirectorRequested');
    if (reqWeek && reqWeek.type === 'weekDirectorRequested') {
      step = apply(content, step.state, { type: 'weekDirected', week: reqWeek.week, proposal: null });
      events.push(...step.events);
      continue;
    }
    const reqStory = step.events.find((e) => e.type === 'storyRequested');
    if (reqStory) {
      step = apply(content, step.state, { type: 'storyTold', lines: null });
      events.push(...step.events);
      continue;
    }
    if (step.state.walk || step.state.cue) {
      step = apply(content, step.state, { type: 'tick', dtMs: 250 });
      events.push(...step.events);
      continue;
    }
    break;
  }
  return { state: step.state, events };
}

function formatEvents(content: LoadedContent, events: readonly GameEvent[]): string[] {
  const lines: string[] = [];
  for (const ev of events) {
    if (ev.type === 'said') {
      const who = ev.by === 'player' ? 'Paws' : called(content, ev.by);
      lines.push(ev.thought ? `  [${who}, thinking]: ${ev.line}` : `  [${who}]: ${ev.line}`);
    } else if (ev.type === 'itemShown') {
      if (ev.line) lines.push(`  [${called(content, ev.character)}]: ${ev.line}`);
      else if (ev.fired.length === 0) lines.push(`  [Paws]: ${content.items[ev.item]?.noUse ?? '(shows it; no reaction)'}`);
    } else if (ev.type === 'fellBack') {
      if (ev.line) lines.push(`  [${called(content, ev.character)}]: ${ev.line}`);
    } else if (ev.type === 'captioned') {
      lines.push(`  (Title card: ${ev.text})`);
    } else if (ev.type === 'announced') {
      lines.push(`  (Call-out: ${ev.text})`);
    } else if (ev.type === 'sounded') {
      lines.push(`  (Sound: ${ev.sound})`);
    } else if (ev.type === 'wore' || ev.type === 'tookOff') {
      lines.push(`  (${ev.type === 'wore' ? 'Put on' : 'Took off'}: ${content.items[ev.item]?.name ?? ev.item})`);
    } else if (ev.type === 'goalAdded') {
      lines.push(`  (New goal: ${goalName(content, ev.goal)})`);
    } else if (ev.type === 'statChanged') {
      const stat = content.stats.find((one) => one.id === ev.stat);
      if (stat && !stat.hidden) lines.push(`  (${stat.name}: ${ev.value})`);
    } else if (ev.type === 'joinedBand' || ev.type === 'leftBand') {
      lines.push(`  (${called(content, ev.character)} ${ev.type === 'joinedBand' ? `joined the band on ${ev.instrument}` : 'left the band'})`);
    } else if (ev.type === 'rankChanged') {
      lines.push(`  (Chart: number ${ev.place}, was ${ev.was})`);
    } else if (ev.type === 'dayStarted' || ev.type === 'dayEnded') {
      lines.push(`  (Day ${ev.day})`);
    } else if (ev.type === 'weekShowDue') {
      lines.push(`  (${ev.nudge})`);
    } else if (ev.type === 'worldUnlocked') {
      lines.push(`  (New world to visit: ${ev.world})`);
    } else if (ev.type === 'itemAdded' || ev.type === 'pickedUp') {
      const name = content.items[ev.item]?.name ?? ev.item;
      lines.push(`  (+ Received item: ${name} [${ev.item}])`);
    } else if (ev.type === 'itemRemoved') {
      const name = content.items[ev.item]?.name ?? ev.item;
      lines.push(`  (- Used/removed item: ${name} [${ev.item}])`);
    } else if (ev.type === 'goalReached') {
      lines.push(`  (★ Goal reached: ${goalName(content, ev.goal)})`);
    } else if (ev.type === 'actStarted') {
      lines.push(`  (=== ACT STARTED: ${ev.act} ===)`);
    } else if (ev.type === 'roomChanged') {
      const r = content.rooms[ev.room];
      lines.push(`  (-> Moved to: ${r?.place?.name ?? ev.room} [${ev.room}])`);
    }
  }
  return lines;
}

function print(content: LoadedContent, events: readonly GameEvent[]) {
  const lines = formatEvents(content, events);
  if (lines.length) console.log(lines.join('\n'));
}

type UiChoice =
  | { kind: 'reply'; text: string; replyText: string; mark?: string }
  | { kind: 'show-option'; text: string; item: string; replyText: string; mark?: string }
  | { kind: 'leave'; text: string; mark?: string }
  | { kind: 'offer'; text: string; offer: Offer }
  | { kind: 'join-face'; text: string; offer: Offer };

/**
 * Computes the exact numbered dialogue buttons the browser UI renders
 * (`frontend/src/presentation/ui/dialogue.ts` lines 933-984), including
 * `suggested(replies, shows)` priority ordering and `MAX_SUGGESTIONS` cap.
 */
function buildUiChoices(
  content: LoadedContent,
  s: GameState,
  chId: string,
  turn: DialogueTurn | null,
): { over: boolean; choices: UiChoice[] } {
  if (!turn) return { over: false, choices: [] };
  const reason = turn.reason ?? undefined;
  const sub = (text: string) => withBandName(text, s.bandName);
  const allOffers = offers(content, s, chId);
  const offered = heldOffers(turn, reason, allOffers);
  const over = Boolean(turn.ended && offered.length === 0);
  if (over) return { over: true, choices: [] };

  const choiceByTag = new Map<string, UiChoice>();
  let seq = 0;
  const tagChoice = (choice: UiChoice): string => {
    const id = `c${seq++}`;
    choiceByTag.set(id, choice);
    return id;
  };

  type Sugg = readonly [string, () => void, (string | undefined)?, ('aside' | 'hint' | undefined)?];
  const makeSugg = (
    choice: UiChoice,
    mark?: string,
    kind?: 'aside' | 'hint',
  ): Sugg => {
    const id = tagChoice(choice);
    const noop = () => {};
    (noop as unknown as { __choiceId: string }).__choiceId = id;
    return [choice.text, noop, mark, kind];
  };

  const replies: Sugg[] = turn.options.map((opt) => {
    const shown = opt.show !== undefined && s.inventory.carried.includes(opt.show) ? opt.show : undefined;
    if (shown !== undefined) {
      const itemName = content.items[shown]?.name ?? shown;
      const mark = `Show: ${itemName}`;
      return makeSugg({ kind: 'show-option', text: sub(opt.text), item: shown, replyText: opt.text, mark }, mark);
    }
    if (opt.leave === true && !s.improv?.stay) {
      return makeSugg({ kind: 'leave', text: sub(opt.text), mark: 'Leave' }, 'Leave');
    }
    return makeSugg(
      { kind: 'reply', text: sub(opt.text), replyText: opt.text },
      undefined,
      opt.aside ? 'aside' : undefined,
    );
  });

  const faces = reason ? [] : allOffers.filter((o) => o.kind === 'deal' && o.joins === true);
  const asksOf = (offer: Offer) => (offer.kind === 'hint' ? (s.hintAsks?.[offer.target] ?? 0) : 0);
  const shows: Sugg[] = [
    ...[...offered]
      .sort((a, b) => asksOf(a) - asksOf(b))
      .map((offer) =>
        makeSugg(
          { kind: 'offer', text: sub(offerText(offer)), offer },
          undefined,
          offer.kind === 'hint' ? 'hint' : undefined,
        ),
      ),
    ...faces.map((offer) => makeSugg({ kind: 'join-face', text: sub(offerText(offer)), offer })),
  ];

  const picked = suggested(replies, shows);
  const choices = picked.map(([, fn]) => choiceByTag.get((fn as unknown as { __choiceId: string }).__choiceId)!);
  return { over: false, choices };
}

function describeRoom(content: LoadedContent, p: Persisted) {
  const s = p.state;
  const room = content.rooms[s.room];
  console.log(`\n=== ${room?.label ?? s.room} (Act ${s.act}, Mode: ${p.mode.toUpperCase()}) ===`);
  if (room?.hint) console.log(`Scene hint: ${room.hint}`);

  // Active band-name prompt
  if (s.namingBand) {
    console.log('\n[BAND NAME PROMPT]');
    console.log('Use: name-band <Your Band Name>');
    return;
  }

  // Active week results screen
  if (s.weekClosing?.status === 'showing') {
    console.log(`\n[WEEK ${s.weekClosing.week} RESULTS]`);
    for (const line of [...(s.weekClosing.result.recap ?? []), ...s.weekClosing.result.news]) {
      console.log(`  - ${withBandName(line, s.bandName)}`);
    }
    console.log('Use: dismiss-week');
    return;
  }

  // Active scripted conversation choice
  if (s.choosing) {
    const { conversation: id, node: at } = s.choosing;
    const node = content.conversations[id]?.nodes[at];
    console.log(`\n[YOUR REPLY TO: ${nameOf(content, s, content.conversations[id]?.character ?? id)}]`);
    // Only the options that hold are offered, numbered as `choose` counts them.
    const options = node?.type === 'choice' ? node.options.filter(({ when }) => allHold(content, s, when)) : [];
    options.forEach((o, i) => console.log(`  ${i + 1}. ${withBandName(o.text, s.bandName)}`));
    console.log('Use: choose <number>');
    return;
  }

  // Active ranking board
  if (s.board) {
    console.log(`\n[${s.board.name}]${s.board.subtitle ? ` ${s.board.subtitle}` : ''}`);
    for (const place of s.board.places) console.log(`  ${place.place}. ${place.name}${place.player ? ' (you)' : ''}`);
    console.log('Use: close-ranking');
    return;
  }

  // Active string board / puzzle
  if (s.connecting) {
    console.log('\n[ACTIVE PUZZLE BOARD]');
    const board = s.connecting;
    const leads = board.pins.filter((pin) => !pin.socket);
    // What the browser draws: a lead's colour and a socket's shape as shown this game.
    const colourOf = (id: string) => {
      const i = leads.findIndex((pin) => pin.id === id);
      return cableOf(leads[i]!, i);
    };
    console.log(
      'Photos/Pins:',
      board.pins
        .map((pin) => {
          const mark = pin.socket ? `, shape: ${pin.socket}` : board.look === 'cables' ? `, ${colourOf(pin.id)}` : '';
          return `${pin.id} ("${pin.name}"${mark})`;
        })
        .join(', '),
    );
    const missing = (s.connecting as unknown as { missing?: Array<{ id: string; missing?: string; name?: string }> }).missing;
    if (missing?.length) {
      console.log('Missing slots (still need to find):', missing.map((m) => `${m.id} ("${m.missing ?? m.name}")`).join(', '));
    }
    if (board.chart) {
      const shapeOf = (id: string) => board.pins.find((pin) => pin.id === id)?.socket;
      const rows = board.links.map(([a, b]) => {
        const [lead, socket] = shapeOf(a) ? [b, a] : [a, b];
        return `${colourOf(lead)} -> ${shapeOf(socket)}`;
      });
      console.log('Hook-up chart open:', rows.join(', '));
    }
    if (s.connecting.cards) {
      console.log('Strung photo pairs:', JSON.stringify(s.connecting.strung ?? []));
      const telling = (s.connecting as unknown as { telling?: { lines?: string[] } }).telling;
      if (telling?.lines) {
        console.log('Story told:', telling.lines.join(' / '));
      }
      console.log('Deduction board: tie related PHOTOS together (photo-to-photo), then run tell-story once all photos are strung.');
      console.log('Use: tie <photoA> <photoB> | tell-story | retry-board | close-board');
    } else {
      if (board.check === 'end') {
        const strung = board.strung ?? [];
        console.log('Tied so far:', strung.length === 0 ? '(nothing)' : strung.map((pair) => pair.join(' + ')).join(', '));
        console.log('Nothing is judged until everything is tied.');
      } else {
        console.log('Tied:', board.tied.length, '/', board.links.length);
      }
      console.log('Use: tie <pinA> <pinB>   OR   close-board');
    }
    return;
  }

  // Active compose (dream song)
  if (s.composing) {
    console.log('\n[ACTIVE SONG COMPOSER]');
    const memory = (id: string) => `${id} ("${content.knowledge[id]?.memory?.name ?? id}")`;
    console.log(`In the songbook: ${s.composing.picks.length ? s.composing.picks.map(memory).join(', ') : '(nothing)'}; it takes ${s.composing.need}.`);
    console.log('Memories here:', s.composing.candidates.map(memory).join(', '));
    console.log('Use: compose <id1> <id2> <id3>');
    return;
  }

  // Active prompt
  if (s.prompting) {
    console.log(`\n[PROMPT]: ${s.prompting.text}`);
    s.prompting.options.forEach((o, i) => console.log(`  ${i + 1}. ${o.text}`));
    console.log('Use: choose <number>');
    return;
  }

  // Active conversation
  if (s.talking) {
    const chId = s.talking;
    const chName = nameOf(content, s, chId);
    console.log(`\n[IN CONVERSATION WITH: ${chName} (${chId})]`);
    if (p.lastTurn) {
      if (p.lastTurn.line && !turned) console.log(`  [${chName}]: ${withBandName(p.lastTurn.line, s.bandName)}`);
      const { over, choices } = buildUiChoices(content, s, chId, p.lastTurn);
      if (over) {
        console.log('  (Conversation ended. Run: leave)');
      } else {
        console.log('  Options:');
        choices.forEach((c, i) => {
          const tag =
            c.kind === 'show-option'
              ? ` [${c.mark}]`
              : c.kind === 'leave'
                ? ' [leave]'
                : c.kind === 'offer'
                  ? ` [${c.offer.kind}]`
                  : c.kind === 'join-face'
                    ? ' [deal]'
                    : '';
          console.log(`    ${i + 1}. ${c.text}${tag}`);
        });
      }
    }
    console.log(
      p.mode === 'ai'
        ? '  Use: say "<your message>" | pick <num> | show <item-id> | leave'
        : '  Use: pick <num> | show <item-id> | leave',
    );
    return;
  }

  // Visible hotspots
  const visible = (room?.hotspots ?? []).filter((h) => isPresent(content, s, h) && !isScenery(h));
  console.log('\nHotspots:');
  for (const h of visible) {
    const label = hotspotName(content, s, h);
    console.log(`  - ${h.id}: ${h.verb ?? 'Interact'} "${label}"`);
  }

  if (s.selected) console.log(`\nIn hand: ${content.items[s.selected]?.name ?? s.selected} (act <hotspot> uses it there; use ${s.selected} again puts it away)`);

  // Unlocked worlds (e.g. street, dream, online)
  const unlockedWorlds = content.worlds.filter((w) => isUnlocked(content, s, w));
  if (unlockedWorlds.length > 1) {
    console.log('\nWorlds:', unlockedWorlds.map((w) => `${w.name} [${w.id}]`).join(', '), '(use: world <id>)');
  }

  // Inventory & Act 2 status
  console.log(
    '\nInventory:',
    s.inventory.carried.length === 0
      ? '(empty)'
      : s.inventory.carried.map((id) => `${content.items[id]?.name ?? id} [${id}]`).join(', '),
  );
  if (s.stats.money !== undefined) console.log(`Money: ${s.stats.money} Punds`);
  if (s.week) {
    console.log(
      `Week: ${s.week}, Day: ${s.day ?? 1}${s.bandName ? `, Band: "${s.bandName}"` : ''}${s.band?.length ? `, Members: ${s.band.map((m) => `${m.character}(${m.instrument})`).join(', ')}` : ''}`,
    );
  }

  // The game shows its finale and credits over the room, which can still be explored.
  const finale = completedFinalAct({ content, state: s });
  if (finale) {
    const ending = ENDINGS[finale.id];
    console.log(`\n=== THE END${ending ? ` · ${ending.headline}` : ''} (the credits roll) ===`);
    if (ending) console.log(`${ending.subtitle}\n${ending.epilogue}`);
  }

  // Goals
  const act = content.acts.find((a) => a.id === s.act);
  const goals = act ? goalTree(act).filter((placed) => isGoalOpen(s, placed)) : [];
  console.log(`\nOpen Goals:${goals.length === 0 ? ' (none)' : ''}`);
  for (const { goal: g } of goals) {
    console.log(`  - ${withBandName(g.name, s.bandName)}`);
  }
}

function loadChatsForDir(contentDir: string, content: LoadedContent): () => Promise<WrittenChats> {
  const root = resolveContentRoot(contentDir);
  const chatsPath = path.join(root, 'chats.json');
  return async () => {
    const shipped = await loadWrittenChats();
    const baseChats: WrittenChats = fs.existsSync(chatsPath)
      ? (JSON.parse(fs.readFileSync(chatsPath, 'utf8')) as WrittenChats)
      : shipped;
    return content.chats ? overlayChats(baseChats, content.chats) : baseChats;
  };
}

function makeBackend(content: LoadedContent, contentDir: string, apiBase: string, p: Persisted) {
  const session = new GameSession(content, p.state, { save: async () => {} });
  const online = new BackendDialogue({
    game: null,
    base: apiBase,
    headers: (): Record<string, string> => (p.token ? { Authorization: `Bearer ${p.token}` } : {}),
  });
  const askedMap = new Map<string, Set<string>>(
    Object.entries(p.askedOffline ?? {}).map(([k, v]) => [k, new Set(v)]),
  );
  const offeredMap = new Map<string, readonly ChatTopic[]>(Object.entries(p.offeredOffline ?? {}));
  const chats = writtenChats(
    session,
    online,
    () => p.mode === 'offline',
    loadChatsForDir(contentDir, content),
    askedMap,
    offeredMap,
  );
  const syncAsked = () => {
    p.askedOffline = Object.fromEntries([...askedMap.entries()].map(([k, v]) => [k, [...v]]));
    p.offeredOffline = Object.fromEntries(offeredMap);
  };
  return { session, online, chats, syncAsked };
}

/** The player left a conversation by this command. */
let left = false;

/** A turn of a conversation was asked for by this command. */
let turned = false;

async function doDialogueTurn(
  content: LoadedContent,
  contentDir: string,
  apiBase: string,
  p: Persisted,
  character: string,
  reply: string | null,
  showing?: string,
  fired?: string,
  said?: string,
): Promise<void> {
  turned = true;
  const { chats, syncAsked } = makeBackend(content, contentDir, apiBase, p);
  const oq = openQuestions(content, p.state).map((q) => q.id);
  const cq = closedQuestions(content, p.state).map((q) => q.id);
  const og = openGoals(content, p.state);
  const hw = helpsWith(content, p.state, character);
  const hh = helpsHere(content, p.state);
  const facts = gameFacts(content, p.state, oq, cq, {
    open: og,
    helps: hw,
    here: hh,
    character,
  });
  const plan = promptPlan(content, p.state, character, facts, answers(content, p.state, character));
  if (plan) facts.plan = plan;

  const turn = await chats.turn(character, reply, p.state.inventory.carried, facts, showing, fired, said, p.state.improv?.stay === true);
  syncAsked();
  p.lastTurn = turn;
  if (!turn) return;

  // The character's line comes before what it sets off.
  if (turn.line) console.log(`  [${called(content, character)}]: ${withBandName(turn.line, p.state.bandName)}`);

  // Apply any fired triggers or deals returned by AI or offline backend
  const firedList = Array.isArray(turn.fired) ? turn.fired : turn.fired ? [turn.fired] : [];
  for (const trigId of firedList) {
    let cmdToRun: Command;
    if (trigId.startsWith('reveal:')) {
      cmdToRun = { type: 'offer', character, deal: trigId.slice(7), action: 'reveal' };
    } else if (trigId.startsWith('give:')) {
      const choice = turn.choices?.[trigId];
      cmdToRun = {
        type: 'offer',
        character,
        deal: trigId.slice(5),
        action: 'give',
        ...(choice ? { choice } : {}),
      };
    } else {
      cmdToRun = { type: 'trigger', character, trigger: trigId };
    }
    const res = runCommand(content, p.state, cmdToRun);
    p.state = res.state;
    const evLines = formatEvents(content, res.events);
    if (evLines.length) console.log(evLines.join('\n'));
  }
  if (turn.line) {
    const res = runCommand(content, p.state, { type: 'heard', line: turn.line });
    p.state = res.state;
  }
  const { over } = buildUiChoices(content, p.state, character, turn);
  if (over && p.state.talking) {
    console.log('  (Conversation over.)');
    const res = runCommand(content, p.state, { type: 'leave' });
    p.state = res.state;
  }
}

/** Holds a carried item up to the character, as the browser's Show tray does. */
async function showItem(content: LoadedContent, opts: CliOptions, p: Persisted, character: string, item: string, text?: string) {
  const res = runCommand(content, p.state, { type: 'show', character, item });
  p.state = res.state;
  const answered = res.events.some((e) => e.type === 'itemShown' && e.fired.length > 0);
  if (!answered && offers(content, p.state, character).some((o) => o.kind === 'show' && o.item === item)) {
    // What its own button does, as in the browser.
    const used = runCommand(content, p.state, { type: 'offer', character, item });
    p.state = used.state;
    p.lastTurn = null;
    print(content, used.events);
    return;
  }
  // With the AI, its own line for it is the answer.
  const spoken = (e: GameEvent) => Number(e.type === 'itemShown');
  print(content, p.mode === 'ai' ? res.events.filter((e) => !spoken(e)) : [...res.events].sort((a, b) => spoken(b) - spoken(a)));
  if (p.state.talking !== character) return;
  const shown = res.events.find((e) => e.type === 'itemShown');
  const fired = shown?.type === 'itemShown' ? backendFiredId(shown.fired) : undefined;
  const name = content.items[item]?.name ?? item;
  await doDialogueTurn(content, opts.contentDir, opts.apiBase, p, character, p.mode === 'ai' ? (text ?? null) : null, name, fired);
}

/** Saves the game and prints where it stands, first opening any conversation the command led into. */
async function finish(content: LoadedContent, opts: CliOptions, p: Persisted) {
  if (!happened.some((e) => e.type !== 'saved') && !turned && !left) console.log('  (Nothing happens.)');
  if (happened.some((e) => e.type === 'sat' && e.who === undefined)) console.log('  (You sit or lie down there.)');
  const started = happened.findLast((e) => e.type === 'conversationStarted');
  if (p.state.talking && started?.type === 'conversationStarted' && started.character === p.state.talking && !turned) {
    const lead = happened.findLast((e) => e.type === 'said' && (e.to === p.state.talking || e.by === p.state.talking));
    const line = lead?.type === 'said' ? lead.line : undefined;
    const mine = line !== undefined && lead?.type === 'said' && lead.by === 'player';
    const item = started.item === undefined ? undefined : content.items[started.item];
    await doDialogueTurn(
      content,
      opts.contentDir,
      opts.apiBase,
      p,
      p.state.talking,
      mine && !item ? line : null,
      item?.name,
      undefined,
      mine ? undefined : line,
    );
    // Without the AI the cat says why the item does nothing here, as in the browser.
    if (item?.noUse && p.mode === 'offline') console.log(`  [Paws]: ${item.noUse}`);
  }
  savePersisted(opts.stateFile, p);
  describeRoom(content, p);
}

function printHelp() {
  console.log(`Punland CLI Playtest Harness

Usage:
  npx tsx scripts/playtest-cli.ts [flags] <command> [args...]

Flags:
  --content <dir>   Content directory (default: frontend/src/content)
  --state <file>    State JSON path (default: $TMPDIR/punland-playtest-state.json)
  --api <url>       Backend API URL for AI mode (default: http://127.0.0.1:8787)
  --ai              Enable AI mode on reset (equivalent to \`reset ai\`)

Commands:
  reset [offline|ai] [act]    Start a fresh game (defaults to offline, Act 1)
  look                        Show current room, hotspots, inventory, goals, or active chat
  act <hotspot-id>            Interact with a hotspot (Look at / Go in / Pick up / Talk to)
  walk | run                  Walk or run to the far side of the room (a click or a double click on the floor)
  use <item-id>               Use or inspect an inventory item
  use <item-id> on <target>   Use an item on a hotspot OR another inventory item
  wait [minutes]              Let time pass where you are (townsfolk come and go)
  map | phone-map             Open the street or world map
  world <world-id>            Switch to an unlocked world (e.g. street, dream, online)
  say <text>                  Say something in the active conversation (AI mode)
  pick <num>                  Pick numbered option in active conversation
  show <item-id>              Show an item in active conversation
  leave                       Leave active conversation
  tie <pinA> <pinB>           Tie two pins/photos on an active puzzle board
  tell-story                  Tell the story on a completed deduction board
  retry-board                 Reset strings on a deduction board
  close-board                 Close active puzzle board
  choose <num>                Choose option in an active prompt or scripted choice
  compose <id1> <id2> <id3>   Weave 3 memories into a song in the Dream world
  name-band <name>            Submit a band name when prompted
  dismiss-week                Dismiss the week results screen
  close-ranking               Close the ranking board`);
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const [cmd, ...args] = opts.positional;

  if (!cmd || cmd === 'help' || cmd === '--help' || cmd === '-h') {
    printHelp();
    return;
  }

  const content = loadContentFromDir(opts.contentDir);

  if (cmd === 'reset') {
    let mode: 'offline' | 'ai' = opts.aiFlag ? 'ai' : 'offline';
    let actArg: string | undefined;
    if (args[0] === 'ai' || args[0] === 'offline') {
      mode = args[0];
      actArg = args[1];
    } else {
      actArg = args[0];
    }
    const token = mode === 'ai' ? await getTestToken(opts.apiBase, `playtest-act${actArg ?? '1'}-${Date.now()}`) : null;
    let state: GameState;
    if (actArg) {
      const started = startState(content, { act: actArg });
      if ('problem' in started) throw new Error(started.problem);
      state = started.state;
    } else {
      state = newGame(content);
    }
    const began = runCommand(content, state, { type: 'begin', opening: true });
    state = began.state;
    const p: Persisted = { mode, token, state, lastTurn: null, chatLog: [], askedOffline: {} };
    const lines = formatEvents(content, began.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  const p = loadPersisted(opts.stateFile);
  current = p.state;

  // What the browser wouldn't let the player do now is said, not ignored.
  const s = p.state;
  const busy = s.talking
    ? 'in a conversation: pick, show or leave'
    : s.choosing || s.prompting
      ? 'being asked something: choose <number>'
      : s.connecting || s.board || s.namingBand || s.weekClosing
        ? 'looking at something else: see `look`'
        : undefined;
  if (busy && ['act', 'use', 'map', 'phone-map', 'world', 'wait', 'walk', 'run'].includes(cmd)) throw new Error(`You are ${busy}.`);

  if (cmd === 'wait') {
    // Time passes: townsfolk come and go.
    const minutes = Math.min(Number(args[0] ?? 1) || 1, 30);
    const passed: GameEvent[] = [];
    for (let i = 0; i < minutes * 60; i++) {
      const res = runCommand(content, p.state, { type: 'tick', dtMs: 1000 });
      p.state = res.state;
      passed.push(...res.events);
    }
    const lines = formatEvents(content, passed);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'look') {
    describeRoom(content, p);
    return;
  }

  if (cmd === 'act') {
    const target = args[0];
    if (!target) throw new Error('Usage: act <hotspot-id>');
    if (!content.rooms[p.state.room]?.hotspots.some((h) => h.id === target && isPresent(content, p.state, h) && !isScenery(h))) {
      throw new Error(`There is no "${target}" here.`);
    }
    const res = runCommand(content, p.state, { type: 'activate', hotspot: target });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'walk' || cmd === 'run') {
    // The far side: where one stands to reach the hotspot farthest from here.
    const from = p.state.at ?? content.rooms[p.state.room]!.start;
    const away = (to: typeof from) => Math.hypot(to.x - from.x, to.y - from.y);
    const spots = content.rooms[p.state.room]!.hotspots.filter((h) => isPresent(content, p.state, h)).map((h) => h.walkTo);
    const to = spots.reduce((far, spot) => (away(spot) > away(far) ? spot : far), from);
    const res = runCommand(content, p.state, { type: 'walk', to, ...(cmd === 'run' && { run: true }) });
    p.state = res.state;
    console.log(cmd === 'run' ? '  (Paws runs to the far side.)' : '  (Paws walks to the far side.)');
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'map' || cmd === 'phone-map') {
    const roomWorld = content.rooms[p.state.room]?.world;
    const inOnline = Boolean(roomWorld && roomWorld !== 'street');
    const res = runCommand(
      content,
      p.state,
      inOnline || cmd === 'phone-map' ? { type: 'openWorldMap' } : { type: 'useItem', item: 'map' },
    );
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'use') {
    const item = args[0];
    if (!item) throw new Error('Usage: use <item-id> [on <target>]');
    if (args[1] === 'on' && args[2]) {
      const target = args[2];
      if (!p.state.inventory.carried.includes(item)) throw new Error(`Not carrying "${item}".`);
      if (
        !p.state.inventory.carried.includes(target) &&
        !content.rooms[p.state.room]?.hotspots.some((h) => h.id === target && isPresent(content, p.state, h) && !isScenery(h))
      ) {
        throw new Error(`There is no "${target}" here or in the bag.`);
      }
      if (p.state.inventory.carried.includes(target)) {
        const res = runCommand(content, p.state, { type: 'combine', item, on: target });
        p.state = res.state;
        const lines = formatEvents(content, res.events);
        console.log(lines.length ? lines.join('\n') : "  (Those two don't go together.)");
      } else {
        const sel = p.state.selected === item ? { state: p.state, events: [] } : runCommand(content, p.state, { type: 'select', item });
        const act = runCommand(content, sel.state, { type: 'activate', hotspot: target });
        p.state = act.state;
        const lines = formatEvents(content, [...sel.events, ...act.events]);
        if (lines.length) console.log(lines.join('\n'));
      }
    } else if (item === 'recipe-card' && p.state.inventory.carried.includes('recipe-card')) {
      console.log("  [Inspecting Chef's recipe card]:");
      console.log('    HERB OMELETTE');
      console.log('    1 FRESH EGG');
      console.log('    FRESH HERBS');
      console.log('    BUTTER');
      console.log('    MILK');
      console.log('    WHISK IN BOWL - COOK ON STOVE');
    } else {
      const res = runCommand(content, p.state, { type: 'useItem', item });
      p.state = res.state;
      const lines = formatEvents(content, res.events);
      if (lines.length) console.log(lines.join('\n'));
    }
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'say') {
    if (!p.state.talking) throw new Error('Not in a conversation.');
    const text = args.join(' ');
    await doDialogueTurn(content, opts.contentDir, opts.apiBase, p, p.state.talking, text);
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'pick') {
    if (!p.state.talking || !p.lastTurn) throw new Error('Not in a conversation.');
    const ch = p.state.talking;
    const { choices } = buildUiChoices(content, p.state, ch, p.lastTurn);
    const idx = Number(args[0]) - 1;
    const choice = choices[idx];
    if (!choice) throw new Error(`Invalid option number ${args[0]}`);
    if (choice.kind === 'leave') {
      const res = runCommand(content, p.state, { type: 'leave' });
      p.state = res.state;
      p.lastTurn = null;
    } else if (choice.kind === 'show-option') {
      await showItem(content, opts, p, ch, choice.item, choice.replyText);
    } else if (choice.kind === 'offer') {
      const o = choice.offer;
      let offerCmd: Command;
      if (o.kind === 'show') offerCmd = { type: 'offer', character: ch, item: o.item };
      else if (o.kind === 'hint') offerCmd = { type: 'offer', character: ch, hint: o.target };
      else if (o.kind === 'deal') {
        offerCmd = {
          type: 'offer',
          character: ch,
          deal: o.deal,
          action: o.action,
          ...(o.choice !== undefined ? { choice: o.choice } : {}),
        };
      } else {
        offerCmd = { type: 'offer', character: ch, trigger: o.trigger };
      }
      const res = runCommand(content, p.state, offerCmd);
      p.state = res.state;
      const lines = formatEvents(content, res.events);
      if (lines.length) console.log(lines.join('\n'));
      if (o.kind !== 'hint' && p.state.talking) {
        const left = runCommand(content, p.state, { type: 'leave' });
        p.state = left.state;
        p.lastTurn = null;
      }
    } else if (choice.kind === 'join-face') {
      const o = choice.offer;
      if (o.kind === 'deal' && (o.action === 'reveal' || o.action === 'ask')) {
        if (o.action === 'reveal') {
          const rev = runCommand(content, p.state, {
            type: 'trigger',
            character: ch,
            trigger: `${DEAL_REVEAL_PREFIX}${o.deal}`,
          });
          p.state = rev.state;
          const lines = formatEvents(content, rev.events);
          if (lines.length) console.log(lines.join('\n'));
        }
        if (p.state.talking) {
          await doDialogueTurn(content, opts.contentDir, opts.apiBase, p, ch, 'Will you join my band?');
        }
      } else if (o.kind === 'deal') {
        const res = runCommand(content, p.state, {
          type: 'offer',
          character: ch,
          deal: o.deal,
          action: o.action,
          ...(o.choice !== undefined ? { choice: o.choice } : {}),
        });
        p.state = res.state;
        const lines = formatEvents(content, res.events);
        if (lines.length) console.log(lines.join('\n'));
        if (p.state.talking) {
          const left = runCommand(content, p.state, { type: 'leave' });
          p.state = left.state;
          p.lastTurn = null;
        }
      }
    } else {
      await doDialogueTurn(content, opts.contentDir, opts.apiBase, p, ch, choice.replyText);
    }
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'show') {
    if (!p.state.talking) throw new Error('Not in a conversation.');
    const item = args[0];
    if (!item) throw new Error('Usage: show <item-id>');
    const ch = p.state.talking;
    if (!p.state.inventory.carried.includes(item)) throw new Error(`Not carrying ${item}.`);
    await showItem(content, opts, p, ch, item);
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'leave') {
    if (p.state.talking) {
      left = true;
      const res = runCommand(content, p.state, { type: 'leave' });
      p.state = res.state;
      p.lastTurn = null;
      const lines = formatEvents(content, res.events);
      if (lines.length) console.log(lines.join('\n'));
    }
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'tie') {
    const a = args[0];
    const b = args[1];
    if (!a || !b) throw new Error('Usage: tie <pinA> <pinB>');
    const res = runCommand(content, p.state, { type: 'tieString', a, b });
    const board = p.state.connecting;
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    // The board's own lines, which the browser says over it.
    if (res.events.some((e) => e.type === 'stringSnapped')) {
      console.log(`  (It comes undone.)${board?.onWrong ? `\n  [Paws]: ${board.onWrong}` : ''}`);
    } else if (board?.onRight && (p.state.connecting?.solved || (!board.check && res.events.some((e) => e.type === 'stringTied')))) {
      console.log(`  [Paws]: ${board.onRight}`);
    } else if (res.events.length === 0) {
      console.log(`  (No such pair: ${a}, ${b})`);
    }
    if (p.state.connecting?.solved) {
      const done = runCommand(content, p.state, { type: 'closeStrings' });
      p.state = done.state;
      const dlines = formatEvents(content, done.events);
      if (dlines.length) console.log(dlines.join('\n'));
    }
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'close-board') {
    const res = runCommand(content, p.state, { type: 'closeStrings' });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'choose') {
    const idx = Number(args[0]) - 1;
    const command: Command = (p.state as unknown as Record<string, unknown>).choosing
      ? { type: 'choose', option: idx }
      : { type: 'answer', option: idx };
    const res = runCommand(content, p.state, command);
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'world') {
    const wid = args[0];
    if (!wid) throw new Error('Usage: world <world-id>');
    const res = runCommand(content, p.state, { type: 'enterWorld', world: wid });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'name-band') {
    const name = args.join(' ');
    const res = runCommand(content, p.state, { type: 'setBandName', name });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'dismiss-week') {
    const res = runCommand(content, p.state, { type: 'dismissWeekResults' });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'close-ranking') {
    const res = runCommand(content, p.state, { type: 'closeBoard' });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'tell-story') {
    const board = p.state.connecting;
    const loose = board?.pins.filter((pin) => !(board.strung ?? []).some((pair) => pair.includes(pin.id))) ?? [];
    if (board?.cards && loose.length) throw new Error(`Not strung yet: ${loose.map((pin) => pin.name).join(', ')}.`);
    const res = runCommand(content, p.state, { type: 'tellStory' });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'retry-board') {
    const res = runCommand(content, p.state, { type: 'retryStrings' });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  if (cmd === 'compose') {
    const picks = args;
    const composing = p.state.composing;
    if (!composing) throw new Error('No song to write here.');
    const strange = picks.find((id) => !composing.candidates.includes(id));
    if (strange !== undefined) throw new Error(`There is no memory "${strange}" here.`);
    if (picks.length !== composing.need || new Set(picks).size !== picks.length) {
      throw new Error(`The songbook takes ${composing.need} different memories.`);
    }
    const allEvents: GameEvent[] = [];
    for (const mem of picks) {
      const step = runCommand(content, p.state, { type: 'songPick', memory: mem });
      p.state = step.state;
      allEvents.push(...step.events);
    }
    const req = allEvents.find((e) => e.type === 'songRequested');
    if (req && req.type === 'songRequested') {
      const fin = runCommand(content, p.state, { type: 'songComposed', lines: null });
      p.state = fin.state;
      allEvents.push(...fin.events);
    }
    const lines = formatEvents(content, allEvents);
    if (lines.length) console.log(lines.join('\n'));
    await finish(content, opts, p);
    return;
  }

  throw new Error(`Unknown command: ${cmd}`);
}

main().catch((err: unknown) => {
  console.error('ERROR:', err instanceof Error ? err.message : String(err));
  process.exit(1);
});
