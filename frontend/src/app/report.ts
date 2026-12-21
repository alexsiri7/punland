import { type Content, type GameState, toSave } from '../domain';
import type { Renderer } from '../presentation/renderer';
import { type ChatLine, composeShot, openReport } from '../presentation/ui';
import { ANNIE_ORIGIN } from './annie';
import type { AnnieRef } from './chatEdits';

/**
 * Reporting something while playtesting (scenes spec, "Dev mode", "Reporting from the dev site",
 * Alex 2026-12-21): on the dev site, playing a game from Annie, the dev column's Report button takes
 * a screenshot of the game as it is, then asks what is wrong. The report goes to the Annie project
 * the game is played from, with where the player is, the chat open with its lines, the dev log and
 * a save to play it again from, where an agent watching Annie's reports picks it up.
 */

/** The dev log's tail that goes along: enough to see what led here, well inside Annie's limit. */
export const LOG_TAIL = 60_000;

/** The chat open when the report was started: whom with, and its lines so far. */
export interface OpenChat {
  readonly character: string;
  readonly lines: readonly ChatLine[];
}

/** Where the player is, for the report's context: Annie lists reports by `room`, `act` and `chat.character`. */
export function reportContext(
  game: { content: Content; state: GameState },
  chat: OpenChat | null,
  page: { href: string; userAgent: string; width: number; height: number },
  log: { sessionId: string; markdown: string } | null,
  now: Date = new Date(),
): Record<string, unknown> {
  const { state, content } = game;
  return {
    at: now.toISOString(),
    act: state.act,
    room: state.room,
    ...(state.day !== undefined && { day: state.day }),
    items: state.inventory.carried,
    ...(chat && { chat: { character: chat.character, lines: chat.lines } }),
    url: withoutSecrets(page.href),
    screen: { w: page.width, h: page.height },
    ua: page.userAgent,
    ...(log && { session: log.sessionId, log: log.markdown.length > LOG_TAIL ? `…${log.markdown.slice(-LOG_TAIL)}` : log.markdown }),
    save: toSave(state, content),
  };
}

/** The address with no token in its fragment: a report never carries the dev site's Annie token. */
export function withoutSecrets(href: string): string {
  try {
    const url = new URL(href);
    const params = new URLSearchParams(url.hash.replace(/^#/, ''));
    params.delete('token');
    url.hash = params.toString();
    return url.href;
  } catch {
    return '';
  }
}

/** A data URL's bytes as a Blob, for the multipart body; null for anything that isn't one. */
export function dataUrlBlob(dataUrl: string): Blob | null {
  const match = /^data:([^;,]+);base64,(.*)$/.exec(dataUrl);
  if (!match) return null;
  const bytes = Uint8Array.from(atob(match[2]!), (c) => c.charCodeAt(0));
  return new Blob([bytes], { type: match[1]! });
}

/** Sends a report to the Annie project; answers null when Annie keeps it, or why not. */
export async function sendReport(
  annie: AnnieRef,
  report: { text: string; context: Record<string, unknown>; screenshot: string | null },
  fetch: typeof globalThis.fetch = globalThis.fetch.bind(globalThis),
): Promise<string | null> {
  const form = new FormData();
  form.set('text', report.text);
  form.set('context', JSON.stringify(report.context));
  const shot = report.screenshot ? dataUrlBlob(report.screenshot) : null;
  if (shot) form.set('file', shot, 'screenshot.jpg');
  let res: Response;
  try {
    res = await fetch(`${ANNIE_ORIGIN}/api/projects/${encodeURIComponent(annie.project)}/game/reports`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${annie.token}` },
      body: form,
    });
  } catch {
    return 'Not sent: Annie could not be reached.';
  }
  if (res.ok) return null;
  if (res.status === 401 || res.status === 403)
    return "Not sent: this browser's Annie token can't send reports. Connect it again from Annie (the game's Dev site page), then try again.";
  const body: unknown = await res.json().catch(() => null);
  const error = typeof body === 'object' && body !== null && typeof (body as { error?: unknown }).error === 'string' ? (body as { error: string }).error : '';
  return `Not sent: ${error || `Annie answered ${res.status}`}.`;
}

/**
 * The dev column's Report button: pressed, it takes the screenshot first, the game as it is with
 * the UI painted over it, then opens the report box, whose Send goes to Annie.
 */
export function reportButton(
  doc: Document,
  options: {
    annie: AnnieRef;
    renderer: Pick<Renderer, 'canvas' | 'screenshot'>;
    container: HTMLElement;
    game(): { content: Content; state: GameState };
    chat(): OpenChat | null;
    log?: { readonly sessionId: string; markdown(): string } | undefined;
  },
): HTMLButtonElement {
  const button = doc.createElement('button');
  button.type = 'button';
  button.className = 'dev-log-btn dev-report';
  button.textContent = 'Report';
  button.title = 'Report something: a screenshot and what is wrong, sent to Annie';
  button.addEventListener('click', () => {
    void (async () => {
      const scene = options.renderer.screenshot?.() ?? null;
      const screenshot = scene ? await composeShot(options.container, options.renderer.canvas(), scene).catch(() => scene) : null;
      const game = options.game();
      const chat = options.chat();
      const view = doc.defaultView;
      const context = reportContext(
        game,
        chat,
        { href: view?.location.href ?? '', userAgent: view?.navigator.userAgent ?? '', width: view?.innerWidth ?? 0, height: view?.innerHeight ?? 0 },
        options.log ? { sessionId: options.log.sessionId, markdown: options.log.markdown() } : null,
      );
      const where = [game.state.room, chat ? `talking to ${chat.character}` : null].filter(Boolean).join(', ');
      openReport(doc.body, {
        screenshot,
        where,
        send: (text, withScreenshot) => sendReport(options.annie, { text, context, screenshot: withScreenshot ? screenshot : null }),
      });
    })();
  });
  return button;
}
