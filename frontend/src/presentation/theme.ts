import { type Feeling, SCENE } from '../domain';

/**
 * Tune Story design tokens (docs/design/STYLE.md). Scenes and UI take their colours
 * and fonts from here, never from ad-hoc hex values.
 */
export const palette = {
  // Sky
  duskBlue: '#2E3A52',
  hazeViolet: '#6E6478',
  horizonClay: '#C98A6C',
  // City
  pavement: '#5E5A62',
  // Light
  windowGlow: '#E8B566',
  bulb: '#FFE3A0',
  signGold: '#E3C58A',
  lampAmber: '#C99A54',
  // Accents
  sprayTeal: '#5FA39A',
  posterRed: '#C8483B',
  posterViolet: '#8A7FA8',
  flyerPaper: '#D9CDB4',
  // Ink & UI
  uiGround: '#1C1D22',
  slot: '#26272E',
  slotEdge: '#3A3C46',
  divider: '#34363F',
  uiText: '#E8E4DC',
  mutedText: '#A9A6B2',
  labelText: '#8E8B98',
  castShadow: '#141218',
} as const;

/** The light round a memory in the dream, by how it felt (schema 1.109). */
export const feelingGlow: Readonly<Record<Feeling, string>> = {
  hopeful: palette.windowGlow,
  touched: palette.horizonClay,
  nervous: palette.posterViolet,
  angry: palette.posterRed,
  cheeky: palette.sprayTeal,
  proud: palette.bulb,
  afraid: palette.mutedText,
  sad: palette.duskBlue,
};

export const fonts = {
  ui: 'Inter, system-ui, sans-serif',
  sign: '"Bebas Neue", Impact, sans-serif',
} as const;

/** Scene art is 1280 x 640; the UI bar sits under it (STYLE.md, UI bar). */
export const SCENE_WIDTH = SCENE.width;
export const SCENE_HEIGHT = SCENE.height;
export const UI_BAR_HEIGHT = 160;
