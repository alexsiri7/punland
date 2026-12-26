"""A room's scene model (asset contract, docs/ARCHITECTURE.md section 8): its `cam_main`, its
`floor`, its `hit_<id>` hotspots, its far set pieces in the depth ramp, its signs, and previews
from its camera. Points are in glTF axes (see __init__.py).

A room is laid out in the scene pixels of its reference art, docs/design/rooms/<room>.svg, seen
through `cam_main` as the placeholder rooms are (lens() in frontend/scripts/make-placeholders.mjs):
the camera is 25° high, 2.5 m up and tipped 6° down, placed so the front centre of the content's
walkable area is the origin. So the content's floor points land where they did on the
placeholder, and the protagonist stands about 256 px tall at the front. Content in metres
(#233) writes them {x, z} on the ground (`Room.ground()`), and the lens is placed from the
scene pixel the room's front centre was at before it moved to metres (`LENS_FRONT`), so a room
rebuilt keeps its camera; content still in scene pixels writes them {x, y}, seen through the lens.

A set is closed (#232). The game films a room from more than `cam_main`: a conversation's
close-up looks across it from behind the player's head, turned up to 90 degrees from `cam_main`
(`twoShot()` in frontend/src/presentation/three3d/room.ts), and the zoom effect dollies in,
or goes round whoever stands in front of the thing, up to 110 degrees to either side. So
an interior is a closed box, `Room.shell()`: the back wall, both side walls, a ceiling over the
whole floor and a plain front wall behind `cam_main`. Every surface `cam_main` sees carries on
MARGIN metres past its frame's sides (`Room.sides()`), and the side wall the close-ups face is
dressed. `Room.previews()` renders each placed character's close-up (`closeup-<id>.png`) and the
view back toward `cam_main` (`reverse.png`): no sky may show in an interior's.
"""

import json
import math
import os
import re
from collections.abc import Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector

from .build import Body, Point, blender, gltf, limb
from .palette import material
from .preview import REPO, render, stage, toon

YFOV = math.radians(25)
# The scene pixel (x, row) each room's walkable area had its front centre at before content
# moved to metres (#233): its lens is placed from it, so a rebuilt room keeps its camera. A new
# room in metres takes DEFAULT_FRONT.
LENS_FRONT = {
    "bathroom": (640, 615), "coach-station": (640, 612), "dream": (660, 620), "feed": (640, 606),
    "flat": (640, 615), "high-street": (640, 610), "holding-pen": (640, 615), "map": (640, 615),
    "mayors-office": (640, 615), "music-shop": (640, 615), "opening": (820, 610), "pub": (640, 615),
}
DEFAULT_FRONT = (640, 615)
EYE = 2.5
TILT = math.radians(-6)
#: A room's scene in pixels (SCENE in frontend/src/domain/geometry.ts), its reference art's frame.
SCENE_WIDTH, SCENE_HEIGHT = 1280, 640
#: How far the floor may reach past the front of the walk line (the contract's tolerance is 0.02).
FRONT = 0.015
#: STYLE.md's depth ramp, near to far: each layer lighter and bluer.
DEPTH_RAMP = ("#2F2D35", "#4A4A5E", "#6E6A82", "#8E879C")
UP = (0, 1, 0)
#: glTF's axes in Blender's (blender() as a matrix).
GLTF_TO_BLENDER = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
#: What a seat may be (`Room.seat`'s `kind`).
SEAT_KINDS = ("chair", "stool", "bench", "banquette")
#: The dark of a doorway behind a door leaf (`Room.leaf`), seen while it stands open.
DOORWAY = "#141218"
#: Default depth (in metres) of the recessed vestibule behind an open door leaf (`Room.leaf`).
#: Deep enough to clear `spawn_<node>` (0.6 m) so characters step into a real 3D space.
VESTIBULE_DEPTH = 1.25
#: Valid destination presets for `Room.leaf(..., beyond=...)`.
VESTIBULE_PRESETS = ("hallway", "street", "warm", "shop", "tiled", "stage")
#: How far, in metres, every surface `cam_main` sees carries on past its frame's sides.
MARGIN = 3.0
#: How far behind `cam_main` an interior's front wall stands.
BEHIND = 1.0
#: The in-world sign face (STYLE.md, "Type"), from the frontend's own @fontsource package.
SIGN_FONT = "frontend/node_modules/@fontsource/bebas-neue/files/bebas-neue-latin-400-normal.woff2"


class Lens:
    """`cam_main` placed so the scene pixel `front` is over the origin, and the room's pixels as
    points through it."""

    def __init__(self, front: tuple[float, float]):
        towards = self.direction(*front)
        reach = EYE / -towards.y
        self.eye = Vector((-reach * towards.x, EYE, -reach * towards.z))

    @staticmethod
    def direction(x: float, y: float) -> Vector:
        """The ray from the camera through the scene pixel (x, y)."""
        tan = math.tan(YFOV / 2)
        dx = (2 * x / SCENE_WIDTH - 1) * tan * SCENE_WIDTH / SCENE_HEIGHT
        dy = (1 - 2 * y / SCENE_HEIGHT) * tan
        return Vector(
            (dx, dy * math.cos(TILT) + math.sin(TILT), dy * math.sin(TILT) - math.cos(TILT))
        )

    def on(self, x: float, y: float, point: Point, normal: Point) -> Vector:
        """Where the ray through the scene pixel (x, y) meets the plane through `point`."""
        ray = self.direction(x, y)
        normal = Vector(normal)
        return self.eye + ray * ((Vector(point) - self.eye).dot(normal) / ray.dot(normal))

    def floor(self, x: float, y: float) -> Vector:
        """The ground (y = 0) under the scene pixel (x, y)."""
        return self.on(x, y, (0, 0, 0), UP)

    def at(self, x: float, y: float, z: float) -> Vector:
        """The point at depth `z` under the scene pixel (x, y)."""
        return self.on(x, y, (0, 0, z), (0, 0, 1))

    def depth_at(self, row: float) -> float:
        """The depth at which the pixel row `row` meets the ground (the same across the row)."""
        return self.floor(SCENE_WIDTH / 2, row).z

    def box(self, x: float, y: float, width: float, height: float, z: float, depth: float):
        """A box whose front face, at depth `z`, covers the pixel rect; `depth` deep behind it."""
        left, top = self.at(x, y, z)[:2]
        right, bottom = self.at(x + width, y + height, z)[:2]
        return box((left, bottom, z - depth), (right, top, z))

    def outline(self, points: Sequence[tuple[float, float]], z: float, depth: float) -> list[Point]:
        """The pixel outline `points` at depth `z`, `depth` deep behind it."""
        front = [self.at(x, y, z) for x, y in points]
        return [tuple(p) for p in front] + [(p.x, p.y, z - depth) for p in front]

    def metres(self, z: float) -> float:
        """How many metres a pixel spans at depth `z`."""
        return self.at(1, 0, z).x - self.at(0, 0, z).x

    def standing(self, x: float, y: float, width: float, height: float, depth: float):
        """A box over the pixel rect standing on the ground where its foot (the rect's bottom)
        meets it, `depth` deep behind that."""
        return self.box(x, y, width, height, self.depth_at(y + height), depth)


def box(low: Point, high: Point) -> list[Point]:
    """The corners of the box between two opposite corners."""
    return [
        (x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])
    ]


def rect(x: float, y: float, w: float, h: float) -> list[tuple[float, float]]:
    """A pixel rect's corners."""
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def rounded(
    x: float, y: float, w: float, h: float, r: float, steps: int = 4
) -> list[tuple[float, float]]:
    """A pixel rect's outline with its corners rounded `r` pixels, `steps` segments a corner."""
    corners = ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0))
    corners += ((x + r, y + h - r, 90), (x + r, y + r, 180))
    return [
        (cx + r * math.cos(t), cy + r * math.sin(t))
        for cx, cy, start in corners
        for t in (math.radians(start + 90 * i / steps) for i in range(steps + 1))
    ]


def border(x: float, y: float, w: float, h: float, bar: float) -> list[list[tuple[float, float]]]:
    """A pixel rect's border, `bar` pixels wide: its top, bottom, left and right strips."""
    return [
        rect(x, y, w, bar),
        rect(x, y + h - bar, w, bar),
        rect(x, y, bar, h),
        rect(x + w - bar, y, bar, h),
    ]


def ellipse(
    cx: float, cy: float, rx: float, ry: float, turn: float = 0.0, sides: int = 10
) -> list[tuple[float, float]]:
    """`sides` points round a pixel ellipse, turned `turn` degrees."""
    t = math.radians(turn)
    out = []
    for i in range(sides):
        a = 2 * math.pi * i / sides
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        out.append(
            (cx + ex * math.cos(t) - ey * math.sin(t), cy + ex * math.sin(t) + ey * math.cos(t))
        )
    return out


class Wall:
    """An upright plane that is not square to the camera, with points in its own (along, up,
    out) metres: from `origin` along the level direction `along`, up, and out of its face."""

    def __init__(self, origin: Point, along: tuple[float, float]):
        self.origin = Vector(origin)
        self.along = Vector((along[0], 0, along[1])).normalized()
        self.out = Vector(UP).cross(self.along)

    def point(self, s: float, y: float, out: float = 0.0) -> Point:
        return tuple(self.origin + s * self.along + Vector((0, y, 0)) + out * self.out)

    def box(self, s: tuple[float, float], y: tuple[float, float], out: tuple[float, float]):
        """The box from s[0] to s[1] along it, y[0] to y[1] up, and out[0] to out[1] out of it."""
        return [self.point(a, b, c) for a in s for b in y for c in out]


class Room:
    """A room being built: its content, the lens its reference art is seen through, and one
    material per part from `colours`, with the depth ramp's layers as `depth-0` to `depth-3`."""

    def __init__(self, room: str, colours: dict[str, str], *, content: dict | None = None):
        self.id = room
        room_json = os.path.join(REPO, "frontend/src/content/rooms", f"{room}.json")
        if os.path.exists(room_json):
            with open(room_json) as file:
                self.content = json.load(file)
        elif content is not None:
            self.content = content
        else:
            raise FileNotFoundError(room_json)
        svg = os.path.join(REPO, "docs/design/rooms", f"{room}.svg")
        if os.path.exists(svg):
            with open(svg) as file:
                frame = re.search(r'<svg[^>]*viewBox="([^"]*)"', file.read())
            if frame is None or frame.group(1).split() != ["0", "0", "1280", "640"]:
                raise ValueError(f"docs/design/rooms/{room}.svg is not in the 1280 x 640 scene frame")
        walkable = self.content["walkable"]
        if self.in_metres:
            self.front_pixel = LENS_FRONT.get(room, DEFAULT_FRONT)
        else:
            row = max(p["y"] for p in walkable)
            front = [p["x"] for p in walkable if p["y"] == row]
            self.front_pixel = ((min(front) + max(front)) / 2, row)
        self.lens = Lens(self.front_pixel)
        self.materials = {part: material(part, tone) for part, tone in colours.items()}
        #: The door leaves split off (`leaf`), which the previews show open too.
        self.leaves: list[bpy.types.Object] = []
        #: Doorway cutouts queued by `leaf()` and applied in `camera()` once all walls exist.
        self._door_cutouts: list[tuple] = []
        for step, tone in enumerate(DEPTH_RAMP):
            # A room's own colours may set a depth layer's tone (the online world's bright screen).
            if f"depth-{step}" not in colours:
                self.materials[f"depth-{step}"] = material(f"depth-{step}", tone)

    def sides(self, z: float) -> tuple[float, float]:
        """The x of the frame's left and right edges at depth `z`, each MARGIN further out: where
        a closed set's side walls stand, at least."""
        return self.lens.at(0, SCENE_HEIGHT / 2, z).x - MARGIN, self.lens.at(SCENE_WIDTH, SCENE_HEIGHT / 2, z).x + MARGIN

    @property
    def front(self) -> float:
        """The depth of an interior's front wall, BEHIND metres behind `cam_main`."""
        return self.lens.eye.z + BEHIND

    def shell(
        self,
        body: Body,
        left: float,
        right: float,
        back: float,
        height: float,
        wall: str,
        floor: str | None = None,
        ceiling: str | None = None,
        thick: float = 0.2,
    ) -> None:
        """A closed set's box, in metres, round what a room already builds: the side walls at x
        `left` and `right` and the front wall behind `cam_main` (`front`), from the back wall's
        face at depth `back`, `height` high, in `wall`; and when given, a floor slab just under
        the ground and a ceiling slab just over `height` across the whole box, so no slab edge
        shows. Each is a solid slab, so the faces that face into the room are drawn (the renderer
        draws front faces only). The walls are low-poly: they are mostly off `cam_main`'s frame."""
        front = self.front
        body.hull(box((left - thick, 0, back - thick), (left, height + thick, front + thick)), wall)
        body.hull(box((right, 0, back - thick), (right + thick, height + thick, front + thick)), wall)
        body.hull(box((left, 0, front), (right, height + thick, front + thick)), wall)
        if floor is not None:
            body.hull(box((left, -thick, back - thick), (right, -0.002, front)), floor)
        if ceiling is not None:
            body.hull(box((left, height + 0.002, back - thick), (right, height + thick, front)), ceiling)

    def dress(
        self,
        body: Body,
        x: float,
        back: float,
        inward: float,
        parts: dict[str, str],
        rail: float,
        skirting: float,
        door: float | None = None,
        pictures: Sequence[float] = (),
        poster: float | None = None,
    ) -> None:
        """Dresses the side wall at x `x` from the back wall's face at depth `back` to the front
        wall, its face towards `inward` (1 for the left wall, -1 for the right): a wainscot up to
        the dado rail at height `rail` and the skirting up to `skirting`, both along the whole
        wall; a door `door` metres along it from the back corner; framed pictures at each of
        `pictures`; and a poster at `poster`. `parts` names the materials, by the keys
        wainscot, rail, skirting, door-frame, door, door-panel, handle, frame, picture, poster
        and poster-mark: a key left out leaves that piece out."""
        side = Wall((x, 0, back), (0, 1))

        def piece(s: tuple[float, float], y: tuple[float, float], out: tuple[float, float], key: str) -> None:
            if key in parts:
                into = (inward * out[0], inward * out[1])
                body.hull(side.box(s, y, (min(into), max(into))), parts[key])

        end = self.front - back
        spans = ((0.0, max(0.0, door - 0.09)), (min(end, door + 1.09), end)) if door is not None else ((0.0, end),)
        for span in spans:
            if span[1] - span[0] > 0.01:
                piece(span, (0.0, rail), (0.0, 0.032), "wainscot")
                piece(span, (rail - 0.04, rail + 0.04), (0.0, 0.068), "rail")
                piece(span, (rail + 0.02, rail + 0.06), (0.0, 0.082), "rail")
                piece(span, (0.0, skirting), (0.0, 0.056), "skirting")
                piece(span, (skirting - 0.025, skirting), (0.0, 0.064), "skirting")
        if door is not None:
            width, high = 1.0, 2.15
            piece((door - 0.09, door + width + 0.09), (0.0, high + 0.09), (0.0, 0.072), "door-frame")
            piece((door - 0.12, door + width + 0.12), (high + 0.07, high + 0.13), (0.0, 0.095), "door-frame")
            piece((door, door + width), (0.0, high), (0.0, 0.078), "door")
            piece((door + 0.12, door + width - 0.12), (1.15, high - 0.15), (0.078, 0.092), "door-panel")
            piece((door + 0.12, door + width - 0.12), (0.2, 1.0), (0.078, 0.092), "door-panel")
            piece((door + width - 0.16, door + width - 0.1), (1.0, 1.08), (0.078, 0.125), "handle")
        art_dark = "door-frame" if "door-frame" in parts else ("wainscot" if "wainscot" in parts else "frame")
        art_accent = "poster" if "poster" in parts else ("rail" if "rail" in parts else "frame")
        art_light = "poster-mark" if "poster-mark" in parts else "picture"
        for idx, at in enumerate(pictures):
            # Stepped outer frame, inner mat, and subtle stylized skyline/stage print silhouette
            piece((at, at + 0.72), (1.54, 2.36), (0.0, 0.042), "frame")
            piece((at + 0.05, at + 0.67), (1.59, 2.31), (0.042, 0.048), "picture")
            piece((at + 0.10, at + 0.62), (1.64, 2.26), (0.048, 0.052), art_dark)
            if idx % 2 == 0:
                piece((at + 0.12, at + 0.60), (1.96, 2.24), (0.052, 0.055), art_accent)
                piece((at + 0.14, at + 0.28), (1.66, 2.02), (0.052, 0.056), art_light)
                piece((at + 0.30, at + 0.44), (1.66, 2.12), (0.052, 0.056), art_light)
                piece((at + 0.46, at + 0.58), (1.66, 1.94), (0.052, 0.056), art_light)
            else:
                piece((at + 0.12, at + 0.60), (1.66, 1.92), (0.052, 0.055), art_accent)
                piece((at + 0.24, at + 0.48), (1.94, 2.20), (0.052, 0.056), art_light)
                piece((at + 0.18, at + 0.54), (1.74, 1.82), (0.052, 0.057), art_light)
        if poster is not None:
            piece((poster, poster + 0.62), (1.4, 2.26), (0.0, 0.022), "poster")
            piece((poster + 0.05, poster + 0.57), (1.98, 2.16), (0.022, 0.027), "poster-mark")
            piece((poster + 0.08, poster + 0.54), (1.68, 1.80), (0.022, 0.027), "poster-mark")
            piece((poster + 0.12, poster + 0.50), (1.50, 1.56), (0.022, 0.027), "poster-mark")

    @property
    def in_metres(self) -> bool:
        """Whether the room's content writes its floor points {x, z} in metres (#233)."""
        start = self.content["start"]
        return "z" in start and "y" not in start

    def ground(self, point: dict) -> Vector:
        """A content floor point on the ground, in glTF axes: {x, z} in metres as it is, and
        {x, y} in scene pixels where the lens sees the ground through it."""
        if "z" in point:
            return Vector((point["x"], 0.0, point["z"]))
        return self.lens.floor(point["x"], point["y"])

    @property
    def walkable(self) -> list[Vector]:
        """The content's walkable area on the ground."""
        return [self.ground(p) for p in self.content["walkable"]]

    def body(self) -> Body:
        return Body(self.materials)

    def camera(self) -> bpy.types.Object:
        """`cam_main`. The exporter takes the aspect from the render size, so that is set too."""
        self._apply_door_cutouts()
        scene = bpy.context.scene
        scene.render.resolution_x, scene.render.resolution_y = SCENE_WIDTH, SCENE_HEIGHT
        cam = bpy.data.objects.new("cam_main", bpy.data.cameras.new("cam_main"))
        cam.data.sensor_fit = "VERTICAL"
        cam.data.angle_y = YFOV
        cam.data.clip_start = 0.1
        cam.data.clip_end = 400
        cam.location = blender(self.lens.eye)
        cam.rotation_euler = (math.pi / 2 + TILT, 0, 0)
        scene.collection.objects.link(cam)
        return cam

    def floor(self, outline: Sequence[tuple[float, float]], part: str) -> bpy.types.Object:
        """`floor`: the ground (y = 0) inside the (x, z) `outline`. It must hold the walkable
        area and reach no further forward than FRONT."""
        body = self.body()
        body.plate([(x, 0, z) for x, z in outline], part, UP)
        if max(z for _x, z in outline) > FRONT:
            raise ValueError(f"the floor reaches past the front of the walk line: {outline}")
        return body.finish("floor")

    def panel(
        self,
        body: Body,
        wall: float,
        points: Sequence[tuple[float, float]],
        out: float,
        depth: float,
        part: str,
    ) -> None:
        """The pixel outline `points`, standing `out` off the back wall at depth `wall` and
        `depth` deep."""
        body.hull(self.lens.outline(points, wall + out, depth), part)

    def green_door(self, body: Body, wall: float) -> None:
        """The reference art's green door on the left of a room, from (60, 150) to (220, 480), on
        the back wall at depth `wall`: its frame's posts and head, in `door-frame`, and the door in
        them, in `green-door`."""
        for points in (rect(60, 150, 12, 330), rect(208, 150, 12, 330), rect(60, 150, 160, 12)):
            body.hull(self.lens.outline(points, wall + 0.06, 0.06), "door-frame")
        body.hull(self.lens.box(72, 162, 136, 318, wall + 0.03, 0.03), "green-door")

    def leaf(
        self,
        door: bpy.types.Object,
        parts: Sequence[str],
        *,
        proud: float = 0.14,
        away: Point = (0.0, 0.0, -1.0),
        swing_in: bool = False,
        beyond: str = "doorway",
        margin: float = 0.0,
        top: float | None = None,
        carry: Sequence[bpy.types.Object] = (),
    ) -> bpy.types.Object:
        """Splits the moving panel off the door mesh `door`, under `hit_<node>` (call it after
        `hotspot`), as its child `leaf_<node>` (asset contract, "Scene nodes"): the box round its faces in the
        materials `parts` (the leaf itself), reaching `proud` metres further toward the room for
        its handle and trim, and every face wholly inside it. The leaf's origin is on the hinge
        line at floor level, on its left edge seen from the room (its right swinging in), and its
        axes are turned so that +90 degrees about its +Y swings it away from the room, toward `away` (the way out
        through the door), or into the room with `swing_in` (custom property `swing: in`). The
        doorway is filled behind it in the material `beyond`: dark by default, or a room's own
        part, such as a lit kitchen's glow.
        `margin` widens the box to each side and up, for a backing a little wider than the leaf.
        `top`, if given, caps the leaf's height (a fascia in the leaf's colour above it). The
        objects `carry`, such as a sign on the door, move onto the leaf, to swing with it. Also places `spawn_<node>`, the approach point 0.6 m beyond
        the door, off the floor."""
        hit = door.parent
        node = hit.name.removeprefix("hit_") if hit and hit.name.startswith("hit_") else door.name
        mesh = door.data
        out = Vector(away)
        out.y = 0
        out.normalize()
        slots = [i for i, m in enumerate(mesh.materials) if m.name.split(".")[0] in parts]
        if not slots:
            raise ValueError(f"{self.id}: {node} has none of the materials {parts}")
        points = [gltf(mesh.vertices[k].co) for f in mesh.polygons if f.material_index in slots for k in f.vertices]
        low = Vector(min(p[i] for p in points) for i in range(3))
        high = Vector(max(p[i] for p in points) for i in range(3))
        if top is not None:
            high.y = min(high.y, top)
        # The leaf's span along `out` (away from the room): min is its frontmost face, max its back.
        depths = [p.dot(out) for p in map(Vector, points)]
        face_at, back_at = min(depths), max(depths)
        across = Vector((abs(out.z), 0.0, abs(out.x)))
        low -= across * margin
        high += across * margin + Vector((0.0, margin, 0.0))
        # Out toward the room (against `away`), for what stands proud of the leaf.
        for i in (0, 2):
            if -out[i] > 0.5:
                high[i] += proud
            elif -out[i] < -0.5:
                low[i] -= proud
        lo, hi = blender(tuple(low)), blender(tuple(high))
        lo, hi = Vector(map(min, lo, hi)), Vector(map(max, lo, hi))

        def inside(face) -> bool:
            return all(all(lo[i] - 1e-6 <= v.co[i] <= hi[i] + 1e-6 for i in range(3)) for v in (mesh.vertices[k] for k in face.vertices))

        chosen = {f.index for f in mesh.polygons if inside(f)}
        if not chosen:
            raise ValueError(f"{self.id}: no faces of {door.name} inside the leaf box of {node!r}")
        panel = mesh.copy()
        panel.name = f"leaf_{node}"
        for data, keep in ((panel, True), (mesh, False)):
            bm = bmesh.new()
            bm.from_mesh(data)
            bm.faces.ensure_lookup_table()
            gone = [f for f in bm.faces if (f.index in chosen) != keep]
            bmesh.ops.delete(bm, geom=gone, context="FACES")
            loose = [v for v in bm.verts if not v.link_faces]
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
            bm.to_mesh(data)
            bm.free()
        # The leaf's frame: +X along the panel from the hinge, so that +90 degrees about +Y,
        # which turns +X to -Z, turns the panel to `away` (or, swinging in, away from it).
        along = Vector((-out.z, 0.0, out.x)) if not swing_in else Vector((out.z, 0.0, -out.x))
        # The hinge: the panel's corner where `along` starts, on its face toward `away`.
        corners = [Vector((x, 0.0, z)) for x in (low.x, high.x) for z in (low.z, high.z)]
        face = out if not swing_in else -out
        hinge_at = min(corners, key=lambda c: (round(c.dot(along), 6), -c.dot(face)))
        yaw = math.atan2(-along.z, along.x)
        frame = Matrix.Translation(blender(tuple(hinge_at))) @ (GLTF_TO_BLENDER @ Matrix.Rotation(yaw, 3, "Y") @ GLTF_TO_BLENDER.inverted()).to_4x4()
        panel.transform(frame.inverted())
        leaf = bpy.data.objects.new(f"leaf_{node}", panel)
        bpy.context.scene.collection.objects.link(leaf)
        leaf.parent = door
        leaf.matrix_world = door.matrix_world @ frame
        if swing_in:
            leaf["swing"] = "in"
        for part in carry:
            world = part.matrix_world.copy()
            part.parent = leaf
            part.matrix_world = world
        self.spawn(node, (low + high) / 2, out)
        self.leaves.append(leaf)
        # Just in front of the leaf's back face so it stays behind recessed glazing & raised panels
        # when shut, yet sits cleanly behind the frame when the door swings open.
        behind = back_at - 0.002 if back_at - face_at > 0.004 else face_at + 0.004
        across = Vector((-out.z, 0.0, out.x))
        a, b = sorted((c.dot(across) for c in corners))[::3]
        self._build_vestibule(node, a, b, low.y, high.y, behind, across, out, beyond)
        self._door_cutouts.append((node, a, b, low.y, high.y, face_at, behind, VESTIBULE_DEPTH, across, out, door))
        return leaf

    def _mat(self, name: str, hex_colour: str) -> str:
        """Ensures material `name` exists on this room, creating it with `hex_colour` if needed."""
        if name not in self.materials:
            self.materials[name] = material(name, hex_colour)
        return name

    def _build_vestibule(
        self,
        node: str,
        a: float,
        b: float,
        y0: float,
        y1: float,
        behind: float,
        across: Vector,
        out: Vector,
        beyond: str,
    ) -> bpy.types.Object:
        """Builds a recessed 3D vestibule (`beyond_<node>`) behind a doorway so open doors reveal
        a styled glimpse of the space beyond instead of a flat void, and characters walking to
        `spawn_<node>` (0.6 m behind the door) step into a real space."""
        preset = beyond if beyond in VESTIBULE_PRESETS else "hallway"
        if beyond == "stage-glow":
            preset = "stage"
        elif beyond in ("window-glow", "glass-warm"):
            preset = "shop"

        w = b - a
        h = y1 - y0
        d = VESTIBULE_DEPTH
        # Slight inset on left/right/top so the vestibule never z-fights with the door jambs.
        ins = 0.003

        def pt(u: float, y: float, z: float) -> Point:
            v = across * (a + u) + Vector((0.0, y0 + y, 0.0)) + out * (behind + z)
            return (v.x, v.y, v.z)

        def box_uv(u0: float, u1: float, yy0: float, yy1: float, z0: float, z1: float) -> list[Point]:
            return [
                pt(u0, yy0, z0), pt(u1, yy0, z0), pt(u1, yy1, z0), pt(u0, yy1, z0),
                pt(u0, yy0, z1), pt(u1, yy0, z1), pt(u1, yy1, z1), pt(u0, yy1, z1),
            ]

        body = self.body()
        n_up = (0.0, 1.0, 0.0)
        n_down = (0.0, -1.0, 0.0)
        n_right = (across.x, 0.0, across.z)
        n_left = (-across.x, 0.0, -across.z)
        n_in = (-out.x, 0.0, -out.z)

        def add_room_box(
            floor_mat: str,
            wall_mat: str,
            ceil_mat: str | None,
            *,
            back_mat: str | None = None,
            reveal_only: float | None = None,
        ) -> None:
            # Floor
            body.plate(
                [pt(ins, 0.0, 0.0), pt(w - ins, 0.0, 0.0), pt(w - ins, 0.0, d), pt(ins, 0.0, d)],
                floor_mat,
                n_up,
            )
            wall_d = reveal_only if reveal_only is not None else d
            # Left wall (u = ins, facing +across)
            body.plate(
                [pt(ins, 0.0, 0.0), pt(ins, 0.0, wall_d), pt(ins, h - ins, wall_d), pt(ins, h - ins, 0.0)],
                wall_mat,
                n_right,
            )
            # Right wall (u = w - ins, facing -across)
            body.plate(
                [pt(w - ins, 0.0, wall_d), pt(w - ins, 0.0, 0.0), pt(w - ins, h - ins, 0.0), pt(w - ins, h - ins, wall_d)],
                wall_mat,
                n_left,
            )
            if ceil_mat is not None:
                body.plate(
                    [pt(ins, h - ins, wall_d), pt(w - ins, h - ins, wall_d), pt(w - ins, h - ins, 0.0), pt(ins, h - ins, 0.0)],
                    ceil_mat,
                    n_down,
                )
            # Back wall (z = d, facing -out)
            body.plate(
                [pt(ins, 0.0, d), pt(w - ins, 0.0, d), pt(w - ins, h - ins, d), pt(ins, h - ins, d)],
                back_mat or wall_mat,
                n_in,
            )

        if preset == "street":
            pave = self._mat("beyond-pavement", "#3E3C48")
            kerb = self._mat("beyond-kerb", "#565264")
            reveal = self._mat("beyond-reveal", "#2C2733")
            sky = self._mat("beyond-sky", "#2E3254")
            horizon = self._mat("beyond-horizon", "#5E5074")
            haze = self._mat("beyond-haze", "#8A6F82")
            far_bldg = self._mat("depth-1", "#4A4A5E")
            near_bldg = self._mat("depth-0", "#2F2D35")
            glow = self._mat("window-glow", "#F4CE78")

            # Short masonry door reveal at the entrance, open dusk sky behind it.
            add_room_box(pave, reveal, reveal, back_mat=sky, reveal_only=0.28)
            # Side sky walls past the reveal so angled views never see void.
            for u_side, n_side in ((ins, n_right), (w - ins, n_left)):
                pts = [pt(u_side, 0.0, 0.28), pt(u_side, 0.0, d), pt(u_side, h - ins, d), pt(u_side, h - ins, 0.28)]
                body.plate(pts if u_side == ins else list(reversed(pts)), sky, n_side)
            body.plate(
                [pt(ins, h - ins, d), pt(w - ins, h - ins, d), pt(w - ins, h - ins, 0.28), pt(ins, h - ins, 0.28)],
                sky,
                n_down,
            )
            # Stone doorstep / kerb threshold
            body.hull(box_uv(ins, w - ins, 0.0, 0.025, 0.0, 0.24), kerb)
            # Layered dusk horizon bands on back wall
            body.hull(box_uv(ins, w - ins, 0.0, h * 0.44, d - 0.015, d - 0.002), horizon)
            body.hull(box_uv(ins, w - ins, 0.0, h * 0.18, d - 0.022, d - 0.010), haze)
            # Silhouetted street buildings across the way with warm glowing windows
            b1_u1 = w * 0.38
            b2_u0, b2_u1 = w * 0.32, w * 0.72
            b3_u0 = w * 0.66
            body.hull(box_uv(ins, b1_u1, 0.0, h * 0.62, d - 0.045, d - 0.018), far_bldg)
            body.hull(box_uv(b2_u0, b2_u1, 0.0, h * 0.74, d - 0.065, d - 0.032), near_bldg)
            body.hull(box_uv(b3_u0, w - ins, 0.0, h * 0.56, d - 0.050, d - 0.020), far_bldg)
            # Warm lit windows in the silhouettes
            for wu, wy in ((0.18, 0.46), (0.48, 0.58), (0.58, 0.42), (0.80, 0.38)):
                ww, wh = max(0.06, w * 0.085), max(0.09, h * 0.065)
                body.hull(box_uv(w * wu - ww / 2, w * wu + ww / 2, h * wy, h * wy + wh, d - 0.074, d - 0.058), glow)

        elif preset == "warm":
            flr = self._mat("beyond-warm-floor", "#4E382A")
            wall_m = self._mat("beyond-warm-wall", "#7C4A3C")
            wain = self._mat("beyond-warm-wainscot", "#5A3A29")
            trim = self._mat("beyond-warm-trim", "#38241A")
            ceil_m = self._mat("ceiling", "#2E2220")
            glow = self._mat("lamp-amber", "#F5C469")
            warm_wash = self._mat("glass-warm", "#E5B066")

            add_room_box(flr, wall_m, ceil_m)
            # Floorboard seams
            for frac in (0.33, 0.66):
                body.hull(box_uv(ins, w - ins, 0.0, 0.005, d * frac, d * frac + 0.014), trim)
            # Wainscoting + dado rail + skirting on left, right, back
            wain_h = min(0.88, h * 0.42)
            body.hull(box_uv(ins, ins + 0.025, 0.0, wain_h, 0.0, d), wain)
            body.hull(box_uv(w - ins - 0.025, w - ins, 0.0, wain_h, 0.0, d), wain)
            body.hull(box_uv(ins, w - ins, 0.0, wain_h, d - 0.03, d), wain)
            body.hull(box_uv(ins, ins + 0.04, wain_h - 0.03, wain_h + 0.03, 0.0, d), trim)
            body.hull(box_uv(w - ins - 0.04, w - ins, wain_h - 0.03, wain_h + 0.03, 0.0, d), trim)
            body.hull(box_uv(ins, w - ins, wain_h - 0.03, wain_h + 0.03, d - 0.045, d), trim)
            # Warm wall sconce + soft amber light panel on the back wall
            sx, sy = w * 0.5, h * 0.72
            body.hull(box_uv(sx - 0.04, sx + 0.04, sy - 0.06, sy + 0.04, d - 0.05, d - 0.01), trim)
            body.hull(box_uv(sx - 0.055, sx + 0.055, sy + 0.02, sy + 0.14, d - 0.11, d - 0.04), glow)
            # Cozy framed print below/beside sconce
            body.hull(box_uv(w * 0.24, w * 0.76, h * 0.48, h * 0.64, d - 0.038, d - 0.01), trim)
            body.hull(box_uv(w * 0.28, w * 0.72, h * 0.50, h * 0.62, d - 0.044, d - 0.028), warm_wash)

        elif preset == "shop":
            flr_a = self._mat("beyond-shop-tile-a", "#8E8478")
            flr_b = self._mat("beyond-shop-tile-b", "#6B635B")
            wall_m = self._mat("beyond-shop-wall", "#C9B79C")
            wain = self._mat("beyond-shop-wainscot", "#5A7366")
            trim = self._mat("beyond-shop-trim", "#3B4D45")
            shelf = self._mat("beyond-shop-shelf", "#6E523D")
            ceil_m = self._mat("ceiling", "#423B36")
            glow = self._mat("glass-warm", "#F3CC82")

            add_room_box(flr_a, wall_m, ceil_m)
            # Subtle checkerboard tile accents on floor
            for iz in range(3):
                for iu in range(3):
                    if (iz + iu) % 2 == 1:
                        body.hull(
                            box_uv(
                                ins + (w - 2 * ins) * iu / 3,
                                ins + (w - 2 * ins) * (iu + 1) / 3,
                                0.0,
                                0.006,
                                d * iz / 3,
                                d * (iz + 1) / 3,
                            ),
                            flr_b,
                        )
            wain_h = min(0.95, h * 0.45)
            body.hull(box_uv(ins, ins + 0.025, 0.0, wain_h, 0.0, d), wain)
            body.hull(box_uv(w - ins - 0.025, w - ins, 0.0, wain_h, 0.0, d), wain)
            body.hull(box_uv(ins, w - ins, 0.0, wain_h, d - 0.03, d), wain)
            body.hull(box_uv(ins, w - ins, wain_h - 0.025, wain_h + 0.025, d - 0.045, d), trim)
            # Warm overhead glow strip + back counter/shelf with silhouette jars
            body.hull(box_uv(w * 0.16, w * 0.84, h * 0.80, h * 0.89, d - 0.05, d - 0.01), glow)
            body.hull(box_uv(ins + 0.05, w - ins - 0.05, h * 0.56, h * 0.59, d - 0.22, d - 0.01), shelf)
            for frac, jh in ((0.28, 0.14), (0.48, 0.18), (0.68, 0.13)):
                body.hull(box_uv(w * frac - 0.04, w * frac + 0.04, h * 0.59, h * 0.59 + jh, d - 0.16, d - 0.07), trim)

        elif preset == "tiled":
            flr = self._mat("beyond-tiled-floor", "#4C5564")
            grout = self._mat("beyond-tiled-grout", "#363D49")
            wall_m = self._mat("beyond-tiled-wall", "#8E8D86")
            tile = self._mat("beyond-tiled-dado", "#5B7A7C")
            trim = self._mat("beyond-tiled-trim", "#394E52")
            ceil_m = self._mat("ceiling", "#383B42")
            glow = self._mat("glass-warm", "#EED08C")

            add_room_box(flr, wall_m, ceil_m)
            for frac in (0.33, 0.66):
                body.hull(box_uv(ins, w - ins, 0.0, 0.005, d * frac, d * frac + 0.015), grout)
            dado_h = min(1.15, h * 0.54)
            body.hull(box_uv(ins, ins + 0.025, 0.0, dado_h, 0.0, d), tile)
            body.hull(box_uv(w - ins - 0.025, w - ins, 0.0, dado_h, 0.0, d), tile)
            body.hull(box_uv(ins, w - ins, 0.0, dado_h, d - 0.03, d), tile)
            body.hull(box_uv(ins, w - ins, dado_h - 0.025, dado_h + 0.025, d - 0.045, d), trim)
            # Frosted bulkhead lamp high on the back wall
            body.hull(box_uv(w * 0.30, w * 0.70, h * 0.78, h * 0.87, d - 0.06, d - 0.01), trim)
            body.hull(box_uv(w * 0.33, w * 0.67, h * 0.795, h * 0.855, d - 0.08, d - 0.04), glow)

        elif preset == "stage":
            flr = self._mat("beyond-stage-floor", "#3B3942")
            nosing = self._mat("beyond-stage-nosing", "#D8A84E")
            wall_m = self._mat("beyond-stage-wall", "#2B2933")
            rib = self._mat("beyond-stage-rib", "#3D3A48")
            ceil_m = self._mat("ceiling", "#23212A")
            glow = self._mat("stage-glow", "#F6D27A")
            hot = self._mat("bulbs", "#FFF0B8")

            add_room_box(flr, wall_m, ceil_m, back_mat=glow)
            # Stage threshold nosing
            body.hull(box_uv(ins, w - ins, 0.0, 0.018, 0.0, 0.14), nosing)
            # Acoustic tunnel ribs along the side walls
            for zf in (0.25, 0.55, 0.85):
                body.hull(box_uv(ins, ins + 0.045, 0.0, h - ins, d * zf, d * zf + 0.06), rib)
                body.hull(box_uv(w - ins - 0.045, w - ins, 0.0, h - ins, d * zf, d * zf + 0.06), rib)
            # Bright spotlight core on the stage backdrop
            body.hull(box_uv(w * 0.22, w * 0.78, h * 0.35, h * 0.86, d - 0.02, d - 0.004), hot)

        else:  # "hallway" (default)
            flr = self._mat("beyond-hall-floor", "#453834")
            runner = self._mat("beyond-hall-runner", "#6B3B48")
            wall_m = self._mat("beyond-hall-wall", "#554D64")
            wain = self._mat("beyond-hall-wainscot", "#3E3646")
            trim = self._mat("beyond-hall-trim", "#2B242E")
            ceil_m = self._mat("ceiling", "#2A2530")
            glow = self._mat("lamp-amber", "#F2BF68")

            add_room_box(flr, wall_m, ceil_m)
            # Carpet runner down the centre of the corridor
            body.hull(box_uv(w * 0.22, w * 0.78, 0.0, 0.008, 0.04, d - 0.02), runner)
            # Wainscot + dado rail + skirting
            wain_h = min(0.86, h * 0.41)
            body.hull(box_uv(ins, ins + 0.025, 0.0, wain_h, 0.0, d), wain)
            body.hull(box_uv(w - ins - 0.025, w - ins, 0.0, wain_h, 0.0, d), wain)
            body.hull(box_uv(ins, w - ins, 0.0, wain_h, d - 0.03, d), wain)
            body.hull(box_uv(ins, ins + 0.04, wain_h - 0.025, wain_h + 0.025, 0.0, d), trim)
            body.hull(box_uv(w - ins - 0.04, w - ins, wain_h - 0.025, wain_h + 0.025, 0.0, d), trim)
            body.hull(box_uv(ins, w - ins, wain_h - 0.025, wain_h + 0.025, d - 0.045, d), trim)
            # Warm corridor sconce on the back wall
            sx, sy = w * 0.5, h * 0.73
            body.hull(box_uv(sx - 0.035, sx + 0.035, sy - 0.05, sy + 0.03, d - 0.05, d - 0.01), trim)
            body.hull(box_uv(sx - 0.05, sx + 0.05, sy + 0.02, sy + 0.13, d - 0.10, d - 0.04), glow)

        return body.finish(f"beyond_{node}")

    def _apply_door_cutouts(self) -> None:
        """Punches clean rectangular openings through room wall meshes (and any backing slab on
        the door mesh itself) behind every door leaf so its recessed `beyond_<node>` vestibule is
        visible when the door swings open. Uses `bmesh.ops.bisect_plane` so both closed solids and
        single-sided plates (e.g. brick courses, wainscoting, mortar strips) are cut cleanly
        without producing invalid mesh topology."""
        if not self._door_cutouts:
            return
        bpy.context.view_layer.update()
        gltf_from_blender = GLTF_TO_BLENDER.transposed()

        def cut_mesh(
            obj: bpy.types.Object,
            u0: float,
            u1: float,
            y0: float,
            y1: float,
            d0: float,
            d1: float,
            across: Vector,
            out: Vector,
        ) -> None:
            mw = obj.matrix_world
            mw_inv = mw.inverted()
            # Quick world-space AABB overlap test in glTF coordinates.
            o_pts = [gltf_from_blender @ (mw @ Vector(v)) for v in obj.bound_box]
            ou = [p.dot(across) for p in o_pts]
            oy = [p.y for p in o_pts]
            od = [p.dot(out) for p in o_pts]
            if max(ou) <= u0 or min(ou) >= u1 or max(oy) <= y0 or min(oy) >= y1 or max(od) <= d0 or min(od) >= d1:
                return

            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bm.faces.ensure_lookup_table()

            # Restrict bisect to faces whose vertices overlap the cutout box.
            def overlaps(face: bmesh.types.BMFace) -> bool:
                pts = [gltf_from_blender @ (mw @ v.co) for v in face.verts]
                fu = [p.dot(across) for p in pts]
                fy = [p.y for p in pts]
                fd = [p.dot(out) for p in pts]
                return not (
                    max(fu) <= u0 or min(fu) >= u1
                    or max(fy) <= y0 or min(fy) >= y1
                    or max(fd) <= d0 or min(fd) >= d1
                )

            hit_faces = [f for f in bm.faces if overlaps(f)]
            if not hit_faces:
                bm.free()
                return

            # 6 planes of the cutout box in object local space (Blender axes).
            planes_gltf = (
                (across * u0, across),
                (across * u1, -across),
                (Vector((0.0, y0, 0.0)), Vector((0.0, 1.0, 0.0))),
                (Vector((0.0, y1, 0.0)), Vector((0.0, -1.0, 0.0))),
                (out * d0, out),
                (out * d1, -out),
            )
            mw_inv_3 = mw_inv.to_3x3().transposed()  # unused; transform normal via mw_inv.transposed()
            n_mat = mw.to_3x3().inverted().transposed()
            geom_set = set(hit_faces)
            for p_gltf, n_gltf in planes_gltf:
                p_local = mw_inv @ Vector(blender(tuple(p_gltf)))
                n_local = (n_mat @ Vector(blender(tuple(n_gltf)))).normalized()
                # Collect active faces & their edges/verts
                active_faces = [f for f in geom_set if f.is_valid]
                if not active_faces:
                    break
                active_edges = list({e for f in active_faces for e in f.edges})
                active_verts = list({v for f in active_faces for v in f.verts})
                res = bmesh.ops.bisect_plane(
                    bm,
                    geom=active_faces + active_edges + active_verts,
                    plane_co=p_local,
                    plane_no=n_local,
                    dist=1e-5,
                    clear_inner=False,
                    clear_outer=False,
                )
                for g in res.get("geom", ()):
                    if isinstance(g, bmesh.types.BMFace):
                        geom_set.add(g)
                # Newly split faces may not be in res["geom"]; include any overlapping face.
                bm.faces.ensure_lookup_table()
                for f in bm.faces:
                    if f not in geom_set and overlaps(f):
                        geom_set.add(f)

            eps = 1e-4
            to_delete = []
            for f in bm.faces:
                c = gltf_from_blender @ (mw @ f.calc_center_median())
                cu, cy, cd = c.dot(across), c.y, c.dot(out)
                if (u0 + eps) < cu < (u1 - eps) and (y0 + eps) < cy < (y1 - eps) and (d0 + eps) < cd < (d1 - eps):
                    to_delete.append(f)

            if to_delete:
                bmesh.ops.delete(bm, geom=to_delete, context="FACES")
                loose_e = [e for e in bm.edges if not e.link_faces]
                if loose_e:
                    bmesh.ops.delete(bm, geom=loose_e, context="EDGES")
                loose_v = [v for v in bm.verts if not v.link_faces and not v.link_edges]
                if loose_v:
                    bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
                bm.to_mesh(obj.data)
                obj.data.update()
            bm.free()

        for node, a, b, y0, y1, face_at, behind, depth, across, out, door_obj in self._door_cutouts:
            hit_parent = door_obj.parent if door_obj.parent and door_obj.parent.name.startswith("hit_") else None
            ins = 0.005
            u0, u1 = a + ins, b - ins
            cy0, cy1 = y0 + 0.002, y1 - ins
            d_far = behind + depth + 0.08

            # 1) Cut any backing slab on the door mesh itself strictly behind the leaf.
            cut_mesh(door_obj, u0, u1, cy0, cy1, behind - 0.001, d_far, across, out)

            # 2) Cut background wall/wainscot/skirting meshes spanning the doorway opening.
            d_near = face_at - 0.06
            for obj in list(bpy.data.objects):
                if obj is door_obj or obj.type != "MESH":
                    continue
                if obj.name.startswith(("leaf_", "beyond_", "proxy_", "floor")):
                    continue
                anc = obj.parent
                skip = False
                while anc is not None:
                    if anc is hit_parent or anc is door_obj:
                        skip = True
                        break
                    anc = anc.parent
                if skip:
                    continue
                cut_mesh(obj, u0, u1, cy0, cy1, d_near, d_far, across, out)

        self._door_cutouts.clear()

    def seat(self, id: str, front: Point, facing: float = 0.0, kind: str | None = None) -> bpy.types.Object:
        """`seat_<id>` (asset contract, "Scene nodes"): an empty at the front-centre edge of a seat
        surface, `front` (at seat height), its +Z the way a sitter faces, `facing` degrees about
        +Y from +Z (toward the camera); `kind`, if given, a custom property: chair, stool, bench
        or banquette."""
        if kind is not None and kind not in SEAT_KINDS:
            raise ValueError(f"a seat's kind is one of {SEAT_KINDS}, not {kind!r}")
        if front[1] <= 0.05:
            raise ValueError(f"seat_{id} must be above the floor")
        seat = bpy.data.objects.new(f"seat_{id}", None)
        bpy.context.scene.collection.objects.link(seat)
        seat.location = blender(front)
        # glTF's +Y is Blender's +Z, turned the same way.
        seat.rotation_euler = (0.0, 0.0, math.radians(facing))
        if kind is not None:
            seat["kind"] = kind
        return seat

    def place_node(self, id: str, at: Point, facing: float = 0.0) -> bpy.types.Object:
        """`place_<id>` (asset contract, "Scene nodes", #584): an empty on a surface (table, bar,
        hatch, till, basket stack) where a prop can be set down, `at` at surface height, +Z turned
        `facing` degrees about +Y from +Z (toward the camera)."""
        node = bpy.data.objects.new(f"place_{id}", None)
        bpy.context.scene.collection.objects.link(node)
        node.location = blender(at)
        node.rotation_euler = (0.0, 0.0, math.radians(facing))
        return node

    def spawn(self, node: str, centre: Point, away: Point) -> bpy.types.Object:
        """`spawn_<node>`: where someone coming in through the door (or up the stairs) `node`
        starts, on the ground 0.6 m beyond its middle `centre`, toward `away`, off the floor."""
        out = Vector(away)
        out.y = 0
        out.normalize()
        spawn = bpy.data.objects.new(f"spawn_{node}", None)
        bpy.context.scene.collection.objects.link(spawn)
        at = Vector(centre) + 0.6 * out
        spawn.location = blender((at.x, 0.0, at.z))
        return spawn

    def seams(self, body: Body, back: float, part: str) -> None:
        """The seams of the floorboards laid across the room from the back wall at depth `back`
        out past the camera, their ends staggered row by row."""
        z, row = back + 0.62, 0
        while z < 3:
            body.plate(
                [(-14, 0.002, z), (14, 0.002, z), (14, 0.002, z + 0.02), (-14, 0.002, z + 0.02)],
                part,
                UP,
            )
            for x in range(-12 + 2 * (row % 2), 13, 4):
                joint = x + (0.8 * row) % 1.7
                body.plate(
                    [
                        (joint, 0.002, z - 0.62),
                        (joint + 0.02, 0.002, z - 0.62),
                        (joint + 0.02, 0.002, z),
                        (joint, 0.002, z),
                    ],
                    part,
                    UP,
                )
            z, row = z + 0.64, row + 1

    def hotspot(self, node: str, *parts: bpy.types.Object, strict: bool = True) -> bpy.types.Object:
        """`hit_<node>`, for the content's hotspot on the scene node `node`: an empty holding the
        visible `parts` the player points at. The renderer picks and frames the node with its
        children, and draws every mesh, so a hit area is what is seen rather than a proxy."""
        if strict:
            nodes = {h["target"].get("node") for h in self.content["hotspots"]}
            if node not in nodes:
                raise ValueError(f"{self.id} has no hotspot on the node {node!r}")
        hit = bpy.data.objects.new(f"hit_{node}", None)
        bpy.context.scene.collection.objects.link(hit)
        for part in parts:
            part.parent = hit
        return hit

    def area(self, hotspot: str, *parts: bpy.types.Object) -> bpy.types.Object:
        """`hit_<hotspot>`, for the content's hotspot `hotspot` that places an entity (a map pin):
        an empty holding the visible `parts` of the scene that pick it too, such as the building the
        pin marks. The renderer always draws them, and picks them only while the hotspot is present."""
        ids = {h["id"] for h in self.content["hotspots"] if "entity" in h["target"]}
        if hotspot not in ids:
            raise ValueError(f"{self.id} has no hotspot {hotspot!r} that places an entity")
        hit = bpy.data.objects.new(f"hit_{hotspot}", None)
        bpy.context.scene.collection.objects.link(hit)
        for part in parts:
            part.parent = hit
        return hit

    def depth(self, z: float) -> str:
        """The depth ramp's layer for a far set piece whose front is at depth `z`: the nearest
        out to twice the camera's distance to the back of the walkable area, then a step lighter
        and bluer each time that distance doubles."""
        near = self.lens.eye.z - min(p.z for p in self.walkable)
        steps = math.log2(max(1.0, (self.lens.eye.z - z) / near))
        return f"depth-{min(len(DEPTH_RAMP) - 1, int(steps))}"

    def far(self, body: Body, points: Sequence[Point]) -> None:
        """A far set piece: a hull in its depth ramp layer, with no detail (STYLE.md)."""
        body.hull(points, self.depth(max(p[2] for p in points)))

    def sign(
        self,
        name: str,
        text: str,
        part: str,
        height: float,
        at: Point,
        turn: tuple[float, float, float] = (0, 0, 0),
        spacing: float = 1.0,
    ) -> bpy.types.Object:
        """In-world lettering in the sign face, flat, as a mesh: `text` in capitals `height`
        metres tall, centred on `at`, facing +Z turned by `turn` (degrees about x, y and z, glTF
        axes), its letters `spacing` times their own advance apart."""
        path = os.path.join(REPO, SIGN_FONT)
        if not os.path.exists(path):
            raise FileNotFoundError(f"{SIGN_FONT} is missing: run `npm ci` in frontend/ first")
        font = bpy.data.fonts.load(path, check_existing=True)
        curve = bpy.data.curves.new(name, "FONT")
        curve.font = font
        curve.body = text
        # Bebas Neue's capitals are 0.7 of its size.
        curve.size = height / 0.7
        curve.space_character = spacing
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.resolution_u = 2
        letters = bpy.data.objects.new(name, curve)
        bpy.context.scene.collection.objects.link(letters)
        mesh = bpy.data.meshes.new_from_object(
            letters.evaluated_get(bpy.context.evaluated_depsgraph_get())
        )
        bpy.data.objects.remove(letters)
        bpy.data.curves.remove(curve)
        mesh.materials.append(self.materials[part])
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        rotation = Matrix.Identity(3)
        for axis, degrees in zip("XYZ", turn, strict=True):
            rotation = Matrix.Rotation(math.radians(degrees), 3, axis) @ rotation
        # The lettering's own axes are glTF's: across +X, up +Y, facing +Z.
        obj.matrix_world = Matrix.Translation(blender(at)) @ (GLTF_TO_BLENDER @ rotation).to_4x4()
        return obj

    def signpost(
        self, name: str, node: str, x: float, text: str, band: str, pointing: int
    ) -> bpy.types.Object:
        """`hit_<node>`: a street's wayfinding sign, `name`, standing on the pavement at the
        reference art's 56 x 160 px post from (x, 384): `text` on its `band`, over an arrow
        pointing left (-1) or right (1)."""
        lens = self.lens
        post = self.body()
        post.hull(lens.standing(x, 384, 56, 160, 0.14), "fascia")
        front = lens.depth_at(544)
        post.hull(lens.box(x + 4, 392, 48, 36, front + 0.006, 0.01), band)
        lettering = self.sign(
            f"{node}-sign",
            text,
            "fascia",
            12 * lens.metres(front),
            tuple(lens.at(x + 28, 405, front + 0.008)),
            spacing=1.2,
        )
        ends = (lens.at(x + 14, 419, front + 0.008), lens.at(x + 42, 419, front + 0.008))
        tip, tail = ends if pointing < 0 else ends[::-1]
        post.hull(
            [
                (tip.x, tip.y, tip.z),
                (tip.x - pointing * 0.03, tip.y + 0.02, tip.z),
                (tip.x - pointing * 0.03, tip.y - 0.02, tip.z),
                (tip.x - pointing * 0.01, tip.y, tip.z - 0.004),
            ],
            "fascia",
        )
        post.hull(
            limb(
                (tip.x - pointing * 0.02, tip.y, tip.z - 0.002),
                (tail.x, tail.y, tail.z - 0.002),
                0.005,
                0.005,
                4,
            ),
            "fascia",
        )
        return self.hotspot(node, post.finish(name), lettering)

    def previews(self, folder: str) -> None:
        """The room from `cam_main` (`scene.png`), with the protagonist at the content's start
        for scale, and from up and to the right (`overview.png`), to look at the set pieces off
        the game's camera. Then, for each character the content places, the close-up the game
        films a conversation in (`closeup-<character>.png`), and the room from the front of its
        walkable area looking back toward `cam_main` (`reverse.png`): nothing void may show in an
        interior's. Run after the export: it swaps the materials for toon ones."""
        os.makedirs(folder, exist_ok=True)
        stage()
        for obj in bpy.data.objects:
            if obj.name.startswith("proxy_"):
                obj.hide_render = True
        player = self.place("characters/protagonist.glb", self.content["start"])
        cam = bpy.data.objects["cam_main"]
        render(os.path.join(folder, "scene.png"), cam, SCENE_WIDTH, SCENE_HEIGHT)
        overview = bpy.data.objects.new("overview", bpy.data.cameras.new("overview"))
        bpy.context.scene.collection.objects.link(overview)
        overview.data.clip_end = 400
        overview.data.lens = 24
        overview.location = blender((9, 11, 15))
        overview.rotation_euler = (
            (blender((-3, 0, -8)) - overview.location).to_track_quat("-Z", "Y").to_euler()
        )
        render(os.path.join(folder, "overview.png"), overview, SCENE_WIDTH, SCENE_HEIGHT)
        if self.leaves:
            # The doors open, each leaf turned +90 degrees about its +Y (glTF's +Y is Blender's +Z).
            for leaf in self.leaves:
                leaf.rotation_euler.z += math.pi / 2
            render(os.path.join(folder, "doors-open.png"), cam, SCENE_WIDTH, SCENE_HEIGHT)
            for leaf in self.leaves:
                leaf.rotation_euler.z -= math.pi / 2
        self.closeups(folder, player)
        reverse = self.shot("reverse", Vector((0, EYE * 0.6, 0)), Vector((0, EYE * 0.6, 10)), 55)
        render(os.path.join(folder, "reverse.png"), reverse, SCENE_WIDTH, SCENE_HEIGHT)

    def place(self, file: str, at: dict) -> bpy.types.Object:
        """A model from frontend/public/models/ in toon materials, standing at the floor point `at`."""
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(REPO, "frontend/public/models", file))
        root = None
        # Meshes of one model may share a material (the protagonist's body and carried guitar).
        tooned = set()
        for obj in set(bpy.data.objects) - before:
            for slot in obj.material_slots if obj.type == "MESH" else ():
                if slot.material.name not in tooned:
                    tooned.add(slot.material.name)
                    toon(slot.material)
            if obj.name.startswith("worn_") or obj.name == "carried_guitar":
                obj.hide_render = True
            if obj.parent is None and not any(c.name == "glTF_not_exported" for c in obj.users_collection):
                root = obj
                obj.location = blender(self.ground(at))
        if root is None:
            raise ValueError(f"{file} has no root")
        return root

    def closeups(self, folder: str, player: bpy.types.Object) -> None:
        """`closeup-<character>.png` for each character the content places, with the player at
        its hotspot's walk-to point, framed as the game frames a conversation (two_shot())."""
        with open(os.path.join(REPO, "frontend/src/content/characters.json")) as file:
            characters = {c["id"]: c["model"] for c in json.load(file)["characters"]}
        with open(os.path.join(REPO, "frontend/src/assets/models.json")) as file:
            files = {m["id"]: m["model3d"]["file"] for m in json.load(file)["models"]}
        for hotspot in self.content["hotspots"]:
            who = hotspot["target"].get("entity")
            if not who:
                continue
            model_id = characters.get(who) or (f"character/{who}" if f"character/{who}" in files else None)
            if not model_id or model_id not in files:
                continue
            other = self.place(files[model_id].removeprefix("models/"), hotspot["target"]["at"])
            walk_to = hotspot["walkTo"]
            player.location = blender(self.ground(walk_to))
            position, look, fov = two_shot(player, other, self.lens.eye)
            cam = self.shot(f"closeup-{who}", position, look, fov)
            render(os.path.join(folder, f"closeup-{who}.png"), cam, SCENE_WIDTH, SCENE_HEIGHT)
            for obj in [other, *other.children_recursive]:
                bpy.data.objects.remove(obj)

    @staticmethod
    def shot(name: str, position: Vector, look: Vector, fov: float) -> bpy.types.Object:
        """A camera at `position` (glTF axes) aimed at `look`, `fov` degrees high."""
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        bpy.context.scene.collection.objects.link(cam)
        cam.data.sensor_fit = "VERTICAL"
        cam.data.angle_y = math.radians(fov)
        cam.data.clip_start = 0.05
        cam.data.clip_end = 400
        cam.location = blender(position)
        cam.rotation_euler = (blender(look) - cam.location).to_track_quat("-Z", "Y").to_euler()
        return cam


def head(model: bpy.types.Object) -> Vector:
    """A placed model's `anchor_head`, else the top middle of its bounds, in glTF axes."""
    bpy.context.view_layer.update()
    anchor = next((o for o in model.children_recursive if o.name.startswith("anchor_head")), None)
    if anchor is not None:
        return GLTF_TO_BLENDER.transposed() @ anchor.matrix_world.translation
    corners = [
        GLTF_TO_BLENDER.transposed() @ (o.matrix_world @ Vector(c))
        for o in [model, *model.children_recursive]
        if o.type == "MESH"
        for c in o.bound_box
    ]
    low = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    high = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    return Vector(((low.x + high.x) / 2, high.y, (low.z + high.z) / 2))


def two_shot(
    player: bpy.types.Object, other: bpy.types.Object, eye: Vector
) -> tuple[Vector, Vector, float]:
    """The game's conversation close-up, ported from `twoShot()` in
    frontend/src/presentation/three3d/room.ts (keep the two in step): the two turned to face each
    other, the camera behind and beside the player's head, on `cam_main`'s (at `eye`) side of the
    line between them, aimed 75% of the way to the far head and a little down. Gives the camera's
    position and the point it looks at (glTF axes), and its field of view in degrees."""
    near, far = head(player), head(other)
    toward = Vector((far.x - near.x, 0, far.z - near.z))
    apart = toward.length
    toward.normalize()
    # Turned to face each other: a glTF model faces +Z, turned about the up axis (Blender's Z).
    player.rotation_mode = other.rotation_mode = "XYZ"
    player.rotation_euler = (player.rotation_euler.x, player.rotation_euler.y, math.atan2(toward.x, toward.z))
    other.rotation_euler = (other.rotation_euler.x, other.rotation_euler.y, math.atan2(-toward.x, -toward.z))
    standing = GLTF_TO_BLENDER.transposed() @ player.matrix_world.translation
    tall = max(near.y - standing.y, 0.1)
    side = Vector((toward.z, 0, -toward.x))
    if side.dot(eye - near) < 0:
        side = -side
    position = near - toward * (0.35 * apart + 0.6 * tall) + side * (0.65 * tall) + Vector((0, 0.02 * tall, 0))
    look = near.lerp(far, 0.75) + Vector((0, -0.45 * tall, 0))
    distance = (position - far).length
    fov = min(55.0, max(20.0, math.degrees(2 * math.atan(1.1 * tall / distance))))
    return position, look, fov
