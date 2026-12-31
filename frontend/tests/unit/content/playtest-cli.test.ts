// @vitest-environment node
import { cpSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { loadContent } from '../../../src/content';
import { newGame, type PromptPlan } from '../../../src/domain';

// The playtest harness (scripts/playtest-cli.ts) in AI mode: the backend asks the model only for a
// turn that names what applies (dialogue spec, "A game that sends no plan").

const CLI = resolve('../scripts/playtest-cli.ts');

let folder: string;
const argv = process.argv;
beforeEach(() => {
  folder = mkdtempSync(join(tmpdir(), 'playtest-'));
});
afterEach(() => {
  process.argv = argv;
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  rmSync(folder, { recursive: true, force: true });
});

/** Annie's export of the story, as far as the harness reads it: its sheets are not under content/. */
function exported(): string {
  cpSync('src/content', join(folder, 'content'), { recursive: true });
  rmSync(join(folder, 'content/characters'), { recursive: true });
  return folder;
}

it.each([
  ['the built-in story', () => []],
  ["Annie's export", () => ['--content', exported()]],
])('sends the plan with a turn, playing %s', async (_story, flags: () => string[]) => {
  const state = newGame(loadContent());
  writeFileSync(join(folder, 'state.json'), JSON.stringify({ mode: 'ai', token: 't', state, lastTurn: null, chatLog: [], askedOffline: {} }));
  const turns: { state: { plan?: PromptPlan } }[] = [];
  vi.stubGlobal('fetch', async (_url: string, { body }: { body: string }) => {
    turns.push(JSON.parse(body));
    return Response.json({ line: 'Evening.', options: [{ text: 'Hi.' }], ended: false });
  });
  vi.spyOn(console, 'log').mockImplementation(() => {});
  process.argv = ['node', CLI, ...flags(), '--state', join(folder, 'state.json'), 'act', 'tina-turnip'];
  vi.resetModules();
  await import(/* @vite-ignore */ CLI);
  await vi.waitFor(() => expect(turns).toHaveLength(1), { timeout: 20_000 });
  expect(turns[0]!.state.plan).toBeDefined();
}, 30_000);
