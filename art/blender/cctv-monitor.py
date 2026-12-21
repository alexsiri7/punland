"""Retro boxy CRT security monitor (`object/cctv-monitor`), Act 3:
Lionel Rent-chie's `CAM 4: FLAT 4` monitor from the security room, which Paws steals
and loops with rehearsal footage to build his Act 3 alibi.

Dimensions: ~0.42 m wide × 0.38 m tall × 0.36 m deep, origin at bottom centre via `rest()`.
Strictly <= 2,000 triangles total across base + `state_live` + `state_loop`.

Two switchable screen states (both children of root, `state_live` first/default in glTF):
- `state_live`: green-tinted glowing CRT screen showing Paws's empty Gutter Lane bedsit
  (glowing pink kebab window, round cat bed, pinned posters, scanline bars, red `REC` dot).
- `state_loop`: same CRT housing, screen showing stylized orange cat Paws with guitar
  rehearsing in front of the bed, with amber/green timestamp bar `14:32` and `LOOP` badge.

    blender -b --factory-startup --python art/blender/cctv-monitor.py -- \\
        --out frontend/public/models/objects/cctv-monitor.glb \\
        [--previews docs/screenshots/blender/cctv-monitor]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from mathutils import Matrix

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, lathe, placed, rest

COLOURS = {
    # Retro boxy charcoal CRT housing & hardware
    "chassis": "#353742",      # Main charcoal steel CRT monitor shell
    "chassis-dark": "#23252D", # Deep recessed bezel cavity, rear vents & rubber feet
    "bezel": "#484B58",        # Front raised CRT bezel frame
    "panel": "#2B2D36",        # Lower-right control strip recess
    "dial": "#9E9CA8",         # Rotary brightness/contrast dials & coax jack
    "dial-cap": "#23252D",     # Dial face / indicator
    "handle": "#585B68",       # Top recessed metal carry bar
    "led-green": "#5FA39A",    # Power LED indicator
    # Self-lit CRT screen materials (matching look.ts GLOW_MATERIALS)
    "screen-glow": "#3E7A62",  # Green-tinted glowing phosphor CRT screen base
    "bulb": "#E8423B",         # Bright glowing red REC dot (GLOW_MATERIALS)
    "neon": "#F26B9E",         # Pink kebab-shop window glow on CCTV screen (GLOW_MATERIALS)
    "lamp-amber": "#E8B566",   # Glowing amber timestamp bar & LOOP badge (GLOW_MATERIALS)
    "window-glow": "#C8E6C0",  # Bright phosphor highlight / 7-segment digits (GLOW_MATERIALS)
    # Stylized flat silhouette tones rendered on the CCTV phosphor screen
    "cctv-dark": "#1E3B32",    # Dark room walls / shadows on green CRT
    "cctv-mid": "#2E5A4B",     # Floor / bed outline on green CRT
    "cctv-poster": "#548E7E",  # Pinned wall posters on green CRT
    "paws-fur": "#D88A4A",     # Paws's ginger cat silhouette (STYLE.md)
    "paws-hoodie": "#4F6A8A",  # Paws's blue hoodie (STYLE.md)
    "paws-jeans": "#26262C",   # Paws's jeans (STYLE.md)
    "paws-guitar": "#8A5A34",  # Paws's guitar (STYLE.md)
    "paws-muzzle": "#EBC9A4",  # Paws's snout / highlights (STYLE.md)
}

# Screen glass opening geometry (glTF coords before rest() shift)
# Monitor body spans x ∈ [-0.21, 0.21] (0.42 m), y ∈ [0.02, 0.38] (0.36 m + 0.02 m feet = 0.38 m), z ∈ [-0.18, 0.18]
SCR_X0, SCR_X1 = -0.175, 0.125  # 0.30 m wide CRT tube (leaves 0.085 m right column for control dials!)
SCR_Y0, SCR_Y1 = 0.068, 0.332   # 0.264 m tall CRT tube
SCR_Z = 0.162                   # Recessed slightly behind front bezel at z = 0.180


def _add_7seg_digit(body: Body, ch: str, cx: float, cy: float, w: float, h: float, z0: float, z1: float, part: str) -> None:
    """Crisp ultra-low-poly 7-segment digit (<= 7 boxes -> <= 84 tris max, usually ~48 tris)."""
    # Segments: a=top, b=top-right, c=bot-right, d=bot, e=bot-left, f=top-left, g=mid
    segs_map = {
        "0": "abcdef",
        "1": "bc",
        "2": "abdeg",
        "3": "abcdg",
        "4": "bcfg",
        "5": "acdfg",
        "6": "acdefg",
        "7": "abc",
        "8": "abcdefg",
        "9": "abcdfg",
        "L": "def",
        "O": "abcdef",
        "P": "abefg",
    }
    t = max(0.0028, w * 0.22)
    hw, hh = w / 2.0, h / 2.0
    segs = segs_map.get(ch, "")
    if "a" in segs:
        box(body, (cx - hw, cy + hh - t, z0), (cx + hw, cy + hh, z1), part)
    if "d" in segs:
        box(body, (cx - hw, cy - hh, z0), (cx + hw, cy - hh + t, z1), part)
    if "g" in segs:
        box(body, (cx - hw, cy - t * 0.5, z0), (cx + hw, cy + t * 0.5, z1), part)
    if "f" in segs:
        box(body, (cx - hw, cy, z0), (cx - hw + t, cy + hh, z1), part)
    if "e" in segs:
        box(body, (cx - hw, cy - hh, z0), (cx - hw + t, cy, z1), part)
    if "b" in segs:
        box(body, (cx + hw - t, cy, z0), (cx + hw, cy + hh, z1), part)
    if "c" in segs:
        box(body, (cx + hw - t, cy - hh, z0), (cx + hw, cy, z1), part)


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Charcoal boxy CRT security monitor chassis, bezel, dials, rear CRT hump & coax jack."""
    body = Body(mats)

    # 1. Four stubby rubber feet raising chassis to y = 0.020
    for fx in (-0.165, 0.165):
        for fz in (-0.115, 0.125):
            box(body, (fx - 0.024, 0.0, fz - 0.024), (fx + 0.024, 0.020, fz + 0.024), "chassis-dark")

    # 2. Main front cube chassis (0.42 m wide × 0.36 m tall)
    box(body, (-0.210, 0.020, -0.095), (0.210, 0.380, 0.160), "chassis")
    # Tapered rear CRT cathode-tube hump
    body.hull(
        [
            (-0.185, 0.045, -0.095), (0.185, 0.045, -0.095),
            (0.185, 0.355, -0.095), (-0.185, 0.355, -0.095),
            (-0.125, 0.095, -0.180), (0.125, 0.095, -0.180),
            (0.125, 0.305, -0.180), (-0.125, 0.305, -0.180),
        ],
        "chassis",
    )
    # Rear BNC coaxial input jack & recessed vent plate
    box(body, (-0.095, 0.125, -0.184), (0.095, 0.275, -0.178), "chassis-dark")
    lathe(
        body,
        [(0.0, 0.011), (0.024, 0.011), (0.026, 0.008)],
        "dial",
        placed((-90.0, 0.0, 0.0), (0.045, 0.165, -0.182)),
        sides=6,
    )

    # 3. Top ventilation slots (3 recessed dark bars) & sturdy top metal carry handle
    for vz in (-0.065, -0.020, 0.025):
        box(body, (-0.145, 0.378, vz), (0.145, 0.384, vz + 0.018), "chassis-dark")
    # Recessed industrial top grip bars
    box(body, (-0.085, 0.380, 0.060), (-0.068, 0.402, 0.078), "handle")
    box(body, (0.068, 0.380, 0.060), (0.085, 0.402, 0.078), "handle")
    box(body, (-0.085, 0.396, 0.058), (0.085, 0.410, 0.080), "handle")

    # 4. Chunky front CRT bezel framing the recessed screen opening
    z0, z1 = 0.158, 0.180
    box(body, (-0.212, 0.332, z0), (0.212, 0.382, z1), "bezel")       # top bar
    box(body, (-0.212, 0.018, z0), (0.212, 0.068, z1), "bezel")       # bottom bar
    box(body, (-0.212, 0.068, z0), (SCR_X0, 0.332, z1), "bezel")      # left bar
    box(body, (SCR_X1, 0.068, z0), (0.212, 0.332, z1), "bezel")       # right control bezel column
    # Inner dark bezel shadow lip around screen
    box(body, (SCR_X0 - 0.008, SCR_Y0 - 0.008, 0.155), (SCR_X1 + 0.008, SCR_Y1 + 0.008, 0.161), "chassis-dark")

    # 5. Right-hand control strip: recessed panel, 3 rotary dials, power switch & green LED
    cx = 0.168
    box(body, (0.136, 0.076, 0.175), (0.200, 0.324, 0.183), "panel")
    for dy in (0.282, 0.228, 0.174):
        lathe(
            body,
            [(0.0, 0.018), (0.016, 0.017), (0.018, 0.014)],
            "dial",
            placed((90.0, 0.0, 0.0), (cx, dy, 0.181)),
            sides=8,
        )
        box(body, (cx - 0.003, dy, 0.197), (cx + 0.003, dy + 0.013, 0.201), "dial-cap")
    # Chunky rocker power button & tiny glowing power LED + speaker grille slits
    box(body, (cx - 0.018, 0.118, 0.180), (cx + 0.018, 0.140, 0.194), "chassis-dark")
    box(body, (cx - 0.007, 0.094, 0.181), (cx + 0.007, 0.106, 0.189), "led-green")
    # Small speaker grille slots along bottom bezel under screen
    for sx in (-0.14, -0.09, -0.04, 0.01, 0.06):
        box(body, (sx, 0.036, 0.178), (sx + 0.032, 0.046, 0.183), "chassis-dark")

    return body.finish("cctv-monitor")


def _build_room_backdrop(body: Body) -> None:
    """Shared simplified Gutter Lane bedsit backdrop rendered on the green CRT phosphor screen."""
    # Glowing green CRT phosphor screen plate
    box(body, (SCR_X0, SCR_Y0, SCR_Z - 0.004), (SCR_X1, SCR_Y1, SCR_Z + 0.001), "screen-glow")

    # Perspective back-wall & floor tones inside the CCTV feed
    box(body, (SCR_X0 + 0.006, SCR_Y0 + 0.006, SCR_Z), (SCR_X1 - 0.006, SCR_Y0 + 0.075, SCR_Z + 0.003), "cctv-mid")
    box(body, (SCR_X0 + 0.006, SCR_Y0 + 0.075, SCR_Z), (SCR_X1 - 0.006, SCR_Y1 - 0.006, SCR_Z + 0.0025), "cctv-dark")

    # Iconic glowing pink kebab-shop window on back wall of Paws's room!
    box(body, (-0.055, 0.175, SCR_Z + 0.002), (0.048, 0.278, SCR_Z + 0.005), "neon")
    # Window sash crossbars
    box(body, (-0.055, 0.224, SCR_Z + 0.004), (0.048, 0.231, SCR_Z + 0.0065), "cctv-dark")
    box(body, (-0.006, 0.175, SCR_Z + 0.004), (0.001, 0.278, SCR_Z + 0.0065), "cctv-dark")

    # Paws's round cat bed silhouette on lower-left floor
    box(body, (-0.155, 0.095, SCR_Z + 0.002), (-0.060, 0.140, SCR_Z + 0.0055), "cctv-poster")
    box(body, (-0.145, 0.118, SCR_Z + 0.004), (-0.070, 0.136, SCR_Z + 0.0065), "screen-glow")

    # Pinned band posters on left wall & crooked wardrobe on right
    box(body, (-0.150, 0.215, SCR_Z + 0.002), (-0.116, 0.268, SCR_Z + 0.005), "cctv-poster")
    box(body, (-0.106, 0.200, SCR_Z + 0.002), (-0.076, 0.246, SCR_Z + 0.005), "cctv-poster")
    box(body, (0.066, 0.115, SCR_Z + 0.002), (0.114, 0.282, SCR_Z + 0.005), "cctv-mid")

    # Subtle CRT phosphor scanline bars across the screen
    for sy in (0.108, 0.160, 0.212, 0.264):
        box(body, (SCR_X0 + 0.006, sy, SCR_Z + 0.0068), (SCR_X1 - 0.006, sy + 0.003, SCR_Z + 0.0078), "screen-glow")


def build_state_live(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    """Default state (`state_live`): empty Gutter Lane room feed with blinking red REC dot."""
    body = Body(mats)
    _build_room_backdrop(body)

    # Top-left blinking red REC dot (`bulb` — self-lit red!) + green LIVE bar
    box(body, (-0.158, 0.296, SCR_Z + 0.006), (-0.138, 0.316, SCR_Z + 0.011), "bulb")
    box(body, (-0.128, 0.301, SCR_Z + 0.006), (-0.078, 0.312, SCR_Z + 0.010), "window-glow")

    # Bottom-left minimal timestamp dash bar
    box(body, (-0.158, 0.080, SCR_Z + 0.005), (-0.040, 0.095, SCR_Z + 0.009), "screen-glow")

    obj = body.finish("state_live")
    obj.parent = parent
    return obj


def build_state_loop(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    """Alibi loop state (`state_loop`): Paws (stylized orange cat with blue hoodie & guitar)
    rehearsing in front of the bed, with glowing amber/green `14:32` timestamp & `LOOP` badge."""
    body = Body(mats)
    _build_room_backdrop(body)

    # 1. Stylized orange cat Paws rehearsing right in front of the bed & pink kebab window!
    #    Centred around x = -0.025, y = 0.105..0.285
    z0, z1 = SCR_Z + 0.007, SCR_Z + 0.012
    px = -0.025

    # Legs (dark jeans) & sneakers
    box(body, (px - 0.026, 0.112, z0), (px - 0.008, 0.168, z1), "paws-jeans")
    box(body, (px + 0.006, 0.112, z0), (px + 0.024, 0.168, z1), "paws-jeans")
    box(body, (px - 0.032, 0.105, z0), (px - 0.006, 0.115, z1 + 0.001), "window-glow")
    box(body, (px + 0.004, 0.105, z0), (px + 0.032, 0.115, z1 + 0.001), "window-glow")

    # Ginger tail curling out to the left
    box(body, (px - 0.056, 0.155, z0), (px - 0.024, 0.169, z1), "paws-fur")
    box(body, (px - 0.064, 0.166, z0), (px - 0.050, 0.194, z1), "paws-fur")

    # Blue hoodie torso & arms gripping guitar
    box(body, (px - 0.028, 0.164, z0), (px + 0.028, 0.226, z1), "paws-hoodie")
    box(body, (px - 0.044, 0.180, z0), (px - 0.024, 0.218, z1), "paws-hoodie")
    box(body, (px + 0.024, 0.184, z0), (px + 0.050, 0.212, z1), "paws-hoodie")

    # Ginger cat head with sharp angular pointed cat ears & snout!
    box(body, (px - 0.024, 0.226, z0), (px + 0.024, 0.266, z1 + 0.001), "paws-fur")
    # Pointed left & right cat ears (wedges via hull)
    body.hull(
        [
            (px - 0.025, 0.264, z0), (px - 0.007, 0.264, z0), (px - 0.022, 0.289, z0),
            (px - 0.025, 0.264, z1 + 0.001), (px - 0.007, 0.264, z1 + 0.001), (px - 0.022, 0.289, z1 + 0.001),
        ],
        "paws-fur",
    )
    body.hull(
        [
            (px + 0.007, 0.264, z0), (px + 0.025, 0.264, z0), (px + 0.022, 0.289, z0),
            (px + 0.007, 0.264, z1 + 0.001), (px + 0.025, 0.264, z1 + 0.001), (px + 0.022, 0.289, z1 + 0.001),
        ],
        "paws-fur",
    )
    # Pale muzzle & expressive dark eyes
    box(body, (px - 0.013, 0.232, z1), (px + 0.013, 0.245, z1 + 0.002), "paws-muzzle")
    box(body, (px - 0.015, 0.249, z1), (px - 0.006, 0.256, z1 + 0.002), "cctv-dark")
    box(body, (px + 0.006, 0.249, z1), (px + 0.015, 0.256, z1 + 0.002), "cctv-dark")

    # Wooden guitar slung diagonally across Paws's torso (rehearsing!)
    gtr_p = placed(turn=(0.0, 0.0, 22.0), move=(px + 0.006, 0.194, z1 + 0.002))
    box(body, (-0.044, -0.022, 0.0), (0.006, 0.022, 0.004), "paws-guitar", gtr_p)    # guitar body
    box(body, (-0.026, -0.008, 0.003), (-0.012, 0.008, 0.0055), "cctv-dark", gtr_p)  # soundhole
    box(body, (0.004, -0.006, 0.0), (0.072, 0.006, 0.004), "paws-muzzle", gtr_p)     # neck
    box(body, (0.070, -0.011, 0.0), (0.088, 0.011, 0.0045), "paws-guitar", gtr_p)    # headstock

    # 2. Top-left red REC dot & top-right amber `LOOP` badge!
    box(body, (-0.158, 0.296, z0), (-0.140, 0.314, z1), "bulb")
    # Glowing amber LOOP badge backing box (top right of screen)
    box(body, (0.014, 0.292, z0), (0.112, 0.320, z1), "lamp-amber")
    for idx, ch in enumerate("LOOP"):
        _add_7seg_digit(body, ch, 0.030 + idx * 0.022, 0.306, 0.015, 0.020, z1, z1 + 0.0025, "cctv-dark")

    # 3. Glowing amber/green bottom timestamp bar reading `14:32`!
    box(body, (-0.162, 0.074, z0), (0.112, 0.104, z1), "cctv-dark")
    box(body, (-0.162, 0.102, z0), (0.112, 0.1055, z1 + 0.001), "lamp-amber")
    # Crisp 7-segment `14:32` digits in glowing amber!
    digits = [("1", -0.140), ("4", -0.115), ("3", -0.076), ("2", -0.050)]
    for ch, dx in digits:
        _add_7seg_digit(body, ch, dx, 0.089, 0.016, 0.021, z1, z1 + 0.0025, "lamp-amber")
    # Colon dots between 14 and 32
    box(body, (-0.098, 0.092, z1), (-0.093, 0.096, z1 + 0.0025), "lamp-amber")
    box(body, (-0.098, 0.082, z1), (-0.093, 0.086, z1 + 0.0025), "lamp-amber")
    # Green-phosphor progress loop bar to the right of `14:32`
    box(body, (-0.024, 0.085, z1), (0.098, 0.093, z1 + 0.002), "window-glow")

    obj = body.finish("state_loop")
    obj.parent = parent
    return obj


def _add_alibi_photo_text(mats: dict[str, bpy.types.Material], shift) -> list[bpy.types.Object]:
    """Temporary crisp Bebas Neue overlay labels added ONLY for the 800x600 Case Board photo
    (never exported into the glb, keeping glb well below 2,000 tris)."""
    from lib.preview import REPO
    from lib.scene import GLTF_TO_BLENDER, SIGN_FONT

    font_path = os.path.join(REPO, SIGN_FONT)
    font = bpy.data.fonts.load(font_path, check_existing=True)
    created: list[bpy.types.Object] = []

    def label(name: str, text: str, mat_key: str, height: float, pos: Point) -> None:
        curve = bpy.data.curves.new(name, "FONT")
        curve.font = font
        curve.body = text
        curve.size = height / 0.7
        curve.space_character = 1.08
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.resolution_u = 2
        obj = bpy.data.objects.new(name, curve)
        bpy.context.scene.collection.objects.link(obj)
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(obj)
        bpy.data.curves.remove(curve)
        mesh.materials.append(mats[mat_key])
        mobj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(mobj)
        mobj.matrix_world = Matrix.Translation(blender(pos) + shift) @ GLTF_TO_BLENDER.to_4x4()
        created.append(mobj)

    # Clean high-contrast Case Board CCTV overlay text on top of the screen
    z_txt = SCR_Z + 0.017
    label("photo-cam", "CAM 4  ·  FLAT 4", "window-glow", 0.017, (-0.068, 0.305, z_txt))
    label("photo-stamp", "14:32  ·  GUTTER LN", "lamp-amber", 0.020, (-0.025, 0.088, z_txt))
    return created


def main() -> None:
    args = arguments("Build Rent-chie's retro boxy CRT security monitor (object/cctv-monitor).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}

    root = build_base(mats)
    s_live = build_state_live(mats, root)
    s_loop = build_state_loop(mats, root)

    # Rest root on y = 0 and apply identical shift to both state children so they align perfectly
    shift = rest(root)
    for child in (s_live, s_loop):
        for v in child.data.vertices:
            v.co += shift

    # Grip anchor at the top carry handle in case Paws carries the monitor
    grip = bpy.data.objects.new("anchor_grip", None)
    bpy.context.scene.collection.objects.link(grip)
    grip.parent = root
    grip.location = blender((0.0, 0.402, 0.068)) + shift

    t_base = sum(len(p.vertices) - 2 for p in root.data.polygons)
    t_live = sum(len(p.vertices) - 2 for p in s_live.data.polygons)
    t_loop = sum(len(p.vertices) - 2 for p in s_loop.data.polygons)
    total = t_base + t_live + t_loop
    print(f"cctv-monitor: base={t_base}, state_live={t_live}, state_loop={t_loop}, total={total} triangles")
    assert total <= 2000, f"cctv-monitor exceeds 2,000 tri budget: {total}"

    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, inventory, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()

        # 1. Default state_live turnaround
        s_loop.hide_render = True
        s_live.hide_render = False
        turnaround(root, folder, 0.46)

        # 2. Inventory tile showing default state_live
        fl.hide_render = True
        inventory(root, folder)
        fl.hide_render = False

        # 3. state_loop hero preview (three-quarter & front)
        s_live.hide_render = True
        s_loop.hide_render = False
        centre = blender((0.0, 0.205, 0.0))
        cam_loop = camera("state-loop", centre + blender((-0.38, 0.14, 1.45)), centre, ortho=0.52)
        render(os.path.join(folder, "state-loop.png"), cam_loop)

        # 4. Crisp 800x600 Case Board close-up of state_loop's glowing screen (Paws rehearsing at 14:32 · GUTTER LN)
        #    Saved as PNG in previews folder; convert to frontend/public/pictures/detectives-office/cctv-alibi.webp via PIL.
        fl.hide_render = True
        photo_labels = _add_alibi_photo_text(mats, shift)
        # Replace bottom bar area cleanly behind our crisp "14:32 · GUTTER LN" label so there's zero double text!
        mask_body = Body(mats)
        box(mask_body, (-0.163, 0.073, SCR_Z + 0.013), (0.113, 0.102, SCR_Z + 0.0155), "cctv-dark")
        mask_obj = mask_body.finish("photo-mask")
        for v in mask_obj.data.vertices:
            v.co += shift
        from lib.preview import toon
        for m in mask_obj.data.materials:
            if m and any(n.type == "BSDF_PRINCIPLED" for n in m.node_tree.nodes):
                toon(m)
        scr_cx = 0.5 * (SCR_X0 + SCR_X1)
        scr_cy = 0.5 * (SCR_Y0 + SCR_Y1)
        scr_focus = blender((scr_cx, scr_cy, SCR_Z)) + shift
        cam_photo = camera(
            "alibi-photo",
            scr_focus + blender((0.0, 0.0, 1.2)),
            scr_focus,
            ortho=0.312,
        )
        render(os.path.join(folder, "cctv-alibi-800x600.png"), cam_photo, 800, 600)
        for tmp in (*photo_labels, mask_obj):
            bpy.data.objects.remove(tmp)


if __name__ == "__main__":
    main()
