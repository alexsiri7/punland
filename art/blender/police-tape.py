"""Police tape, object/police-tape (#730): yellow-and-black "DO NOT CROSS" tape taped in an X across
the Song Master's flat door on the High Street in Act 3, when his flat is a crime scene (Annie room
`high-street`, hotspot `flat-door`).

Two strands of signal-yellow tape, each sagging a little under its own weight, cross the doorway
from corner to corner, the left-to-right one in front where they cross. Each end is pinned to the
door frame with a red drawing pin over a folded tab, and the roll's cut end hangs loose below the
top left pin. The lettering is real geometry in the in-world sign face (Bebas Neue, STYLE.md),
black on the tape's front, "POLICE LINE" and "DO NOT CROSS" along each strand, bent to follow its
sag, with black bars between. No textures (the asset contract).

A free-standing object for a doorway about 0.9 m wide and up to 2 m tall: its origin is the floor
at the centre of the doorway, in the plane of the door frame's face. The folded tabs lie flat on
that face and the tape bows just proud of it (+Z, towards the street), its pins 0.92 m apart, the
upper ones 1.56 m up so they land on the jambs of the High Street's door (a 0.78 m by 1.6 m leaf in
a 1.0 m frame) as on a taller door.

    timeout 600 blender -b --factory-startup --python art/blender/police-tape.py -- \\
        --out frontend/public/models/objects/police-tape.glb \\
        [--previews docs/screenshots/blender/police-tape]

Needs `npm ci` in frontend/ first, for the font. Built from scratch every run, <= 2,000 tris,
glTF axes.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from mathutils import Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import lathe, placed

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SIGN_FONT = "frontend/node_modules/@fontsource/bebas-neue/files/bebas-neue-latin-400-normal.woff2"

COLOURS = {
    "tape": "#EBC23A",  # signal yellow, warmed to the dusk palette
    "ink": "#1C1D22",  # UI ground: the lettering and bars
    "pin": "#C8483B",  # poster red drawing-pin heads
    "pin-rim": "#9E332B",  # their shaded rims
}

#: The tape's width and thickness, metres.
WIDE, THICK = 0.072, 0.004
#: The pins' x either side of the doorway's centre, and how far the tape stands off the frame.
PIN_X = 0.46
#: Where each strand's end lies: on its folded tab, whose back is flush with the frame's face.
TAB_Z = THICK / 2 - 0.0005
END_Z = TAB_Z + THICK
#: The lettering's capital height.
CAPS = 0.036

#: The two strands, each from its left end to its right end: (left (x, y), right (x, y), z off the
#: frame, how far it sags at its middle). The first is in front where they cross.
STRANDS = (
    ((-PIN_X, 1.56), (PIN_X, 0.34), 0.034, 0.050),
    ((-PIN_X, 0.40), (PIN_X, 1.50), 0.020, 0.044),
)
#: Each strand's lettering: (share of the strand's length its middle is at, text). The middle,
#: where the strands cross, is left plain.
WORDS = ((0.24, "POLICE LINE"), (0.76, "DO NOT CROSS"))
#: Black bars between the words, at these shares of each strand.
BARS = (0.07, 0.41, 0.59, 0.93)


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


class Strand:
    """A strand's centreline, sagging between its two ends, looked up by distance along it."""

    def __init__(self, left: tuple[float, float], right: tuple[float, float], z: float, sag: float, samples: int = 240):
        self.points = []
        for i in range(samples + 1):
            t = i / samples
            bulge = 4.0 * t * (1.0 - t)
            x = left[0] + (right[0] - left[0]) * t
            y = left[1] + (right[1] - left[1]) * t - sag * bulge
            # It lies on its tab at each pin and bows a touch off the frame between them.
            lift = min(1.0, 3.0 * bulge)
            self.points.append(Vector((x, y, END_Z + (z + 0.010 * bulge - END_Z) * lift)))
        self.lengths = [0.0]
        for a, b in zip(self.points, self.points[1:]):
            self.lengths.append(self.lengths[-1] + (b - a).length)

    @property
    def length(self) -> float:
        return self.lengths[-1]

    def frame(self, s: float) -> tuple[Vector, Vector, Vector, Vector]:
        """The point `s` metres along, its tangent, the tape's up across it, and its front."""
        s = max(0.0, min(self.length, s))
        for i in range(1, len(self.lengths)):
            if self.lengths[i] >= s:
                break
        a, b = self.points[i - 1], self.points[i]
        seg = self.lengths[i] - self.lengths[i - 1]
        p = a.lerp(b, (s - self.lengths[i - 1]) / seg if seg else 0.0)
        tangent = (b - a).normalized()
        front = Vector((0.0, 0.0, 1.0))
        up = front.cross(tangent).normalized()
        front = tangent.cross(up).normalized()
        return p, tangent, up, front


def ribbon(body: Body, frames: list[tuple[Vector, Vector, Vector]], part: str, wide: float = WIDE) -> None:
    """A thin flat ribbon through `frames` (point, up across it, front), front and back, its two
    edges and its two ends."""
    bm, slot = body.bm, _slot(body, part)
    half, t = wide / 2, THICK / 2
    rings = []
    for p, up, front in frames:
        corners = (p + up * half + front * t, p - up * half + front * t, p - up * half - front * t, p + up * half - front * t)
        rings.append([bm.verts.new(blender(tuple(c))) for c in corners])
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(4):
            j = (k + 1) % 4
            faces.append(bm.faces.new((r0[k], r1[k], r1[j], r0[j])))
    faces.append(bm.faces.new(tuple(reversed(rings[0]))))
    faces.append(bm.faces.new(tuple(rings[-1])))
    for f in faces:
        f.material_index = slot
        f.smooth = False


def lettering(text: str) -> tuple[list[tuple[float, float]], list[tuple[int, ...]], float]:
    """`text` in the sign face, CAPS tall, centred on (0, 0): its outline's vertices (x along,
    y up), its faces and its width."""
    path = os.path.join(REPO, SIGN_FONT)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{SIGN_FONT} is missing: run `npm ci` in frontend/ first")
    curve = bpy.data.curves.new(text, "FONT")
    curve.font = bpy.data.fonts.load(path, check_existing=True)
    curve.body = text
    # Bebas Neue's capitals are 0.7 of its size.
    curve.size = CAPS / 0.7
    curve.space_character = 1.06
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    letters = bpy.data.objects.new(text, curve)
    bpy.context.scene.collection.objects.link(letters)
    mesh = bpy.data.meshes.new_from_object(letters.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(letters)
    bpy.data.curves.remove(curve)
    verts = [(v.co.x, v.co.y) for v in mesh.vertices]
    faces = [tuple(p.vertices) for p in mesh.polygons]
    bpy.data.meshes.remove(mesh)
    xs = [x for x, _ in verts]
    return verts, faces, max(xs) - min(xs)


def words_on(body: Body, strand: Strand, at: float, text: str) -> None:
    """`text` in black on the strand's front, its middle `at` metres along, bent to its sag."""
    verts, faces, _ = lettering(text)
    bm, slot = body.bm, _slot(body, "ink")
    made = []
    for u, v in verts:
        p, _tangent, up, front = strand.frame(at + u)
        made.append(bm.verts.new(blender(tuple(p + up * v + front * (THICK / 2 + 0.0012)))))
    for face in faces:
        f = bm.faces.new([made[i] for i in face])
        f.material_index = slot
        f.smooth = False


def bar_on(body: Body, strand: Strand, at: float, length: float = 0.05) -> None:
    """A black bar across the middle of the tape's front, `at` metres along."""
    bm, slot = body.bm, _slot(body, "ink")
    quad = []
    for du, dv in ((-length / 2, -CAPS / 2), (length / 2, -CAPS / 2), (length / 2, CAPS / 2), (-length / 2, CAPS / 2)):
        p, _tangent, up, front = strand.frame(at + du)
        quad.append(bm.verts.new(blender(tuple(p + up * dv + front * (THICK / 2 + 0.0012)))))
    f = bm.faces.new(quad)
    f.material_index = slot
    f.smooth = False


def pin(body: Body, at: Point) -> None:
    """A red drawing pin pushed into the frame at `at` (x, y; z its head's back), its head facing
    the street."""
    x, y, z = at
    place = placed((90, 0, 0), (x, y, z))
    lathe(body, [(0.0, 0.0), (0.0, 0.017), (0.005, 0.018), (0.009, 0.013), (0.013, 0.0)], "pin", place, sides=10)
    lathe(body, [(0.009, 0.0), (0.009, 0.0075), (0.016, 0.006), (0.020, 0.0)], "pin-rim", place, sides=8)


def tab(body: Body, p: Vector, tangent: Vector, up: Vector, z: float) -> None:
    """The tape's end folded back under its pin, flat on the frame."""
    front = Vector((0.0, 0.0, 1.0))
    a = Vector((p.x, p.y, z)) - tangent * 0.030
    b = Vector((p.x, p.y, z)) + tangent * 0.024
    ribbon(body, [(a, up, front), (b, up, front)], "tape")


def build(mats) -> bpy.types.Object:
    body = Body(mats)
    for left, right, z, sag in STRANDS:
        strand = Strand(left, right, z, sag)
        n = 28
        frames = []
        for i in range(n + 1):
            p, _tangent, up, front = strand.frame(strand.length * i / n)
            frames.append((p, up, front))
        ribbon(body, frames, "tape")
        for share, text in WORDS:
            words_on(body, strand, strand.length * share, text)
        for share in BARS:
            bar_on(body, strand, strand.length * share)
        # Each end folded flat onto the frame under a pin
        for s in (0.0, strand.length):
            p, tangent, up, _front = strand.frame(s)
            tab(body, p, tangent, up, TAB_Z)
            pin(body, (p.x, p.y, END_Z + THICK / 2 - 0.0005))

    # The roll's cut end, hanging loose below the top left pin with a half twist
    top_left = Vector((STRANDS[0][0][0], STRANDS[0][0][1], END_Z))
    frames = []
    for i in range(9):
        t = i / 8
        twist = math.radians(160.0 * t * t)
        p = top_left + Vector((-0.012 - 0.030 * t, -0.230 * t, 0.010 * t + 0.022 * t * t))
        down = Vector((0.0, -1.0, 0.0))
        across = Vector((math.cos(twist), 0.0, math.sin(twist)))
        front = down.cross(across).normalized() * -1.0
        frames.append((p, across, front))
    ribbon(body, frames, "tape", wide=WIDE * 0.96)
    return body.finish("police-tape")


def main() -> None:
    args = arguments("Build the police tape across the Song Master's door (object/police-tape).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    obj = build(mats)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 2.0)
        # Straight on and close, to read the lettering.
        centre = blender((0.0, 1.0, 0.0))
        cam = camera("tape-front", centre + blender((0.0, 0.0, 4.0)), centre, ortho=1.3)
        render(os.path.join(folder, "tape-front.png"), cam)
        words = blender((-0.24, 1.28, 0.0))
        cam = camera("tape-words", words + blender((0.0, 0.0, 3.0)), words, ortho=0.5)
        render(os.path.join(folder, "tape-words.png"), cam)
        floor.hide_render = True
        # On the Song Master's door on the High Street, seen from cam_main. The door's centre and
        # the face of its frame, measured from scene/high-street.
        in_room([(obj, (0.8245, -2.018), 0.0)], os.path.join(folder, "scene-high-street.png"), "high-street")


if __name__ == "__main__":
    main()
