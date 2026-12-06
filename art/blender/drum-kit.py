"""The drum kit prop, object/drum-kit: compact vintage indie/jazz club drum kit for The Holding
Pen's full-band stage (#392). Built from scratch every run, <= 2,000 triangles, origin at base
centre (y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/drum-kit.py -- \\
        --out frontend/public/models/objects/drum-kit.glb \\
        [--previews docs/screenshots/blender/drum-kit]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from lib.build import Body, Point, blender, limb
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround

COLOURS = {
    "shell": "#2E3A52",
    "head": "#D9CDB4",
    "wood": "#8A5A34",
    "chrome": "#8E8B98",
    "iron": "#1E1E24",
    "brass": "#E3C58A",
    "brass-warm": "#C99A54",
    "fascia": "#1A2822",
    "seat": "#32261F",
}


def add_cyl(body: Body, p0: Point, p1: Point, r0: float, r1: float, part: str, sides: int = 12) -> None:
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    from mathutils import Vector

    v0 = Vector(blender(p0))
    v1 = Vector(blender(p1))
    axis = v1 - v0
    if axis.length < 1e-6:
        return
    z_ax = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(z_ax.z) < 0.9 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    ring0 = [bm.verts.new(v0 + r0 * (math.cos(2 * math.pi * k / sides) * x_ax + math.sin(2 * math.pi * k / sides) * y_ax)) for k in range(sides)]
    ring1 = [bm.verts.new(v1 + r1 * (math.cos(2 * math.pi * k / sides) * x_ax + math.sin(2 * math.pi * k / sides) * y_ax)) for k in range(sides)]
    faces = []
    for k in range(sides):
        j = (k + 1) % sides
        faces.append(bm.faces.new((ring0[k], ring0[j], ring1[j], ring1[k])))
    faces.append(bm.faces.new(list(reversed(ring0))))
    faces.append(bm.faces.new(ring1))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = (len(f.verts) == 4)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Bass drum centred around (0, 0.30, 0.02), facing +Z
    bd_r = 0.27
    bd_y = 0.30
    bd_d = 0.19
    add_cyl(body, (0, bd_y, -bd_d), (0, bd_y, bd_d), bd_r, bd_r, "shell", sides=16)
    # Front & back maple hoops
    add_cyl(body, (0, bd_y, bd_d - 0.01), (0, bd_y, bd_d + 0.024), bd_r + 0.016, bd_r + 0.016, "wood", sides=16)
    add_cyl(body, (0, bd_y, -bd_d - 0.024), (0, bd_y, -bd_d + 0.01), bd_r + 0.016, bd_r + 0.016, "wood", sides=16)
    # Cream resonant front head & sound port
    add_cyl(body, (0, bd_y, bd_d + 0.018), (0, bd_y, bd_d + 0.028), bd_r - 0.008, bd_r - 0.008, "head", sides=16)
    add_cyl(body, (0.09, bd_y - 0.08, bd_d + 0.026), (0.09, bd_y - 0.08, bd_d + 0.032), 0.048, 0.048, "iron", sides=10)
    # Vintage emblem bar on front head
    add_cyl(body, (-0.01, bd_y + 0.07, bd_d + 0.026), (-0.01, bd_y + 0.07, bd_d + 0.032), 0.075, 0.075, "fascia", sides=12)
    # Spurs resting squarely on y = 0
    for s in (-1, 1):
        add_cyl(body, (s * (bd_r - 0.02), bd_y - 0.08, 0.05), (s * (bd_r + 0.09), 0.0, 0.14), 0.010, 0.009, "chrome", sides=6)

    # 2. Mounted rack tom above bass drum
    add_cyl(body, (0.0, bd_y + bd_r - 0.01, -0.02), (0.0, bd_y + bd_r + 0.13, -0.02), 0.012, 0.012, "chrome", sides=6)
    add_cyl(body, (0.0, bd_y + bd_r + 0.12, -0.02), (0.11, bd_y + bd_r + 0.12, -0.02), 0.011, 0.011, "chrome", sides=6)
    tx, ty, tz = 0.12, bd_y + bd_r + 0.12, -0.02
    add_cyl(body, (tx, ty - 0.08, tz), (tx, ty + 0.08, tz), 0.115, 0.115, "shell", sides=12)
    add_cyl(body, (tx, ty + 0.075, tz), (tx, ty + 0.092, tz), 0.120, 0.120, "chrome", sides=12)
    add_cyl(body, (tx, ty + 0.088, tz), (tx, ty + 0.096, tz), 0.112, 0.112, "head", sides=12)

    # 3. Floor tom on stage-left (-x)
    fx, fz = -0.34, -0.08
    add_cyl(body, (fx, 0.26, fz), (fx, 0.56, fz), 0.155, 0.155, "shell", sides=12)
    add_cyl(body, (fx, 0.55, fz), (fx, 0.57, fz), 0.162, 0.162, "chrome", sides=12)
    add_cyl(body, (fx, 0.565, fz), (fx, 0.575, fz), 0.152, 0.152, "head", sides=12)
    for k in range(3):
        a = math.radians(30 + k * 120)
        add_cyl(body, (fx + 0.15 * math.cos(a), 0.42, fz + 0.15 * math.sin(a)), (fx + 0.17 * math.cos(a), 0.0, fz + 0.17 * math.sin(a)), 0.008, 0.008, "chrome", sides=6)

    # 4. Snare drum on tripod stand (right, +x)
    sx, sz = 0.34, 0.02
    add_cyl(body, (sx, 0.10, sz), (sx, 0.54, sz), 0.011, 0.011, "chrome", sides=6)
    for k in range(3):
        a = math.radians(20 + k * 120)
        add_cyl(body, (sx, 0.18, sz), (sx + 0.14 * math.cos(a), 0.0, sz + 0.14 * math.sin(a)), 0.008, 0.008, "chrome", sides=6)
    add_cyl(body, (sx, 0.52, sz), (sx, 0.63, sz), 0.135, 0.135, "chrome", sides=12)
    add_cyl(body, (sx, 0.625, sz), (sx, 0.640, sz), 0.140, 0.140, "brass-warm", sides=12)
    add_cyl(body, (sx, 0.635, sz), (sx, 0.645, sz), 0.132, 0.132, "head", sides=12)
    # Pair of drumsticks resting across snare
    add_cyl(body, (sx - 0.13, 0.652, sz + 0.04), (sx + 0.13, 0.654, sz - 0.04), 0.006, 0.004, "wood", sides=5)
    add_cyl(body, (sx - 0.11, 0.652, sz - 0.05), (sx + 0.14, 0.654, sz + 0.02), 0.006, 0.004, "wood", sides=5)

    # 5. Hi-hat stand & twin brass cymbals
    hx, hz = 0.44, -0.18
    add_cyl(body, (hx, 0.08, hz), (hx, 0.94, hz), 0.009, 0.007, "chrome", sides=6)
    for k in range(3):
        a = math.radians(45 + k * 120)
        add_cyl(body, (hx, 0.16, hz), (hx + 0.12 * math.cos(a), 0.0, hz + 0.12 * math.sin(a)), 0.007, 0.007, "chrome", sides=6)
    add_cyl(body, (hx, 0.84, hz), (hx, 0.855, hz), 0.135, 0.04, "brass-warm", sides=12)
    add_cyl(body, (hx, 0.865, hz), (hx, 0.885, hz), 0.135, 0.035, "brass", sides=12)

    # 6. Crash cymbal on boom stand (left)
    cx, cz = -0.30, 0.10
    add_cyl(body, (cx, 0.08, cz), (cx, 1.02, cz), 0.010, 0.008, "chrome", sides=6)
    for k in range(3):
        a = math.radians(15 + k * 120)
        add_cyl(body, (cx, 0.18, cz), (cx + 0.15 * math.cos(a), 0.0, cz + 0.15 * math.sin(a)), 0.008, 0.008, "chrome", sides=6)
    add_cyl(body, (cx, 1.00, cz), (cx + 0.03, 1.035, cz + 0.05), 0.21, 0.04, "brass", sides=14)
    add_cyl(body, (cx + 0.03, 1.035, cz + 0.05), (cx + 0.035, 1.055, cz + 0.058), 0.015, 0.012, "iron", sides=6)

    # 7. Compact drum throne behind bass drum
    thx, thz = 0.0, -0.44
    add_cyl(body, (thx, 0.12, thz), (thx, 0.44, thz), 0.014, 0.012, "chrome", sides=6)
    for k in range(3):
        a = math.radians(60 + k * 120)
        add_cyl(body, (thx, 0.16, thz), (thx + 0.15 * math.cos(a), 0.0, thz + 0.15 * math.sin(a)), 0.009, 0.009, "iron", sides=6)
    add_cyl(body, (thx, 0.43, thz), (thx, 0.50, thz), 0.135, 0.135, "seat", sides=12)

    return body


def main() -> None:
    args = arguments("Build the drum kit prop (object/drum-kit).")
    empty_scene()
    obj = build().finish("drum-kit")
    export_glb(args.out)
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 1.15)


if __name__ == "__main__":
    main()
