import {
  ARTICLE_HEADLINE,
  ARTICLE_SUBTITLE,
  evaluateArticleChecklist,
} from '../../domain';
import type { Session } from '../session';

const SVG = 'http://www.w3.org/2000/svg';

export interface ArticleView {
  readonly element: HTMLElement;
  /** Whether Billy's chewed magazine clipping is open: the room behind it takes no input. */
  open(): boolean;
}

/**
 * Billy Gruff's chewed magazine clipping overlay ("4 WAYS TO TOP THE PUNLAND CHARTS").
 * Renders the 4 double-meaning Act 2 checklist items evaluated by `evaluateArticleChecklist`,
 * with hand-drawn checkboxes and pun/grind margin notes.
 * Closes via Close button, backdrop click, or Escape.
 */
export function createArticleView(
  doc: Document,
  session: Session,
  on?: { click?: () => void },
): ArticleView {
  const element = doc.createElement('div');
  element.className = 'article-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');

  const sheet = doc.createElement('article');
  sheet.className = 'article-clipping';

  const masthead = doc.createElement('header');
  masthead.className = 'article-header';

  const kicker = doc.createElement('p');
  kicker.className = 'article-subtitle';
  kicker.textContent = ARTICLE_SUBTITLE;

  const title = doc.createElement('h2');
  title.className = 'article-title';
  title.id = 'article-title';
  title.textContent = ARTICLE_HEADLINE;
  element.setAttribute('aria-labelledby', title.id);

  masthead.append(kicker, title);

  const list = doc.createElement('ol');
  list.className = 'article-list';

  const footer = doc.createElement('footer');
  footer.className = 'article-footer';

  const tally = doc.createElement('p');
  tally.className = 'article-tally';

  const close = doc.createElement('button');
  close.type = 'button';
  close.className = 'article-close';
  close.textContent = 'Close';

  footer.append(tally, close);
  sheet.append(masthead, list, footer);
  element.append(sheet);

  const shut = () => {
    if (!session.state.article) return;
    on?.click?.();
    session.dispatch({ type: 'closeArticle' });
  };

  close.addEventListener('click', shut);
  // Clicking the dimmed backdrop outside the clipping dismisses it cleanly.
  element.addEventListener('click', (event) => {
    event.stopPropagation();
    if (event.target === element) shut();
  });
  element.addEventListener('pointerdown', (event) => event.stopPropagation());

  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      shut();
    },
    true,
  );

  const render = () => {
    if (!session.state.article) {
      element.hidden = true;
      list.replaceChildren();
      return;
    }

    const items = evaluateArticleChecklist(session.content, session.state);
    const doneCount = items.filter((item) => item.checked).length;

    list.replaceChildren(
      ...items.map((item) => {
        const li = doc.createElement('li');
        li.className = 'article-item';
        li.dataset.itemId = item.id;
        li.dataset.checked = String(item.checked);
        li.dataset.completion = item.completion;
        if (item.checked) li.classList.add('is-checked');

        const row = doc.createElement('div');
        row.className = 'article-item-row';

        const check = createHandDrawnCheckbox(doc, item.checked);

        const body = doc.createElement('div');
        body.className = 'article-item-body';

        const heading = doc.createElement('div');
        heading.className = 'article-item-heading';

        const text = doc.createElement('span');
        text.className = 'article-item-text';
        text.textContent = `${item.number}. ${item.text}`;

        const tag = doc.createElement('span');
        tag.className = 'article-item-stat';
        tag.textContent = item.statLabel;

        heading.append(text, tag);
        body.append(heading);

        if (item.note !== null) {
          const note = doc.createElement('p');
          note.className = 'article-item-note';
          note.dataset.kind = item.completion;
          note.textContent = item.note;
          body.append(note);
        }

        row.append(check, body);
        li.append(row);
        return li;
      }),
    );

    tally.textContent = `${doneCount} of ${items.length} checked`;

    const opening = element.hidden;
    element.hidden = false;
    if (opening) close.focus();
  };

  session.subscribe((event) => {
    if (
      event.type === 'articleShown' ||
      event.type === 'articleClosed' ||
      (session.state.article !== undefined && (event.type === 'statChanged' || event.type === 'saved'))
    ) {
      render();
    }
  });

  render();

  return { element, open: () => !element.hidden };
}

function createHandDrawnCheckbox(doc: Document, checked: boolean): SVGSVGElement {
  const svg = doc.createElementNS(SVG, 'svg');
  svg.setAttribute('viewBox', '0 0 28 28');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', 'article-checkbox');

  const box = doc.createElementNS(SVG, 'path');
  box.setAttribute('class', 'article-checkbox-box');
  // Slightly imperfect hand-drawn square outline.
  box.setAttribute('d', 'M4.5 5.2 L22.8 4.4 L23.5 23.1 L5.1 23.6 Z');
  svg.append(box);

  if (checked) {
    const tick = doc.createElementNS(SVG, 'path');
    tick.setAttribute('class', 'article-checkbox-tick');
    tick.setAttribute('d', 'M7.2 14.8 L12.4 19.8 L22.5 7.4');
    svg.append(tick);
  }

  return svg;
}
