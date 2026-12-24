"""Shared character animation clips for rigs built by rig.py.

Core clips: `idle`, `walk`, `run`, `talk`, `pickup`, `use`, plus expressive contract clips
(`look`, `curious`, `bored`, `smug`, `panicked`), the stage loops, gestures and interactions
(`gesture_clips`), and optional `sit` with `sit_down` and `stand_up` via `sit_clip()`. A clip's
action carries its glTF extras as custom properties: `speed` (m/s) on `walk` and `run`, and
`contact` (s) on a once-clip whose hand meets something.

Turns are angles (degrees about the model's own axes), so they fit any biped as they are; hip
translations are metres, scaled with `biped.leg_length / PILOT_LEG`. Poses name bones a biped may
not have (ears, tail); a rig without them ignores them cleanly. `drum` and `keys` play instruments
that stand on the floor at a size of their own, so `stand_clips` solves their arms for each biped.
"""

import math
from dataclasses import dataclass

import bpy
from mathutils import Matrix, Vector

from .build import Point, Rig, blender, gltf
from .rig import Biped

#: The hip height the moves below were tuned on: the protagonist's.
PILOT_LEG = 0.62


@dataclass(frozen=True)
class Style:
    """A character's own walk; the defaults are the protagonist's.

    `stride` scales how far the legs and arms swing, `knee` how far the knees bend (below 1 is a
    stiff walk), and `waddle` rolls the hips from side to side, in degrees. `head` is how the head
    is held through the idle, a turn in degrees on top of its breathing: chin up and turned aside
    reads as aloof.
    """

    stride: float = 1.0
    knee: float = 1.0
    waddle: float = 0.0
    head: tuple[float, float, float] = (0.0, 0.0, 0.0)


def legs(left_thigh, left_shin, left_foot, right_thigh, right_shin, right_foot):
    return {
        "thigh_l": {"turn": (left_thigh, 0, 0)},
        "shin_l": {"turn": (left_shin, 0, 0)},
        "foot_l": {"turn": (left_foot, 0, 0)},
        "thigh_r": {"turn": (right_thigh, 0, 0)},
        "shin_r": {"turn": (right_shin, 0, 0)},
        "foot_r": {"turn": (right_foot, 0, 0)},
    }


def mirrored(pose):
    """The pose with left and right swapped, turns about y and z flipped."""
    swap = {"_l": "_r", "_r": "_l"}
    out = {}
    for bone, parts in pose.items():
        name = bone[:-2] + swap[bone[-2:]] if bone[-2:] in swap else bone
        turn = parts.get("turn", (0, 0, 0))
        out[name] = {**parts, "turn": (turn[0], -turn[1], -turn[2])}
        if "move" in parts:
            mx, my, mz = parts["move"]
            out[name]["move"] = (-mx, my, mz)
    return out


# Turns are degrees about the model's own axes: +x tips a bone that hangs down backwards and one
# that points up forwards; +y turns to its left.
REST_ARMS = {
    "upper_arm_l": {"turn": (0, 0, 5)},
    "upper_arm_r": {"turn": (0, 0, -5)},
    "forearm_l": {"turn": (-8, 0, 0)},
    "forearm_r": {"turn": (-8, 0, 0)},
}


#: The clips' frame rate.
FPS = 24


def ground_speed(leg: float, forward: float, back: float, frames: int) -> float:
    """A walk's or run's ground speed in m/s, rounded to the centimetre: two steps a cycle of
    `frames`, each as long as the foot travels under hips `leg` high as the thigh swings from
    `forward` to `back` degrees."""
    step = leg * (math.sin(math.radians(forward)) + math.sin(math.radians(back)))
    return round(2 * step * FPS / frames, 2)


def idle_pose(k: float, style: "Style") -> dict:
    """The idle's first pose (and last): where `stand_up` ends and a once-clip starts from."""
    hx, hy, hz = style.head
    return {
        **REST_ARMS,
        "hips": {"move": (0.006 * k, 0.0, 0.0), "turn": (0, 1.5, 1.2)},
        "spine": {"turn": (-1.0, -1.0, -0.8)},
        "chest": {"turn": (-2.2, 0, 0)},
        "head": {"turn": (hx - 2.0, hy + 2.5, hz)},
        "upper_arm_l": {"turn": (1.5, 0, 5.5)},
        "upper_arm_r": {"turn": (-1.5, 0, -5.5)},
        "tail_1": {"turn": (4, 0, 5)},
        "tail_2": {"turn": (0, 0, 9)},
        "tail_3": {"turn": (0, 0, 11)},
    }


def clips(rig: Rig, biped: Biped, style: Style | None = None, scale: float = 1.0) -> None:
    """Every shared clip but `sit_clip`'s. `scale` is what the finished rig is scaled by afterwards."""
    style = style or Style()
    k = biped.leg_length / PILOT_LEG
    hx, hy, hz = style.head
    stride, knee = style.stride, style.knee

    # 1. `idle` (72f = 3.0 s): organic 4-beat breathing with subtle hip weight shift, relaxed
    #    shoulder sway, occasional curious glance, ear flick, and gentle tail curve.
    idle_0 = idle_pose(k, style)
    idle_1 = {
        **REST_ARMS,
        "hips": {"move": (0.0, -0.004 * k, 0.0), "turn": (0, 0, 0)},
        "spine": {"turn": (1.2, 0, 0)},
        "chest": {"turn": (2.4, 0, 0)},
        "head": {"turn": (hx + 2.2, hy + 4.5, hz + 1.5)},
        "upper_arm_l": {"turn": (-1.0, 0, 4.0)},
        "upper_arm_r": {"turn": (1.0, 0, -4.0)},
        "ear_r": {"turn": (0, 0, -11)},
        "tail_1": {"turn": (2, 0, -3)},
        "tail_2": {"turn": (0, 0, -7)},
        "tail_3": {"turn": (0, 0, -9)},
    }
    idle_2 = {
        **REST_ARMS,
        "hips": {"move": (-0.006 * k, 0.0, 0.0), "turn": (0, -1.5, -1.2)},
        "spine": {"turn": (-1.0, 1.0, 0.8)},
        "chest": {"turn": (-2.0, 0, 0)},
        "head": {"turn": (hx - 1.5, hy - 3.5, hz - 1.0)},
        "upper_arm_l": {"turn": (-1.5, 0, 5.5)},
        "upper_arm_r": {"turn": (1.5, 0, -5.5)},
        "ear_l": {"turn": (0, 0, 9)},
        "tail_1": {"turn": (5, 0, -5)},
        "tail_2": {"turn": (0, 0, -8)},
        "tail_3": {"turn": (0, 0, -10)},
    }
    idle_3 = {
        **REST_ARMS,
        "hips": {"move": (0.0, -0.004 * k, 0.0), "turn": (0, 0, 0)},
        "spine": {"turn": (1.0, 0, 0)},
        "chest": {"turn": (2.2, 0, 0)},
        "head": {"turn": (hx + 2.0, hy - 1.5, hz)},
        "upper_arm_l": {"turn": (1.0, 0, 4.0)},
        "upper_arm_r": {"turn": (-1.0, 0, -4.0)},
        "tail_1": {"turn": (3, 0, 4)},
        "tail_2": {"turn": (0, 0, 7)},
        "tail_3": {"turn": (0, 0, 8)},
    }
    rig.clip("idle", {0: idle_0, 18: idle_1, 36: idle_2, 54: idle_3, 72: idle_0})

    # 2. `walk` (20f = 0.83 s): smooth heel-to-toe stride, continuous arm crossing (no passing
    #    snap), counter-rotated hips/chest, subtle lateral weight shift, and lively tail/ear motion.
    contact = {
        **legs(-28 * stride, 8 * knee, -14 * stride, 24 * stride, 24 * knee, 20 * stride),
        "hips": {"move": (0.010 * k, -0.036 * k, 0), "turn": (0, 7, style.waddle + 1.5)},
        "spine": {"turn": (4.5, -5, -1.0)},
        "chest": {"turn": (1.0, -7, 0)},
        "head": {"turn": (-3.5, 5, 0)},
        "upper_arm_l": {"turn": (26 * stride, 0, 5)},
        "forearm_l": {"turn": (-10, 0, 0)},
        "upper_arm_r": {"turn": (-28 * stride, 0, -5)},
        "forearm_r": {"turn": (-28, 0, 0)},
        "ear_l": {"turn": (4, 0, 3)},
        "ear_r": {"turn": (4, 0, -3)},
        "tail_1": {"turn": (18, 0, 11)},
        "tail_2": {"turn": (0, 0, -8)},
        "tail_3": {"turn": (0, 0, -6)},
    }
    passing = {
        **legs(5 * stride, 4 * knee, -4 * stride, -16 * stride, 64 * knee, 10 * stride),
        "hips": {"move": (0.014 * k, 0.014 * k, 0), "turn": (0, 1, style.waddle * 0.5 + 2.2)},
        "spine": {"turn": (5.5, -1, -1.2)},
        "chest": {"turn": (0, 0, 0)},
        "head": {"turn": (-2.5, 1, 0)},
        "upper_arm_l": {"turn": (4 * stride, 0, 5)},
        "forearm_l": {"turn": (-14, 0, 0)},
        "upper_arm_r": {"turn": (-4 * stride, 0, -5)},
        "forearm_r": {"turn": (-16, 0, 0)},
        "ear_l": {"turn": (-2, 0, 0)},
        "ear_r": {"turn": (-2, 0, 0)},
        "tail_1": {"turn": (22, 0, 2)},
        "tail_2": {"turn": (0, 0, 7)},
        "tail_3": {"turn": (0, 0, 6)},
    }
    walk = rig.clip(
        "walk", {0: contact, 5: passing, 10: mirrored(contact), 15: mirrored(passing), 20: contact}
    )
    # Its ground speed (glTF extras): two steps a cycle, each as long as the feet travel under the
    # hips from the thigh's reach forward to its reach back.
    walk["speed"] = ground_speed(biped.leg_length, 28 * stride, 24 * stride, 20)

    # 3. `run` (14f = 0.58 s): energetic leaning jog for double-click / double-tap running, with
    #    pumping bent elbows, higher knee lift, forward torso lean, and swept ears/tail.
    run_stride = min(1.35, max(0.35, stride * 1.25))
    run_knee = min(1.3, max(0.35, knee * 1.15))
    run_contact = {
        **legs(-38 * run_stride, 16 * run_knee, -18 * run_stride, 32 * run_stride, 36 * run_knee, 26 * run_stride),
        "hips": {"move": (0.012 * k, -0.052 * k, 0), "turn": (4, 10, style.waddle * 0.8)},
        "spine": {"turn": (11, -7, 0)},
        "chest": {"turn": (6, -9, 0)},
        "head": {"turn": (-10, 6, 0)},
        "upper_arm_l": {"turn": (40 * run_stride, 0, 8)},
        "forearm_l": {"turn": (-54, 0, 0)},
        "upper_arm_r": {"turn": (-42 * run_stride, 0, -8)},
        "forearm_r": {"turn": (-74, 0, 0)},
        "ear_l": {"turn": (-14, 0, 4)},
        "ear_r": {"turn": (-14, 0, -4)},
        "tail_1": {"turn": (32, 0, 12)},
        "tail_2": {"turn": (8, 0, -10)},
        "tail_3": {"turn": (6, 0, -8)},
    }
    run_flight = {
        **legs(10 * run_stride, 12 * run_knee, -8 * run_stride, -26 * run_stride, 82 * run_knee, 16 * run_stride),
        "hips": {"move": (0.0, 0.028 * k, 0), "turn": (3, 0, 0)},
        "spine": {"turn": (12, 0, 0)},
        "chest": {"turn": (5, 0, 0)},
        "head": {"turn": (-9, 0, 0)},
        "upper_arm_l": {"turn": (6 * run_stride, 0, 8)},
        "forearm_l": {"turn": (-64, 0, 0)},
        "upper_arm_r": {"turn": (-6 * run_stride, 0, -8)},
        "forearm_r": {"turn": (-64, 0, 0)},
        "ear_l": {"turn": (-10, 0, 0)},
        "ear_r": {"turn": (-10, 0, 0)},
        "tail_1": {"turn": (36, 0, 0)},
        "tail_2": {"turn": (10, 0, 6)},
        "tail_3": {"turn": (8, 0, 6)},
    }
    run = rig.clip(
        "run",
        {0: run_contact, 3: run_flight, 7: mirrored(run_contact), 10: mirrored(run_flight), 14: run_contact},
    )
    run["speed"] = ground_speed(biped.leg_length, 38 * run_stride, 32 * run_stride, 14)

    # 4. `talk` (48f = 2.0 s): expressive two-handed conversation beats with torso lean & head nods.
    talk_0 = {
        **REST_ARMS,
        "spine": {"turn": (2, -2, 0)},
        "chest": {"turn": (1, -3, 0)},
        "head": {"turn": (hx - 3, hy + 2, hz)},
        "upper_arm_r": {"turn": (-34, 0, -12)},
        "forearm_r": {"turn": (-56, 0, 0)},
        "upper_arm_l": {"turn": (-10, 0, 8)},
        "forearm_l": {"turn": (-26, 0, 0)},
        "tail_2": {"turn": (0, 0, 6)},
    }
    talk_1 = {
        **REST_ARMS,
        "spine": {"turn": (4, 2, 0)},
        "chest": {"turn": (3, 3, 0)},
        "head": {"turn": (hx + 4, hy + 5, hz + 3)},
        "upper_arm_r": {"turn": (-44, 0, -18)},
        "forearm_r": {"turn": (-72, 0, 0)},
        "upper_arm_l": {"turn": (-20, 0, 12)},
        "forearm_l": {"turn": (-42, 0, 0)},
        "ear_l": {"turn": (0, 0, 9)},
        "tail_2": {"turn": (0, 0, -6)},
    }
    talk_2 = {
        **REST_ARMS,
        "spine": {"turn": (2, 3, 0)},
        "chest": {"turn": (0, 4, 0)},
        "head": {"turn": (hx - 2, hy - 4, hz - 3)},
        "upper_arm_r": {"turn": (-16, 0, -9)},
        "forearm_r": {"turn": (-34, 0, 0)},
        "upper_arm_l": {"turn": (-34, 0, 14)},
        "forearm_l": {"turn": (-62, 0, 0)},
        "ear_r": {"turn": (0, 0, -9)},
        "tail_2": {"turn": (0, 0, 8)},
    }
    talk_3 = {
        **REST_ARMS,
        "spine": {"turn": (3, -1, 0)},
        "chest": {"turn": (2, -2, 0)},
        "head": {"turn": (hx + 3, hy + 2, hz + 1)},
        "upper_arm_r": {"turn": (-38, 0, -14)},
        "forearm_r": {"turn": (-66, 0, 0)},
        "upper_arm_l": {"turn": (-14, 0, 10)},
        "forearm_l": {"turn": (-36, 0, 0)},
        "tail_2": {"turn": (0, 0, -5)},
    }
    rig.clip("talk", {0: talk_0, 12: talk_1, 24: talk_2, 36: talk_3, 48: talk_0})

    # 5. `pickup` (18f one-shot): crouch and reach with brief anticipation & clean recovery.
    prep = {
        **legs(-10, 20, -10, -10, 20, -10),
        "hips": {"move": (0, -0.015 * k, 0)},
        "spine": {"turn": (6, 0, 0)},
        "upper_arm_r": {"turn": (8, 0, -6)},
        "forearm_r": {"turn": (-16, 0, 0)},
        "upper_arm_l": {"turn": (4, 0, 6)},
    }
    reach = {
        **legs(-32, 62, -30, -32, 62, -30),
        "hips": {"move": (0, -0.072 * k, 0)},
        "spine": {"turn": (24, -4, 0)},
        "chest": {"turn": (15, -4, 0)},
        "head": {"turn": (-15, 4, 0)},
        "upper_arm_r": {"turn": (-52, 0, -4)},
        "forearm_r": {"turn": (-14, 0, 0)},
        "upper_arm_l": {"turn": (14, 0, 8)},
        "forearm_l": {"turn": (-18, 0, 0)},
        "tail_1": {"turn": (14, 0, 0)},
    }
    pickup = rig.clip("pickup", {0: REST_ARMS, 4: prep, 10: reach, 18: REST_ARMS})
    pickup["contact"] = round(10 / FPS, 3)

    # 6. `use` (18f one-shot): lean forward and extend hand with crisp press/flick.
    use_prep = {
        **REST_ARMS,
        "chest": {"turn": (-2, 4, 0)},
        "upper_arm_r": {"turn": (-24, 0, -8)},
        "forearm_r": {"turn": (-42, 0, 0)},
    }
    use_act = {
        **REST_ARMS,
        "spine": {"turn": (5, -4, 0)},
        "chest": {"turn": (6, -5, 0)},
        "head": {"turn": (-4, 3, 0)},
        "upper_arm_r": {"turn": (-78, 0, -6)},
        "forearm_r": {"turn": (-18, 0, 0)},
        "hand_r": {"turn": (12, 0, 0)},
        "upper_arm_l": {"turn": (8, 0, 6)},
    }
    rig.clip("use", {0: REST_ARMS, 4: use_prep, 9: use_act, 18: REST_ARMS})

    # 7. Expressive contract clips (`look`, `curious`, `bored`, `smug`, `panicked`).
    look_l = {
        **REST_ARMS,
        "spine": {"turn": (6, 4, 0)},
        "chest": {"turn": (5, 5, 0)},
        "head": {"turn": (hx - 4, hy + 16, hz + 3)},
        "upper_arm_r": {"turn": (-34, 0, -10)},
        "forearm_r": {"turn": (-82, 0, 0)},
        "ear_l": {"turn": (6, 0, 10)},
        "ear_r": {"turn": (6, 0, -6)},
    }
    look_r = {
        **REST_ARMS,
        "spine": {"turn": (6, -4, 0)},
        "chest": {"turn": (5, -5, 0)},
        "head": {"turn": (hx - 3, hy - 14, hz - 3)},
        "upper_arm_r": {"turn": (-32, 0, -8)},
        "forearm_r": {"turn": (-78, 0, 0)},
        "ear_l": {"turn": (6, 0, 6)},
        "ear_r": {"turn": (6, 0, -10)},
    }
    rig.clip("look", {0: look_l, 24: look_r, 48: look_l})

    curious_a = {
        **REST_ARMS,
        "spine": {"turn": (7, 0, 2)},
        "chest": {"turn": (5, 2, 2)},
        "head": {"turn": (hx - 5, hy + 8, hz + 12)},
        "upper_arm_l": {"turn": (-16, 0, 12)},
        "forearm_l": {"turn": (-42, 0, 0)},
        "ear_l": {"turn": (8, 0, 12)},
        "ear_r": {"turn": (4, 0, -4)},
        "tail_1": {"turn": (10, 0, 8)},
    }
    curious_b = {
        **REST_ARMS,
        "spine": {"turn": (5, 0, -2)},
        "chest": {"turn": (4, -2, -2)},
        "head": {"turn": (hx - 4, hy - 8, hz - 10)},
        "upper_arm_l": {"turn": (-12, 0, 10)},
        "forearm_l": {"turn": (-36, 0, 0)},
        "ear_l": {"turn": (4, 0, 4)},
        "ear_r": {"turn": (8, 0, -12)},
        "tail_1": {"turn": (10, 0, -8)},
    }
    rig.clip("curious", {0: curious_a, 24: curious_b, 48: curious_a})

    bored_a = {
        **REST_ARMS,
        "hips": {"move": (-0.014 * k, -0.012 * k, 0), "turn": (0, 0, -3)},
        "spine": {"turn": (6, 0, 3)},
        "chest": {"turn": (7, 0, 2)},
        "head": {"turn": (hx + 10, hy - 8, hz + 5)},
        "upper_arm_l": {"turn": (4, 0, 3)},
        "upper_arm_r": {"turn": (4, 0, -3)},
        "ear_l": {"turn": (-10, 0, -8)},
        "ear_r": {"turn": (-10, 0, 8)},
        "tail_1": {"turn": (-10, 0, -4)},
    }
    bored_b = {
        **bored_a,
        "hips": {"move": (0.010 * k, -0.016 * k, 0), "turn": (0, 0, 2)},
        "chest": {"turn": (10, 0, -2)},
        "head": {"turn": (hx + 13, hy + 6, hz - 4)},
    }
    rig.clip("bored", {0: bored_a, 30: bored_b, 60: bored_a})

    smug_a = {
        "hips": {"move": (0.010 * k, 0.0, 0.0), "turn": (0, -8, 3)},
        "spine": {"turn": (-5, 4, -2)},
        "chest": {"turn": (-6, 6, 0)},
        "head": {"turn": (hx - 10, hy + 10, hz - 4)},
        "upper_arm_l": {"turn": (6, 0, 36)},
        "forearm_l": {"turn": (-36, 0, -54)},
        "upper_arm_r": {"turn": (6, 0, -36)},
        "forearm_r": {"turn": (-36, 0, 54)},
        "tail_1": {"turn": (14, 0, 10)},
        "tail_2": {"turn": (0, 0, 12)},
    }
    smug_b = {
        **smug_a,
        "chest": {"turn": (-8, 8, 0)},
        "head": {"turn": (hx - 12, hy + 14, hz - 6)},
        "tail_2": {"turn": (0, 0, -10)},
    }
    rig.clip("smug", {0: smug_a, 24: smug_b, 48: smug_a})

    panic_l = {
        **legs(-12, 24, -12, -8, 18, -10),
        "hips": {"move": (-0.014 * k, -0.022 * k, 0), "turn": (0, 6, -3)},
        "spine": {"turn": (10, -6, 3)},
        "chest": {"turn": (8, -6, 0)},
        "head": {"turn": (hx - 8, hy + 18, hz - 5)},
        "upper_arm_l": {"turn": (-82, 0, 32)},
        "forearm_l": {"turn": (-68, 0, 0)},
        "upper_arm_r": {"turn": (-68, 0, -24)},
        "forearm_r": {"turn": (-82, 0, 0)},
        "ear_l": {"turn": (-18, 0, 14)},
        "ear_r": {"turn": (-18, 0, -14)},
        "tail_1": {"turn": (30, 0, 18)},
    }
    panic_r = {
        **legs(-8, 18, -10, -12, 24, -12),
        "hips": {"move": (0.014 * k, -0.022 * k, 0), "turn": (0, -6, 3)},
        "spine": {"turn": (10, 6, -3)},
        "chest": {"turn": (8, 6, 0)},
        "head": {"turn": (hx - 8, hy - 18, hz + 5)},
        "upper_arm_l": {"turn": (-68, 0, 24)},
        "forearm_l": {"turn": (-82, 0, 0)},
        "upper_arm_r": {"turn": (-82, 0, -32)},
        "forearm_r": {"turn": (-68, 0, 0)},
        "ear_l": {"turn": (-18, 0, 14)},
        "ear_r": {"turn": (-18, 0, -14)},
        "tail_1": {"turn": (30, 0, -18)},
    }
    rig.clip("panicked", {0: panic_l, 12: panic_r, 24: panic_l})

    # 8. Stage performance loops (`strum`, `sing`) — 32f rhythmic grooves so any character in the
    #    cast can play guitar/bass or lead vocals on stage; `stand_clips` adds `drum` and `keys`.
    strum_down = {
        **legs(-10 * stride, 22 * knee, -12 * stride, -10 * stride, 22 * knee, -12 * stride),
        "hips": {"move": (0.010 * k, -0.022 * k, 0), "turn": (0, -5, 2)},
        "spine": {"turn": (5, -4, 1)},
        "chest": {"turn": (4, -6, 0)},
        "head": {"turn": (hx + 5, hy + 6, hz + 3)},
        "upper_arm_l": {"turn": (7, 52, -18)},
        "forearm_l": {"turn": (-90, 16, 68)},
        "upper_arm_r": {"turn": (-13, 9, 13)},
        "forearm_r": {"turn": (-38, 10, 21)},
        "hand_r": {"turn": (10, 0, 0)},
        "tail_1": {"turn": (14, 0, 10)},
        "tail_2": {"turn": (0, 0, 8)},
    }
    strum_up = {
        **legs(-6 * stride, 12 * knee, -6 * stride, -6 * stride, 12 * knee, -6 * stride),
        "hips": {"move": (-0.008 * k, 0.004 * k, 0), "turn": (0, 3, -2)},
        "spine": {"turn": (2, 2, -1)},
        "chest": {"turn": (1, 3, 0)},
        "head": {"turn": (hx - 4, hy + 2, hz - 2)},
        "upper_arm_l": {"turn": (7, 52, -18)},
        "forearm_l": {"turn": (-90, 16, 68)},
        "upper_arm_r": {"turn": (-15, 9, 13)},
        "forearm_r": {"turn": (-52, 10, 21)},
        "hand_r": {"turn": (-10, 0, 0)},
        "tail_1": {"turn": (10, 0, -8)},
        "tail_2": {"turn": (0, 0, -8)},
    }
    strum_accent = {
        **legs(-14 * stride, 28 * knee, -14 * stride, -8 * stride, 18 * knee, -10 * stride),
        "hips": {"move": (0.014 * k, -0.028 * k, 0), "turn": (2, -8, 3)},
        "spine": {"turn": (8, -6, 2)},
        "chest": {"turn": (6, -8, 0)},
        "head": {"turn": (hx + 8, hy + 10, hz + 4)},
        "upper_arm_l": {"turn": (7, 52, -18)},
        "forearm_l": {"turn": (-90, 16, 68)},
        "upper_arm_r": {"turn": (-12, 9, 13)},
        "forearm_r": {"turn": (-34, 10, 21)},
        "hand_r": {"turn": (14, 0, 0)},
        "ear_l": {"turn": (-6, 0, 6)},
        "ear_r": {"turn": (-6, 0, -6)},
        "tail_1": {"turn": (18, 0, 12)},
        "tail_2": {"turn": (0, 0, 10)},
    }
    rig.clip(
        "strum",
        {0: strum_down, 8: strum_up, 16: strum_accent, 24: strum_up, 32: strum_down},
    )

    sing_a = {
        **REST_ARMS,
        "hips": {"move": (0.010 * k, -0.012 * k, 0), "turn": (0, -4, 2)},
        "spine": {"turn": (5, -3, 1)},
        "chest": {"turn": (3, -4, 0)},
        "head": {"turn": (hx - 5, hy + 4, hz + 2)},
        "upper_arm_r": {"turn": (-60, 0, 8)},
        "forearm_r": {"turn": (-80, 0, 22)},
        "upper_arm_l": {"turn": (-24, 0, 22)},
        "forearm_l": {"turn": (-42, 0, 0)},
        "tail_1": {"turn": (12, 0, 8)},
    }
    sing_belt = {
        **REST_ARMS,
        "hips": {"move": (-0.010 * k, -0.004 * k, 0), "turn": (0, 5, -2)},
        "spine": {"turn": (-4, 4, -1)},
        "chest": {"turn": (-6, 5, 0)},
        "head": {"turn": (hx - 12, hy - 6, hz - 3)},
        "upper_arm_r": {"turn": (-66, 0, 10)},
        "forearm_r": {"turn": (-86, 0, 24)},
        "upper_arm_l": {"turn": (-48, 0, 34)},
        "forearm_l": {"turn": (-32, 0, 0)},
        "ear_l": {"turn": (4, 0, 8)},
        "ear_r": {"turn": (4, 0, -8)},
        "tail_1": {"turn": (18, 0, -10)},
    }
    sing_groove = {
        **REST_ARMS,
        "hips": {"move": (0.008 * k, -0.018 * k, 0), "turn": (0, 2, 1)},
        "spine": {"turn": (6, 2, 0)},
        "chest": {"turn": (4, 2, 0)},
        "head": {"turn": (hx + 4, hy - 4, hz + 3)},
        "upper_arm_r": {"turn": (-56, 0, 6)},
        "forearm_r": {"turn": (-76, 0, 20)},
        "upper_arm_l": {"turn": (-32, 0, 16)},
        "forearm_l": {"turn": (-54, 0, 0)},
        "tail_1": {"turn": (10, 0, 6)},
    }
    rig.clip("sing", {0: sing_a, 8: sing_belt, 16: sing_groove, 24: sing_belt, 32: sing_a})
    # `sing_mic` (32f): the same, with a microphone in the right hand (object/microphone, held by
    # its grip in `anchor_hand_r`): the hand stays under the chin so the mic's head is just in front
    # of the mouth, and the left hand does the gesturing. Solved for the protagonist (#497).
    mic = {"upper_arm_r": {"turn": (-16, 16, 8)}, "forearm_r": {"turn": (-106, 16, -16)}, "hand_r": {"turn": (0, 0, 0)}}
    rig.clip(
        "sing_mic",
        {0: {**sing_a, **mic}, 8: {**sing_belt, **mic}, 16: {**sing_groove, **mic}, 24: {**sing_belt, **mic}, 32: {**sing_a, **mic}},
    )

    stand_clips(rig, biped, style, scale)
    band_clips(rig, k, style)
    gesture_clips(rig, k, style)
    living_clips(rig, biped, k, style)


#: Where a performer stands to an instrument on the floor, in metres: its origin straight ahead of
#: theirs, unturned (docs/ARCHITECTURE.md section 8).
KIT_AHEAD = 0.40
KEYS_AHEAD = 0.42
#: How far the middle of a hand is over what it touches, in metres.
PALM = 0.03
#: How much of its length an arm straightens to at most, so the elbow never locks.
STRETCH = 0.985
#: object/drum-kit's struck faces (centre, radius) from its origin, by hand: the first in reach is played.
DRUMS = {
    "l": (((0.34, 0.646, 0.02), 0.13), ((0.125, 0.769, -0.043), 0.07), ((0.44, 0.874, -0.18), 0.12)),
    "r": (((-0.34, 0.576, -0.08), 0.15), ((-0.265, 1.02, 0.148), 0.19)),
}
#: The top of object/keyboard-stand's white keys, and the middle of their length from its origin.
KEYS_TOP = 0.91
KEYS_MIDDLE = -0.12


def arm_points(biped: Biped, side: str) -> tuple[Vector, Vector, Vector]:
    """The shoulder, elbow and middle of the hand (its anchor) at rest."""
    x = 1 if side == "l" else -1
    hand = biped.hand or tuple((a + b) / 2 for a, b in zip(biped.arm[2], biped.arm[3], strict=True))
    return tuple(Vector((x * p[0], p[1], p[2])) for p in (*biped.arm[:2], hand))


def posed_shoulder(rig: Rig, pose: dict, side: str) -> tuple[Vector, Matrix]:
    """The shoulder in `pose`, and the chest's turn from rest (Blender's axes)."""
    rig.pose(pose)
    bpy.context.view_layer.update()
    chest = rig.object.pose.bones["chest"]
    turn = chest.matrix.to_3x3() @ chest.bone.matrix_local.to_3x3().inverted()
    return rig.object.pose.bones[f"upper_arm_{side}"].head.copy(), turn


def as_turn(m: Matrix) -> dict:
    """A rotation (Blender's axes) as a pose's `turn`."""
    columns = [gltf(m @ blender(axis)) for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
    return {"turn": tuple(math.degrees(v) for v in Matrix(columns).transposed().to_euler("XYZ"))}


def reach(rig: Rig, biped: Biped, pose: dict, side: str, at: Point) -> dict:
    """`pose` with the arm on `side` bent (two-bone inverse kinematics) so the middle of its hand is
    at `at`, or as near as it goes."""
    start, chest = posed_shoulder(rig, pose, side)
    shoulder, elbow, hand = arm_points(biped, side)
    upper, fore = blender(elbow - shoulder), blender(hand - elbow)
    a, b = upper.length, fore.length
    way = blender(at) - start
    d = min(max(way.length, abs(a - b) + 0.01), (a + b) * STRETCH)
    way.normalize()
    # The elbow bends down, out and a little back.
    pole = blender((0.7 if side == "l" else -0.7, -1.0, -0.3))
    pole = (pole - pole.dot(way) * way).normalized()
    cos = (a * a + d * d - b * b) / (2 * a * d)
    to_elbow = way * (a * cos) + pole * (a * math.sqrt(max(0.0, 1 - cos * cos)))
    to_hand = way * d - to_elbow
    upper_turn = (chest @ upper).rotation_difference(to_elbow).to_matrix() @ chest
    fore_turn = (upper_turn @ fore).rotation_difference(to_hand).to_matrix() @ upper_turn
    return {
        **pose,
        f"upper_arm_{side}": as_turn(chest.inverted() @ upper_turn),
        f"forearm_{side}": as_turn(upper_turn.inverted() @ fore_turn),
        f"hand_{side}": {"turn": (0, 0, 0)},
    }


def stand_clips(rig: Rig, biped: Biped, style: Style, scale: float) -> None:
    """`drum` and `keys` (32f loops): the hands land on object/drum-kit `KIT_AHEAD` and
    object/keyboard-stand `KEYS_AHEAD` in front, whatever the biped's size. Positions are metres in
    the game, so they are divided by `scale`. `keys` leaves the hips alone: the game plays it over
    the idle's."""
    hx, hy, hz = style.head
    leg = biped.leg[0][1] - biped.leg[2][1]

    def crouch(sway: float, nod: float) -> dict:
        return {
            **legs(-26, 50, -24, -26, 50, -24),
            "hips": {"move": (0.0, -0.094 * leg, 0.0), "turn": (0, 2 * sway, 0)},
            "spine": {"turn": (13, 2 * sway, 0)},
            "chest": {"turn": (12, 3 * sway, 0)},
            "head": {"turn": (hx - 12 + nod, hy - 3 * sway, hz)},
            "tail_1": {"turn": (14, 0, -8 * sway)},
        }

    def struck(side: str) -> Vector:
        """The point nearest the shoulder, in from the rim, of the first face in reach (else the nearest face)."""
        start = gltf(posed_shoulder(rig, crouch(0, 0), side)[0])
        shoulder, elbow, hand = arm_points(biped, side)
        length = ((elbow - shoulder).length + (hand - elbow).length) * STRETCH
        points = []
        for (x, y, z), radius in DRUMS[side]:
            centre = Vector((x, y + PALM, z + KIT_AHEAD)) / scale
            inward = Vector((start.x - centre.x, 0, start.z - centre.z))
            points.append(centre + inward.normalized() * min(inward.length, (radius - 0.03) / scale))
        near = min(points, key=lambda p: (p - start).length)
        return next((p for p in points if (p - start).length <= length), near)

    faces = {side: struck(side) for side in "lr"}

    def hit(left_up: float, right_up: float, sway: float, nod: float) -> dict:
        pose = crouch(sway, nod)
        for side, up in (("l", left_up), ("r", right_up)):
            pose = reach(rig, biped, pose, side, faces[side] + Vector((0, 0.16, -0.05)) * up / scale)
        return pose

    right, left = hit(1, 0, -1, 8), hit(0, 1, 1, 8)
    to_left, to_right = hit(0.6, 0.8, -0.3, 0), hit(0.8, 0.6, 0.3, 0)
    beat = (right, to_left, left, to_right)
    rig.clip("drum", {4 * i: beat[i % 4] for i in range(9)})

    def press(left_x: float, right_x: float, left_up: float, right_up: float, sway: float) -> dict:
        pose = {
            **legs(-4, 8, -4, -4, 8, -4),
            "spine": {"turn": (9, 2 * sway, -1.5 * sway)},
            "chest": {"turn": (8, 2 * sway, -1.5 * sway)},
            "head": {"turn": (hx - 4 + 3 * abs(sway), hy - 6 * sway, hz + 2 * sway)},
            "tail_1": {"turn": (10, 0, 8 * sway)},
        }
        for side, x, up in (("l", left_x, left_up), ("r", right_x, right_up)):
            at = Vector((x, KEYS_TOP + PALM + 0.05 * up, KEYS_AHEAD + KEYS_MIDDLE)) / scale
            pose = reach(rig, biped, pose, side, at)
        return pose

    first = press(0.24, -0.12, 0, 1, 1)
    rig.clip(
        "keys",
        {
            0: first,
            4: press(0.24, -0.12, 1, 0, 0.7),
            8: press(0.19, -0.17, 0, 1, 0),
            12: press(0.19, -0.17, 1, 0, -0.5),
            16: press(0.13, -0.24, 0, 1, -1),
            20: press(0.13, -0.24, 1, 0, -0.7),
            24: press(0.19, -0.17, 0, 1, 0),
            28: press(0.19, -0.17, 1, 0, 0.5),
            32: first,
        },
    )


def band_clips(rig: Rig, k: float, style: Style) -> None:
    """9. The band's other instruments (#486): `trumpet`, `bass` (an upright double bass, plucked),
    `tambourine` and `bongos`, 48f (2 s) loops like the stage loops above. Each goes with its
    object (`object/trumpet`, `double-bass`, `tambourine`, `hand-drums`) as the game holds it: the
    trumpet and tambourine in the right hand, taken while the loop plays (a band member in the pose
    `play`), so the hand's pose here is where `anchor_grip` puts them; the bass and bongos on the
    front, the bass standing on the floor at the holder's front left, its neck by the left hand.
    The hands' turns were solved for the protagonist (examples/band-clips.py renders them)."""
    hx, hy, hz = style.head
    stride, knee = style.stride, style.knee

    def mix(a: Point, b: Point, t: float) -> Point:
        return tuple(x + (y - x) * t for x, y in zip(a, b, strict=True))

    # `trumpet`: both hands up at the mouth, elbows out, blowing; the body rocks back on the long
    # notes and dips forward on the short ones, the bell lifting with the head.
    def horn(lean: float, head_up: float, sway: float, dip: float, bend: float) -> dict:
        return {
            **legs(-8 * stride - bend, 16 * knee + 2 * bend, -8 * stride, -8 * stride - bend, 16 * knee + 2 * bend, -8 * stride),
            "hips": {"move": (0.008 * k * sway, -dip * k, 0), "turn": (0, 0, 1.5 * sway)},
            "spine": {"turn": (lean, 0, 0)},
            "chest": {"turn": (lean * 0.8, 0, 0)},
            "head": {"turn": (hx - head_up, hy + 2 * sway, hz)},
            # The right hand round the valves, the mouthpiece at the lips; the left cupped round
            # the casings from its side. The arms hold still on the chest, so the trumpet the
            # right hand holds stays at the lips while the body rocks.
            "upper_arm_r": {"turn": (-91, 16, -33)},
            "forearm_r": {"turn": (-51, -1, -3)},
            "upper_arm_l": {"turn": (-67, -20, -13)},
            "forearm_l": {"turn": (-80, 10, -62)},
            "ear_l": {"turn": (-4 * sway, 0, 6)},
            "ear_r": {"turn": (4 * sway, 0, -6)},
            "tail_1": {"turn": (10, 0, 8 * sway)},
            "tail_2": {"turn": (0, 0, 6 * sway)},
        }

    rig.clip(
        "trumpet",
        {
            0: horn(2, 2, 1, 0.010, 0),
            12: horn(-3, 5, 0, 0.002, 0),
            18: horn(-4, 6, -0.4, 0.0, 0),
            24: horn(3, 0, -1, 0.016, 4),
            36: horn(-2, 4, 0, 0.004, 0),
            48: horn(2, 2, 1, 0.010, 0),
        },
    )

    # `bass`: an upright double bass at the left: the left hand high up its neck, sliding down and
    # back up, the right hand plucking low in front, the head nodding on the beat.
    def upright(neck: float, pluck: float, nod: float, sway: float) -> dict:
        return {
            **legs(-6 * stride, 12 * knee, -6 * stride, -10 * stride, 18 * knee, -8 * stride),
            "hips": {"move": (0.010 * k * sway, -0.012 * k, 0), "turn": (0, 10 + 2 * sway, 1.5 * sway)},
            "spine": {"turn": (4, 6, 2)},
            "chest": {"turn": (3, 6, 2)},
            "head": {"turn": (hx + 4 + nod, hy + 18, hz + 4)},
            # The left hand round the neck (where object/double-bass's grip stands it), from
            # high up at 0 down a hand's width at 1; the right plucking over the fingerboard's end.
            "upper_arm_l": {"turn": mix((-44, 0, -39), (-36, 9, -52), neck)},
            "forearm_l": {"turn": mix((-80, -16, -58), (-80, -12, -54), neck)},
            "upper_arm_r": {"turn": (-46 + 3 * pluck, 16, 0)},
            "forearm_r": {"turn": (-19 - 10 * pluck, 38, -14)},
            "hand_r": {"turn": (14 * pluck, 0, 0)},
            "tail_1": {"turn": (10, 0, 8 * sway)},
            "tail_2": {"turn": (0, 0, 6 * sway)},
        }

    rig.clip(
        "bass",
        {
            0: upright(0.0, 1.0, 8, 1),
            6: upright(0.1, -0.6, 0, 0.6),
            12: upright(0.4, 1.0, 8, 0),
            18: upright(0.6, -0.6, 0, -0.6),
            24: upright(1.0, 1.0, 8, -1),
            30: upright(0.8, -0.6, 0, -0.6),
            36: upright(0.4, 1.0, 8, 0),
            42: upright(0.2, -0.6, 0, 0.6),
            48: upright(0.0, 1.0, 8, 1),
        },
    )

    # `tambourine`: shaken high in the right hand beside the head, brought down to be slapped on
    # the left palm, stepping side to side on the beat. `up` lifts the right arm (0 down by the
    # shoulder, 1 up by the ear), `slap` brings the left hand across to the tambourine.
    def shake(up: float, slap: float, step: float) -> dict:
        return {
            **legs(
                -8 * stride - 6 * max(step, 0), 14 * knee + 14 * max(step, 0), -8 * stride,
                -8 * stride - 6 * max(-step, 0), 14 * knee + 14 * max(-step, 0), -8 * stride,
            ),
            "hips": {"move": (0.016 * k * step, -0.012 * k * abs(step), 0), "turn": (0, -4 * step, 3 * step)},
            "spine": {"turn": (2, 3 * step, -2 * step)},
            "chest": {"turn": (2, 4 * step, -2 * step)},
            "head": {"turn": (hx - 2 + 4 * slap, hy - 6 * step, hz - 4 * step)},
            "upper_arm_r": {"turn": mix((-76, -2, 2), (-92, -18, 0), up)},
            "forearm_r": {"turn": (-80, -16, -22)},
            "hand_r": {"turn": (-10 * up, 0, 0)},
            "upper_arm_l": {"turn": mix((-26, -16, 21), (-99, -41, 9), slap)},
            "forearm_l": {"turn": mix((-106, 0, 2), (-43, -3, -8), slap)},
            "ear_l": {"turn": (-6 * up, 0, 8)},
            "ear_r": {"turn": (-6 * up, 0, -8)},
            "tail_1": {"turn": (14, 0, 12 * step)},
            "tail_2": {"turn": (0, 0, 10 * step)},
        }

    rig.clip(
        "tambourine",
        {
            0: shake(1.0, 0.0, 1.0),
            6: shake(0.6, 0.2, 0.5),
            12: shake(0.0, 1.0, 0.0),
            18: shake(0.7, 0.2, -0.5),
            24: shake(1.0, 0.0, -1.0),
            30: shake(0.6, 0.2, -0.5),
            36: shake(0.0, 1.0, 0.0),
            42: shake(0.7, 0.2, 0.5),
            48: shake(1.0, 0.0, 1.0),
        },
    )

    # `bongos`: the pair held at the belly, both hands beating in turn (the left on the small drum,
    # the right on the big one), a double on the third beat, the head bobbing.
    def beat(left: float, right: float, bob: float) -> dict:
        return {
            **legs(-12 * stride, 22 * knee + 8 * bob, -10 * stride, -12 * stride, 22 * knee + 8 * bob, -10 * stride),
            "hips": {"move": (0.004 * k * (left - right), (-0.014 - 0.010 * bob) * k, 0), "turn": (0, 3 * (left - right), 0)},
            "spine": {"turn": (8 + 2 * bob, 2 * (left - right), 0)},
            "chest": {"turn": (6 + 2 * bob, 3 * (left - right), 0)},
            "head": {"turn": (hx + 8 + 8 * bob, hy - 3 * (left - right), hz)},
            # Each hand down on its drum's skin at 0, lifted off it at 1.
            "upper_arm_l": {"turn": (-32 - 5 * left, -16, 6)},
            "forearm_l": {"turn": (-61 - 30 * left, 0, 10)},
            "upper_arm_r": {"turn": (-27 - 5 * right, 16, -13)},
            "forearm_r": {"turn": (-68 - 30 * right, 0, -11)},
            "tail_1": {"turn": (12, 0, 6 * (left - right))},
        }

    rig.clip(
        "bongos",
        {
            0: beat(1, 0, 1),
            6: beat(0, 1, 0),
            12: beat(1, 0, 0.5),
            18: beat(0, 1, 0),
            24: beat(1, 1, 1),
            30: beat(0, 0, 0),
            36: beat(0, 1, 0.5),
            42: beat(1, 0, 0),
            48: beat(1, 0, 1),
        },
    )


def gesture_clips(rig: Rig, k: float, style: Style) -> None:
    """10. Gestures, interactions and turns (#497, the motion plan's A1), at 24 fps: the loops
    `listen`, `talk_b`, `talk_c`, `lean` and `carry`, and the once-clips `nod`, `headshake`,
    `shrug`, `point`, `wave`, `clap`, `give`, `take`, `reach_high`, `reach_mid`, `knock`,
    `open_door`, `turn_l` and `turn_r`. Every length is an even number of frames, as the export
    samples every other frame (so the plan's 0.8 s and 0.7 s are 20f and 18f). A once-clip starts and ends on the idle's first pose, and
    one whose hand meets something says when, in seconds (glTF `extras.contact`), so the engine can
    time a prop to it. The turns step in place; the engine turns the body."""
    hx, hy, hz = style.head
    rest = idle_pose(k, style)

    def at(base: dict, **bones: dict) -> dict:
        return {**base, **bones}

    def turn(x: float, y: float = 0.0, z: float = 0.0) -> dict:
        return {"turn": (x, y, z)}

    def once(name: str, keys: dict[int, dict], contact: float | None = None) -> None:
        action = rig.clip(name, {0: rest, **keys})
        if contact is not None:
            action["contact"] = round(contact, 3)

    # `listen` (72f = 3.0 s): weight on the left leg, arms easy, two small nods at 0.8 s and 2.1 s.
    stand = at(
        REST_ARMS,
        **legs(2, 3, -2, -3, 9, 0),
        hips={"move": (0.014 * k, -0.004 * k, 0.0), "turn": (0, 4, 3)},
        spine=turn(-1, -2, -2),
        chest=turn(-1, -2, 0),
        head=turn(hx - 1, hy + 4, hz + 3),
        tail_1=turn(4, 0, 6),
        tail_2=turn(0, 0, 9),
    )
    nodded = at(stand, head=turn(hx + 9, hy + 3, hz + 2), chest=turn(1, -2, 0))
    breathe = at(stand, chest=turn(1, -2, 0), head=turn(hx, hy + 6, hz + 4), ear_l=turn(0, 0, 8))
    rig.clip("listen", {0: stand, 14: stand, 19: nodded, 25: stand, 36: breathe, 45: stand, 50: nodded, 57: stand, 72: stand})

    # `talk_b` (58f = 2.4 s): explaining with one hand, the right palm-up, beating twice; the left rests.
    explain = at(
        REST_ARMS,
        spine=turn(2, -2, 0),
        chest=turn(2, -4, 0),
        head=turn(hx - 1, hy + 3, hz),
        upper_arm_r=turn(-30, 0, -16),
        forearm_r=turn(-62, 0, 10),
        hand_r=turn(0, -40, 0),
    )
    beat = at(explain, upper_arm_r=turn(-38, 0, -20), forearm_r=turn(-80, 0, 14), head=turn(hx + 4, hy + 1, hz + 2), chest=turn(4, -3, 0))
    rig.clip("talk_b", {0: explain, 10: beat, 20: explain, 34: beat, 44: at(explain, head=turn(hx - 2, hy - 3, hz)), 58: explain})

    # `talk_c` (38f = 1.6 s): emphatic, both forearms chopping down together, leaning in.
    up = at(
        REST_ARMS,
        spine=turn(6, 0, 0),
        chest=turn(5, 0, 0),
        head=turn(hx - 3, hy, hz),
        upper_arm_l=turn(-36, 0, 14),
        upper_arm_r=turn(-36, 0, -14),
        forearm_l=turn(-96, 0, -6),
        forearm_r=turn(-96, 0, 6),
    )
    chop = at(up, forearm_l=turn(-50, 0, -6), forearm_r=turn(-50, 0, 6), chest=turn(9, 0, 0), head=turn(hx + 6, hy, hz))
    rig.clip("talk_c", {0: up, 8: chop, 14: up, 20: chop, 28: at(up, head=turn(hx - 2, hy + 4, hz)), 38: up})

    # `nod` (14f = 0.6 s) and `headshake` (20f = 0.83 s): the head and chest only.
    down = at(rest, head=turn(hx + 14, hy, hz), chest=turn(1, 0, 0))
    once("nod", {4: down, 8: at(rest, head=turn(hx + 2, hy, hz)), 11: at(rest, head=turn(hx + 8, hy, hz)), 14: rest})
    side = lambda y: at(rest, head=turn(hx + 3, hy + y, hz), chest=turn(-1, y * 0.15, 0))  # noqa: E731
    once("headshake", {4: side(16), 8: side(-16), 12: side(12), 16: side(-6), 20: rest})

    # `shrug` (20f = 0.83 s): elbows out, forearms forward, palms up and out at 0.35 s, head tipped.
    shrugged = at(
        rest,
        chest=turn(-3, 0, 0),
        head=turn(hx - 4, hy, hz + 8),
        upper_arm_l=turn(-12, 0, 24),
        upper_arm_r=turn(-12, 0, -24),
        forearm_l=turn(-70, 0, 26),
        forearm_r=turn(-70, 0, -26),
        hand_l=turn(0, 50, 0),
        hand_r=turn(0, -50, 0),
        ear_l=turn(0, 0, 10),
        ear_r=turn(0, 0, -10),
    )
    once("shrug", {8: shrugged, 12: shrugged, 20: rest}, contact=8 / FPS)

    # `point` (22f = 0.9 s): the right arm straight out in front at head height, held 0.3 to 0.7 s.
    pointing = at(
        rest,
        spine=turn(2, -4, 0),
        chest=turn(1, -6, 0),
        head=turn(hx - 4, hy - 2, hz),
        upper_arm_r=turn(-96, 0, -4),
        forearm_r=turn(-6, 0, 0),
        hand_r=turn(-6, 0, 0),
    )
    once("point", {4: at(pointing, upper_arm_r=turn(-70, 0, -6), forearm_r=turn(-30, 0, 0)), 7: pointing, 17: pointing, 22: rest})

    # `wave` (24f = 1.0 s): the right hand up beside the head, waggled three times.
    def waving(z: float) -> dict:
        return at(rest, head=turn(hx, hy - 4, hz - 4), chest=turn(-1, -3, 2), upper_arm_r=turn(-18, 0, -80), forearm_r=turn(-6, 0, -72 + z), hand_r=turn(0, 0, z * 0.5))

    once("wave", {4: waving(0), 7: waving(18), 10: waving(-14), 13: waving(18), 16: waving(-14), 19: waving(0), 24: rest})

    # `clap` (24f = 1.0 s): four claps, the hands meeting in front of the chest.
    apart = at(
        rest,
        upper_arm_l=turn(-30, 0, 14),
        upper_arm_r=turn(-30, 0, -14),
        forearm_l=turn(-62, -24, 0),
        forearm_r=turn(-62, 24, 0),
        head=turn(hx - 3, hy, hz),
    )
    together = at(apart, forearm_l=turn(-64, -58, 0), forearm_r=turn(-64, 58, 0), upper_arm_l=turn(-32, 0, 10), upper_arm_r=turn(-32, 0, -10))
    once("clap", {3: apart, 5: together, 8: apart, 10: together, 13: apart, 15: together, 18: apart, 20: together, 24: rest}, contact=5 / FPS)

    # `give` and `take` (20f = 0.83 s): leaning gently forward across a counter, the right hand out
    # at chest height, ~0.4 m in front, at 0.42 s, held 0.17 s and drawn back; `take` closes the hand.
    out = at(
        rest,
        spine=turn(6, -3, 0),
        chest=turn(4, -4, 0),
        head=turn(hx - 4, hy - 2, hz),
        upper_arm_r=turn(-64, 0, -5),
        forearm_r=turn(-24, 12, 0),
        hand_r=turn(0, -60, 0),
    )
    half = at(rest, spine=turn(3, -1, 0), upper_arm_r=turn(-38, 0, -7), forearm_r=turn(-48, 4, 2), chest=turn(2, -2, 0))
    once("give", {5: half, 10: out, 14: out, 20: rest}, contact=10 / FPS)
    closed = at(out, hand_r=turn(24, -60, 0))
    once("take", {5: half, 10: out, 12: closed, 14: closed, 20: at(rest, forearm_r=turn(-28, 0, 0))}, contact=10 / FPS)

    # `reach_high` (20f = 0.83 s): up on the toes, the right hand overhead and in front, at 1.05x height.
    high = at(
        rest,
        **legs(0, 0, 18, 0, 0, 18),
        hips={"move": (0.0, 0.03 * k, 0.0), "turn": (0, 0, 0)},
        spine=turn(-6, 0, 0),
        chest=turn(-8, -3, 0),
        head=turn(hx - 16, hy, hz),
        upper_arm_r=turn(-162, 0, -6),
        forearm_r=turn(-8, 0, 0),
        upper_arm_l=turn(-20, 0, 12),
    )
    lower = at(rest, upper_arm_r=turn(-96, 0, -8), forearm_r=turn(-24, 0, 0), head=turn(hx - 6, hy, hz))
    once("reach_high", {6: at(high, upper_arm_r=turn(-120, 0, -8), forearm_r=turn(-30, 0, 0)), 10: high, 12: high, 16: lower, 20: rest}, contact=10 / FPS)

    # `reach_mid` (18f = 0.75 s): the hand forward 0.4 m, between hip and chest height, at 0.35 s.
    mid = at(
        rest,
        **legs(-6, 10, -4, 4, 6, 0),
        hips={"move": (0.0, -0.01 * k, 0.02 * k), "turn": (0, -4, 0)},
        spine=turn(10, -3, 0),
        chest=turn(6, -4, 0),
        head=turn(hx + 6, hy - 2, hz),
        upper_arm_r=turn(-58, 0, -6),
        forearm_r=turn(-14, 0, 0),
        hand_r=turn(-10, 0, 0),
    )
    once("reach_mid", {4: at(mid, upper_arm_r=turn(-30, 0, -8), forearm_r=turn(-40, 0, 0)), 8: mid, 11: mid, 18: rest}, contact=8 / FPS)

    # `knock` (22f = 0.9 s): the right fist raps three times at 0.8x height, 0.3 m in front.
    def rap(z: float) -> dict:
        return at(rest, chest=turn(2, -4, 0), head=turn(hx, hy - 3, hz), upper_arm_r=turn(-64 - z, 0, -10), forearm_r=turn(-74 + z, 0, 6), hand_r=turn(20, 0, 0))

    once("knock", {4: rap(-6), 7: rap(6), 10: rap(-6), 12: rap(6), 15: rap(-6), 17: rap(6), 22: rest}, contact=7 / FPS)

    # `open_door` (22f = 0.9 s): the right hand takes a handle at 1.0 m at 0.25 s and pulls 0.2 m.
    handle = at(
        rest,
        spine=turn(4, -4, 0),
        chest=turn(3, -5, 0),
        head=turn(hx + 2, hy - 2, hz),
        upper_arm_r=turn(-46, 0, -4),
        forearm_r=turn(-26, 0, 0),
        hand_r=turn(0, -80, 0),
    )
    pulled = at(
        handle,
        **legs(4, 8, -2, -8, 14, 2),
        hips={"move": (0.0, -0.006 * k, -0.05 * k), "turn": (0, -6, 0)},
        spine=turn(-2, -6, 0),
        upper_arm_r=turn(-30, 0, -10),
        forearm_r=turn(-42, 0, 0),
    )
    once("open_door", {6: handle, 9: handle, 15: pulled, 22: rest}, contact=6 / FPS)

    # `lean` (72f = 3.0 s): forearms on a counter 0.95 to 1.0 m high, chest 20 degrees forward, breathing.
    leaning = at(
        REST_ARMS,
        **legs(-6, 6, 0, 2, 10, -2),
        hips={"move": (0.0, -0.01 * k, -0.04 * k), "turn": (4, 0, 0)},
        spine=turn(10, 0, 0),
        chest=turn(10, 0, 0),
        head=turn(hx - 14, hy + 2, hz),
        upper_arm_l=turn(-40, 0, 14),
        upper_arm_r=turn(-40, 0, -14),
        forearm_l=turn(-58, -26, 0),
        forearm_r=turn(-58, 26, 0),
        tail_1=turn(10, 0, 4),
    )
    rig.clip(
        "lean",
        {
            0: leaning,
            24: at(leaning, chest=turn(12, 0, 0), head=turn(hx - 12, hy + 6, hz + 2)),
            48: at(leaning, chest=turn(9, 2, 0), head=turn(hx - 16, hy - 4, hz - 2), ear_r=turn(0, 0, -8)),
            72: leaning,
        },
    )

    # `carry` (20f = 0.83 s, the walk's length): forearms up near level and the hands together in front
    # at the belly, where a held two-handed prop rides; the shoulders counter-swing a little.
    def carrying(y: float) -> dict:
        return at(
            REST_ARMS,
            chest=turn(-2, y, 0),
            upper_arm_l=turn(-14, 0, 10),
            upper_arm_r=turn(-14, 0, -10),
            forearm_l=turn(-78, -44, 0),
            forearm_r=turn(-78, 44, 0),
        )

    rig.clip("carry", {0: carrying(-4), 5: carrying(0), 10: carrying(4), 15: carrying(0), 20: carrying(-4)})

    # `turn_l` and `turn_r` (10f = 0.4 s): two quick steps in place for a 90 degree pivot, the hips
    # leading the way the body goes; no turn of the root.
    def stepping(y: float, first: str) -> dict[int, dict]:
        lift = legs(-24, 48, -10, 0, 4, 0) if first == "l" else legs(0, 4, 0, -24, 48, -10)
        other = legs(0, 4, 0, -24, 48, -10) if first == "l" else legs(-24, 48, -10, 0, 4, 0)
        lead = {"move": (0.0, -0.01 * k, 0.0), "turn": (0, y, 0)}
        return {
            3: at(rest, **lift, hips=lead, chest=turn(0, y * 0.4, 0), head=turn(hx, hy + y * 0.8, hz)),
            6: at(rest, **other, hips=lead, chest=turn(0, y * 0.3, 0), head=turn(hx, hy + y * 0.5, hz)),
            10: rest,
        }

    once("turn_l", stepping(12, "l"))
    once("turn_r", stepping(-12, "r"))


def living_clips(rig: Rig, biped: Biped, k: float, style: Style) -> None:
    """11. Living places clips (#584): seated upper-body loops `eat`, `drink`, `laugh` and `chat`,
    plus `carry_tray`, a walk with both hands raised to hold a serving tray level. Every length is
    even (the export samples every other frame). Upper-body loops layer cleanly over `sit`."""
    hx, hy, hz = style.head
    stride, knee = style.stride, style.knee

    def at(base: dict, **bones: dict) -> dict:
        return {**base, **bones}

    def turn(x: float, y: float = 0.0, z: float = 0.0) -> dict:
        return {"turn": (x, y, z)}

    # `eat` (48f = 2.0 s loop): seated upper-body loop. Right hand scoops from plate height, lifts
    # to mouth as head dips gently, chews in two soft nods while lowering back for the next bite.
    eat_plate = at(
        REST_ARMS,
        spine=turn(7, -2, 0),
        chest=turn(6, -3, 0),
        head=turn(hx + 10, hy - 2, hz),
        upper_arm_l=turn(-24, 0, 12),
        forearm_l=turn(-60, -18, 0),
        upper_arm_r=turn(-34, 0, -10),
        forearm_r=turn(-54, 14, 0),
        hand_r=turn(10, -25, 0),
    )
    eat_lift = at(
        eat_plate,
        spine=turn(8, -1, 0),
        chest=turn(5, -2, 0),
        head=turn(hx + 7, hy, hz),
        upper_arm_r=turn(-48, 0, -10),
        forearm_r=turn(-78, 22, 0),
        hand_r=turn(0, -35, 0),
    )
    eat_bite = at(
        eat_plate,
        spine=turn(9, 0, 0),
        chest=turn(6, 0, 0),
        head=turn(hx + 12, hy, hz),
        upper_arm_r=turn(-60, 0, -8),
        forearm_r=turn(-96, 28, 0),
        hand_r=turn(-12, -40, 0),
    )
    eat_chew_a = at(
        eat_plate,
        spine=turn(3, 1, 0),
        chest=turn(2, 1, 0),
        head=turn(hx + 2, hy + 4, hz + 2),
        upper_arm_r=turn(-30, 0, -12),
        forearm_r=turn(-62, 16, 0),
        hand_r=turn(6, -20, 0),
    )
    eat_chew_b = at(
        eat_chew_a,
        head=turn(hx + 6, hy - 2, hz - 1),
        chest=turn(4, 0, 0),
    )
    rig.clip(
        "eat",
        {
            0: eat_plate,
            8: eat_lift,
            16: eat_bite,
            22: eat_bite,
            30: eat_chew_a,
            36: eat_chew_b,
            42: eat_chew_a,
            48: eat_plate,
        },
    )

    # `drink` (48f = 2.0 s loop): seated upper-body loop. Right hand raises a glass from table
    # height to lips, tilts wrist & head back for a sip, holds, then sets the glass smoothly down.
    drink_rest = at(
        REST_ARMS,
        spine=turn(2, -2, 0),
        chest=turn(2, -2, 0),
        head=turn(hx, hy + 2, hz),
        upper_arm_l=turn(-20, 0, 12),
        forearm_l=turn(-56, -14, 0),
        upper_arm_r=turn(-32, 0, -10),
        forearm_r=turn(-60, 10, 0),
        hand_r=turn(0, -10, 0),
    )
    drink_raise = at(
        drink_rest,
        spine=turn(1, -1, 0),
        chest=turn(0, -1, 0),
        head=turn(hx - 4, hy, hz),
        upper_arm_r=turn(-52, 0, -8),
        forearm_r=turn(-84, 18, 0),
        hand_r=turn(-8, -14, 0),
    )
    drink_sip = at(
        drink_rest,
        spine=turn(-3, 0, 0),
        chest=turn(-4, 0, 0),
        head=turn(hx - 14, hy, hz),
        upper_arm_r=turn(-68, 0, -6),
        forearm_r=turn(-96, 22, 0),
        hand_r=turn(-24, -18, 0),
    )
    drink_after = at(
        drink_rest,
        spine=turn(3, 1, 0),
        chest=turn(2, 1, 0),
        head=turn(hx + 3, hy - 3, hz + 1),
        upper_arm_r=turn(-34, 0, -10),
        forearm_r=turn(-62, 10, 0),
    )
    rig.clip(
        "drink",
        {
            0: drink_rest,
            8: drink_raise,
            16: drink_sip,
            26: drink_sip,
            34: drink_raise,
            40: drink_after,
            48: drink_rest,
        },
    )

    # `carry_tray` (20f = 0.83 s loop, the walk's length): walking with both hands raised flat at
    # upper-chest / shoulder height to carry a pub serving tray level, with the full walk's stride
    # and `speed` extra so it plays cleanly standalone or as an upper-body layer over `walk`.
    tray_arms = {
        "upper_arm_l": turn(-36, 0, 14),
        "upper_arm_r": turn(-36, 0, -14),
        "forearm_l": turn(-86, -12, 8),
        "forearm_r": turn(-86, 12, -8),
        "hand_l": turn(38, 0, 0),
        "hand_r": turn(38, 0, 0),
    }
    tray_contact = {
        **legs(-28 * stride, 8 * knee, -14 * stride, 24 * stride, 24 * knee, 20 * stride),
        "hips": {"move": (0.010 * k, -0.036 * k, 0), "turn": (0, 6, style.waddle + 1.2)},
        "spine": turn(2.0, -4, -0.8),
        "chest": turn(-2.0, -3, 0),
        "head": turn(hx - 2.0, hy + 2, hz),
        **tray_arms,
        "tail_1": turn(16, 0, 9),
        "tail_2": turn(0, 0, -6),
    }
    tray_passing = {
        **legs(5 * stride, 4 * knee, -4 * stride, -16 * stride, 64 * knee, 10 * stride),
        "hips": {"move": (0.014 * k, 0.014 * k, 0), "turn": (0, 1, style.waddle * 0.5 + 1.8)},
        "spine": turn(2.5, -1, -1.0),
        "chest": turn(-2.5, 0, 0),
        "head": turn(hx - 1.5, hy, hz),
        **tray_arms,
        "tail_1": turn(20, 0, 2),
        "tail_2": turn(0, 0, 5),
    }
    tray_contact_r = {
        **mirrored(tray_contact),
        **tray_arms,
        "head": turn(hx - 2.0, hy - 2, hz),
    }
    tray_passing_r = {
        **mirrored(tray_passing),
        **tray_arms,
        "head": turn(hx - 1.5, hy, hz),
    }
    carry_tray = rig.clip(
        "carry_tray",
        {0: tray_contact, 5: tray_passing, 10: tray_contact_r, 15: tray_passing_r, 20: tray_contact},
    )
    carry_tray["speed"] = ground_speed(biped.leg_length, 28 * stride, 24 * stride, 20)

    # `laugh` (32f = 1.33 s loop): seated hearty chuckle — head tipped back, chest bouncing in
    # rhythmic beats, right hand lifted warmly near the chest, ears perking.
    laugh_up = at(
        REST_ARMS,
        spine=turn(-6, 2, 0),
        chest=turn(-8, 3, 2),
        head=turn(hx - 14, hy + 6, hz + 4),
        upper_arm_l=turn(-22, 0, 18),
        forearm_l=turn(-66, -24, 0),
        upper_arm_r=turn(-32, 0, -18),
        forearm_r=turn(-84, 26, 0),
        ear_l=turn(-6, 0, 10),
        ear_r=turn(-6, 0, -10),
    )
    laugh_in = at(
        laugh_up,
        spine=turn(4, -2, 0),
        chest=turn(5, -3, -2),
        head=turn(hx - 4, hy - 5, hz - 3),
        upper_arm_r=turn(-26, 0, -14),
        forearm_r=turn(-72, 20, 0),
    )
    laugh_up_b = at(
        laugh_up,
        spine=turn(-5, -2, 0),
        chest=turn(-7, -3, -2),
        head=turn(hx - 13, hy - 6, hz - 4),
    )
    rig.clip("laugh", {0: laugh_up, 8: laugh_in, 16: laugh_up_b, 24: laugh_in, 32: laugh_up})

    # `chat` (48f = 2.0 s loop): relaxed seated table banter — leaning slightly in, alternating
    # easy hand gestures at table height, warm head tilts and nods.
    chat_a = at(
        REST_ARMS,
        spine=turn(5, -4, 0),
        chest=turn(3, -5, 0),
        head=turn(hx - 2, hy + 7, hz + 4),
        upper_arm_l=turn(-24, 0, 12),
        forearm_l=turn(-60, -12, 0),
        upper_arm_r=turn(-36, 0, -14),
        forearm_r=turn(-72, 14, 0),
        hand_r=turn(0, -35, 0),
    )
    chat_b = at(
        REST_ARMS,
        spine=turn(6, 2, 0),
        chest=turn(4, 3, 0),
        head=turn(hx + 4, hy + 2, hz - 2),
        upper_arm_l=turn(-34, 0, 16),
        forearm_l=turn(-68, -14, 0),
        hand_l=turn(0, 35, 0),
        upper_arm_r=turn(-24, 0, -10),
        forearm_r=turn(-54, 10, 0),
    )
    chat_c = at(
        REST_ARMS,
        spine=turn(4, 4, 0),
        chest=turn(2, 5, 0),
        head=turn(hx - 3, hy - 7, hz - 4),
        upper_arm_l=turn(-28, 0, 14),
        forearm_l=turn(-66, -16, 0),
        upper_arm_r=turn(-32, 0, -16),
        forearm_r=turn(-64, 16, 0),
    )
    chat_d = at(
        chat_a,
        spine=turn(5, -1, 0),
        chest=turn(4, -2, 0),
        head=turn(hx + 3, hy + 4, hz + 2),
    )
    rig.clip("chat", {0: chat_a, 12: chat_b, 24: chat_c, 36: chat_d, 48: chat_a})


def sit_clip(rig: Rig, biped: Biped, style: Style | None = None) -> None:
    """`sit`: sitting on a seat about as high as its hips' bottom (a bench, a banquette), a loop,
    with `sit_down` and `stand_up` into and out of it.

    The hips drop a little and sit back, the thighs come forward level and the shins hang down in
    front of the seat; the back leans into the seat's back, the arms rest at its sides, and it
    breathes and looks about now and then. A placement's `pose` (Punland scenes spec, "Sitting and
    poses") plays it wherever the game would play `idle`.
    """
    style = style or Style()
    k = biped.leg_length / PILOT_LEG
    hx, hy, hz = style.head
    seated = {
        **legs(-78, 92, -14, -74, 88, -12),
        "hips": {"move": (0, -0.075 * k, -0.06 * k), "turn": (-6, 0, 0)},
        "spine": {"turn": (-6, 0, 0)},
        "chest": {"turn": (-4, 0, 0)},
        "upper_arm_l": {"turn": (8, 0, 10)},
        "upper_arm_r": {"turn": (8, 0, -10)},
        "forearm_l": {"turn": (-22, 0, 0)},
        "forearm_r": {"turn": (-22, 0, 0)},
        "tail_1": {"turn": (-30, 0, 0)},
    }
    first = {**seated, "chest": {"turn": (-5, 0, 0)}, "head": {"turn": (hx - 2, hy, hz)}, "tail_2": {"turn": (0, 0, 6)}}
    # Halfway down or up: knees bent, the hips back over the seat's edge, the chest forward over
    # the knees to balance.
    crouch = {
        **legs(-48, 70, -24, -46, 68, -24),
        "hips": {"move": (0, -0.05 * k, -0.035 * k), "turn": (8, 0, 0)},
        "spine": {"turn": (14, 0, 0)},
        "chest": {"turn": (10, 0, 0)},
        "head": {"turn": (hx - 12, hy, hz)},
        "upper_arm_l": {"turn": (-18, 0, 12)},
        "upper_arm_r": {"turn": (-18, 0, -12)},
        "forearm_l": {"turn": (-30, 0, 0)},
        "forearm_r": {"turn": (-30, 0, 0)},
        "tail_1": {"turn": (-12, 0, 0)},
    }
    rest = idle_pose(k, style)
    # `sit_down` (20f = 0.83 s), from standing at the seat's front edge to the first frame of `sit`;
    # `stand_up` (18f = 0.75 s), from there to the first frame of `idle`. Even lengths: the export
    # samples every other frame, so an odd last frame would be lost.
    rig.clip("sit_down", {0: rest, 10: crouch, 20: first})
    rig.clip("stand_up", {0: first, 8: crouch, 18: rest})
    rig.clip(
        "sit",
        {
            0: first,
            30: {
                **seated,
                "chest": {"turn": (-2, 1.5, 0)},
                "head": {"turn": (hx + 1, hy + 11, hz + 2)},
                "forearm_r": {"turn": (-28, 0, 0)},
                "tail_2": {"turn": (0, 0, -7)},
            },
            60: {
                **seated,
                "chest": {"turn": (-5, -1.5, 0)},
                "head": {"turn": (hx - 2, hy - 8, hz - 2)},
                "forearm_l": {"turn": (-28, 0, 0)},
                "ear_r": {"turn": (0, 0, -10)},
                "tail_2": {"turn": (0, 0, 7)},
            },
            96: first,
        },
    )


def perched_sit_clip(rig: Rig, _biped: Biped, style: Style | None = None) -> None:
    """`sit` for characters already seated/perched in their rest pose (e.g. a crow on a cushion
    or Frank Sinatrout inside his fishbowl): keeps hips anchored so they don't sink into their
    perch while gently breathing, swaying, and glancing about."""
    style = style or Style()
    hx, hy, hz = style.head
    base = {
        **REST_ARMS,
        "spine": {"turn": (-3, 0, 0)},
        "chest": {"turn": (-2, 0, 0)},
        "forearm_l": {"turn": (-16, 0, 0)},
        "forearm_r": {"turn": (-16, 0, 0)},
    }
    rig.clip(
        "sit",
        {
            0: {**base, "head": {"turn": (hx - 2, hy, hz)}, "tail_2": {"turn": (0, 0, 5)}},
            30: {
                **base,
                "chest": {"turn": (0, 2.0, 0)},
                "head": {"turn": (hx + 1, hy + 10, hz + 2)},
                "forearm_r": {"turn": (-22, 0, 0)},
                "tail_2": {"turn": (0, 0, -6)},
            },
            60: {
                **base,
                "chest": {"turn": (-3, -2.0, 0)},
                "head": {"turn": (hx - 1, hy - 8, hz - 2)},
                "forearm_l": {"turn": (-22, 0, 0)},
                "tail_2": {"turn": (0, 0, 6)},
            },
            96: {**base, "head": {"turn": (hx - 2, hy, hz)}, "tail_2": {"turn": (0, 0, 5)}},
        },
    )


def lie_clip(rig: Rig, biped: Biped, style: Style | None = None) -> None:
    """`lie`: lying curled on its side on a bed, a loop (Punland's `lie` effect, schema 1.63).

    It rolls onto its right side, its head to its right (screen left, facing the camera), the
    knees drawn up towards its chest, the arms folded in front of it and the tail curled round its
    feet, and it breathes slowly, its ears and tail twitching now and then. Its hips are a hand's
    width off the ground, so the lowest of it rests on the ground under its root: the game puts that
    on the bed's surface.
    """
    style = style or Style()
    k = biped.leg_length / PILOT_LEG
    hx, hy, hz = style.head
    curled = {
        **legs(-92, 118, -20, -80, 110, -16),
        # Rolled a quarter turn onto its right side, a little back so the curl sits over the root.
        "hips": {"move": (0.22 * k, -0.47 * k, -0.04 * k), "turn": (0, 0, 88)},
        "spine": {"turn": (18, 0, 0)},
        "chest": {"turn": (12, 0, 0)},
        "head": {"turn": (hx - 8, hy, hz - 14)},
        # The top arm lies along its side, the paw in front of its tummy; the lower one is tucked
        # in front of its chest.
        "upper_arm_l": {"turn": (-18, 0, -14)},
        "upper_arm_r": {"turn": (-38, 0, -6)},
        "forearm_l": {"turn": (-62, 0, 0)},
        "forearm_r": {"turn": (-96, 0, 0)},
        "tail_1": {"turn": (-20, 0, -40)},
        "tail_2": {"turn": (0, 0, -35)},
        "tail_3": {"turn": (0, 0, -30)},
        "tail_4": {"turn": (0, 0, -20)},
    }
    breath_in = {
        **curled,
        "spine": {"turn": (16.5, 0, 0)},
        "chest": {"turn": (10.5, 0, 0)},
        "head": {"turn": (hx - 7, hy + 1.5, hz - 14)},
        "tail_3": {"turn": (0, 0, -24)},
    }
    rig.clip(
        "lie",
        {
            0: curled,
            24: breath_in,
            48: {**curled, "ear_l": {"turn": (0, 0, 10)}, "tail_4": {"turn": (0, 0, -8)}},
            72: breath_in,
            96: curled,
        },
    )
