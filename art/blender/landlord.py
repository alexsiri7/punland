"""Lionel Rent-chie, character/landlord (#730): the smooth, silver-tongued old goat who lets cheap
rooms on Gutter Lane and croons his sentences like slow love songs. Until now he borrowed
`character/extra-goat` (Billy Gruff, the lanky pub regular in a green jumper); this is his own
model, with a silhouette of its own.

An older, shorter, comfortably round goat with a slight crooner's stoop: mid grey fur, a swept-back
silver pompadour between long scimitar horns that curve back and down behind his head, droopy lop
ears, a long silver goatee and sideburns, heavy-lidded bedroom eyes, and gold half-moon
reading glasses perched low on his roman nose on a chain that loops under his chin. He wears a
slightly shabby wine velvet smoking jacket with dark satin shawl lapels and turned-back cuffs, a
gold tasselled sash tied at the waist, a teal cravat and pocket square over a cream shirt,
charcoal trousers and oxblood brogues, and a heavy brass ring of keys on his right hip. About
1.5 m tall to the top of his quiff.

    timeout 900 blender -b --factory-startup --python art/blender/landlord.py -- \\
        --out frontend/public/models/characters/landlord.glb \\
        [--previews docs/screenshots/blender/landlord]

With `--previews`, besides the turnaround, clip frames and the shot in the Co-op, it renders
`lineup-front.png` and `lineup-three-quarter.png`: Lionel next to `character/extra-goat`.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, blend
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin
from lib.townsfolk import (
    add_curved_tube,
    add_ellipsoid,
    add_face,
    add_loft,
    loft_profile,
    outfit_limbs,
    outfit_torso,
    profile_point,
)

COLOURS = {
    "fur": "#A9A6B2",
    "fur-shade": "#8E8B98",
    "hair": "#E8E4DC",
    "skin": "#3A3C46",
    "nose": "#26272E",
    "horn": "#8A7A64",
    "horn-ring": "#5E5244",
    "velvet": "#6E3440",
    "velvet-shade": "#5A2A34",
    "satin": "#2F2D35",
    "sash": "#C99A54",
    "shirt": "#D9CDB4",
    "cravat": "#5FA39A",
    "trousers": "#4A4A5E",
    "cuff": "#3A3C46",
    "shoes": "#5A332D",
    "sole": "#1C1D22",
    "brass": "#C9A86A",
    "key": "#E3C58A",
    "gold": "#E3C58A",
    "eyes": "#F4EFE6",
    "pupils": "#16161A",
    "eye-shine": "#FFE3A0",
    "eyelids": "#8E8B98",
    "brows": "#E8E4DC",
    "mouth": "#2A1C1A",
    "mouth-inside": "#141218",
}

#: The top of his quiff (the horns' arc stays just under it): shorter than Billy Gruff.
HEIGHT = 1.47

# An older, rounder goat than Billy Gruff: shorter legs, a comfortable paunch and a crooner's stoop,
# the head carried forward and a touch low.
BIPED = Biped(
    spine=(
        (0.0, 0.565, -0.004),
        (0.0, 0.745, 0.010),
        (0.0, 0.935, 0.028),
        (0.0, 1.062, 0.050),
        (0.0, 1.128, 0.060),
        (0.0, HEIGHT, 0.020),
    ),
    arm=(
        (0.172, 0.978, 0.026),
        (0.204, 0.770, 0.030),
        (0.190, 0.586, 0.072),
        (0.176, 0.506, 0.090),
    ),
    leg=(
        (0.080, 0.565, 0.0),
        (0.082, 0.305, 0.014),
        (0.084, 0.068, -0.006),
        (0.084, 0.018, 0.122),
    ),
    back=(0.0, 0.875, -0.170),
    ears=((0.078, 1.300, 0.036), (0.176, 1.190, 0.034)),
)

# A slow, unhurried saunter: a short stride, soft knees, a little roll of the hips, chin up and
# turned aside like a crooner at the microphone.
STYLE = Style(stride=0.84, knee=0.9, waddle=2.6, head=(4.0, 6.0, 2.0))

# Head geometry is drawn about Billy Gruff's proportions and moved here, forward and down with the
# stoop.
DY, DZ = -0.024, 0.026


def h(x: float, y: float, z: float) -> Point:
    """A head point, moved with the stoop."""
    return (x, y + DY, z + DZ)


HEAD_PROFILE = [
    (1.160 + DY, 0.068, 0.100 + DZ, -0.030 + DZ),  # heavier old jowls
    (1.215 + DY, 0.090, 0.120 + DZ, -0.050 + DZ),  # cheeks
    (1.275 + DY, 0.100, 0.128 + DZ, -0.064 + DZ),  # cheekbones
    (1.332 + DY, 0.096, 0.124 + DZ, -0.070 + DZ),  # eye and brow level
    (1.380 + DY, 0.082, 0.108 + DZ, -0.066 + DZ),  # sloping forehead
    (1.414 + DY, 0.060, 0.084 + DZ, -0.054 + DZ),  # crown between the horn bases
    (1.432 + DY, 0.032, 0.056 + DZ, -0.034 + DZ),  # crown cap
]


def _muzzle(body: Body) -> None:
    """A long roman-nosed muzzle, its bridge arched with age, and a soft broad lip."""
    stations = [
        # (z, cy, rx, ry_top, ry_bot)
        (0.108, 1.270, 0.062, 0.054, 0.046),
        (0.146, 1.258, 0.052, 0.050, 0.040),
        (0.184, 1.244, 0.044, 0.044, 0.036),
        (0.216, 1.234, 0.038, 0.036, 0.030),
        (0.236, 1.230, 0.026, 0.024, 0.020),
    ]
    segs = 10
    rings: list[list[Point]] = []
    for z, cy, rx, rt, rb in stations:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ry = rt if math.sin(a) >= 0 else rb
            ring.append(h(rx * math.cos(a), cy + ry * math.sin(a), z))
        rings.append(ring)
    add_loft(body, rings, "fur", "head", pole_end=h(0.0, 1.230, 0.243), smooth=True)
    add_ellipsoid(body, h(0.0, 1.243, 0.238), (0.025, 0.016, 0.012), "nose", "head", u_segs=8, v_segs=4, rot_xyz=(-12.0, 0.0, 0.0))


def _beard(body: Body) -> None:
    """A long silver goatee down to the cravat, and silver sideburns on the jowls."""
    add_curved_tube(
        body,
        [h(0.0, 1.210, 0.190), h(0.0, 1.164, 0.192), h(0.0, 1.118, 0.180), h(0.0, 1.076, 0.164), h(0.0, 1.048, 0.152)],
        [(0.020, 0.034), (0.019, 0.036), (0.016, 0.030), (0.011, 0.020), (0.006, 0.010)],
        "hair",
        "head",
        sides=8,
        up_hint=(0.0, 0.0, 1.0),
        pole_end_extend=0.006,
    )
    for sx in (-1, 1):
        # Flanking tufts of the goatee
        add_curved_tube(
            body,
            [h(sx * 0.018, 1.206, 0.186), h(sx * 0.028, 1.160, 0.188), h(sx * 0.022, 1.118, 0.178)],
            [0.017, 0.014, 0.005],
            "hair",
            "head",
            sides=6,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.008,
        )
        # Silver sideburns down the jowls, behind the eyes
        add_curved_tube(
            body,
            [h(sx * 0.094, 1.318, 0.010), h(sx * 0.100, 1.268, 0.022), h(sx * 0.094, 1.218, 0.040), h(sx * 0.078, 1.190, 0.056)],
            [(0.008, 0.022), (0.011, 0.028), (0.010, 0.024), (0.005, 0.010)],
            "hair",
            "head",
            sides=6,
            up_hint=(1.0 * sx, 0.0, 0.0),
            pole_end_extend=0.008,
        )


def _quiff(body: Body) -> None:
    """The swept-back silver pompadour between the horns: a high rolled front, combed back over the
    crown, with two side waves behind the horns."""
    stations = [
        # (y, z, half_width, half_height): a high rolled front, then combed flat over the crown
        # and down the back of the head to a ducktail.
        (1.366, 0.104, 0.034, 0.012),
        (1.412, 0.110, 0.050, 0.028),
        (1.448, 0.074, 0.056, 0.034),
        (1.442, 0.022, 0.056, 0.024),
        (1.420, -0.030, 0.054, 0.020),
        (1.384, -0.072, 0.050, 0.018),
        (1.330, -0.094, 0.040, 0.012),
    ]
    spine = [h(0.0, y, z) for y, z, _, _ in stations]
    radii = [(hh, hw) for _, _, hw, hh in stations]
    add_curved_tube(body, spine, radii, "hair", "head", sides=10, up_hint=(0.0, 1.0, 0.0))
    # Comb grooves: two darker swept ridges along the top
    for sx in (-1, 1):
        add_curved_tube(
            body,
            [h(sx * 0.024, 1.474, 0.080), h(sx * 0.030, 1.462, 0.024), h(sx * 0.030, 1.436, -0.032), h(sx * 0.026, 1.396, -0.076)],
            [0.009, 0.010, 0.008, 0.005],
            "hair",
            "head",
            sides=5,
            up_hint=(0.0, 1.0, 0.0),
        )
        # Side waves swept back above the ears
        add_curved_tube(
            body,
            [h(sx * 0.072, 1.372, 0.040), h(sx * 0.090, 1.366, -0.010), h(sx * 0.084, 1.344, -0.060), h(sx * 0.060, 1.318, -0.086)],
            [(0.012, 0.020), (0.016, 0.024), (0.014, 0.020), (0.006, 0.010)],
            "hair",
            "head",
            sides=6,
            up_hint=(1.0 * sx, 0.0, 0.0),
            pole_end_extend=0.010,
        )


def _horns(body: Body) -> None:
    """Long ridged scimitar horns, an old goat's: they rise from either side of the quiff, sweep
    back and curve down behind the head, a low arc where Billy Gruff's stand up."""
    for sx in (-1, 1):
        pts = [
            h(sx * 0.062, 1.390, 0.036),
            h(sx * 0.076, 1.438, 0.004),
            h(sx * 0.092, 1.458, -0.050),
            h(sx * 0.106, 1.446, -0.112),
            h(sx * 0.114, 1.404, -0.160),
            h(sx * 0.116, 1.346, -0.176),
        ]
        add_curved_tube(body, pts, [0.024, 0.021, 0.017, 0.013, 0.009, 0.004], "horn", "head", sides=8, up_hint=(0.0, 1.0, 0.0), pole_end_extend=0.010)
        # Growth rings along the horn
        for i, frac, rad in ((0, 0.55, 0.0235), (1, 0.45, 0.020), (2, 0.40, 0.0165), (3, 0.35, 0.0125)):
            a, b = pts[i], pts[i + 1]
            c = tuple(a[k] + (b[k] - a[k]) * frac for k in range(3))
            dx, dy, dz = (b[k] - a[k] for k in range(3))
            pitch = math.degrees(math.atan2(dz, dy))
            add_ellipsoid(body, c, (rad, rad * 0.42, rad), "horn-ring", "head", u_segs=8, v_segs=3, rot_xyz=(pitch, 0.0, 0.0))


def _ears(body: Body) -> None:
    """Long lop ears hanging low beside the jowls."""
    base, tip = BIPED.ears
    for s, sx in SIDES.items():
        bone = f"ear_{s}"
        skin = blend((0.0, "head"), (base[1] - 0.005, bone), soft=0.025)
        b = mirror(base, sx)
        t = mirror(tip, sx)
        m1 = (b[0] + (t[0] - b[0]) * 0.32, b[1] + (t[1] - b[1]) * 0.20 + 0.008, b[2] + 0.006)
        m2 = (b[0] + (t[0] - b[0]) * 0.70, b[1] + (t[1] - b[1]) * 0.66, b[2] + 0.004)
        add_curved_tube(
            body,
            [b, m1, m2, t],
            [(0.012, 0.022), (0.011, 0.034), (0.009, 0.030), (0.005, 0.014)],
            "fur",
            skin,
            sides=8,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.010,
        )
        add_curved_tube(
            body,
            [(b[0] + sx * 0.015, b[1] - 0.008, b[2] + 0.010), (m1[0], m1[1] - 0.006, m1[2] + 0.009), (m2[0], m2[1] - 0.005, m2[2] + 0.007)],
            [(0.005, 0.017), (0.005, 0.022), (0.004, 0.015)],
            "fur-shade",
            skin,
            sides=6,
            up_hint=(0.0, 0.0, 1.0),
        )


def _glasses(body: Body) -> None:
    """Gold half-moon reading glasses perched low on the bridge of his nose, each rim lying along
    a side of the muzzle, with a chain from the arms that loops down under the beard."""
    rim_y, rim_z = 1.282, 0.150
    for sx in (-1, 1):
        # A half-moon: flat along the top, round below, turned to lie along the muzzle's side.
        yaw = math.radians(sx * 52.0)
        cx = sx * 0.050
        pts = []
        for i in range(9):
            a = math.pi + math.pi * i / 8  # the lower half circle, left to right
            u, v = 0.022 * math.cos(a), 0.018 * math.sin(a)
            pts.append(h(cx + u * math.cos(yaw), rim_y + v, rim_z - u * math.sin(yaw)))
        pts.append(pts[0])
        add_curved_tube(body, pts, [0.0032] * len(pts), "gold", "head", sides=4, cap_start=False, cap_end=False, up_hint=(0.0, 0.0, 1.0))
        # The arm back to the ear
        inner, outer = pts[0], pts[8]
        far = outer if abs(outer[0]) > abs(inner[0]) else inner
        add_curved_tube(
            body,
            [far, h(sx * 0.086, 1.300, 0.080), h(sx * 0.094, 1.306, 0.020)],
            [0.0028, 0.0028, 0.0024],
            "gold",
            "head",
            sides=4,
            up_hint=(0.0, 1.0, 0.0),
        )
    # The bridge over the top of the nose
    add_curved_tube(
        body,
        [h(-0.034, 1.284, 0.164), h(0.0, 1.312, 0.168), h(0.034, 1.284, 0.164)],
        [0.0032, 0.0034, 0.0032],
        "gold",
        "head",
        sides=4,
        up_hint=(0.0, 0.0, 1.0),
    )
    # The chain: from each arm's end, down behind the jowls and in a loop under the beard
    chain = [
        h(-0.092, 1.300, 0.060),
        h(-0.104, 1.230, 0.070),
        h(-0.086, 1.160, 0.112),
        h(-0.040, 1.118, 0.168),
        h(0.0, 1.106, 0.186),
        h(0.040, 1.118, 0.168),
        h(0.086, 1.160, 0.112),
        h(0.104, 1.230, 0.070),
        h(0.092, 1.300, 0.060),
    ]
    add_curved_tube(body, chain, [0.0034] * len(chain), "gold", "head", sides=4, up_hint=(0.0, 0.0, 1.0))


def _head(body: Body) -> None:
    neck_skin = blend((1.05, "chest"), (1.10, "neck"), (1.17, "head"), soft=0.035)
    add_curved_tube(
        body,
        [(0.0, 1.050, 0.044), (0.0, 1.110, 0.054), (0.0, 1.170, 0.060)],
        [(0.070, 0.072), (0.066, 0.068), (0.064, 0.066)],
        "fur",
        neck_skin,
        sides=10,
        up_hint=(0.0, 0.0, 1.0),
    )
    loft_profile(body, HEAD_PROFILE, "fur", "head", segs=12, squircle=0.06, smooth=True)
    _muzzle(body)
    _beard(body)
    _quiff(body)
    _horns(body)
    _ears(body)
    # Heavy-lidded bedroom eyes, bushy silver brows and a slow, knowing smile.
    add_face(
        body,
        eye_x=0.052,
        eye_y=1.334 + DY,
        eye_z=0.116 + DZ,
        eye_rx=0.022,
        eye_ry=0.022,
        eye_rz=0.010,
        eye_yaw_deg=26.0,
        mouth_y=1.212 + DY,
        mouth_z=0.226 + DZ,
        mouth_w=0.026,
        mouth_smile=0.008,
        mouth_curve_z=0.009,
        brow_lift=0.031,
        brow_tilt=-0.006,
        brow_arch=0.005,
        brow_z_off=0.008,
        lid_hood=0.40,
    )
    _glasses(body)


def _cravat(body: Body) -> None:
    """A teal silk cravat puffed at the open neck of the shirt."""
    skin = blend((0.0, "chest"), (1.05, "neck"), soft=0.03)
    add_ellipsoid(body, (0.0, 1.034, 0.142), (0.040, 0.026, 0.020), "cravat", skin, u_segs=8, v_segs=4, rot_xyz=(-10.0, 0.0, 0.0))
    add_curved_tube(
        body,
        [(0.0, 1.020, 0.150), (0.004, 0.990, 0.160), (-0.002, 0.958, 0.164), (0.0, 0.934, 0.162)],
        [(0.010, 0.026), (0.012, 0.032), (0.011, 0.030), (0.004, 0.014)],
        "cravat",
        "chest",
        sides=6,
        up_hint=(0.0, 0.0, 1.0),
    )


def _jacket_details(body: Body, profile, skin) -> None:
    """The sash's knot and tasselled ends, the teal pocket square, and the key ring on the hip."""
    y_belt = BIPED.spine[1][1] + 0.005
    # Sash knot on his left front and its two hanging tasselled ends
    knot = profile_point(profile, y_belt, math.radians(28.0), 0.020)
    add_ellipsoid(body, knot, (0.024, 0.022, 0.014), "sash", skin, u_segs=8, v_segs=4, rot_xyz=(0.0, 28.0, 0.0))
    for k, (dx, drop) in enumerate(((-0.012, 0.150), (0.016, 0.120))):
        top = (knot[0] + dx, knot[1] - 0.012, knot[2] + 0.006)
        mid = (knot[0] + dx * 1.6, knot[1] - drop * 0.5, knot[2] + 0.014 + 0.004 * k)
        end = (knot[0] + dx * 2.0, knot[1] - drop, knot[2] + 0.016)
        add_curved_tube(body, [top, mid, end], [(0.004, 0.012), (0.004, 0.013), (0.004, 0.012)], "sash", "hips", sides=5, up_hint=(0.0, 0.0, 1.0))
        add_ellipsoid(body, (end[0], end[1] - 0.016, end[2]), (0.010, 0.020, 0.010), "sash", "hips", u_segs=6, v_segs=3)
    # Pocket square peaking from the left breast pocket
    y_ch = BIPED.spine[2][1]
    for k, (deg, up) in enumerate(((38.0, 0.030), (44.0, 0.040), (50.0, 0.026))):
        base = profile_point(profile, y_ch + 0.010, math.radians(deg), 0.012)
        tip = profile_point(profile, y_ch + 0.010 + up, math.radians(deg + (k - 1) * 2.0), 0.014)
        add_curved_tube(body, [base, tip], [(0.004, 0.010), (0.002, 0.003)], "cravat", "chest", sides=4, up_hint=(0.0, 0.0, 1.0))
    # Breast pocket welt under it
    welt = [profile_point(profile, y_ch + 0.006, math.radians(d), 0.010) for d in (32.0, 44.0, 56.0)]
    add_curved_tube(body, welt, [(0.004, 0.006)] * 3, "satin", "chest", sides=4, up_hint=(0.0, 1.0, 0.0))

    # A heavy brass key ring on a clip at his right hip, the keys hanging from it.
    clip_top = profile_point(profile, y_belt - 0.014, math.radians(-36.0), 0.016)
    cx, cy, cz = clip_top[0], clip_top[1] - 0.060, clip_top[2] + 0.010
    add_curved_tube(body, [clip_top, (cx, cy + 0.040, cz)], [(0.004, 0.008), (0.004, 0.008)], "brass", "hips", sides=4, up_hint=(0.0, 0.0, 1.0))
    ring = []
    for i in range(13):
        a = 2.0 * math.pi * (i % 12) / 12
        ring.append((cx + 0.040 * math.cos(a) * 0.82, cy + 0.040 * math.sin(a), cz + 0.040 * math.cos(a) * 0.40))
    add_curved_tube(body, ring, [0.0055] * len(ring), "brass", "hips", sides=5, cap_start=False, cap_end=False, up_hint=(0.0, 0.0, 1.0))
    # Five old keys of different lengths fanned under the ring: a bow, a shank and a bit
    for k, (deg, length) in enumerate(((-130.0, 0.074), (-108.0, 0.090), (-88.0, 0.082), (-68.0, 0.094), (-48.0, 0.070))):
        a = math.radians(deg)
        bx, by, bz = cx + 0.034 * math.cos(a), cy + 0.040 * math.sin(a), cz + 0.034 * math.cos(a) * 0.40 + 0.004
        sway = (k - 2) * 0.010
        ex, ey, ez = bx + sway * 0.6, by - length, bz + 0.006 + 0.004 * (k % 2)
        part = "key" if k % 2 == 0 else "brass"
        add_ellipsoid(body, (bx, by - 0.010, bz), (0.012, 0.012, 0.004), part, "hips", u_segs=8, v_segs=3, rot_xyz=(0.0, 0.0, 0.0))
        add_curved_tube(body, [(bx, by - 0.018, bz), (ex, ey, ez)], [0.0042, 0.0036], part, "hips", sides=4, up_hint=(0.0, 0.0, 1.0))
        add_curved_tube(
            body,
            [(ex, ey + 0.016, ez), (ex - 0.014, ey + 0.012, ez), (ex - 0.014, ey + 0.002, ez)],
            [(0.003, 0.004)] * 3,
            part,
            "hips",
            sides=4,
            up_hint=(0.0, 0.0, 1.0),
        )


def _open_mouth(rig, mat):
    """Sculpted dark open-mouth mesh (`face_mouth_open`) riding the `head` bone.

    Placed on the lower front of Lionel's goat muzzle, cleanly below the black nose and above
    the silver goatee so the beard never hides it. Modelled at normal "ah" size around its own
    origin; the engine hides it while shut and scales it up to 1.6x while talking.
    """
    import bmesh
    import bpy
    from mathutils import Matrix

    from lib.build import blender

    center = h(0.0, 1.213, 0.234)
    rx = 0.0205
    ry_top = 0.0062
    ry_bot = 0.0135
    rz_front = 0.0085
    rz_back = 0.020
    curve_z = 0.014
    pitch = math.radians(18.0)
    cp, sp = math.cos(pitch), math.sin(pitch)
    u_segs = 14

    def mouth_pt(scale_xy: float, local_z: float, ang: float) -> Point:
        ux, uy_raw = math.cos(ang), math.sin(ang)
        if uy_raw >= 0.0:
            y0 = ry_top * (uy_raw ** 0.78) * scale_xy
            x0 = rx * ux * scale_xy
        else:
            down = -uy_raw
            y0 = -ry_bot * (down ** 0.88) * scale_xy
            x0 = rx * ux * (1.0 - 0.14 * down) * scale_xy
        z0 = local_z - curve_z * (ux * ux) * scale_xy
        yr = y0 * cp - z0 * sp
        zr = y0 * sp + z0 * cp
        return (x0, yr, zr)

    bm = bmesh.new()
    slices = [
        (0.55, -rz_back * 0.75),
        (0.92, -rz_back * 0.15),
        (1.00, rz_front * 0.45),
        (0.70, rz_front * 0.88),
    ]
    v_rings = [
        [bm.verts.new(blender(mouth_pt(s_xy, lz, 2.0 * math.pi * i / u_segs))) for i in range(u_segs)]
        for s_xy, lz in slices
    ]
    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for i in range(u_segs):
            j = (i + 1) % u_segs
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

    def pole(local_z: float) -> Point:
        y0 = -0.18 * (ry_bot - ry_top)
        return (0.0, y0 * cp - local_z * sp, y0 * sp + local_z * cp)

    p_back = bm.verts.new(blender(pole(-rz_back)))
    p_front = bm.verts.new(blender(pole(rz_front)))
    for i in range(u_segs):
        j = (i + 1) % u_segs
        bm.faces.new((p_back, v_rings[0][j], v_rings[0][i]))
        bm.faces.new((v_rings[-1][i], v_rings[-1][j], p_front))

    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    mesh = bpy.data.meshes.new("face_mouth_open")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)

    obj = bpy.data.objects.new("face_mouth_open", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = rig.object
    obj.parent_type = "BONE"
    obj.parent_bone = "head"
    bpy.context.view_layer.update()
    obj.matrix_world = Matrix.Translation(blender(center))
    return obj


def build(mats):
    rig = armature("landlord", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.05)

    profile = outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.156,
        d_hip=0.118,
        w_waist=0.158,
        d_waist=0.120,
        w_chest=0.170,
        d_chest=0.124,
        top_part="velvet",
        hem_part="velvet-shade",
        hem_drop=0.085,
        hem_flare=1.06,
        belly_forward=0.034,
        collar_part="shirt",
        collar_style="shirt",
        lapel_part="satin",
        belt_part="sash",
        pockets=True,
        pocket_part="satin",
    )
    outfit_limbs(
        body,
        BIPED,
        arm_r=(0.046, 0.040, 0.031),
        leg_r=(0.060, 0.048, 0.037),
        sleeve_part="velvet",
        cuff_part="satin",
        hand_part="skin",
        trouser_cuff_part="cuff",
        shoe_style="brogue",
        lace_part="sole",
    )
    _cravat(body)
    _jacket_details(body, profile, skin)
    _head(body)

    body.finish("landlord-body", rig.object)
    anchors(rig, BIPED)
    mouth_obj = _open_mouth(rig, mats["mouth-inside"])
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig, mouth_obj


def lineup(rig, folder: str) -> None:
    """Lionel beside Billy Gruff (`character/extra-goat`), front and three-quarter, so the two goats
    in town can be told apart."""
    import bpy
    from mathutils import Vector

    from lib.build import blender
    from lib.preview import REPO, camera, ground, render, toon

    before = set(bpy.data.objects)
    actions = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=os.path.join(REPO, "frontend/public/models/characters/extra-goat.glb"))
    imported = set(bpy.data.objects) - before
    for mat in bpy.data.materials:
        if mat.node_tree and any(node.type == "BSDF_PRINCIPLED" for node in mat.node_tree.nodes):
            toon(mat)
    goat = next(obj for obj in imported if obj.type == "ARMATURE")
    goat_idle = next(a for a in set(bpy.data.actions) - actions if a.name.split(".")[0] == "idle")
    animation = goat.animation_data or goat.animation_data_create()
    animation.action = goat_idle
    if getattr(goat_idle, "slots", None):
        animation.action_slot = goat_idle.slots[0]
    floor = ground(6.0)
    rig.play(bpy.data.actions["idle"], 0)
    rig.object.location = blender((-0.36, 0.0, 0.0))
    goat.location = blender((0.36, 0.0, 0.0))
    centre = Vector(blender((0.0, 0.78, 0.0)))
    cam = camera("lineup", centre + Vector(blender((0.0, 0.26, 6.0))), centre + Vector(blender((0.0, 0.05, 0.0))), ortho=2.7)
    for view, degrees in (("front", 0), ("three-quarter", -35), ("side", -90)):
        rig.object.rotation_euler = (0, 0, math.radians(degrees))
        goat.rotation_euler = (0, 0, math.radians(degrees))
        render(os.path.join(folder, f"lineup-{view}.png"), cam, 768, 512)
    rig.object.location = (0, 0, 0)
    rig.object.rotation_euler = (0, 0, 0)
    for obj in imported:
        obj.hide_render = True

    # A close look at the head: glasses, quiff, horns and face.
    rig.object.rotation_euler = (0, 0, math.radians(-30))
    face = Vector(blender((0.0, 1.30, 0.06)))
    cam = camera("head", face + Vector(blender((0.0, 0.08, 3.0))), face, ortho=0.62)
    render(os.path.join(folder, "head-three-quarter.png"), cam)
    rig.object.rotation_euler = (0, 0, 0)
    floor.hide_render = True


def talk_preview(rig, mouth_obj, folder: str) -> None:
    """Renders `talk.png`: face close-up side by side, mouth shut (hidden) vs open (1.6x scale),
    from `cam_main`'s slightly-above front angle."""
    import bpy
    import numpy as np
    from mathutils import Vector

    from lib.build import blender
    from lib.preview import camera, render

    rig.play(bpy.data.actions["idle"], 0)
    rig.object.rotation_euler = (0, 0, math.radians(-16))
    face = Vector(blender(h(0.0, 1.275, 0.145)))
    cam = camera("talk", face + Vector(blender((0.0, 0.38, 3.0))), face, ortho=0.46)

    shut_path = os.path.join(folder, "_talk_shut.png")
    open_path = os.path.join(folder, "_talk_open.png")
    base_scale = mouth_obj.scale.copy()

    mouth_obj.hide_render = True
    render(shut_path, cam, 512, 512)

    mouth_obj.hide_render = False
    mouth_obj.scale = base_scale * 1.6
    bpy.context.view_layer.update()
    render(open_path, cam, 512, 512)

    mouth_obj.scale = base_scale
    mouth_obj.hide_render = True
    rig.object.rotation_euler = (0, 0, 0)

    left_img = bpy.data.images.load(shut_path)
    right_img = bpy.data.images.load(open_path)
    w, h_px = left_img.size[0], left_img.size[1]
    l_px = np.array(left_img.pixels[:], dtype=np.float32).reshape(h_px, w, 4)
    r_px = np.array(right_img.pixels[:], dtype=np.float32).reshape(h_px, w, 4)
    combo = np.concatenate((l_px, r_px), axis=1)
    out_img = bpy.data.images.new("talk_preview", width=w * 2, height=h_px, alpha=True)
    out_img.pixels.foreach_set(combo.ravel())
    out_img.filepath_raw = os.path.join(folder, "talk.png")
    out_img.file_format = "PNG"
    out_img.save()
    for img in (left_img, right_img, out_img):
        bpy.data.images.remove(img)
    for tmp in (shut_path, open_path):
        if os.path.exists(tmp):
            os.remove(tmp)


def main() -> None:
    args = arguments("Build Lionel Rent-chie, the landlord (character/landlord).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    rig, mouth_obj = build(mats)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        folder = os.path.abspath(args.previews)
        mouth_obj.hide_render = True
        previews(rig, folder, HEIGHT, room="co-op", clips=("idle", "walk", "talk", "sit", "give", "wave"), entity="landlord")
        lineup(rig, folder)
        talk_preview(rig, mouth_obj, folder)


if __name__ == "__main__":
    main()
