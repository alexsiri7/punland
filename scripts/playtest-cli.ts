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
 *   npx tsx scripts/playtest-cli.ts ask broken-guitar
 */

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { readContent } from '../frontend/src/content/validate.ts';
import {
  type Command,
  DEAL_REVEAL_PREFIX,
  type DialogueTurn,
  type GameEvent,
  type GameState,
  type Offer,
  type WrittenChats,
  gameFacts,
  newGame,
  withBandName,
} from '../frontend/src/domain/index.ts';
import {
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
import { offerText, suggested } from '../frontend/src/presentation/ui/dialogue.ts';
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
}

function resolveContentRoot(dir: string): string {
  const nested = path.join(dir, 'content');
  if (fs.existsSync(path.join(nested, 'acts.json'))) {
    return nested;
  }
  return dir;
}

function loadContentFromDir(dir: string) {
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
        files[rel] = JSON.parse(fs.readFileSync(full, 'utf8'));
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

type LoadedContent = ReturnType<typeof loadContentFromDir>;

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

function runCommand(
  content: LoadedContent,
  state: GameState,
  command: Command,
): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let step = apply(content, state, command);
  events.push(...step.events);
  let guard = 0;
  while (guard++ < 500) {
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
      const who = ev.by === 'player' ? 'Paws' : (content.characters[ev.by]?.name ?? ev.by);
      lines.push(`  [${who}]: ${ev.line}`);
    } else if (ev.type === 'itemAdded' || ev.type === 'pickedUp') {
      const name = content.items[ev.item]?.name ?? ev.item;
      lines.push(`  (+ Received item: ${name} [${ev.item}])`);
    } else if (ev.type === 'itemRemoved') {
      const name = content.items[ev.item]?.name ?? ev.item;
      lines.push(`  (- Used/removed item: ${name} [${ev.item}])`);
    } else if (ev.type === 'goalReached') {
      lines.push(`  (★ Goal reached: ${ev.goal})`);
    } else if (ev.type === 'actStarted') {
      lines.push(`  (=== ACT STARTED: ${ev.act} ===)`);
    } else if (ev.type === 'roomChanged') {
      const r = content.rooms[ev.room];
      lines.push(`  (-> Moved to: ${r?.place?.name ?? ev.room} [${ev.room}])`);
    }
  }
  return lines;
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
  const offered =
    reason && !(reason === 'scripted' && turn.ended)
      ? allOffers.filter(
          (o) => reason !== 'scripted' || o.kind !== 'say' || !turn.options.some((opt) => opt.text === o.text),
        )
      : [];
  const over = Boolean(turn.ended && offered.length === 0);
  if (over) return { over: true, choices: [] };

  const choiceByTag = new Map<string, UiChoice>();
  let seq = 0;
  const tagChoice = (choice: UiChoice): string => {
    const id = `c${seq++}`;
    choiceByTag.set(id, choice);
    return id;
  };

  type Sugg = readonly [string, () => void, (string | undefined)?, ('aside' | 'hint' | 'opener' | undefined)?];
  const makeSugg = (
    choice: UiChoice,
    mark?: string,
    kind?: 'aside' | 'hint' | 'opener',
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
    if (opt.leave === true && !s.stay) {
      return makeSugg({ kind: 'leave', text: sub(opt.text), mark: 'Leave' }, 'Leave');
    }
    return makeSugg(
      { kind: 'reply', text: sub(opt.text), replyText: opt.text },
      undefined,
      opt.aside ? 'aside' : opt.opener ? 'opener' : undefined,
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

  const sRec = s as unknown as Record<string, unknown>;

  // Active band-name prompt
  if (sRec.namingBand) {
    console.log('\n[BAND NAME PROMPT]');
    console.log('Use: name-band <Your Band Name>');
    return;
  }

  // Active week results screen
  const wr = sRec.weekResults as Array<{ seen?: boolean }> | { seen?: boolean } | undefined;
  const unseenWeek = Array.isArray(wr) ? wr.find((w) => !w.seen) : (wr && !wr.seen ? wr : null);
  if (unseenWeek) {
    console.log('\n[WEEK RESULTS]', JSON.stringify(unseenWeek));
    console.log('Use: dismiss-week');
    return;
  }

  // Active scripted conversation choice
  const choosing = sRec.choosing as { conversation: string; node: string } | undefined;
  if (choosing) {
    const conv = (content.conversations as Record<string, { nodes?: Record<string, { options?: unknown[]; choices?: unknown[] }> }> | undefined)?.[choosing.conversation];
    const node = conv?.nodes?.[choosing.node];
    console.log(`\n[CONVERSATION CHOICE: ${choosing.conversation} / ${choosing.node}]`);
    const opts = (node?.options ?? node?.choices ?? []) as Array<{ text?: string; label?: string }>;
    opts.forEach((o, i) => console.log(`  ${i + 1}. ${o.text ?? o.label ?? JSON.stringify(o)}`));
    console.log('Use: choose <number>');
    return;
  }

  // Active ranking board
  const board = sRec.board;
  if (board) {
    console.log('\n[RANKING BOARD]', JSON.stringify(board));
    console.log('Use: close-ranking');
    return;
  }

  // Active string board / puzzle
  if (s.connecting) {
    console.log('\n[ACTIVE PUZZLE BOARD]');
    console.log(
      'Photos/Pins:',
      s.connecting.pins
        .map((pin) => {
          const extra = pin as unknown as { colour?: string; shape?: string };
          return `${pin.id} ("${pin.name}"${extra.colour ? `, ${extra.colour}` : ''}${extra.shape ? `, shape: ${extra.shape}` : ''})`;
        })
        .join(', '),
    );
    const missing = (s.connecting as unknown as { missing?: Array<{ id: string; missing?: string; name?: string }> }).missing;
    if (missing?.length) {
      console.log('Missing slots (still need to find):', missing.map((m) => `${m.id} ("${m.missing ?? m.name}")`).join(', '));
    }
    if (s.connecting.chart) {
      console.log('Hook-up chart open: red -> triangle, yellow -> circle, green -> square, violet -> star');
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
      console.log('Tied:', s.connecting.tied.length, '/', s.connecting.links.length);
      console.log('Use: tie <pinA> <pinB>   OR   close-board');
    }
    return;
  }

  // Active compose (dream song)
  if (s.composing) {
    console.log('\n[ACTIVE SONG COMPOSER]');
    const need = (s.composing as unknown as { count?: number }).count ?? 3;
    console.log('Memories mode:', Boolean(s.composing.memories), 'Need:', need);
    console.log(
      'Known memories:',
      (s.known ?? [])
        .filter((k) => content.knowledge[k]?.memory)
        .map((k) => `${k} ("${content.knowledge[k]?.memory?.name}")`)
        .join(', '),
    );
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
    const chName = content.characters[chId]?.name ?? chId;
    console.log(`\n[IN CONVERSATION WITH: ${chName} (${chId})]`);
    if (p.lastTurn) {
      if (p.lastTurn.line) console.log(`  [${chName}]: ${withBandName(p.lastTurn.line, s.bandName)}`);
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
  const visible = (room?.hotspots ?? []).filter((h) => isPresent(content, s, h));
  console.log('\nHotspots:');
  for (const h of visible) {
    let label = h.name ?? h.id;
    if (h.names) {
      for (const n of h.names) {
        if (isPresent(content, s, { presentWhen: n.when } as Parameters<typeof isPresent>[2])) {
          label = n.name;
          break;
        }
      }
    }
    console.log(`  - ${h.id}: ${h.verb ?? 'Interact'} "${label}"`);
  }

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

  // Goals
  const goals = openGoals(content, s);
  console.log('\nOpen Goals:');
  for (const g of goals) {
    console.log(`  - [${g.id}] ${g.name}`);
  }
}

function loadChatsForDir(contentDir: string, content: LoadedContent): () => Promise<WrittenChats> {
  const root = resolveContentRoot(contentDir);
  const chatsPath = path.join(root, 'chats.json');
  const openersPath = path.join(root, 'openers.json');
  return async () => {
    const shipped = await loadWrittenChats();
    const baseChats: WrittenChats = fs.existsSync(chatsPath)
      ? {
          ...(JSON.parse(fs.readFileSync(chatsPath, 'utf8')) as WrittenChats),
          openers: fs.existsSync(openersPath)
            ? (JSON.parse(fs.readFileSync(openersPath, 'utf8')) as WrittenChats['openers'])
            : shipped.openers,
        }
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
  const chats = writtenChats(
    session,
    online,
    () => p.mode === 'offline',
    loadChatsForDir(contentDir, content),
    askedMap,
  );
  const syncAsked = () => {
    p.askedOffline = Object.fromEntries([...askedMap.entries()].map(([k, v]) => [k, [...v]]));
  };
  return { session, online, chats, syncAsked };
}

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

  const turn = await chats.turn(character, reply, p.state.inventory.carried, facts, showing, fired, said, p.state.stay);
  syncAsked();
  p.lastTurn = turn;
  if (!turn) return;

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
    const res = runCommand(content, p.state, { type: 'leave' });
    p.state = res.state;
  }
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
  use <item-id>               Use or inspect an inventory item
  use <item-id> on <target>   Use an item on a hotspot OR another inventory item
  map | phone-map             Open the street or world map
  world <world-id>            Switch to an unlocked world (e.g. street, dream, online)
  say <text>                  Say something in the active conversation (AI mode)
  pick <num>                  Pick numbered option in active conversation
  show <item-id>              Show an item in active conversation
  ask <question-id>           Ask a story question in active conversation (offline mode)
  say-offer <num>             Pick a story action button in active conversation
  deal <num> [choice]         Accept/trigger a deal button in active conversation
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
    if (p.state.talking) {
      const lead = began.events.find((e) => e.type === 'said' && e.to === p.state.talking);
      await doDialogueTurn(
        content,
        opts.contentDir,
        opts.apiBase,
        p,
        p.state.talking,
        null,
        undefined,
        undefined,
        lead && lead.type === 'said' ? lead.line : undefined,
      );
    }
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  const p = loadPersisted(opts.stateFile);

  if (cmd === 'look') {
    describeRoom(content, p);
    return;
  }

  if (cmd === 'act') {
    const target = args[0];
    if (!target) throw new Error('Usage: act <hotspot-id>');
    const res = runCommand(content, p.state, { type: 'activate', hotspot: target });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    if (p.state.talking) {
      const lead = res.events.find((e) => e.type === 'said' && e.by === p.state.talking);
      await doDialogueTurn(
        content,
        opts.contentDir,
        opts.apiBase,
        p,
        p.state.talking,
        null,
        undefined,
        undefined,
        lead && lead.type === 'said' ? lead.line : undefined,
      );
    }
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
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
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'use') {
    const item = args[0];
    if (!item) throw new Error('Usage: use <item-id> [on <target>]');
    if (args[1] === 'on' && args[2]) {
      const target = args[2];
      if (p.state.inventory.carried.includes(target)) {
        const res = runCommand(content, p.state, { type: 'combine', item, on: target });
        p.state = res.state;
        const lines = formatEvents(content, res.events);
        if (lines.length) console.log(lines.join('\n'));
      } else {
        const sel = runCommand(content, p.state, { type: 'select', item });
        const act = runCommand(content, sel.state, { type: 'activate', hotspot: target });
        p.state = act.state;
        const lines = formatEvents(content, [...sel.events, ...act.events]);
        if (lines.length) console.log(lines.join('\n'));
        if (p.state.talking) {
          const lead = act.events.find((e) => e.type === 'said' && e.by === p.state.talking);
          await doDialogueTurn(
            content,
            opts.contentDir,
            opts.apiBase,
            p,
            p.state.talking,
            null,
            undefined,
            undefined,
            lead && lead.type === 'said' ? lead.line : undefined,
          );
        }
      }
    } else if (item === 'recipe-card' && p.state.inventory.carried.includes('recipe-card')) {
      console.log("  [Inspecting Chef's recipe card]:");
      console.log('    HERB OMELETTE');
      console.log('    [ ] 1 FRESH EGG');
      console.log('    [ ] FRESH HERBS');
      console.log('    [ ] BUTTER');
      console.log('    [ ] MILK');
      console.log('    WHISK IN BOWL - COOK ON STOVE');
    } else {
      const res = runCommand(content, p.state, { type: 'useItem', item });
      p.state = res.state;
      const lines = formatEvents(content, res.events);
      if (lines.length) console.log(lines.join('\n'));
    }
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'say') {
    if (!p.state.talking) throw new Error('Not in a conversation.');
    const text = args.join(' ');
    await doDialogueTurn(content, opts.contentDir, opts.apiBase, p, p.state.talking, text);
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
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
      const itemName = content.items[choice.item]?.name ?? choice.item;
      const off = runCommand(content, p.state, { type: 'offer', character: ch, item: choice.item });
      p.state = off.state;
      const lines = formatEvents(content, off.events);
      if (lines.length) console.log(lines.join('\n'));
      if (p.state.talking) {
        await doDialogueTurn(content, opts.contentDir, opts.apiBase, p, ch, choice.replyText, itemName);
      }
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
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'show') {
    if (!p.state.talking) throw new Error('Not in a conversation.');
    const item = args[0];
    if (!item) throw new Error('Usage: show <item-id>');
    const ch = p.state.talking;
    const itemName = content.items[item]?.name ?? item;
    const res = runCommand(content, p.state, { type: 'offer', character: ch, item });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    if (p.mode === 'ai' && p.state.talking) {
      await doDialogueTurn(content, opts.contentDir, opts.apiBase, p, ch, `Here, look at this (${itemName}).`, itemName);
    }
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'ask') {
    if (!p.state.talking) throw new Error('Not in a conversation.');
    const triggerOrHint = args[0];
    if (!triggerOrHint) throw new Error('Usage: ask <trigger-or-hint-id>');
    const ch = p.state.talking;
    const res = runCommand(content, p.state, { type: 'offer', character: ch, trigger: triggerOrHint });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'say-offer') {
    if (!p.state.talking) throw new Error('Not in a conversation.');
    const ch = p.state.talking;
    const offs = offers(content, p.state, ch);
    const idx = Number(args[0]) - 1;
    const off = offs[idx];
    if (!off || off.kind !== 'say') throw new Error(`Invalid say-offer ${args[0]}`);
    const res = runCommand(content, p.state, { type: 'trigger', character: ch, trigger: off.trigger });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'leave') {
    if (p.state.talking) {
      const res = runCommand(content, p.state, { type: 'leave' });
      p.state = res.state;
      p.lastTurn = null;
      const lines = formatEvents(content, res.events);
      if (lines.length) console.log(lines.join('\n'));
    }
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'tie') {
    const a = args[0];
    const b = args[1];
    if (!a || !b) throw new Error('Usage: tie <pinA> <pinB>');
    const res = runCommand(content, p.state, { type: 'tieString', a, b });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    if (p.state.connecting?.solved) {
      const done = runCommand(content, p.state, { type: 'closeStrings' });
      p.state = done.state;
      const dlines = formatEvents(content, done.events);
      if (dlines.length) console.log(dlines.join('\n'));
    }
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'close-board') {
    const res = runCommand(content, p.state, { type: 'closeStrings' });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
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
    if (p.state.talking) {
      const lead = res.events.find((e) => e.type === 'said' && e.by === p.state.talking);
      await doDialogueTurn(
        content,
        opts.contentDir,
        opts.apiBase,
        p,
        p.state.talking,
        null,
        undefined,
        undefined,
        lead && lead.type === 'said' ? lead.line : undefined,
      );
    }
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'world') {
    const wid = args[0];
    if (!wid) throw new Error('Usage: world <world-id>');
    const res = runCommand(content, p.state, { type: 'enterWorld', world: wid });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'name-band') {
    const name = args.join(' ');
    const res = runCommand(content, p.state, { type: 'setBandName', name });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'dismiss-week') {
    const res = runCommand(content, p.state, { type: 'dismissWeekResults' });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'close-ranking') {
    const res = runCommand(content, p.state, { type: 'closeBoard' });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'deal') {
    if (!p.state.talking) throw new Error('Not in a conversation.');
    const ch = p.state.talking;
    const offs = offers(content, p.state, ch);
    const idx = Number(args[0]) - 1;
    const off = offs[idx];
    if (!off || off.kind !== 'deal') throw new Error(`Invalid deal offer ${args[0]}`);
    const choices = (off as unknown as { choices?: string[] }).choices;
    const choice = args[1] ?? choices?.[0];
    const res = runCommand(content, p.state, {
      type: 'offer',
      character: ch,
      deal: off.deal,
      action: off.action,
      ...(choice ? { choice } : {}),
    });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'tell-story') {
    const res = runCommand(content, p.state, { type: 'tellStory' });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'retry-board') {
    const res = runCommand(content, p.state, { type: 'retryStrings' });
    p.state = res.state;
    const lines = formatEvents(content, res.events);
    if (lines.length) console.log(lines.join('\n'));
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  if (cmd === 'compose') {
    const picks = args;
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
    savePersisted(opts.stateFile, p);
    describeRoom(content, p);
    return;
  }

  throw new Error(`Unknown command: ${cmd}`);
}

main().catch((err: unknown) => {
  console.error('ERROR:', err instanceof Error ? err.message : String(err));
  process.exit(1);
});
