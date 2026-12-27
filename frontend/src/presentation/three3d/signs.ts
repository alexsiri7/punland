import {
  Box3,
  CanvasTexture,
  LinearFilter,
  Mesh,
  MeshBasicMaterial,
  type Object3D,
  PlaneGeometry,
  Raycaster,
  SRGBColorSpace,
  Vector3,
} from 'three';
import { formatBandSub, formatLikes, pageLikes, withBandName } from '../../domain';
import type { BandPage } from '../renderer';
import { palette } from '../theme';

/** The scene nodes whose static text a live sign takes the place of; models.ts keeps them unmerged, so they can be hidden. */
export const SIGN_NODES = {
  band: 'band-name',
  followers: 'follower-sub',
  likes: 'like-count',
  unread: 'unread-count',
  badge: 'inbox-badge-42',
} as const;

/** The feed's four photo frames on the right-hand Band Page corner (art/blender/feed.py): their centres across and up, and a face's size. */
const PAGE_FRAME_XS = [0.76, 1.36, 1.96, 2.56] as const;
const PAGE_FRAME_Y = 1.28;
const PAGE_FACE_SIZE = 0.34;
/** A face's canvas, in pixels. */
const PAGE_FACE_PX = 256;

/** The smallest a label is shrunk to, in canvas pixels. */
const MIN_FONT_PX = 36;

/** What a page's signs say. */
export type PageStats = Pick<BandPage, 'followers' | 'posts' | 'likes'>;

/** Where a sign's plane stands in the world (its centre), and its size, in metres. */
interface Placement {
  center: Vector3;
  width: number;
  height: number;
}

interface TextStyle {
  /** The canvas the text is drawn on, in pixels. */
  canvas: { width: number; height: number };
  fontPx: number;
  color: string;
  /** How far under the canvas's middle the text is centred, in pixels: Bebas Neue sits high. */
  drop: number;
  /** Text wider than the canvas less `margin` is set in a smaller font, or squeezed narrower in the same one. */
  fit?: { by: 'shrink' | 'squeeze'; margin: number };
  /** Whether it is drawn again once the page's fonts have loaded. */
  redrawOnFonts: boolean;
}

function drawOn(width: number, height: number, draw: (ctx: CanvasRenderingContext2D) => void): HTMLCanvasElement | null {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  draw(ctx);
  return canvas;
}

function drawText(text: string, { canvas: { width, height }, fontPx, color, drop, fit }: TextStyle): HTMLCanvasElement | null {
  return drawOn(width, height, (ctx) => {
    const setFont = (px: number) => (ctx.font = `400 ${px}px "Bebas Neue", sans-serif`);
    setFont(fontPx);
    const maxWidth = fit && width - fit.margin;
    if (fit?.by === 'shrink' && maxWidth) {
      const measured = ctx.measureText(text).width;
      if (measured > maxWidth) setFont(Math.max(MIN_FONT_PX, Math.floor((fontPx * maxWidth) / measured)));
    }
    ctx.fillStyle = color;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, width / 2, height / 2 + drop, fit?.by === 'squeeze' ? maxWidth : undefined);
  });
}

/** A transparent plane in the scene that shows one canvas at a time. It owns its mesh and texture. */
class CanvasPlane {
  private mesh: Mesh<PlaneGeometry, MeshBasicMaterial> | null = null;
  private disposed = false;
  /** Where it stands in its parent, taken as the scene loads: the page's build scales the parent down to nothing, and a sign drawn meanwhile still belongs in the same place. */
  private readonly position: Vector3;

  constructor(
    private readonly name: string,
    private readonly parent: Object3D,
    private readonly at: Placement,
  ) {
    this.position = parent.worldToLocal(at.center.clone());
  }

  /** Shows `canvas` in place of the last one; does nothing once disposed. */
  show(canvas: HTMLCanvasElement): void {
    if (this.disposed) return;
    this.clear();
    const map = new CanvasTexture(canvas);
    map.colorSpace = SRGBColorSpace;
    map.minFilter = LinearFilter;
    map.magFilter = LinearFilter;
    this.mesh = new Mesh(
      new PlaneGeometry(this.at.width, this.at.height),
      new MeshBasicMaterial({ map, transparent: true, toneMapped: false }),
    );
    this.mesh.name = this.name;
    this.mesh.position.copy(this.position);
    this.parent.add(this.mesh);
  }

  clear(): void {
    if (!this.mesh) return;
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.map?.dispose();
    this.mesh.material.dispose();
    this.mesh = null;
  }

  dispose(): void {
    this.clear();
    this.disposed = true;
  }
}

/** Text drawn live in place of a static text node of the scene. */
class TextSign {
  private readonly plane: CanvasPlane;
  private label = '';

  constructor(
    readonly node: Object3D,
    parent: Object3D,
    name: string,
    at: Placement,
    private readonly style: TextStyle,
  ) {
    this.plane = new CanvasPlane(name, parent, at);
  }

  /** What the sign says. */
  get text(): string {
    return this.label;
  }

  /** Hides the static text and takes `text` as what the sign says, without drawing it yet. */
  expect(text: string): void {
    this.node.visible = false;
    this.label = text;
  }

  /** Draws `text` in place of what the sign said. */
  show(text: string): void {
    this.expect(text);
    this.draw();
    if (!this.style.redrawOnFonts) return;
    void document.fonts?.ready.then(() => {
      if (this.label === text) this.draw();
    });
  }

  private draw(): void {
    const canvas = drawText(this.label, this.style);
    if (canvas) this.plane.show(canvas);
  }

  dispose(): void {
    this.plane.dispose();
  }
}

/** A text node of the scene and the box it fills, or null in a scene without it. */
function findText(model: Object3D, sign: keyof typeof SIGN_NODES) {
  const node = model.getObjectByName(SIGN_NODES[sign]);
  if (!node) return null;
  model.updateMatrixWorld(true);
  const box = new Box3().setFromObject(node);
  if (box.isEmpty()) return null;
  return {
    node,
    parent: node.parent ?? model,
    box,
    size: box.getSize(new Vector3()),
    /** The middle of the text's front, `off` metres in front of it. */
    inFront: (off: number) => box.getCenter(new Vector3()).setZ(box.max.z + off),
  };
}

/** The feed's `band-name` banner (schema 1.50, #602) and the box around it that picks it. */
class BandBanner {
  private constructor(
    readonly sign: TextSign,
    readonly hitBox: Box3,
  ) {}

  static find(model: Object3D): BandBanner | null {
    const found = findText(model, 'band');
    if (!found) return null;
    const { node, parent, box, size } = found;
    const center = found.inFront(0.006);
    const width = Math.min(2.04, Math.max(size.x * 1.32, 1.92));
    const height = Math.max(size.y * 1.15, 0.36);
    const reach = new Vector3(Math.max(width, 2.15) / 2, Math.max(height, 0.5) / 2, 0);
    const hitBox = new Box3(center.clone().sub(reach).setZ(box.min.z - 0.08), center.clone().add(reach).setZ(box.max.z + 0.08));
    const sign = new TextSign(node, parent, 'band-name-text', { center, width, height }, {
      canvas: { width: 1024, height: 160 },
      fontPx: 116,
      color: palette.signGold,
      drop: 4,
      fit: { by: 'shrink', margin: 48 },
      redrawOnFonts: true,
    });
    return new BandBanner(sign, hitBox);
  }
}

/** The band's page on the feed (#608, #598): its follower line, its like counter and the faces in its photo frames. */
class BandPageSigns {
  /** The page last drawn: a face that loads after another page is drawn is not shown. */
  private drawn = '';

  private constructor(
    readonly followers: TextSign,
    readonly likes: TextSign | null,
    private readonly frames: readonly CanvasPlane[],
  ) {}

  static find(model: Object3D): BandPageSigns | null {
    const found = findText(model, 'followers');
    if (!found) return null;
    const { node, parent, box, size } = found;
    const width = Math.min(2.02, Math.max(size.x * 1.18, 1.85));
    const canvas = { width: 1024, height: 96 };
    const followers = new TextSign(
      node,
      parent,
      'follower-text',
      { center: found.inFront(0.006), width, height: (width * canvas.height) / canvas.width },
      { canvas, fontPx: 64, color: palette.mutedText, drop: 3, redrawOnFonts: false },
    );
    const frames = frameFronts(model, box.max.z + 4).map(
      (center, slot) =>
        new CanvasPlane(`page-face-${slot}`, parent, { center, width: PAGE_FACE_SIZE, height: PAGE_FACE_SIZE }),
    );
    return new BandPageSigns(followers, findLikes(model), frames);
  }

  /** Takes `page` as what the signs say, without drawing it: its faces are still to come. */
  expect(page: PageStats): void {
    this.followers.expect(formatBandSub(page.followers, page.posts));
    this.likes?.expect(likesOf(page));
  }

  /** Draws the page, unless it is the one already drawn. */
  async show(page: PageStats, faces: readonly (string | null)[]): Promise<void> {
    const key = JSON.stringify([page.followers, page.posts, likesOf(page), faces]);
    if (key === this.drawn) return;
    this.drawn = key;
    this.followers.show(formatBandSub(page.followers, page.posts));
    this.likes?.show(likesOf(page));
    await Promise.all(
      this.frames.map(async (frame, slot) => {
        frame.clear();
        const face = faces[slot];
        const canvas = face ? await drawFace(face) : null;
        if (canvas && this.drawn === key) frame.show(canvas);
      }),
    );
  }

  dispose(): void {
    this.followers.dispose();
    this.likes?.dispose();
    for (const frame of this.frames) frame.dispose();
  }
}

function likesOf({ followers, posts, likes }: PageStats): string {
  return formatLikes(likes ?? pageLikes(followers, posts));
}

/** The feed's `like-count` drum window (art/blender/feed.py). */
function findLikes(model: Object3D): TextSign | null {
  const found = findText(model, 'likes');
  if (!found) return null;
  const width = 0.3;
  const canvas = { width: 256, height: 128 };
  return new TextSign(
    found.node,
    found.parent,
    'like-count-text',
    { center: found.inFront(0.004), width, height: (width * canvas.height) / canvas.width },
    { canvas, fontPx: 104, color: palette.uiGround, drop: 4, fit: { by: 'squeeze', margin: 16 }, redrawOnFonts: false },
  );
}

/** Just off the front of each photo frame, found by a ray from `fromZ` in front of it, so they follow the model. */
function frameFronts(model: Object3D, fromZ: number): Vector3[] {
  const ray = new Raycaster();
  return PAGE_FRAME_XS.flatMap((x) => {
    ray.set(new Vector3(x, PAGE_FRAME_Y, fromZ), new Vector3(0, 0, -1));
    const hit = ray.intersectObject(model, true).find((at) => at.object.visible);
    return hit ? [new Vector3(x, PAGE_FRAME_Y, hit.point.z + 0.012)] : [];
  });
}

/** The face at an image URL on the frame's gold ground, or null if the image doesn't load. */
async function drawFace(url: string): Promise<HTMLCanvasElement | null> {
  const image = new Image();
  image.src = url;
  try {
    await image.decode();
  } catch {
    return null;
  }
  return drawOn(PAGE_FACE_PX, PAGE_FACE_PX, (ctx) => {
    ctx.fillStyle = palette.signGold;
    ctx.fillRect(0, 0, PAGE_FACE_PX, PAGE_FACE_PX);
    ctx.drawImage(image, 0, 0, PAGE_FACE_PX, PAGE_FACE_PX);
  });
}

/** The inbox's `unread-count` split-flap counter (art/blender/inbox.py). */
function findUnread(model: Object3D): TextSign | null {
  const found = findText(model, 'unread');
  if (!found) return null;
  const { node, parent, size } = found;
  return new TextSign(
    node,
    parent,
    'unread-count-text',
    { center: found.inFront(0.008), width: Math.max(size.x * 1.18, 1.68), height: Math.max(size.y * 1.45, 0.34) },
    {
      canvas: { width: 512, height: 128 },
      fontPx: 92,
      color: palette.uiText,
      drop: 4,
      fit: { by: 'squeeze', margin: 28 },
      redrawOnFonts: true,
    },
  );
}

/** The red badge on the phone's Inbox app (art/blender/phone-map.py): the inbox's unread count as a bare number. */
function findBadge(model: Object3D): TextSign | null {
  const found = findText(model, 'badge');
  if (!found) return null;
  const side = found.size.y * 2;
  return new TextSign(
    found.node,
    found.parent,
    'inbox-badge-text',
    { center: found.inFront(0.004), width: side, height: side },
    {
      canvas: { width: 128, height: 128 },
      fontPx: 91,
      color: palette.uiText,
      drop: 4,
      fit: { by: 'squeeze', margin: 8 },
      redrawOnFonts: true,
    },
  );
}

/** The live signs of a room's scene: the feed's band page, the inbox's unread counter and the phone's Inbox badge, those the scene has. */
export class SceneSigns {
  private readonly banner: BandBanner | null;
  private readonly page: BandPageSigns | null;
  private readonly unread: TextSign | null;
  private readonly badge: TextSign | null;

  constructor(model: Object3D) {
    this.banner = BandBanner.find(model);
    this.page = BandPageSigns.find(model);
    this.unread = findUnread(model);
    this.badge = findBadge(model);
  }

  /** Names the band on its banner: "THE BAND" while it has no name, never the static `[BAND NAME]` (schema 1.56, #598). */
  setBandName(name: string | null): void {
    this.banner?.sign.show(withBandName('{band}', name ?? undefined).toUpperCase());
  }

  /** What the page's signs say until `setPage` first draws them, with its faces. */
  expectPage(page: PageStats): void {
    this.page?.expect(page);
  }

  /** Draws the band's page; `faces` are image URLs in the frames' order, a frame without one keeping its empty "+". */
  async setPage(page: PageStats, faces: readonly (string | null)[]): Promise<void> {
    await this.page?.show(page, faces);
  }

  setUnreadCount(count: number): void {
    const clean = Math.max(0, Math.floor(Number.isFinite(count) ? count : 0));
    this.unread?.show(`${clean} UNREAD`);
    this.badge?.show(`${clean}`);
  }

  get unreadCount(): string | null {
    return (this.unread ?? this.badge)?.text ?? null;
  }

  get likeCount(): string | null {
    return this.page?.likes?.text ?? null;
  }

  get feedSign(): { band: string; sub: string; bandNodeVisible: boolean; subNodeVisible: boolean } | null {
    if (!this.banner && !this.page) return null;
    return {
      band: this.banner?.sign.text ?? '',
      sub: this.page?.followers.text ?? '',
      bandNodeVisible: this.banner?.sign.node.visible ?? false,
      subNodeVisible: this.page?.followers.node.visible ?? false,
    };
  }

  /** The box that picks the band's banner, or null while the scene shows none. */
  get bannerBox(): Box3 | null {
    if (!this.banner || this.banner.sign.node.parent?.visible === false) return null;
    return this.banner.hitBox;
  }

  dispose(): void {
    this.banner?.sign.dispose();
    this.page?.dispose();
    this.unread?.dispose();
    this.badge?.dispose();
  }
}
