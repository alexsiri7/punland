"""Retro black VHS alibi cassette tape (`object/alibi-tape`), Act 3:
the rehearsal footage tape Paws uses to loop Rent-chie's CCTV monitor.

Rests flat on the ground (`rest()`, origin at bottom centre, y = 0). Features a matte
charcoal cassette shell with hinged dust flap, recessed clear spool windows revealing
twin white toothed tape spools (one fuller than the other with wound magnetic tape),
and a cream-white spine + top label stripe marked with a bold red `REC` dot.

Strictly <= 2,000 tris, glTF axes (+Y up, +Z front), untextured flat palette colours.

    blender -b --factory-startup --python art/blender/alibi-tape.py -- \\
        --out frontend/public/models/objects/alibi-tape.glb \\
        [--previews docs/screenshots/blender/alibi-tape]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, lathe, placed, rest

COLOURS = {
    "shell": "#26272E",       # Matte charcoal-black VHS cassette body
    "flap": "#34363F",        # Hinged front tape-guard dust flap
    "cavity": "#18191F",      # Dark recessed interior behind spool windows
    "window": "#8FA0AA",      # Pale clear-acrylic window rim/glint
    "spool": "#E8E4DC",       # Twin white toothed VHS tape reels
    "tape-coil": "#1E1D24",   # Dark magnetic tape wound around spools
    "label": "#E8E4DC",       # Cream-white top & spine sticker label
    "label-band": "#5FA39A",  # Indie-dusk teal cassette label accent stripe
    "ink": "#2A1C1A",         # Handwritten label stripes
    "rec-red": "#C8483B",     # Bold red REC dot on label & spine
}


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # Stylized VHS cassette resting flat on y = 0 (~0.24 m × 0.036 m × 0.138 m)
    w, h, d = 0.240, 0.036, 0.138
    hw, hd = w / 2.0, d / 2.0

    # 1. Main charcoal cassette shell (lower half + upper deck with recessed window channel)
    box(body, (-hw, 0.0, -hd), (hw, h * 0.56, hd - 0.016), "shell")
    # Front hinged dust-guard flap along +Z edge
    box(body, (-hw + 0.002, 0.001, hd - 0.018), (hw - 0.002, h, hd), "flap")
    # Upper deck framing around the twin spool window bay
    box(body, (-hw, h * 0.54, -hd), (hw, h, -0.028), "shell")          # rear strip (under top label)
    box(body, (-hw, h * 0.54, 0.032), (hw, h, hd - 0.016), "shell")    # front strip behind flap
    box(body, (-hw, h * 0.54, -0.030), (-0.088, h, 0.034), "shell")    # left margin
    box(body, (0.088, h * 0.54, -0.030), (hw, h, 0.034), "shell")      # right margin
    box(body, (-0.022, h * 0.54, -0.030), (0.022, h, 0.034), "shell")  # centre bridge between windows

    # Side finger-grip ribs along left & right edges
    for sx in (-hw - 0.002, hw - 0.001):
        for gz in (-0.044, -0.024, -0.004, 0.016):
            box(body, (sx, 0.006, gz), (sx + 0.003, h - 0.006, gz + 0.009), "flap")

    # 2. Recessed dark spool bays & twin white toothed VHS reels visible through the windows
    for sx, tape_r in ((-0.055, 0.034), (0.055, 0.024)):
        # Recessed dark cavity floor
        box(body, (sx - 0.034, h * 0.50, -0.029), (sx + 0.034, h * 0.62, 0.033), "cavity")
        # Magnetic tape pack wound on the spool (left spool fuller than right!)
        lathe(
            body,
            [(h * 0.61, tape_r), (h * 0.84, tape_r)],
            "tape-coil",
            placed((0, 0, 0), (sx, 0.0, 0.002)),
            sides=12,
        )
        # White spool hub + outer white flange ring
        lathe(
            body,
            [(h * 0.61, 0.017), (h * 0.88, 0.017), (h * 0.88, 0.010), (h * 0.72, 0.010)],
            "spool",
            placed((0, 0, 0), (sx, 0.0, 0.002)),
            sides=10,
        )
        # 5 little white drive teeth inside the spool hub
        for k in range(5):
            ang = 2.0 * math.pi * k / 5.0
            tx = sx + 0.0105 * math.cos(ang)
            tz = 0.002 + 0.0105 * math.sin(ang)
            box(body, (tx - 0.0022, h * 0.72, tz - 0.0022), (tx + 0.0022, h * 0.89, tz + 0.0022), "spool")
        # Crisp thin clear-window corner bevel rails & subtle corner glint accent
        box(body, (sx - 0.032, h * 0.93, -0.027), (sx + 0.032, h * 0.96, -0.0245), "window")
        box(body, (sx - 0.032, h * 0.93, 0.0285), (sx + 0.032, h * 0.96, 0.031), "window")
        glint_p = placed(turn=(0.0, 34.0, 0.0), move=(sx - 0.019, h * 0.955, -0.012))
        box(body, (-0.0020, 0.0, -0.010), (0.0020, 0.0020, 0.010), "window", glint_p)

    # 3. Cream-white top-face label stripe (rear half) with teal band, dark ink lines & red REC dot
    box(body, (-0.096, h - 0.001, -hd + 0.008), (0.096, h + 0.003, -0.033), "label")
    box(body, (-0.096, h + 0.002, -hd + 0.008), (0.096, h + 0.0045, -hd + 0.018), "label-band")
    # Stylized handwritten label text stripes ("FLAT 4 · 14:32 ALIBI")
    box(body, (-0.052, h + 0.002, -0.047), (0.048, h + 0.0048, -0.042), "ink")
    box(body, (-0.052, h + 0.002, -0.039), (0.022, h + 0.0048, -0.035), "ink")
    # Prominent solid red REC dot on top label left side (capped cleanly at r=0)
    lathe(
        body,
        [(h + 0.002, 0.0), (h + 0.002, 0.0085), (h + 0.0055, 0.0085), (h + 0.0055, 0.0)],
        "rec-red",
        placed((0, 0, 0), (-0.075, 0.0, -0.043)),
        sides=10,
    )

    # 4. Cream-white spine label along the rear edge (-Z) with matching red REC dot & ink bar
    box(body, (-0.094, 0.006, -hd - 0.003), (0.094, h - 0.006, -hd + 0.001), "label")
    box(body, (-0.080, 0.011, -hd - 0.005), (-0.066, h - 0.011, -hd - 0.002), "rec-red")
    box(body, (-0.054, 0.015, -hd - 0.005), (0.064, 0.021, -hd - 0.002), "ink")

    # Small label badge on the centre bridge between the two spool windows
    box(body, (-0.016, h - 0.001, -0.018), (0.016, h + 0.003, 0.022), "label")
    box(body, (-0.010, h + 0.002, -0.006), (0.010, h + 0.0045, 0.006), "rec-red")

    return body


def main() -> None:
    args = arguments("Build the retro black VHS alibi cassette tape (object/alibi-tape).")
    empty_scene()
    body = build()
    obj = body.finish("alibi-tape")
    shift = rest(obj)

    # Optional grip anchor on the right edge in case Paws carries the tape in-hand
    grip = bpy.data.objects.new("anchor_grip", None)
    bpy.context.scene.collection.objects.link(grip)
    grip.parent = obj
    grip.location = blender((0.085, 0.018, 0.0)) + shift

    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"alibi-tape: {tris} triangles")
    assert tris <= 2000, f"alibi-tape exceeds 2,000 tri budget: {tris}"

    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, inventory, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 0.28)
        # Extra high-angle hero shot showing top label, REC dot & twin white spools clearly
        centre = blender((0.0, 0.018, 0.0))
        cam_top = camera("top-angle", centre + blender((-0.18, 0.34, 0.38)), centre, ortho=0.32)
        render(os.path.join(folder, "top-three-quarter.png"), cam_top)
        fl.hide_render = True
        inventory(obj, folder)


if __name__ == "__main__":
    main()
