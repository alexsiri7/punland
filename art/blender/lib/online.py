"""Shared helpers for the Online World rooms (#352–#357): indie-dusk + screen-glow palette,
closed dark-screen-void shell, scrolling distant blank posts in the depth ramp, scroll-bar floor
with Spray-teal thumb, phone status bar, and literal 3D floor-edge tab-icon exits (house, feeding
trough, pigeon postbox, camera, flame)."""

import math
from typing import Any

from .build import Body, Point, blender, limb
from .scene import FRONT, UP, Room, box, ellipse, rect, rounded

#: Shared Online World palette (#352: indie dusk + screen glow).
ONLINE_COLOURS: dict[str, str] = {
    "hall-floor": "#A9A6B2",
    "floor-edge": "#8E8B98",
    "scroll-track": "#8E879C",
    "scroll-thumb": "#5FA39A",
    "screen-glow": "#64B5AB",
    "chrome-dark": "#1C1D22",
    "chrome-mid": "#26272E",
    "chrome-light": "#3A3C46",
    "void": "#E8E4DC",
    "void-wall": "#D9CDB4",
    "teal": "#5FA39A",
    "teal-dark": "#3E6F69",
    "violet": "#8A7FA8",
    "violet-dark": "#5B5373",
    "gold": "#E3C58A",
    "brass": "#C9A86A",
    "red": "#C8483B",
    "red-dark": "#8E3028",
    "cream": "#E8E4DC",
    "paper": "#D9CDB4",
    "slate": "#8E8B98",
    "muted": "#A9A6B2",
    "wood": "#6E4628",
    "wood-warm": "#8A5A34",
    "wood-dark": "#3B281B",
    "grass": "#3F5E48",
    "clay": "#B86B4B",
    "sepia": "#A8885C",
    "blue-tick": "#4F8AC4",
    "bulbs": "#FFE3A0",
    "pigeon-grey": "#7C828E",
    "pigeon-dark": "#4A4E59",
    "pigeon-neck": "#5C7C74",
    "spam-blue": "#36547A",
    "spam-pink": "#C9827C",
    "velvet": "#7E2E2B",
    # A bright screen (Alex 2026-12-08: the online world was too dark): the scrolling posts
    # far behind are pale cards on the light screen, darker as they come nearer.
    "depth-0": "#6E6A82",
    "depth-1": "#E8E4DC",
    "depth-2": "#D9CDB4",
    "depth-3": "#A9A6B2",
}

#: Standard fallback content for Online World rooms not yet exported from Annie.
def online_content(
    entities: list[tuple[str, float, float]] | None = None,
    walkable_z: tuple[float, float] = (-1.65, 0.0),
) -> dict[str, Any]:
    z_back, z_front = walkable_z
    hotspots = []
    for ent, x, z in entities or []:
        wx = x - 1.15 if x >= 0 else x + 1.15
        wz = max(z_back + 0.15, min(z_front - 0.15, z + 0.35))
        hotspots.append({
            "id": ent,
            "target": {"entity": ent, "at": {"x": x, "z": z}},
            "walkTo": {"x": wx, "z": wz},
        })
    return {
        "world": "online",
        "start": {"x": -2.0, "z": -0.45},
        "walkable": [
            {"x": -3.15, "z": z_back},
            {"x": 3.15, "z": z_back},
            {"x": 3.00, "z": z_front},
            {"x": -3.00, "z": z_front},
        ],
        "hotspots": hotspots,
    }


def strut(body: Body, a: Point, b: Point, ra: float, rb: float, part: str, sides: int = 6) -> None:
    body.hull(limb(a, b, ra, rb, sides), part)


def _paint(body: Body, faces, part: str, smooth: bool) -> None:
    import bmesh

    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    valid = [f for f in faces if f.is_valid]
    for f in valid:
        f.material_index = slot
        f.smooth = smooth
    if valid:
        bmesh.ops.recalc_face_normals(body.bm, faces=valid)


def lathe(
    body: Body,
    cx: float,
    cz: float,
    prof: list[tuple[float, float]] | tuple[tuple[float, float], ...],
    part: str,
    sides: int = 12,
) -> None:
    """Smooth revolved solid around vertical axis (cx, *, cz)."""
    bm = body.bm
    rings = [
        [
            bm.verts.new(blender((cx + r * math.cos(2 * math.pi * i / sides), y, cz + r * math.sin(2 * math.pi * i / sides))))
            for i in range(sides)
        ]
        for y, r in prof
    ]
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=True)


def ellipsoid(
    body: Body,
    c: Point,
    r: tuple[float, float, float],
    part: str,
    segs: int = 10,
    rings: int = 5,
) -> None:
    """Smooth rounded ellipsoid centered at c with radii (rx, ry, rz)."""
    cx, cy, cz = c
    rx, ry, rz = r
    bm = body.bm
    bot = bm.verts.new(blender((cx, cy - ry, cz)))
    top = bm.verts.new(blender((cx, cy + ry, cz)))
    lat = []
    for ir in range(1, rings):
        phi = -0.5 * math.pi + math.pi * ir / rings
        cp, sp = math.cos(phi), math.sin(phi)
        lat.append([
            bm.verts.new(blender((cx + rx * cp * math.cos(2 * math.pi * i / segs), cy + ry * sp, cz + rz * cp * math.sin(2 * math.pi * i / segs))))
            for i in range(segs)
        ])
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((bot, lat[0][j], lat[0][i])))
    for r0, r1 in zip(lat[:-1], lat[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((lat[-1][i], lat[-1][j], top)))
    _paint(body, faces, part, smooth=True)


def extrude_xy(
    body: Body,
    outline: list[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
    smooth: bool = False,
) -> None:
    """Extrudes a 2D CCW (x, y) polygon cleanly from z0 to z1 (great for hearts, arrows, ribbons)."""
    bm = body.bm
    back = [bm.verts.new(blender((x, y, z0))) for x, y in outline]
    front = [bm.verts.new(blender((x, y, z1))) for x, y in outline]
    faces = [bm.faces.new(list(reversed(back))), bm.faces.new(front)]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
    _paint(body, faces, part, smooth=smooth)


def build_online_base(
    room: Room,
    body: Body,
    *,
    wall_row: float = 490,
    thumb_rect: tuple[float, float, float, float] = (420, 574, 260, 24),
    far_posts: tuple[tuple[float, float, float, float], ...] = (
        (50, 70, 140, 175),
        (50, 285, 140, 175),
        (1090, 70, 140, 175),
        (1090, 285, 140, 175),
    ),
) -> tuple[float, float]:
    """Builds the closed Online-world room shell, scroll-bar floor + glowing teal thumb, top
    status bar, and distant scrolling blank posts in the depth ramp. Returns (wall_z, ceiling_y)."""
    lens = room.lens
    wall = lens.depth_at(wall_row)
    back_floor = wall - 1.4
    top_y = lens.at(640, -10, wall).y

    # 1. Floor (contract: flat at y = 0, ending at FRONT) + front apron behind cam_main
    room.floor([(-14, back_floor), (14, back_floor), (14, FRONT), (-14, FRONT)], "hall-floor")
    body.plate([(-14, 0, FRONT), (14, 0, FRONT), (14, 0, 5.5), (-14, 0, 5.5)], "hall-floor", UP)
    # Crisp glowing back floor edge strip + stepped UI sill kerb
    body.plate(
        [(-14, 0.002, back_floor), (14, 0.002, back_floor), (14, 0.002, back_floor + 0.10), (-14, 0.002, back_floor + 0.10)],
        "floor-edge",
        UP,
    )
    body.plate(
        [(-14, 0.004, back_floor + 0.02), (14, 0.004, back_floor + 0.02), (14, 0.004, back_floor + 0.05), (-14, 0.004, back_floor + 0.05)],
        "screen-glow",
        UP,
    )
    # Scroll track under walkable area + self-lit Spray-teal scroll thumb
    track = [(p.x, 0.002, p.z) for p in room.walkable]
    body.plate(track, "scroll-track", UP)
    thumb = [lens.floor(x, y) for x, y in rounded(*thumb_rect, 10)]
    body.plate([(p.x, 0.005, p.z) for p in thumb], "screen-glow", UP)

    # 2. Closed dark-screen-void shell (#232: zero void in reverse.png or close-ups!)
    left, right = room.sides(wall)
    left -= 1.5
    right += 1.5
    back_shell = wall - 7.0
    room.shell(body, left, right, back_shell, top_y + 1.2, "void-wall", floor="hall-floor", ceiling="void")
    # Solid dark back screen void wall closing the set behind the distant posts
    body.hull(box((left, 0.0, back_shell - 0.3), (right, top_y + 1.2, back_shell)), "void")

    # Subtle side-wall floating UI bars with projecting chrome headers so close-ups feel rich
    def wall_span(side_x: float, sign_in: float, depth: float) -> tuple[float, float]:
        return (side_x, side_x + depth) if sign_in > 0 else (side_x - depth, side_x)

    for side_x, sign_in in ((left + 0.02, 1.0), (right - 0.02, -1.0)):
        for z_card in (-4.5, -1.8, 0.9):
            x0, x1 = wall_span(side_x, sign_in, 0.10)
            body.hull(box((x0, 0.95, z_card - 0.65), (x1, 2.15, z_card + 0.65)), "depth-1")
            hx0, hx1 = wall_span(side_x, sign_in, 0.16)
            body.hull(box((hx0, 2.05, z_card - 0.68), (hx1, 2.18, z_card + 0.68)), "chrome-dark")
            ix0, ix1 = wall_span(side_x, sign_in, 0.13)
            body.hull(box((ix0, 1.45, z_card - 0.52), (ix1, 2.00, z_card + 0.52)), "depth-2")
            body.hull(box((ix0, 1.15, z_card - 0.52), (ix1, 1.24, z_card + 0.25)), "depth-3")

    # 3. Distant scrolling blank posts & notification dots hanging in the back void (depth ramp)
    z_far = back_shell + 0.45
    for x, y, w, h in far_posts:
        room.far(body, lens.outline(rect(x, y, w, h), z_far, 0.16))
        body.hull(lens.outline(rect(x - 4, y - 4, w + 8, 10), z_far + 0.05, 0.08), "chrome-dark")
        body.hull(lens.outline(rect(x + 14, y + 14, w - 28, h * 0.52), z_far + 0.03, 0.03), "depth-2")
        for ln, row in ((w * 0.60, h * 0.72), (w * 0.42, h * 0.82)):
            body.hull(lens.outline(rect(x + 14, y + row, ln, 5), z_far + 0.03, 0.02), "depth-3")
        # Small red notification dot in top-right of each scrolling post
        body.hull(lens.outline(ellipse(x + w - 8, y + 8, 9, 9, sides=10), z_far + 0.06, 0.04), "red")

    # 4. Phone status bar across the very top of cam_main's view
    z_bar = lens.eye.z - 3.0
    body.hull(lens.outline(rect(-40, -40, 1360, 52), z_bar, 0.05), "chrome-dark")
    for pts in (rounded(24, 4, 22, 6, 2), rounded(1224, 4, 30, 6, 2)):
        body.hull(lens.outline(pts, z_bar + 0.01, 0.01), "bulbs")

    return wall, top_y


def tab_exit(room: Room, node_id: str, icon: str, x: float, z: float, *, label: str = "") -> None:
    """Places a literal 3D tab-icon exit plinth at floor edge (x, z) and registers `hit_<node_id>`
    (with strict=False so upcoming Annie exits build cleanly before content export)."""
    tab = room.body()
    # Stepped bevelled dark-chrome UI plinth with glowing screen-glow rim resting on y = 0
    tab.hull(box((x - 0.37, 0.0, z - 0.25), (x + 0.37, 0.04, z + 0.25)), "chrome-light")
    tab.hull(box((x - 0.34, 0.04, z - 0.22), (x + 0.34, 0.115, z + 0.22)), "chrome-dark")
    tab.hull(box((x - 0.32, 0.115, z - 0.20), (x + 0.32, 0.145, z + 0.20)), "screen-glow")

    by = 0.145
    if icon == "house":
        # Literal little house icon (to band's page `feed`)
        tab.hull(box((x - 0.16, by, z - 0.12), (x + 0.16, by + 0.24, z + 0.12)), "cream")
        tab.hull(box((x - 0.05, by, z + 0.11), (x + 0.05, by + 0.15, z + 0.14)), "wood")
        # Pitched roof prism
        tab.hull(
            [
                (x - 0.21, by + 0.23, z - 0.15), (x + 0.21, by + 0.23, z - 0.15),
                (x + 0.21, by + 0.23, z + 0.15), (x - 0.21, by + 0.23, z + 0.15),
                (x, by + 0.42, z - 0.15), (x, by + 0.42, z + 0.15),
            ],
            "red",
        )
    elif icon == "trough":
        # Miniature feeding trough icon (to `timeline`)
        for lx in (x - 0.18, x + 0.18):
            tab.hull(box((lx - 0.03, by, z - 0.11), (lx + 0.03, by + 0.16, z + 0.11)), "wood-dark")
        tab.hull(box((x - 0.22, by + 0.12, z - 0.12), (x + 0.22, by + 0.28, z + 0.12)), "wood-warm")
        tab.hull(box((x - 0.18, by + 0.24, z - 0.08), (x + 0.18, by + 0.30, z + 0.08)), "teal")
    elif icon == "inbox":
        # Pigeon perched on a little postbox (to `inbox`)
        tab.hull(box((x - 0.04, by, z - 0.04), (x + 0.04, by + 0.18, z + 0.04)), "chrome-light")
        tab.hull(box((x - 0.15, by + 0.16, z - 0.11), (x + 0.15, by + 0.34, z + 0.11)), "red")
        tab.hull(box((x - 0.10, by + 0.26, z + 0.10), (x + 0.10, by + 0.30, z + 0.13)), "cream")
        # Tiny perched pigeon silhouette on top
        tab.hull(box((x - 0.08, by + 0.34, z - 0.06), (x + 0.08, by + 0.44, z + 0.06)), "pigeon-grey")
        tab.hull(box((x + 0.04, by + 0.43, z - 0.04), (x + 0.11, by + 0.50, z + 0.04)), "pigeon-neck")
        tab.hull(box((x + 0.10, by + 0.45, z - 0.02), (x + 0.15, by + 0.48, z + 0.02)), "gold")
    elif icon == "camera":
        # Miniature vintage box camera icon (to `photo-booth`)
        tab.hull(box((x - 0.18, by + 0.02, z - 0.11), (x + 0.18, by + 0.28, z + 0.11)), "chrome-dark")
        tab.hull(box((x - 0.14, by + 0.28, z - 0.07), (x - 0.02, by + 0.34, z + 0.07)), "chrome-light")
        tab.hull(box((x + 0.06, by + 0.28, z - 0.05), (x + 0.14, by + 0.33, z + 0.05)), "red")
        # Lens barrel pointing forward
        strut(tab, (x, by + 0.15, z + 0.08), (x, by + 0.15, z + 0.20), 0.085, 0.075, "brass", sides=10)
        strut(tab, (x, by + 0.15, z + 0.18), (x, by + 0.15, z + 0.21), 0.058, 0.058, "teal", sides=10)
    elif icon == "flame":
        # Stylized low-poly flame icon (to `trending`)
        tab.hull(
            [
                (x - 0.14, by + 0.08, z - 0.08), (x + 0.14, by + 0.08, z - 0.08),
                (x + 0.14, by + 0.08, z + 0.08), (x - 0.14, by + 0.08, z + 0.08),
                (x - 0.08, by + 0.28, z), (x + 0.10, by + 0.26, z), (x, by + 0.46, z),
            ],
            "red",
        )
        tab.hull(
            [
                (x - 0.07, by + 0.10, z + 0.05), (x + 0.07, by + 0.10, z + 0.05),
                (x + 0.07, by + 0.10, z + 0.10), (x - 0.07, by + 0.10, z + 0.10),
                (x, by + 0.31, z + 0.08),
            ],
            "gold",
        )

    parts = [tab.finish(f"tab-{node_id}")]
    if label:
        parts.append(
            room.sign(
                f"tab-label-{node_id}",
                label,
                "gold",
                0.070,
                (x, 0.080, z + 0.226),
                spacing=1.18,
            )
        )
    room.hotspot(node_id, *parts, strict=False)
