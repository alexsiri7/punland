import type { Goal, GoalIcon } from '../../domain';

const SVG = 'http://www.w3.org/2000/svg';

/**
 * Crisp 24×24 stroke-only SVG paths matching Punland's indie-dusk icon language
 * (`FLAG`, `CHEVRON` in progress.ts, `EYE` in reveal.ts): 1.75 px round stroke, no fills.
 */
export const GOAL_ICON_PATHS: Readonly<Record<GoalIcon, string>> = {
  flag: 'M6 21V3M6 4h11l-3 4 3 4H6',
  star: 'M12 3l2.7 5.5 6.1.9-4.4 4.3 1 6.1L12 16.9 6.6 19.8l1-6.1-4.4-4.3 6.1-.9z',
  music: 'M9 18V6l11-2v12M9 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0ZM20 16a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0Z',
  guitar: 'M11.5 12.5l6-6M16.5 5.5l2 2M18 4l2 2M11.8 12.2a4.3 4.3 0 1 0 0 6.1 4.3 4.3 0 0 0 0-6.1ZM8.8 15.2h.01',
  stage: 'M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3ZM6 10v1a6 6 0 0 0 12 0v-1M12 17v4M8 21h8',
  band: 'M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM3 20v-1a5 5 0 0 1 10 0v1M16.5 10.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5ZM15 14.5a4.5 4.5 0 0 1 6 4.2V20',
  map: 'M12 21s-6-5.7-6-10.5a6 6 0 1 1 12 0C18 15.3 12 21 12 21ZM12 12.5a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z',
  chat: 'M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v7a2.5 2.5 0 0 1-2.5 2.5H10l-4.5 3.5V16H6.5A2.5 2.5 0 0 1 4 13.5v-7Z',
  ask: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM9.5 9.5a2.5 2.5 0 1 1 3.7 2.2c-.8.4-1.2 1-1.2 1.8V14M12 17.5h.01',
  gear: 'M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.1-3.1a5.5 5.5 0 0 1-7.4 7.4l-6.6 6.6a2 2 0 0 1-2.8-2.8l6.6-6.6a5.5 5.5 0 0 1 7.4-7.4l-3.3 3.3Z',
  key: 'M8 15a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM11.5 11H21M18 11v3M21 11v2',
  clue: 'M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13ZM15.5 15.5L21 21',
  online: 'M7 3h10a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM11 18h2',
  ticket: 'M3 8a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-2a2 2 0 0 0 0-4V8ZM10 6v12',
  heart: 'M12 20s-7.5-4.7-7.5-10.2A4.3 4.3 0 0 1 12 6.8a4.3 4.3 0 0 1 7.5 3C19.5 15.3 12 20 12 20Z',
};

const MATCHERS: readonly (readonly [RegExp, GoalIcon])[] = [
  [/\b(guitar|string|mend(?:ed)?)\b/, 'guitar'],
  [/\b(detectiv\w*|crime|investigat\w*|suspect|motive|case|corkboard|board|clear[- ]?name|clear my name|clue|follow the cheese)\b/, 'clue'],
  [/\b(online|social media|scroll|page|photo|viral|feed|phone|follower)\b/, 'online'],
  [/\b(pass(?:es)?|ticket|approval)\b/, 'ticket'],
  [/\b(get[- ]?together|romance|heart|love)\b/, 'heart'],
  [/\b(keys?|rent|flat|address|lives?[- ]?here|rescue)\b/, 'key'],
  [/\b(ask[- ]?around|find out where)\b/, 'ask'],
  [/\b(headline|top[- ]?charts?|punland charts|become[- ]?star|star[- ]?act|become a star|fame)\b/, 'star'],
  [/\b(interview\w*|question[- ]?band|convince|talk\b|meet[- ]?crows|tell the song master|goodnight|sit with)\b/, 'chat'],
  [/\b(recruit|name[- ]?band|band name|into the band|band[- ]?record)\b/, 'band'],
  [/\b(rehears\w*|set perfect|song\w*|lyric\w*|compose|music)\b/, 'music'],
  [/\b(stage|show|gig|slot|sing\b|jingle|studio|bowl)\b/, 'stage'],
  [/\b(chore\w*|amp\w*|clean|cook\w*|omelette|cheese|job|hired?|close up|help[- ]?close|errand)\b/, 'gear'],
  [/\b(arrive|arrival|go[- ]?crows|go to|find the way|reach[- ]?crows|leave[- ]?home|map|travel)\b/, 'map'],
];

/**
 * Picks a cohesive visual icon for a goal: uses explicit `goal.icon` when authored in content,
 * falling back to deterministic semantic matching on the goal's id and name.
 */
export function goalIconOf(goal: Pick<Goal, 'id' | 'name' | 'icon'>): GoalIcon {
  if (goal.icon !== undefined) return goal.icon;
  const text = `${goal.id} ${goal.name}`.toLowerCase();
  for (const [pattern, icon] of MATCHERS) {
    if (pattern.test(text)) return icon;
  }
  return 'flag';
}

/** Creates an accessible decorative 24×24 inline SVG icon for the goals panel. */
export function createGoalIcon(doc: Document, name: GoalIcon, className = 'goals-icon'): SVGSVGElement {
  const svg = doc.createElementNS(SVG, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', className);
  svg.dataset.icon = name;
  const path = doc.createElementNS(SVG, 'path');
  path.setAttribute('d', GOAL_ICON_PATHS[name]);
  svg.append(path);
  return svg;
}

/** Updates an existing goal icon SVG in place (e.g. the collapsed header icon). */
export function setGoalIcon(svg: SVGSVGElement, name: GoalIcon): void {
  if (svg.dataset.icon === name) return;
  svg.dataset.icon = name;
  const path = svg.querySelector('path');
  if (path) path.setAttribute('d', GOAL_ICON_PATHS[name]);
}
