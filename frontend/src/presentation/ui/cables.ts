import { CABLE_COLOURS, type CableColour, type SocketShape, type StringPin } from '../../domain';

/**
 * A `connect` board with `look: "cables"` (schema 1.78): a patch bay drawn in SVG instead of photos
 * on cork. The leads hang from a rail along the top, each a cable ending in a jack plug with its
 * name on a strip of tape; the sockets sit in the amps' front panels along the bottom, each marked
 * only with its painted shape. A plugged lead runs from its hook down into its socket; a wrong one
 * sparks and drops back. strings.ts drives it from the session's events, as it does the strings.
 *
 * Everything is in the board's own units, 160 x 90 (the board is 16:9), so it never stretches.
 */

/** The board's size in its own units. */
export const BAY = { width: 160, height: 90 } as const;
/** How long a socket's spark shows when a plug pops out, in ms (style.css's animation). */
export const SPARK_MS = 700;

const SVG = 'http://www.w3.org/2000/svg';
/** Where the leads hang from: the rail's height, and where a hanging plug's top is. */
const RAIL_Y = 7;
const HANG_Y = 33;
/** A plugged lead's plug, seen end on in its socket: its radius. */
const CAP_R = 2.9;
/** The amps' top, the sockets' shapes and the sockets themselves. */
const AMP_TOP = 52;
const SOCKET_Y = 66;
/** How far left of its socket a socket's shape is painted, clear of a cable coming down into it. */
const SHAPE_LEFT = 6.4;

/**
 * What a pin is called on a patch bay: a socket by the shape it shows ("Star socket"), since
 * its shape may be shuffled for the game; a lead by its name.
 */
export function pinLabel(pin: StringPin): string {
  return pin.socket ? `${pin.socket[0]!.toUpperCase()}${pin.socket.slice(1)} socket` : pin.name;
}

export interface Point {
  x: number;
  y: number;
}

/** Where each lead's hook is on the rail: spread evenly across the top, in the order given. */
export function hookPoints(count: number): Point[] {
  return Array.from({ length: count }, (_, i) => ({ x: 16 + ((i + 0.5) * 128) / Math.max(count, 1), y: RAIL_Y }));
}

/** Where the hook-up chart is pinned, beside the amps, when there is one (schema 1.79). */
export const CHART = { x: 127, y: 47, width: 27, height: 39 } as const;

/**
 * The amps along the bottom, and where each socket sits in them: up to three sockets in one amp,
 * more split between two, the sockets spread across each amp's panel in the order given. With a
 * chart the amps move left and narrow, leaving its place on the right.
 */
export function ampLayout(count: number, chart = false): { amps: { x: number; width: number }[]; sockets: Point[] } {
  const two = count > 3;
  const amps = chart
    ? two
      ? [
          { x: 6, width: 56 },
          { x: 65, width: 56 },
        ]
      : [{ x: 20, width: 88 }]
    : two
      ? [
          { x: 10, width: 68 },
          { x: 82, width: 68 },
        ]
      : [{ x: 36, width: 88 }];
  const sockets: Point[] = [];
  const first = two ? Math.ceil(count / 2) : count;
  amps.forEach((amp, a) => {
    const n = a === 0 ? first : count - first;
    // Room on the panel's right for the lights.
    const span = amp.width - 16;
    for (let i = 0; i < n; i++) sockets.push({ x: amp.x + 8 + ((i + 0.5) * (span - 4)) / n, y: SOCKET_Y });
  });
  return { amps, sockets };
}

/** A cable from a hook to a plug's top: hanging straight down, or sagging across into a socket. */
export function cablePath(hook: Point, plugTop: Point): string {
  if (Math.abs(plugTop.x - hook.x) < 0.01 && plugTop.y <= HANG_Y + 0.01) {
    return `M ${hook.x} ${hook.y} L ${plugTop.x} ${plugTop.y}`;
  }
  const drop = plugTop.y - hook.y;
  return `M ${hook.x} ${hook.y} C ${hook.x} ${hook.y + drop * 0.75} ${plugTop.x} ${plugTop.y - drop * 0.45} ${plugTop.x} ${plugTop.y}`;
}

/** A shape painted by a socket, centred on (0, 0), about 3.4 units across. */
export function shapePath(shape: SocketShape): string {
  const r = 2.3;
  const poly = (points: [number, number][]) => `M ${points.map(([x, y]) => `${x.toFixed(2)} ${y.toFixed(2)}`).join(' L ')} Z`;
  const around = (n: number, radius: (i: number) => number, turn = -Math.PI / 2) =>
    poly(Array.from({ length: n }, (_, i) => [Math.cos(turn + (i * 2 * Math.PI) / n) * radius(i), Math.sin(turn + (i * 2 * Math.PI) / n) * radius(i)]));
  switch (shape) {
    case 'triangle':
      return around(3, () => r * 1.15);
    case 'square':
      return poly([
        [-r * 0.85, -r * 0.85],
        [r * 0.85, -r * 0.85],
        [r * 0.85, r * 0.85],
        [-r * 0.85, r * 0.85],
      ]);
    case 'circle':
      return `M ${-r} 0 A ${r} ${r} 0 1 0 ${r} 0 A ${r} ${r} 0 1 0 ${-r} 0 Z`;
    case 'star':
      return around(10, (i) => (i % 2 === 0 ? r * 1.2 : r * 0.5));
    case 'diamond':
      return around(4, () => r * 1.15);
    case 'hexagon':
      return around(6, () => r);
  }
}

/** A spark's jagged burst, centred on (0, 0): long and short spikes all round. */
export function sparkPath(): string {
  const spikes = 9;
  const points = Array.from({ length: spikes * 2 }, (_, i) => {
    const radius = i % 2 === 1 ? 1.2 : [6.5, 4.2, 5.6, 3.6][(i / 2) % 4]!;
    const angle = -Math.PI / 2 + (i * Math.PI) / spikes;
    return `${(Math.cos(angle) * radius).toFixed(2)} ${(Math.sin(angle) * radius).toFixed(2)}`;
  });
  return `M ${points.join(' L ')} Z`;
}

export interface Cables {
  readonly element: SVGSVGElement;
  /** Each pin's target, a focusable button in the drawing, by pin id. */
  readonly targets: Map<string, SVGGElement>;
  /** Whether a pin is a socket (else it is a lead). */
  isSocket(id: string): boolean;
  /** A lead goes into a socket (either order). */
  plug(a: string, b: string): void;
  /** A lead comes out of its socket and hangs again (either order). */
  unplug(a: string, b: string): void;
  /** The plug sparks in the socket and drops back to hanging. */
  spark(a: string, b: string): void;
  /** Every lead in: the amps' lights come on. */
  solved(): void;
}

/** A lead's colour: its own `cable`, else the next in the palette by its place among the leads. */
export function cableOf(lead: StringPin, i: number): CableColour {
  return lead.cable ?? CABLE_COLOURS[i % CABLE_COLOURS.length]!;
}

/**
 * The patch bay for a board's pins, each pin's target calling `onPin` when clicked or pressed.
 * With `chart`, the board's links, the hook-up chart is pinned beside the amps: for each link, its
 * lead's colour in its socket's shape, and no words (schema 1.79).
 */
export function createCables(
  doc: Document,
  pins: readonly StringPin[],
  onPin: (id: string) => void,
  schedule: (f: () => void, ms: number) => unknown = (f, ms) => setTimeout(f, ms),
  chart?: readonly (readonly [string, string])[],
): Cables {
  const el = <K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number> = {}, ...classes: string[]) => {
    const node = doc.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
    if (classes.length > 0) node.classList.add(...classes);
    return node;
  };
  const svg = el('svg', { viewBox: `0 0 ${BAY.width} ${BAY.height}`, preserveAspectRatio: 'xMidYMid meet' }, 'cables');
  const leads = pins.filter((p) => !p.socket);
  const sockets = pins.filter((p) => p.socket);
  const hooks = new Map(leads.map((lead, i) => [lead.id, hookPoints(leads.length)[i]!] as const));
  const layout = ampLayout(sockets.length, chart !== undefined);
  const holes = new Map(sockets.map((socket, i) => [socket.id, layout.sockets[i]!] as const));
  const targets = new Map<string, SVGGElement>();
  const socketOf = new Map<string, string>();

  const target = (pin: StringPin, g: SVGGElement) => {
    g.setAttribute('role', 'button');
    g.setAttribute('tabindex', '0');
    g.setAttribute('aria-label', pinLabel(pin));
    g.setAttribute('aria-pressed', 'false');
    g.dataset.pin = pin.id;
    g.addEventListener('click', () => onPin(pin.id));
    g.addEventListener('keydown', (event) => {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      event.preventDefault();
      onPin(pin.id);
    });
    targets.set(pin.id, g);
  };

  // The back wall, the rail the leads hang from, and its hooks.
  svg.append(el('rect', { x: 0, y: 0, width: BAY.width, height: BAY.height }, 'cables-wall'));
  svg.append(el('rect', { x: 8, y: RAIL_Y - 2.4, width: 144, height: 2.4, rx: 0.6 }, 'cables-rail'));
  svg.append(el('rect', { x: 8, y: RAIL_Y - 2.4, width: 144, height: 0.7 }, 'cables-rail-lit'));
  for (const hook of hooks.values()) svg.append(el('circle', { cx: hook.x, cy: hook.y, r: 0.9 }, 'cables-hook'));
  // The floor the amps stand on.
  svg.append(el('rect', { x: 0, y: 86, width: BAY.width, height: 4 }, 'cables-floor'));

  // The amps: a lit top, a dark front, a control strip with the sockets and two lights, a grille.
  const lights: SVGCircleElement[] = [];
  for (const amp of layout.amps) {
    const g = el('g', {}, 'cables-amp');
    g.append(
      el('rect', { x: amp.x + 1.4, y: AMP_TOP + 1.4, width: amp.width, height: 86 - AMP_TOP }, 'cables-cast'),
      el('rect', { x: amp.x, y: AMP_TOP, width: amp.width, height: 86 - AMP_TOP, rx: 1 }, 'cables-amp-body'),
      el('rect', { x: amp.x, y: AMP_TOP, width: amp.width, height: 2.2, rx: 1 }, 'cables-amp-top'),
      el('rect', { x: amp.x + 2, y: AMP_TOP + 3.5, width: amp.width - 4, height: 20 }, 'cables-panel'),
      el('rect', { x: amp.x + 2, y: AMP_TOP + 25, width: amp.width - 4, height: 7 }, 'cables-grille'),
    );
    for (let x = amp.x + 4; x < amp.x + amp.width - 3; x += 2.2) {
      g.append(el('line', { x1: x, y1: AMP_TOP + 25.4, x2: x, y2: AMP_TOP + 31.6 }, 'cables-grille-line'));
    }
    const badge = el('text', { x: amp.x + amp.width / 2, y: AMP_TOP + 30.4, 'text-anchor': 'middle' }, 'cables-badge');
    badge.textContent = 'PUNAMP';
    g.append(el('rect', { x: amp.x + amp.width / 2 - 7, y: AMP_TOP + 26.6, width: 14, height: 4.6, rx: 0.5 }, 'cables-badge-plate'), badge);
    // Red light, green light.
    const red = el('circle', { cx: amp.x + amp.width - 7, cy: SOCKET_Y - 3, r: 1.1 }, 'cables-light', 'red');
    const green = el('circle', { cx: amp.x + amp.width - 7, cy: SOCKET_Y + 3, r: 1.1 }, 'cables-light', 'green');
    lights.push(red, green);
    g.append(red, green);
    svg.append(g);
  }

  // The sockets: a painted shape, and the hole under it.
  for (const pin of sockets) {
    const at = holes.get(pin.id)!;
    const g = el('g', {}, 'cables-socket');
    g.append(
      el('rect', { x: at.x - SHAPE_LEFT - 4, y: at.y - 5, width: SHAPE_LEFT + 8.5, height: 10 }, 'cables-hit'),
      el('path', { d: shapePath(pin.socket!), transform: `translate(${at.x - SHAPE_LEFT} ${at.y})` }, 'cables-shape'),
      el('circle', { cx: at.x, cy: at.y, r: 2.7 }, 'cables-jack'),
      el('circle', { cx: at.x - 0.4, cy: at.y - 0.4, r: 2.1 }, 'cables-jack-lit'),
      el('circle', { cx: at.x, cy: at.y, r: 1.3 }, 'cables-hole'),
    );
    target(pin, g);
    svg.append(g);
  }

  // The leads, in front of everything: a cable from the hook, the plug, the name on tape.
  const colourOf = new Map(leads.map((lead, i) => [lead.id, cableOf(lead, i)] as const));
  if (chart) svg.append(hookUp(chart));
  const parts = new Map<string, { g: SVGGElement; cable: SVGPathElement; plug: SVGGElement; tape: SVGGElement }>();
  leads.forEach((pin, i) => {
    let part: { g: SVGGElement; cable: SVGPathElement; plug: SVGGElement; tape: SVGGElement };
    const hook = hooks.get(pin.id)!;
    const g = el('g', {}, 'cables-lead', `cable-${colourOf.get(pin.id)!}`);
    // Each sways on its hook a little out of step with the others.
    g.style.transformOrigin = `${hook.x}px ${hook.y}px`;
    g.style.animationDelay = `${-i * 0.7}s`;
    const cable = el('path', {}, 'cables-cable');
    const plug = el('g', {}, 'cables-plug');
    const label = pin.name.toUpperCase();
    const tapeWidth = label.length * 1.55 + 2.4;
    const tape = el('g', {}, 'cables-tape');
    const words = el('text', { x: 0, y: -2.7, 'text-anchor': 'middle' }, 'cables-tape-text');
    words.textContent = label;
    tape.append(el('rect', { x: -tapeWidth / 2, y: -5.4, width: tapeWidth, height: 3.9, rx: 0.3 }, 'cables-tape-strip'), words);
    plug.append(
      el('rect', { x: -4, y: -7, width: 8, height: 20 }, 'cables-hit'),
      // The plug's body with its grip, then the metal sleeve and the tip.
      el('rect', { x: -1.8, y: 0, width: 3.6, height: 7, rx: 0.7 }, 'cables-plug-body'),
      el('rect', { x: -1.8, y: 0, width: 1.1, height: 7, rx: 0.5 }, 'cables-plug-lit'),
      el('line', { x1: -1.4, y1: 2, x2: 1.4, y2: 2 }, 'cables-grip'),
      el('line', { x1: -1.4, y1: 3.5, x2: 1.4, y2: 3.5 }, 'cables-grip'),
      el('line', { x1: -1.4, y1: 5, x2: 1.4, y2: 5 }, 'cables-grip'),
      el('rect', { x: -1, y: 7, width: 2, height: 3, rx: 0.2 }, 'cables-sleeve'),
      el('rect', { x: -0.55, y: 9.8, width: 1.1, height: 1.7, rx: 0.5 }, 'cables-tip'),
      // Plugged, the plug is seen end on in its socket: its round back, lit from the upper left.
      el('circle', { cx: 0.5, cy: 0.5, r: CAP_R }, 'cables-cap-shadow'),
      el('circle', { cx: 0, cy: 0, r: CAP_R }, 'cables-cap'),
      el('path', { d: `M ${-CAP_R} 0 A ${CAP_R} ${CAP_R} 0 0 1 0 ${-CAP_R} L 0 0 Z` }, 'cables-cap-lit'),
      el('circle', { cx: 0, cy: 0, r: 1.1 }, 'cables-cap-boot'),
      tape,
    );
    part = { g, cable, plug, tape };
    g.append(cable, plug);
    target(pin, g);
    parts.set(pin.id, part);
    place(pin.id);
    svg.append(g);
  });

  /** The hook-up chart: a sheet taped up beside the amps, a coloured shape for each link. */
  function hookUp(links: readonly (readonly [string, string])[]): SVGGElement {
    const rows = links.flatMap(([a, b]) => {
      const lead = colourOf.has(a) ? a : colourOf.has(b) ? b : null;
      const socket = sockets.find((s) => s.id === (lead === a ? b : a));
      return lead && socket ? [{ colour: colourOf.get(lead)!, shape: socket.socket! }] : [];
    });
    const { x, y, width, height } = CHART;
    const sheet = el('g', { transform: `rotate(-3 ${x + width / 2} ${y + height / 2})` }, 'cables-chart');
    sheet.setAttribute('role', 'img');
    sheet.setAttribute('aria-label', `Hook-up chart: ${rows.map((r) => `${r.colour} ${r.shape}`).join(', ')}`);
    sheet.append(
      el('rect', { x: x + 1.2, y: y + 1.2, width, height }, 'cables-cast'),
      el('rect', { x, y, width, height }, 'cables-chart-paper'),
      el('rect', { x: x + width / 2 - 5, y: y - 1.6, width: 10, height: 3.2 }, 'cables-chart-tape'),
    );
    const title = el('text', { x: x + width / 2, y: y + 6.2, 'text-anchor': 'middle' }, 'cables-chart-title');
    title.textContent = 'HOOK-UP';
    sheet.append(title);
    const step = (height - 9) / Math.max(rows.length, 1);
    rows.forEach((row, i) => {
      const cy = y + 9 + step * (i + 0.5);
      sheet.append(el('path', { d: shapePath(row.shape), transform: `translate(${x + width / 2} ${cy}) scale(1.35)` }, 'cables-chart-shape', `chart-${row.colour}`));
    });
    return sheet;
  }

  /** Draws a lead where it is: hanging from its hook, or into its socket. */
  function place(lead: string): void {
    const part = parts.get(lead);
    const hook = hooks.get(lead);
    if (!part || !hook) return;
    const socket = socketOf.get(lead);
    const hole = socket === undefined ? undefined : holes.get(socket);
    // Hanging, the plug's top is where the cable ends; plugged, the cable runs into the plug's back.
    const at = hole ?? { x: hook.x, y: HANG_Y };
    part.cable.setAttribute('d', cablePath(hook, hole ? { x: hole.x, y: hole.y - CAP_R + 0.4 } : at));
    part.plug.setAttribute('transform', `translate(${at.x} ${at.y})`);
    part.tape.setAttribute('transform', hole ? `translate(0 ${-CAP_R - 4.6}) rotate(-5)` : 'rotate(-5)');
    part.g.classList.toggle('plugged', hole !== undefined);
    part.g.classList.toggle('hanging', hole === undefined);
    // A plugged lead sits over the others, so its cable is never lost behind a hanging one.
    if (hole) svg.append(part.g);
  }
  const ends = (a: string, b: string): [string, string] | null => {
    if (parts.has(a) && holes.has(b)) return [a, b];
    if (parts.has(b) && holes.has(a)) return [b, a];
    return null;
  };

  return {
    element: svg,
    targets,
    isSocket: (id) => holes.has(id),
    plug(a, b) {
      const pair = ends(a, b);
      if (!pair) return;
      socketOf.set(pair[0], pair[1]);
      place(pair[0]);
    },
    unplug(a, b) {
      const pair = ends(a, b);
      if (!pair || socketOf.get(pair[0]) !== pair[1]) return;
      socketOf.delete(pair[0]);
      place(pair[0]);
    },
    spark(a, b) {
      const pair = ends(a, b);
      if (!pair) return;
      const at = holes.get(pair[1])!;
      const spark = el('path', { d: sparkPath(), transform: `translate(${at.x} ${at.y})` }, 'cables-spark');
      svg.append(spark);
      schedule(() => spark.remove(), SPARK_MS);
      socketOf.delete(pair[0]);
      place(pair[0]);
    },
    solved() {
      svg.classList.add('solved');
      for (const light of lights) light.classList.add('on');
    },
  };
}
