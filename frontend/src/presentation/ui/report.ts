/**
 * Dev mode's report box (scenes spec, "Reporting from the dev site"): the screenshot taken when
 * Report was pressed, a box for what is wrong, and Send. What sends it, and where, is the app's
 * (app/report.ts); this is only the box.
 */

export const REPORT_MAX = 4000;

/**
 * The game as the player sees it: the canvas's picture (`scene`, a data URL) with the UI over it
 * painted on top, each shown element's background and its own text where it stands. A sketch of
 * the DOM, not a pixel copy, but it shows the chat drawer, speech and panels as they were. Answers
 * the scene alone where the page can't draw (no 2D canvas).
 */
export async function composeShot(container: HTMLElement, canvas: HTMLCanvasElement, scene: string): Promise<string> {
  const doc = container.ownerDocument;
  const view = doc.defaultView;
  const box = container.getBoundingClientRect();
  if (!view || box.width < 1 || box.height < 1) return scene;
  const scale = Math.min(2, view.devicePixelRatio || 1);
  const out = doc.createElement('canvas');
  out.width = Math.round(box.width * scale);
  out.height = Math.round(box.height * scale);
  const g = out.getContext('2d');
  if (!g) return scene;
  g.scale(scale, scale);
  const image = await loaded(doc, scene);
  if (image) {
    const at = canvas.getBoundingClientRect();
    g.drawImage(image, at.left - box.left, at.top - box.top, at.width, at.height);
  }
  const shown = (el: Element): boolean => {
    if (el === canvas || el.closest('canvas, svg, .report, [hidden]')) return false;
    // Hidden by an ancestor's opacity too, where the browser can tell.
    const check = (el as Element & { checkVisibility?(o: object): boolean }).checkVisibility;
    if (check && !check.call(el, { checkOpacity: true, checkVisibilityCSS: true })) return false;
    const style = view.getComputedStyle(el);
    return style.display !== 'none' && style.visibility !== 'hidden' && Number(style.opacity) !== 0;
  };
  // Backgrounds first, in the page's order, then the text over them.
  for (const el of container.querySelectorAll<HTMLElement>('*')) {
    if (!shown(el)) continue;
    const style = view.getComputedStyle(el);
    if (transparent(style.backgroundColor)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    g.fillStyle = style.backgroundColor;
    g.fillRect(r.left - box.left, r.top - box.top, r.width, r.height);
  }
  // Each run of text where the browser laid it out: its line boxes, from a Range over it.
  const walker = doc.createTreeWalker(container, NodeFilter.SHOW_TEXT);
  const range = doc.createRange();
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const parent = node.parentElement;
    const words = (node.textContent ?? '').replace(/\s+/g, ' ').trim();
    if (!parent || words === '' || !shown(parent)) continue;
    range.selectNodeContents(node);
    const lines = [...range.getClientRects()].filter((r) => r.width >= 1 && r.height >= 1);
    if (lines.length === 0) continue;
    paintText(g, view.getComputedStyle(parent), transformed(words, view.getComputedStyle(parent).textTransform), lines, box);
  }
  // What is typed in a box, or its placeholder.
  for (const field of container.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>('input, textarea')) {
    if (!shown(field) || (field instanceof HTMLInputElement && field.type !== 'text')) continue;
    const style = view.getComputedStyle(field);
    const words = field.value || field.placeholder;
    const r = field.getBoundingClientRect();
    if (!words || r.width < 1) continue;
    const pad = { left: parseFloat(style.paddingLeft) || 0, top: parseFloat(style.paddingTop) || 0 };
    const line = new DOMRect(r.left + pad.left, r.top + pad.top, r.width - 2 * pad.left, parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.3);
    g.globalAlpha = field.value ? 1 : 0.5;
    paintText(g, style, words, [line], box);
    g.globalAlpha = 1;
  }
  return out.toDataURL('image/jpeg', 0.85);
}

const transparent = (color: string): boolean => color === '' || color === 'transparent' || /rgba\([^)]*,\s*0\)$/.test(color);

function transformed(text: string, how: string): string {
  if (how === 'uppercase') return text.toUpperCase();
  if (how === 'lowercase') return text.toLowerCase();
  if (how === 'capitalize') return text.replace(/\b\w/g, (c) => c.toUpperCase());
  return text;
}

/** Text in its own font and colour, its words shared out over the line boxes the browser gave it. */
function paintText(g: CanvasRenderingContext2D, style: CSSStyleDeclaration, text: string, lines: readonly DOMRect[], box: DOMRect): void {
  g.fillStyle = style.color;
  g.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const spacing = parseFloat(style.letterSpacing);
  if ('letterSpacing' in g) (g as { letterSpacing: string }).letterSpacing = Number.isFinite(spacing) ? `${spacing}px` : '0px';
  g.textBaseline = 'middle';
  const words = text.split(' ');
  let next = 0;
  lines.forEach((r, i) => {
    let line = '';
    if (i === lines.length - 1) line = words.slice(next).join(' ');
    else {
      while (next < words.length) {
        const more = line ? `${line} ${words[next]}` : words[next]!;
        if (line && g.measureText(more).width > r.width + 2) break;
        line = more;
        next += 1;
      }
    }
    if (line) g.fillText(line, r.left - box.left, r.top - box.top + r.height / 2);
  });
}

function loaded(doc: Document, src: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const image = doc.createElement('img');
    image.onload = () => resolve(image);
    image.onerror = () => resolve(null);
    image.src = src;
  });
}

/**
 * Opens the report box over `host`: the screenshot, what is wrong, Send and Cancel. `send` answers
 * null once the report is kept, or why not, which the box shows; it closes once sent.
 */
export function openReport(
  host: HTMLElement,
  options: {
    screenshot: string | null;
    /** Where the player is, in a line: shown under the picture. */
    where: string;
    send(text: string, withScreenshot: boolean): Promise<string | null>;
  },
): { readonly element: HTMLElement; close(): void } {
  const doc = host.ownerDocument;
  host.querySelector(':scope > .report')?.remove();
  const box = doc.createElement('section');
  box.className = 'report';
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-label', 'Report');
  const title = doc.createElement('h2');
  title.textContent = 'Report';
  box.append(title);
  let shot: HTMLLabelElement | null = null;
  const keep = doc.createElement('input');
  keep.type = 'checkbox';
  keep.checked = options.screenshot !== null;
  if (options.screenshot) {
    const picture = doc.createElement('img');
    picture.className = 'report-shot';
    picture.alt = 'The game when Report was pressed';
    picture.src = options.screenshot;
    shot = doc.createElement('label');
    shot.className = 'report-keep';
    shot.append(keep, ' Send the screenshot');
    box.append(picture, shot);
  }
  if (options.where) {
    const where = doc.createElement('p');
    where.className = 'report-where';
    where.textContent = options.where;
    box.append(where);
  }
  const label = doc.createElement('label');
  label.className = 'report-label';
  label.textContent = "What's wrong?";
  const text = doc.createElement('textarea');
  text.className = 'report-text';
  text.maxLength = REPORT_MAX;
  text.rows = 4;
  text.placeholder = 'What happened, and what you expected';
  label.append(text);
  const status = doc.createElement('p');
  status.className = 'report-status';
  status.setAttribute('role', 'status');
  const actions = doc.createElement('div');
  actions.className = 'report-actions';
  const send = doc.createElement('button');
  send.type = 'button';
  send.className = 'report-send';
  send.textContent = 'Send to Annie';
  const cancel = doc.createElement('button');
  cancel.type = 'button';
  cancel.className = 'report-cancel';
  cancel.textContent = 'Cancel';
  actions.append(send, cancel);
  box.append(label, status, actions);

  const close = () => box.remove();
  cancel.addEventListener('click', close);
  // The game's keys (Escape leaves a chat, letters pick verbs) stay out of the box while typing.
  box.addEventListener('keydown', (e) => {
    e.stopPropagation();
    if (e.key === 'Escape') close();
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) send.click();
  });
  box.addEventListener('pointerdown', (e) => e.stopPropagation());
  box.addEventListener('click', (e) => e.stopPropagation());
  send.addEventListener('click', () => {
    const words = text.value.trim();
    if (words === '' && !keep.checked) {
      status.textContent = 'Write what is wrong, or send the screenshot.';
      return;
    }
    send.disabled = true;
    status.textContent = 'Sending…';
    void options.send(words, keep.checked).then((problem) => {
      if (problem === null) {
        status.textContent = 'Sent to Annie.';
        box.classList.add('sent');
        setTimeout(close, 900);
      } else {
        status.textContent = problem;
        send.disabled = false;
      }
    });
  });
  host.append(box);
  text.focus();
  return { element: box, close };
}
