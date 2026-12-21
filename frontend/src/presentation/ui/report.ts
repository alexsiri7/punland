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
  for (const el of container.querySelectorAll<HTMLElement>('*')) {
    if (el === canvas || el.closest('canvas, svg, .report')) continue;
    const style = view.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) continue;
    if (el.closest('[hidden]')) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const x = r.left - box.left;
    const y = r.top - box.top;
    if (!transparent(style.backgroundColor)) {
      g.fillStyle = style.backgroundColor;
      g.fillRect(x, y, r.width, r.height);
    }
    const text = ownText(el);
    if (!text) continue;
    g.fillStyle = style.color;
    g.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    g.textBaseline = 'top';
    const size = parseFloat(style.fontSize) || 14;
    const lineHeight = parseFloat(style.lineHeight) || size * 1.25;
    const left = x + (parseFloat(style.paddingLeft) || 0);
    const width = Math.max(size, r.width - (parseFloat(style.paddingLeft) || 0) - (parseFloat(style.paddingRight) || 0));
    let top = y + (parseFloat(style.paddingTop) || 0);
    for (const line of wrap(g, text, width)) {
      if (top > y + r.height) break;
      g.fillText(line, left, top);
      top += lineHeight;
    }
  }
  return out.toDataURL('image/jpeg', 0.85);
}

const transparent = (color: string) => color === '' || color === 'transparent' || /rgba\([^)]*,\s*0\)$/.test(color);

/** The element's own text, not its children's: each element paints its own. */
function ownText(el: HTMLElement): string {
  if (el instanceof HTMLTextAreaElement || el instanceof HTMLInputElement) return el.value;
  let text = '';
  for (const node of el.childNodes) if (node.nodeType === 3) text += node.textContent ?? '';
  return text.replace(/\s+/g, ' ').trim();
}

function wrap(g: CanvasRenderingContext2D, text: string, width: number): string[] {
  const lines: string[] = [];
  let line = '';
  for (const word of text.split(' ')) {
    const next = line ? `${line} ${word}` : word;
    if (line && g.measureText(next).width > width) {
      lines.push(line);
      line = word;
    } else line = next;
  }
  if (line) lines.push(line);
  return lines;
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
