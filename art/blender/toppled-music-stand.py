"""The toppled music stand, object/toppled-music-stand (#485): one of the wreck props of the Song
Master's flat as a crime scene (Act 3). An orchestral folding steel music stand knocked sideways
across the floor: gunmetal slate-steel shaft with brass height-clamp wing-nut, folding tripod base
with diagonal struts and rubber foot caps, bevelled ventilated orchestral desk with deep music
shelf lip, twin brass spring page-clips, and a bent manuscript page still caught under a clip.

    blender -b --factory-startup --python art/blender/toppled-music-stand.py -- \\
        --out frontend/public/models/objects/toppled-music-stand.glb \\
        [--previews docs/screenshots/blender/toppled-music-stand]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of what it rests on.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, lathe, placed, plate, rest, tube

# Readable gunmetal slate-steel & warm antique brass (STYLE.md indie-dusk palette)
COLOURS = {
    "iron": "#4B4E5C",       # Gunmetal steel shaft, legs & desk frame (readable on dark floors!)
    "iron-dark": "#30323D",  # Clamps, rubber feet & recessed desk cutouts
    "brass": "#E3C58A",      # STYLE.md Sign gold: wing-nut, tilt knob & spring page-clips
    "brass-deep": "#C99A54", # Brass collars & hinges
    "paper": "#E6DBC4",      # Bent sheet-music page still caught under a page-clip
    "ink": "#2A1C1A",        # Musical staff lines on the trapped page
}

AT, TURN = (0.4, -0.5), 160.0
HEIGHT = 1.05


def stand(body: Body, place: Place) -> None:
    """Detailed folding orchestral music stand upright in its own frame, desk facing +z."""
    # 1. Folding tripod base: upper sliding collar, lower fixed hub, 3 legs, 3 diagonal braces & rubber feet
    collar_hi = 0.20
    collar_lo = 0.08
    for k in range(3):
        a = math.radians(90 + 120 * k)
        ca, sa = math.cos(a), math.sin(a)
        foot = (0.31 * ca, 0.0, 0.31 * sa)
        mid = (0.17 * ca, 0.095, 0.17 * sa)
        # Main splayed tripod leg
        tube(body, [(0.0, collar_hi, 0.0), mid, foot], [0.013, 0.011, 0.010], "iron", place, sides=6)
        # Diagonal folding brace connecting lower hub to mid-leg
        tube(body, [(0.0, collar_lo, 0.0), mid], [0.007, 0.007], "iron-dark", place, sides=5)
        # Chunky angled rubber foot cap resting cleanly on y = 0
        lathe(
            body,
            [(0.0, 0.0), (0.0, 0.020), (0.018, 0.018), (0.024, 0.012), (0.024, 0.0)],
            "iron-dark",
            place,
            sides=6,
            centre=foot,
        )

    # Lower hub cap + upper sliding tripod collar with brass locking ring
    lathe(body, [(collar_lo - 0.022, 0.0), (collar_lo - 0.022, 0.022), (collar_lo + 0.022, 0.022), (collar_lo + 0.022, 0.0)], "iron-dark", place, sides=8)
    lathe(body, [(collar_hi - 0.030, 0.0), (collar_hi - 0.030, 0.025), (collar_hi + 0.030, 0.025), (collar_hi + 0.030, 0.0)], "iron-dark", place, sides=8)
    lathe(body, [(collar_hi + 0.026, 0.022), (collar_hi + 0.038, 0.020)], "brass-deep", place, sides=8)

    # 2. Telescoping two-tier shaft + stepped height clamp + brass T-bar wing-nut
    lathe(body, [(collar_lo, 0.016), (0.62, 0.016)], "iron", place, sides=8)
    lathe(body, [(0.595, 0.017), (0.602, 0.025), (0.662, 0.025), (0.670, 0.017)], "iron-dark", place, sides=8)
    lathe(body, [(0.662, 0.022), (0.678, 0.018)], "brass-deep", place, sides=8)
    # Brass wing-nut screw + T-handle sticking out of the height clamp
    tube(body, [(0.020, 0.632, 0.0), (0.062, 0.632, 0.0)], 0.0065, "brass-deep", place, sides=5)
    tube(body, [(0.062, 0.604, 0.0), (0.062, 0.660, 0.0)], [0.007, 0.009, 0.007] if False else 0.0075, "brass", place, sides=6)
    # Upper slender telescoping inner shaft
    lathe(body, [(0.675, 0.0115), (HEIGHT, 0.0115)], "iron", place, sides=8)

    # 3. Rear brass tilt-joint clevis & thumbscrew behind the desk
    box(body, (-0.024, HEIGHT - 0.026, -0.024), (0.024, HEIGHT + 0.028, 0.020), "iron-dark", place)
    tube(body, [(-0.048, HEIGHT + 0.004, -0.006), (0.048, HEIGHT + 0.004, -0.006)], 0.007, "brass-deep", place, sides=6)
    knob_p = placed((0, 0, -90), (0.045, HEIGHT + 0.004, -0.006))
    lathe(body, [(0.0, 0.0), (0.0, 0.018), (0.014, 0.018), (0.014, 0.0)], "brass", lambda p: place(knob_p(p)), sides=8)

    # 4. Orchestral ventilated music desk (tilted back slightly on its pivot)
    tilt = placed((-16, 0, 0), (0.0, HEIGHT, 0.024))

    def desk(p):
        return place(tilt(p))

    # Main bevelled desk backplate + rear stamped mounting bracket + proud perimeter rim
    box(body, (-0.255, -0.022, -0.007), (0.255, 0.330, 0.007), "iron", desk)
    # Rear stamped steel mounting plate & reinforcement ribs so the back of the desk reads crisply
    box(body, (-0.065, 0.040, -0.018), (0.065, 0.195, -0.006), "iron-dark", desk)
    box(body, (-0.195, 0.105, -0.014), (0.195, 0.130, -0.006), "iron-dark", desk)
    # Brass mounting rivets on the rear bracket
    for rx in (-0.045, 0.045):
        for ry in (0.065, 0.170):
            box(body, (rx - 0.007, ry - 0.007, -0.022), (rx + 0.007, ry + 0.007, -0.016), "brass-deep", desk)
    # Perimeter steel frame rim (top, bottom, left, right) catching crisp toon light
    box(body, (-0.260, 0.312, -0.009), (0.260, 0.336, 0.014), "iron", desk)
    box(body, (-0.260, -0.024, -0.009), (-0.238, 0.336, 0.014), "iron", desk)
    box(body, (0.238, -0.024, -0.009), (0.260, 0.336, 0.014), "iron", desk)
    # Deep sheet-music shelf lip along bottom with small side end-stops
    box(body, (-0.260, -0.032, -0.009), (0.260, -0.018, 0.068), "iron", desk)
    box(body, (-0.260, -0.026, 0.060), (0.260, -0.004, 0.072), "iron-dark", desk)  # front lip rim
    # Classic 5 recessed dark orchestral ventilator slots + central brass lyre emblem bar
    for sx in (-0.18, -0.09, 0.0, 0.09, 0.18):
        h_lo = 0.035 if sx != 0.0 else 0.055
        h_hi = 0.275 if abs(sx) < 0.15 else 0.250
        box(body, (sx - 0.022, h_lo, 0.005), (sx + 0.022, h_hi, 0.013), "iron-dark", desk)
    # Brass music-desk trim bar & twin brass spring page-holder clips on the bottom shelf!
    box(body, (-0.232, -0.018, 0.010), (0.232, -0.004, 0.018), "brass-deep", desk)
    for cx in (-0.155, 0.155):
        box(body, (cx - 0.010, -0.018, 0.014), (cx + 0.010, 0.052, 0.024), "brass", desk)
        box(body, (cx - 0.012, 0.044, 0.012), (cx + 0.012, 0.056, 0.028), "brass", desk)

    # 5. One askew sheet of cream music paper still caught under the left brass clip!
    page_p = placed((0, 0, -14), (-0.08, 0.145, 0.020))

    def pg(p):
        return desk(page_p(p))

    box(body, (-0.105, -0.135, -0.002), (0.105, 0.135, 0.002), "paper", pg)
    # Crisp ink staves on the caught page
    for sy in (-0.08, -0.03, 0.02, 0.07):
        box(body, (-0.082, sy, 0.002), (0.082, sy + 0.010, 0.0045), "ink", pg)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # Knocked over sideways: resting on two tripod feet and the desk's edge, third leg up.
    stand(body, placed((0, 150, -84)))
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("toppled-music-stand")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 1.4)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
