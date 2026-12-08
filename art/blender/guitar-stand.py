"""The guitar stand prop, object/guitar-stand: tubular tripod stage stand for a bass or second
guitar on The Holding Pen's full-band stage (#392, #631). Features angled tripod legs with
tapered rubber feet, bevelled centre hub collar, contoured brass height clutch with T-knob
thumbscrew, telescoping chrome shaft with rubber backrest pad, curved foam-padded lower U-cradle
arms with domed end-caps, and a sculpted upper neck yoke with brass retaining latch.

Built from scratch every run, <= 2,000 triangles, origin at base centre (y = 0), glTF axes
(+Y up, +Z front).

    blender -b --factory-startup --python art/blender/guitar-stand.py -- \\
        --out frontend/public/models/objects/guitar-stand.glb \\
        [--previews docs/screenshots/blender/guitar-stand]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, limb
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import lathe, placed, tube

COLOURS = {
    "iron": "#1C1D22",      # STYLE.md UI ground ink: tubular tripod legs & lower column
    "iron-mid": "#34363F",  # STYLE.md Divider: cast tripod hub, cradle & yoke brackets
    "chrome": "#CFC9BE",    # STYLE.md icon stroke: telescoping upper shaft & rivet pins
    "rubber": "#4A464E",    # STYLE.md Kerb: tapered rubber feet, foam sleeves & pads
    "brass": "#C9A86A",     # brass height clutch collar, T-knob & retaining latch
}


def strut(body: Body, a, b, ra: float, rb: float, part: str, sides: int = 8) -> None:
    body.hull(limb(a, b, ra, rb, sides), part)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Three angled tripod legs with tapered bevelled rubber foot pads flush on y = 0
    for deg in (90, 210, 330):
        a = math.radians(deg)
        fx, fz = 0.215 * math.cos(a), 0.215 * math.sin(a)
        strut(body, (0.0, 0.165, 0.0), (fx, 0.018, fz), 0.011, 0.010, "iron", sides=8)
        # Bevelled cylindrical rubber foot pad (no raw box!)
        foot = [(0.000, 0.000), (0.000, 0.018), (0.006, 0.020), (0.022, 0.015), (0.026, 0.012), (0.026, 0.000)]
        lathe(body, foot, "rubber", placed((0, 0, 0), (fx, 0.0, fz)), sides=10)
        # Small chrome pivot rivet on tripod hub
        strut(body, (0.014 * math.cos(a), 0.165, 0.014 * math.sin(a)), (0.028 * math.cos(a), 0.165, 0.028 * math.sin(a)), 0.004, 0.004, "chrome", sides=5)

    # 2. Cast bevelled tripod hub collar, telescoping steel shaft & brass clutch with T-knob
    hub = [(0.115, 0.0), (0.115, 0.022), (0.130, 0.027), (0.185, 0.027), (0.198, 0.020), (0.198, 0.0)]
    lathe(body, hub, "iron-mid", sides=10)
    # Main lower steel column
    lathe(body, [(0.095, 0.0), (0.095, 0.016), (0.455, 0.016), (0.455, 0.0)], "iron", sides=10)
    # Contoured brass height-adjustment clutch collar
    clutch = [(0.436, 0.0), (0.436, 0.020), (0.444, 0.024), (0.484, 0.024), (0.494, 0.018), (0.494, 0.0)]
    lathe(body, clutch, "brass", sides=10)
    # Chunky knurled T-knob tightening thumbscrew sticking out +X from the brass clutch
    strut(body, (0.020, 0.465, 0.0), (0.050, 0.465, 0.0), 0.0055, 0.0055, "chrome", sides=6)
    lathe(body, [(-0.018, 0.0), (-0.018, 0.009), (-0.010, 0.012), (0.010, 0.012), (0.018, 0.009), (0.018, 0.0)], "brass", placed((0, 0, 0), (0.052, 0.465, 0.0)), sides=8)

    # Telescoping chrome upper shaft leaning slightly back for guitar balance
    strut(body, (0.0, 0.485, 0.0), (0.0, 0.742, -0.022), 0.0115, 0.0110, "chrome", sides=10)
    # Soft foam rubber backrest pad on the lower column where the guitar back leans
    pad = [(0.265, 0.0), (0.265, 0.018), (0.275, 0.023), (0.370, 0.023), (0.380, 0.018), (0.380, 0.0)]
    lathe(body, pad, "rubber", placed((0, 0, 0), (0.0, 0.0, 0.006)), sides=10)

    # 3. Lower curved U-shaped body cradle with foam-rubber sleeves & domed end-caps (facing +Z)
    strut(body, (0.0, 0.175, 0.010), (0.0, 0.165, 0.095), 0.013, 0.012, "iron-mid", sides=8)
    # Swivel cradle mounting block
    lathe(body, [(-0.020, 0.0), (-0.020, 0.016), (0.020, 0.016), (0.020, 0.0)], "iron-mid", placed((0, 0, 90), (0.0, 0.165, 0.095)), sides=8)
    for s in (-1, 1):
        # Curved steel arm sweeping out & forward
        strut(body, (0.0, 0.165, 0.095), (s * 0.088, 0.162, 0.112), 0.010, 0.010, "iron-mid", sides=7)
        # Smooth multi-segment curved foam rubber cradle sleeve + upturned front lip
        arm_spine = [
            (s * 0.084, 0.162, 0.112),
            (s * 0.116, 0.168, 0.140),
            (s * 0.122, 0.184, 0.210),
            (s * 0.122, 0.214, 0.244),
            (s * 0.122, 0.252, 0.256),
        ]
        tube(body, arm_spine, (0.014, 0.016, 0.016, 0.0155, 0.013), "rubber", sides=8)
        # Domed rubber end-cap
        lathe(body, [(0.0, 0.0), (0.0, 0.013), (0.009, 0.009), (0.013, 0.0)], "iron", placed((18, 0, 0), (s * 0.122, 0.252, 0.256)), sides=8)

    # 4. Sculpted upper neck yoke with curved rubber prongs & brass safety latch
    # Top stem cap + swivel bracket
    lathe(body, [(0.730, 0.0), (0.730, 0.017), (0.758, 0.017), (0.764, 0.012), (0.764, 0.0)], "iron-mid", placed((0, 0, 0), (0.0, 0.0, -0.022)), sides=8)
    strut(body, (0.0, 0.745, -0.022), (0.0, 0.752, 0.044), 0.011, 0.011, "iron-mid", sides=7)
    for s in (-1, 1):
        yoke_spine = [
            (0.0, 0.752, 0.042),
            (s * 0.032, 0.754, 0.056),
            (s * 0.046, 0.756, 0.088),
            (s * 0.044, 0.760, 0.128),
        ]
        tube(body, yoke_spine, (0.011, 0.012, 0.012, 0.010), "rubber", sides=7)
        # Little brass retaining-strap stud on tip
        lathe(body, [(0.0, 0.0), (0.0, 0.007), (0.008, 0.007), (0.008, 0.0)], "brass", placed((90, 0, 0), (s * 0.044, 0.760, 0.126)), sides=6)
    # Slightly arched brass/rubber safety strap across the yoke tips
    tube(body, [(-0.044, 0.760, 0.128), (0.0, 0.764, 0.138), (0.044, 0.760, 0.128)], 0.0042, "brass", sides=5)

    return body


def main() -> None:
    args = arguments("Build the guitar stand prop (object/guitar-stand).")
    empty_scene()
    obj = build().finish("guitar-stand")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 0.85, "holding-pen")


if __name__ == "__main__":
    main()
