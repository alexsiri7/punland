"""The Holding Pen's amps, object/amps (#729): two guitar amps stacked by the stage, a black combo
amp (grille cloth with cream piping, a brass control panel with chicken-head knobs, two input jacks
and a little red power light, a leather strap handle) set a little askew on a bigger 2x12 speaker
cabinet (black tolex, grille cloth, metal corners, side handles, feet), with a tangle of leads on
the floor in front: one from the combo's input coiling away, one in a loose loop with its jack
plug. About 1.1 m tall, standing on the floor; a set prop, so no `anchor_grip`.

    blender -b --factory-startup --python art/blender/amps.py -- \\
        --out frontend/public/models/objects/amps.glb \\
        [--previews docs/screenshots/blender/amps]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, ellipsoid, pipe
from lib.palette import material
from lib.props import Place, box, lathe, placed, rest, same

# STYLE.md palette: UI ground and the chrome darks for tolex and cloth, Flyer paper piping,
# Muted slate corners, Brass panel, Poster red power light, Wood shade strap.
COLOURS = {
    "tolex": "#1C1D22",  # online.py chrome-dark: black tolex
    "tolex-edge": "#26272E",  # STYLE.md UI ground: the cabinet's bevels and back
    "grille": "#3A3C46",  # online.py chrome-light: dark grille cloth
    "weave": "#4A4E59",  # online.py pigeon-dark: the cloth's woven bands
    "piping": "#D9CDB4",  # STYLE.md Flyer paper: cream piping round the cloth
    "metal": "#8E8B98",  # STYLE.md Muted slate: corner protectors, handles, jack plugs
    "panel": "#C9A86A",  # online.py brass: the combo's control panel
    "knob": "#E8E4DC",  # STYLE.md UI text: cream chicken-head knobs
    "power": "#C8483B",  # STYLE.md Poster red: the little power light
    "glow": "#FFE3A0",  # online.py bulbs: the light's lit middle
    "strap": "#3B281B",  # online.py wood-dark: the leather handle
    "lead": "#26272E",  # STYLE.md UI ground: black guitar leads
    "lead-red": "#8E3028",  # online.py red-dark: the mic lead
}

#: The cabinet: half width, top height, half depth.
CAB_X, CAB_TOP, CAB_Z = 0.37, 0.64, 0.18
FEET = 0.024
#: The combo: half width, height, half depth; where it sits on the cabinet and its turn.
COMBO_X, COMBO_H, COMBO_Z = 0.30, 0.41, 0.15
COMBO_AT = (-0.025, CAB_TOP, 0.012)
COMBO_TURN = 7.0


def grille(body: Body, x0: float, x1: float, y0: float, y1: float, z: float, bands: int, place: Place) -> None:
    """Grille cloth on a front at depth `z`: the cloth, woven bands across it and cream piping
    round it."""
    block(body, (x0, y0, z - 0.012), (x1, y1, z + 0.004), "grille", chamfer=0.006, place=place)
    step = (y1 - y0) / (bands + 1)
    for k in range(1, bands + 1):
        y = y0 + step * k
        box(body, (x0 + 0.012, y - 0.0035, z + 0.003), (x1 - 0.012, y + 0.0035, z + 0.0052), "weave", place=place)
    corners = [(x0 + 0.004, y0 + 0.004), (x1 - 0.004, y0 + 0.004), (x1 - 0.004, y1 - 0.004), (x0 + 0.004, y1 - 0.004)]
    pipe(body, [place((x, y, z + 0.004)) for x, y in corners], 0.0055, "piping", sides=4, closed=True)


def cabinet(body: Body) -> None:
    """The 2x12 speaker cabinet the combo stands on."""
    block(body, (-CAB_X, FEET, -CAB_Z), (CAB_X, CAB_TOP, CAB_Z), "tolex", chamfer=0.022)
    grille(body, -CAB_X + 0.035, CAB_X - 0.035, FEET + 0.045, CAB_TOP - 0.045, CAB_Z, 7, same)
    # A brass maker's plate, top left of the cloth.
    block(body, (-0.30, CAB_TOP - 0.115, CAB_Z + 0.004), (-0.17, CAB_TOP - 0.080, CAB_Z + 0.011), "panel", chamfer=0.003)
    box(body, (-0.285, CAB_TOP - 0.101, CAB_Z + 0.010), (-0.185, CAB_TOP - 0.094, CAB_Z + 0.013), "tolex")
    # Metal corner protectors on the front corners, and rubber feet.
    for sx in (-1, 1):
        for y in (FEET, CAB_TOP):
            sy = 1 if y == FEET else -1
            x = sx * CAB_X
            block(
                body,
                (min(x, x - sx * 0.055) - 0.003, min(y, y + sy * 0.055) - 0.003, CAB_Z - 0.055),
                (max(x, x - sx * 0.055) + 0.003, max(y, y + sy * 0.055) + 0.003, CAB_Z + 0.003),
                "metal",
                chamfer=0.006,
            )
        for sz in (-1, 1):
            box(body, (sx * (CAB_X - 0.07) - 0.03, 0.0, sz * (CAB_Z - 0.06) - 0.03),
                (sx * (CAB_X - 0.07) + 0.03, FEET + 0.002, sz * (CAB_Z - 0.06) + 0.03), "tolex-edge")
        # A recessed side handle: a dish and its bar.
        block(body, (sx * CAB_X - 0.008, 0.40, -0.07), (sx * CAB_X + 0.008, 0.45, 0.07), "metal", chamfer=0.004)
        block(body, (sx * (CAB_X + 0.004) - 0.010, 0.418, -0.05), (sx * (CAB_X + 0.004) + 0.010, 0.432, 0.05), "tolex-edge", chamfer=0.003)


def combo(body: Body) -> tuple[float, float, float]:
    """The combo amp on top, a little askew; gives where its input jack is, for the lead."""
    x0, y0, z0 = COMBO_AT
    place = placed(turn=(0, COMBO_TURN, 0), move=(x0, y0, z0))
    block(body, (-COMBO_X, 0.0, -COMBO_Z), (COMBO_X, COMBO_H, COMBO_Z), "tolex", chamfer=0.018, place=place)
    # The control panel: a brass strip along the top of the front, set in.
    py0, py1 = COMBO_H - 0.105, COMBO_H - 0.022
    block(body, (-COMBO_X + 0.022, py0, COMBO_Z - 0.010), (COMBO_X - 0.022, py1, COMBO_Z + 0.003), "panel", chamfer=0.004, place=place)
    grille(body, -COMBO_X + 0.03, COMBO_X - 0.03, 0.035, py0 - 0.018, COMBO_Z, 4, place)
    py = (py0 + py1) / 2
    face = COMBO_Z + 0.003
    # Two input jacks on the left.
    for x in (-0.245, -0.205):
        lathe(body, [(0.0, 0.0), (0.0, 0.011), (0.008, 0.011), (0.008, 0.0)], "tolex",
              place=lambda p, x=x: place(placed(turn=(90, 0, 0), move=(x, py, face))(p)), sides=8)
    # Six chicken-head knobs: a dark skirt and a cream pointer, each turned its own way.
    for k, x in enumerate((-0.140, -0.080, -0.020, 0.040, 0.100, 0.160)):
        knob = placed(turn=(90, 0, 0), move=(x, py, face))
        lathe(body, [(0.0, 0.0), (0.0, 0.015), (0.010, 0.015), (0.014, 0.012), (0.014, 0.0)], "tolex-edge",
              place=lambda p, knob=knob: place(knob(p)), sides=6)
        point = placed(turn=(0, 0, -50 + 37 * k), move=(x, py, face + 0.012))
        body.hull([place(point(q)) for q in ((-0.0045, 0.012, 0.0), (0.0045, 0.012, 0.0), (-0.0045, 0.012, 0.008),
                                              (0.0045, 0.012, 0.008), (0.0, -0.017, 0.0), (0.0, -0.017, 0.006))], "knob")
    # The red power light on the right, its middle lit.
    ellipsoid(body, (0.232, py, face + 0.004), (0.013, 0.013, 0.008), "power", place=place, segs=8, rings=3)
    ellipsoid(body, (0.229, py + 0.003, face + 0.010), (0.005, 0.005, 0.004), "glow", place=place, segs=6, rings=2)
    lathe(body, [(0.0, 0.016), (0.004, 0.016), (0.004, 0.0)], "metal",
          place=lambda p: place(placed(turn=(90, 0, 0), move=(0.232, py, face - 0.002))(p)), sides=8)
    # The leather strap handle on top, its two brass end caps.
    strap = [(-0.10, COMBO_H, 0.0), (-0.085, COMBO_H + 0.035, 0.0), (0.0, COMBO_H + 0.045, 0.0),
             (0.085, COMBO_H + 0.035, 0.0), (0.10, COMBO_H, 0.0)]
    for x in (-0.11, 0.11):
        block(body, (x - 0.022, COMBO_H - 0.004, -0.022), (x + 0.022, COMBO_H + 0.014, 0.022), "panel", chamfer=0.004, place=place)
    for dz in (-0.012, 0.012):
        pipe(body, [place((x, y, dz)) for x, y, _ in strap], 0.009, "strap", sides=4)
    jack = place((-0.245, py, face + 0.011))
    return jack


def leads(body: Body, jack: tuple[float, float, float]) -> None:
    """The tangle of leads on the floor: the guitar lead from the combo's input down the front of
    the cabinet and away in loose coils, and the red mic lead in a loop, its jack plug loose."""
    jx, jy, jz = jack
    # The plug in the jack, then the lead falling over the cabinet's front edge.
    lathe(body, [(0.0, 0.0), (0.0, 0.010), (0.030, 0.010), (0.034, 0.006), (0.034, 0.0)], "metal",
          place=placed(turn=(90, 0, 0), move=(jx, jy, jz - 0.004)), sides=6)
    spine = [
        (jx, jy, jz + 0.034), (jx - 0.005, jy - 0.03, jz + 0.07), (jx - 0.02, CAB_TOP + 0.02, CAB_Z + 0.07),
        (-0.30, CAB_TOP - 0.03, CAB_Z + 0.055), (-0.32, 0.30, CAB_Z + 0.06), (-0.30, 0.06, CAB_Z + 0.09),
        (-0.26, 0.012, CAB_Z + 0.18),
    ]
    # Then coils on the floor, each a flattened loop drifting right, crossing over itself.
    cx, cz = -0.10, CAB_Z + 0.24
    for k in range(13):
        t = 2 * math.pi * k / 6
        r = 0.11 + 0.012 * math.sin(3 * t)
        spine.append((cx + 0.012 * k + r * math.cos(t + math.pi), 0.010 + 0.006 * (k % 2), cz + 0.7 * r * math.sin(t + math.pi)))
    spine += [(0.12, 0.010, CAB_Z + 0.20), (0.24, 0.010, CAB_Z + 0.24)]
    pipe(body, spine, 0.0085, "lead", sides=4)
    # Its loose end: a jack plug lying on the floor.
    lathe(body, [(0.0, 0.0), (0.0, 0.010), (0.045, 0.010), (0.045, 0.006), (0.075, 0.004), (0.075, 0.0)], "metal",
          place=placed(turn=(0, 0, -90), move=(0.24, 0.011, CAB_Z + 0.24)), sides=5)
    # The red mic lead: a figure-of-eight loop on the floor to the right, both plugs showing.
    mic = []
    for k in range(11):
        t = 2 * math.pi * k / 10
        mic.append((0.25 + 0.12 * math.sin(t), 0.012 + 0.008 * math.sin(2 * t) ** 2, CAB_Z + 0.12 + 0.07 * math.sin(2 * t)))
    mic.append((0.43, 0.010, CAB_Z + 0.20))
    pipe(body, mic, 0.0075, "lead-red", sides=4)
    block(body, (0.43, 0.004, CAB_Z + 0.188), (0.50, 0.026, CAB_Z + 0.212), "tolex-edge", chamfer=0.004)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    cabinet(body)
    jack = combo(body)
    leads(body, jack)
    return body


def main() -> None:
    args = arguments("Build the Holding Pen's stacked amps (object/amps).")
    empty_scene()
    obj = build().finish("amps")
    rest(obj)
    print(f"amps: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 1.25, "holding-pen")


if __name__ == "__main__":
    main()
