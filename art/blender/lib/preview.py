"""Preview renders of a model, to look at before calling it done: Eevee with a two-step toon
ramp standing in for the game's (frontend/src/presentation/three3d/look.ts), lit from the upper
left as the game lights it. Run after the export: it swaps the materials for toon ones."""

import json
import math
import os

import bpy
from mathutils import Matrix, Vector

from .build import Rig, blender
from .palette import linear, material

SIZE = 512
#: The game's key light comes from (-6, 9, 2), glTF axes (look.ts).
KEY = (-6, 9, 2)
#: The share of the base tone the shade side keeps: the ambient plus the key light's ramp step
#: (look.ts).
SHADE = 0.25 + 0.75 * 0.52
#: A room's scene in pixels, the floor points' frame (SCENE in frontend/src/domain/geometry.ts).
SCENE_WIDTH, SCENE_HEIGHT = 1280, 640
UI_GROUND = "#1C1D22"
PAVEMENT = "#5E5A62"
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


GLOW_MATERIALS = {
    "bulb",
    "bulbs",
    "window-glow",
    "door-glass",
    "lamp-inner",
    "lamp-liner",
    "lamp-glow",
    "lamp-amber",
    "stair-glow",
    "exit-glow",
    "glass-warm",
    "stage-glow",
    "stage-glow-bright",
    "mirror-light",
    "screen-glow",
    "flame",
    "flame-hot",
    "neon",
}


def toon(mat: bpy.types.Material) -> None:
    """Makes `mat` match browser look.ts: two-step toon ramp + indie-dusk hemisphere fill,
    with unlit pass-through for self-lit bulbs, glowing windows, and online UI accents, and
    alpha blending for transparent glass materials."""
    tree = mat.node_tree
    bsdf = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    base = tuple(bsdf.inputs["Base Color"].default_value)
    alpha = float(bsdf.inputs["Alpha"].default_value) if "Alpha" in bsdf.inputs else 1.0
    is_glow = mat.name.split(".")[0] in GLOW_MATERIALS
    for node in list(tree.nodes):
        tree.nodes.remove(node)

    emission = tree.nodes.new("ShaderNodeEmission")
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    if alpha < 0.999:
        transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
        mix = tree.nodes.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = alpha
        tree.links.new(transparent.outputs["BSDF"], mix.inputs[1])
        tree.links.new(emission.outputs["Emission"], mix.inputs[2])
        # Blender 4.2+/5.x (EEVEE Next) dropped `mat.shadow_method = "NONE"`; route shadow rays
        # straight to Transparent BSDF so transparent glass matches three3d/models.ts (`castShadow = false`).
        light_path = tree.nodes.new("ShaderNodeLightPath")
        no_shadow = tree.nodes.new("ShaderNodeMixShader")
        tree.links.new(light_path.outputs["Is Shadow Ray"], no_shadow.inputs["Fac"])
        tree.links.new(mix.outputs["Shader"], no_shadow.inputs[1])
        tree.links.new(transparent.outputs["BSDF"], no_shadow.inputs[2])
        tree.links.new(no_shadow.outputs["Shader"], out.inputs["Surface"])
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
        if hasattr(mat, "shadow_method"):
            mat.shadow_method = "NONE"
    else:
        tree.links.new(emission.outputs["Emission"], out.inputs["Surface"])

    if is_glow:
        emission.inputs["Color"].default_value = (
            min(1.0, base[0] * 1.08),
            min(1.0, base[1] * 1.06),
            min(1.0, base[2] * 1.03),
            1.0,
        )
        mat.use_backface_culling = True
        return

    geom = tree.nodes.new("ShaderNodeNewGeometry")
    dot_nl = tree.nodes.new("ShaderNodeVectorMath")
    dot_nl.operation = "DOT_PRODUCT"
    l_dir = blender(KEY).normalized()
    dot_nl.inputs[1].default_value = (l_dir.x, l_dir.y, l_dir.z)
    tree.links.new(geom.outputs["Normal"], dot_nl.inputs[0])

    if alpha < 0.999:
        # Transparent glass never receives cast-shadow stripes from opaque liquid inside it
        # (matching three3d/models.ts where props do not receiveShadow): drive two-tone ramp from N·L.
        ramp_glass = tree.nodes.new("ShaderNodeValToRGB")
        ramp_glass.color_ramp.interpolation = "CONSTANT"
        ramp_glass.color_ramp.elements[0].color = (0.52, 0.52, 0.52, 1.0)
        ramp_glass.color_ramp.elements[1].position = 0.02
        ramp_glass.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        tree.links.new(dot_nl.outputs["Value"], ramp_glass.inputs["Fac"])
        key_out = ramp_glass.outputs["Color"]
    else:
        diffuse = tree.nodes.new("ShaderNodeBsdfDiffuse")
        diffuse.inputs["Color"].default_value = (1, 1, 1, 1)
        to_rgb = tree.nodes.new("ShaderNodeShaderToRGB")
        tree.links.new(diffuse.outputs["BSDF"], to_rgb.inputs["Shader"])

        ramp_key = tree.nodes.new("ShaderNodeValToRGB")
        ramp_key.color_ramp.interpolation = "CONSTANT"
        ramp_key.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        # Diffuse BSDF outputs `dot_nl / pi` (Lambertian albedo = 1), so match `ramp_nl`'s 0.02 threshold.
        ramp_key.color_ramp.elements[1].position = 0.02 / math.pi
        ramp_key.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        tree.links.new(to_rgb.outputs["Color"], ramp_key.inputs["Fac"])

        ramp_nl = tree.nodes.new("ShaderNodeValToRGB")
        ramp_nl.color_ramp.interpolation = "CONSTANT"
        ramp_nl.color_ramp.elements[0].color = (0.52, 0.52, 0.52, 1.0)
        ramp_nl.color_ramp.elements[1].position = 0.02
        ramp_nl.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
        tree.links.new(dot_nl.outputs["Value"], ramp_nl.inputs["Fac"])

        key_val = tree.nodes.new("ShaderNodeMath")
        key_val.operation = "MAXIMUM"
        tree.links.new(ramp_key.outputs["Color"], key_val.inputs[0])
        tree.links.new(ramp_nl.outputs["Color"], key_val.inputs[1])
        key_out = key_val.outputs["Value"]

    key_scaled = tree.nodes.new("ShaderNodeMix")
    key_scaled.data_type = "RGBA"
    key_scaled.blend_type = "MULTIPLY"
    key_scaled.inputs["Factor"].default_value = 1.0
    key_scaled.inputs["A"].default_value = (0.78, 0.75, 0.70, 1.0)
    tree.links.new(key_out, key_scaled.inputs["B"])

    sep = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(geom.outputs["Normal"], sep.inputs["Vector"])
    mrange = tree.nodes.new("ShaderNodeMapRange")
    mrange.inputs["From Min"].default_value = -1.0
    mrange.inputs["From Max"].default_value = 1.0
    tree.links.new(sep.outputs["Z"], mrange.inputs["Value"])

    hemi_mix = tree.nodes.new("ShaderNodeMix")
    hemi_mix.data_type = "RGBA"
    hemi_mix.inputs["A"].default_value = (0.32, 0.23, 0.16, 1.0)
    hemi_mix.inputs["B"].default_value = (0.18, 0.21, 0.34, 1.0)
    tree.links.new(mrange.outputs["Result"], hemi_mix.inputs["Factor"])

    total_light = tree.nodes.new("ShaderNodeMix")
    total_light.data_type = "RGBA"
    total_light.blend_type = "ADD"
    total_light.inputs["Factor"].default_value = 1.0
    tree.links.new(hemi_mix.outputs["Result"], total_light.inputs["A"])
    tree.links.new(key_scaled.outputs["Result"], total_light.inputs["B"])

    tint = tree.nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0
    tint.inputs["A"].default_value = base
    tree.links.new(total_light.outputs["Result"], tint.inputs["B"])
    tree.links.new(tint.outputs["Result"], emission.inputs["Color"])
    # The game draws only a face's front (glTF's default, single-sided), so the previews do too.
    mat.use_backface_culling = True


def stage() -> None:
    """Eevee, the key light, a backdrop only the camera sees, and toon materials."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 16
    # Blender 4.2+ (EEVEE Next) dropped the shadow map sizes.
    for setting in ("shadow_cube_size", "shadow_cascade_size"):
        if hasattr(scene.eevee, setting):
            setattr(scene.eevee, setting, "2048")
    scene.view_settings.view_transform = "Standard"
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("backdrop")
    world.use_nodes = True
    scene.world = world
    tree = world.node_tree
    for node in list(tree.nodes):
        tree.nodes.remove(node)
    dark = tree.nodes.new("ShaderNodeBackground")
    dark.inputs["Color"].default_value = (0, 0, 0, 1)
    seen = tree.nodes.new("ShaderNodeBackground")
    seen.inputs["Color"].default_value = linear(UI_GROUND)
    camera_ray = tree.nodes.new("ShaderNodeLightPath")
    mix = tree.nodes.new("ShaderNodeMixShader")
    out = tree.nodes.new("ShaderNodeOutputWorld")
    tree.links.new(camera_ray.outputs["Is Camera Ray"], mix.inputs["Fac"])
    tree.links.new(dark.outputs["Background"], mix.inputs[1])
    tree.links.new(seen.outputs["Background"], mix.inputs[2])
    tree.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    sun = bpy.data.objects.new("key", bpy.data.lights.new("key", "SUN"))
    sun.data.energy = 1.0
    sun.data.angle = 0.0
    sun.rotation_euler = (-blender(KEY)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(sun)
    for mat in bpy.data.materials:
        toon(mat)
    # Match three3d/models.ts (`object.castShadow = !list.every((m) => m.transparent)`): disable
    # shadow map casting on glass-only meshes so highlights & walls don't cast stripes in EEVEE Next.
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.data.materials:
            if all(getattr(m, "surface_render_method", None) == "BLENDED" for m in obj.data.materials if m):
                obj.visible_shadow = False


def ground(size: float = 4.0) -> bpy.types.Object:
    mesh = bpy.data.meshes.new("ground")
    h = size / 2
    mesh.from_pydata([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [], [(0, 1, 2, 3)])
    mat = material("ground", PAVEMENT)
    toon(mat)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("ground", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def camera(
    name: str, look_from: Vector, look_at: Vector, ortho: float | None = None
) -> bpy.types.Object:
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    bpy.context.scene.collection.objects.link(cam)
    cam.location = look_from
    cam.rotation_euler = (look_at - look_from).to_track_quat("-Z", "Y").to_euler()
    if ortho is not None:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho
    return cam


def render(path: str, cam: bpy.types.Object, width: int = SIZE, height: int = SIZE) -> None:
    scene = bpy.context.scene
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def turnaround(obj: bpy.types.Object, folder: str, height: float) -> None:
    """Front, three-quarter, side and back, `obj` turned under a fixed camera and light."""
    centre = blender((0, height / 2, 0))
    cam = camera(
        "turnaround",
        centre + blender((0, height / 6, 6)),
        centre + blender((0, height / 30, 0)),
        ortho=height * 1.18,
    )
    for view, degrees in (("front", 0), ("three-quarter", -40), ("side", -90), ("back", 180)):
        obj.rotation_euler = (0, 0, math.radians(degrees))
        render(os.path.join(folder, f"turnaround-{view}.png"), cam)
    obj.rotation_euler = (0, 0, 0)


def frames(rig: Rig, folder: str, height: float, clip: str, count: int = 4) -> None:
    """`count` evenly spaced frames of `clip`, seen three-quarter on: from the side for a walk,
    nearer the front for the others."""
    centre = blender((0, height / 2, 0))
    cam = camera(
        clip, centre + blender((0, 0.25, 6)), centre + blender((0, 0.05, 0)), ortho=height * 1.18
    )
    action = bpy.data.actions[clip]
    start, end = action.frame_range
    rig.object.rotation_euler = (0, 0, math.radians(-60 if clip == "walk" else -30))
    for i in range(count):
        rig.play(action, start + (end - start) * i / count)
        render(os.path.join(folder, f"{clip}-{i + 1}.png"), cam)
    rig.object.rotation_euler = (0, 0, 0)


def in_scene(target: bpy.types.Object, folder: str, room: str, entity: str | None = None) -> None:
    """`target` where the room places `entity`, or at the room's start point, seen from the room's
    `cam_main` as the game sees it."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(
        filepath=os.path.join(REPO, "frontend/public/models/scenes", f"{room}.glb")
    )
    imported = set(bpy.data.objects) - before
    for mat in bpy.data.materials:
        if mat.node_tree and any(node.type == "BSDF_PRINCIPLED" for node in mat.node_tree.nodes):
            toon(mat)
    cam = next(obj for obj in imported if obj.type == "CAMERA")
    with open(os.path.join(REPO, "frontend/src/content/rooms", f"{room}.json")) as file:
        content = json.load(file)
    at = next(
        (
            spot["target"]["at"]
            for spot in content["hotspots"]
            if entity and spot["target"].get("entity") == entity
        ),
        content["start"],
    )
    # {x, z} in metres is on the ground as it is (#233), in Blender's axes; {x, y} is a scene pixel.
    target.location = Vector((at["x"], -at["z"], 0)) if "z" in at else floor_point(cam, at["x"], at["y"])
    render(os.path.join(folder, f"scene-{room}.png"), cam, 2 * SIZE, SIZE)
    target.location = (0, 0, 0)
    for obj in imported:
        obj.hide_render = True


def floor_point(cam: bpy.types.Object, x: float, y: float) -> Vector:
    """Where the ray from `cam` through the scene pixel (x, y) meets the ground."""
    cam.data.sensor_fit = "VERTICAL"
    tan = math.tan(cam.data.angle_y / 2)
    aspect = SCENE_WIDTH / SCENE_HEIGHT
    local = Vector(((2 * x / SCENE_WIDTH - 1) * tan * aspect, (1 - 2 * y / SCENE_HEIGHT) * tan, -1))
    origin = cam.matrix_world.translation
    ray = cam.matrix_world.to_3x3() @ local
    return origin + ray * (-origin.z / ray.z)


def talk(rig: Rig, folder: str, size: int = SIZE) -> None:
    """`talk.png`: face close-up twice side by side from `cam_main`'s front-slightly-above angle,
    mouth shut on the left (`face_mouth_open` hidden, `jaw` at rest) and mouth open on the right
    (`face_mouth_open` shown at 1.6x scale, `jaw` rotated +0.35 rad about local x)."""
    import numpy as np

    rig.play(bpy.data.actions["idle"], 0)
    bpy.context.view_layer.update()
    head_bone = rig.object.pose.bones["head"]
    head_start = rig.object.matrix_world @ head_bone.head
    head_end = rig.object.matrix_world @ head_bone.tail
    head_span = (head_end - head_start).length
    focus = head_start.lerp(head_end, 0.50)
    # Front, a little above (~10 deg), matching cam_main's look-down angle.
    direction = blender((0.0, 0.18, 1.0)).normalized()
    cam = camera("talk-closeup", focus + direction * 3.0, focus, ortho=head_span * 2.25)

    mouth = next((o for o in rig.object.children_recursive if o.name == "face_mouth_open"), None)
    jaw = next((o for o in rig.object.children_recursive if o.name == "jaw"), None)
    jaw_rest_mode = jaw.rotation_mode if jaw else None
    jaw_rest_euler = jaw.rotation_euler.copy() if jaw else None
    jaw_rest_quat = jaw.rotation_quaternion.copy() if jaw else None

    shut_path = os.path.join(folder, "_talk_shut.png")
    open_path = os.path.join(folder, "_talk_open.png")
    out_path = os.path.join(folder, "talk.png")

    # Left: mouth shut.
    if mouth is not None:
        mouth.hide_render = True
        mouth.scale = (1.0, 1.0, 1.0)
    render(shut_path, cam, size, size)

    # Right: mouth open at 1.6x scale, jaw swung +0.35 rad about local x.
    if mouth is not None:
        mouth.hide_render = False
        mouth.scale = (1.6, 1.6, 1.6)
    if jaw is not None:
        jaw.rotation_mode = "XYZ"
        jaw.rotation_euler = (jaw_rest_euler.x + 0.35, jaw_rest_euler.y, jaw_rest_euler.z)
    render(open_path, cam, size, size)

    # Restore rest state.
    if mouth is not None:
        mouth.hide_render = True
        mouth.scale = (1.0, 1.0, 1.0)
    if jaw is not None and jaw_rest_mode is not None:
        jaw.rotation_mode = jaw_rest_mode
        jaw.rotation_euler = jaw_rest_euler
        jaw.rotation_quaternion = jaw_rest_quat

    # Stitch shut (left) and open (right) side by side with no colour-space conversion.
    img_l = bpy.data.images.load(shut_path)
    img_r = bpy.data.images.load(open_path)
    img_l.colorspace_settings.name = "Non-Color"
    img_r.colorspace_settings.name = "Non-Color"
    px_l = np.empty(size * size * 4, dtype=np.float32)
    px_r = np.empty(size * size * 4, dtype=np.float32)
    img_l.pixels.foreach_get(px_l)
    img_r.pixels.foreach_get(px_r)
    joined = np.concatenate((px_l.reshape(size, size, 4), px_r.reshape(size, size, 4)), axis=1)
    combined = bpy.data.images.new("talk_combined", width=2 * size, height=size, alpha=True)
    combined.colorspace_settings.name = "Non-Color"
    combined.pixels.foreach_set(joined.ravel())
    combined.filepath_raw = out_path
    combined.file_format = "PNG"
    combined.save()

    for img in (img_l, img_r, combined):
        bpy.data.images.remove(img)
    for tmp in (shut_path, open_path):
        if os.path.exists(tmp):
            os.remove(tmp)


def previews(
    rig: Rig,
    folder: str,
    height: float,
    room: str = "opening",
    clips: tuple[str, ...] = ("walk",),
    entity: str | None = None,
) -> None:
    """A turnaround, frames of each of `clips`, and the rig in `room` (see `in_scene`)."""
    os.makedirs(folder, exist_ok=True)
    stage()
    floor = ground()
    rig.play(bpy.data.actions["idle"], 0)
    turnaround(rig.object, folder, height)
    for clip in clips:
        frames(rig, folder, height, clip)
    if any(obj.name in ("face_mouth_open", "jaw") for obj in rig.object.children_recursive):
        talk(rig, folder)
    floor.hide_render = True
    rig.play(bpy.data.actions["idle"], 0)
    in_scene(rig.object, folder, room, entity)


def object_previews(
    obj: bpy.types.Object, folder: str, size: float, room: str, entity: str | None = None
) -> None:
    """A turnaround of an object about `size` across, and the object in `room` (see
    `in_scene`)."""
    os.makedirs(folder, exist_ok=True)
    stage()
    floor = ground()
    turnaround(obj, folder, size)
    floor.hide_render = True
    in_scene(obj, folder, room, entity)


def _mesh_bounds(objects: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    """The world-space bounds of the meshes in `objects`, in Blender's axes."""
    bpy.context.view_layer.update()
    corners = [
        obj.matrix_world @ v.co for obj in objects if obj.type == "MESH" for v in obj.data.vertices
    ]
    low = Vector(tuple(min(c[i] for c in corners) for i in range(3)))
    high = Vector(tuple(max(c[i] for c in corners) for i in range(3)))
    return low, high


def inventory(obj: bpy.types.Object, folder: str, px: int = 128) -> None:
    """`inventory.png`: `obj` framed as the bag's 128 px tile frames it (three3d/thumbnail.ts:
    from the front, a little left and above, 30 degrees, a 1.12 margin) on the slot colour."""
    low, high = _mesh_bounds([obj])
    centre = (low + high) / 2
    direction = blender((-0.45, 0.55, 1)).normalized()
    forward = -direction
    right = forward.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(forward).normalized()
    tan = math.tan(math.radians(15))
    distance = 0.0
    for x in (low.x, high.x):
        for y in (low.y, high.y):
            for z in (low.z, high.z):
                corner = Vector((x, y, z)) - centre
                span = max(abs(corner.dot(right)), abs(corner.dot(up)))
                distance = max(distance, corner.dot(direction) + span * 1.12 / tan)
    cam = camera("inventory", centre + direction * distance, centre)
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle_y = math.radians(30)
    cam.data.clip_start = max(0.001, distance / 50)
    world = bpy.context.scene.world.node_tree
    seen = [n for n in world.nodes if n.type == "BACKGROUND"][1]
    before = tuple(seen.inputs["Color"].default_value)
    seen.inputs["Color"].default_value = linear("#26272E")
    render(os.path.join(folder, "inventory.png"), cam, px, px)
    seen.inputs["Color"].default_value = before


def in_hand(obj: bpy.types.Object, folder: str, grip: str = "anchor_grip") -> None:
    """`held.png` and `held-close.png`: `obj` in the protagonist's right hand as the game holds
    it (three3d/room.ts `hold`: its `grip` on his `anchor_hand_r`, in his own axes, while he
    plays `carry`), the whole cat from three-quarter on, then close on the hand."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(
        filepath=os.path.join(REPO, "frontend/public/models/characters/protagonist.glb")
    )
    imported = set(bpy.data.objects) - before
    tooned = set()
    for other in imported:
        for slot in other.material_slots if other.type == "MESH" else ():
            if slot.material and slot.material.name not in tooned:
                tooned.add(slot.material.name)
                toon(slot.material)
        if other.name.startswith(("worn_", "carried_")):
            other.hide_render = True
    rig = next(o for o in imported if o.type == "ARMATURE")
    action = bpy.data.actions.get("carry") or bpy.data.actions.get("idle")
    rig.animation_data.action = action
    if getattr(action, "slots", None):
        rig.animation_data.action_slot = action.slots[0]
    bpy.context.scene.frame_set(int(action.frame_range[0]))
    bpy.context.view_layer.update()
    hand = next(o for o in imported if o.name.startswith("anchor_hand_r"))
    obj.matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()
    grip_matrix = bpy.data.objects[grip].matrix_world.copy()
    holder = rig.matrix_world.to_3x3().normalized().to_4x4()
    obj.matrix_world = (
        Matrix.Translation(hand.matrix_world.translation) @ holder @ grip_matrix.inverted()
    )
    bpy.context.view_layer.update()
    # The whole cat, from his front left as the game's cam_main mostly sees him.
    view = blender((-0.5, 0.1, 1)).normalized()
    look = blender((0, 0.78, 0))
    whole = camera("held", look + view * 6, look, ortho=1.75)
    render(os.path.join(folder, "held.png"), whole)
    # Close on the hand and what it holds.
    low, high = _mesh_bounds([obj])
    centre = (low + hand.matrix_world.translation) / 2 + (high - low) / 4
    size = max(0.32, (high - low).length * 1.5)
    close = camera("held-close", centre + view * 6, centre, ortho=size)
    render(os.path.join(folder, "held-close.png"), close)
    for other in imported:
        other.hide_render = True
    obj.matrix_world = Matrix.Identity(4)


def item_previews(obj: bpy.types.Object, folder: str, size: float, held: bool = True) -> None:
    """For a carried item: a turnaround of `obj` about `size` across, its bag tile
    (`inventory.png`) and, if it is `held`, the protagonist holding it (`held.png`,
    `held-close.png`)."""
    os.makedirs(folder, exist_ok=True)
    stage()
    floor = ground()
    turnaround(obj, folder, size)
    floor.hide_render = True
    inventory(obj, folder)
    floor.hide_render = False
    if held:
        in_hand(obj, folder)


def in_room(
    targets: list[tuple[bpy.types.Object, tuple[float, float], float]],
    path: str,
    room: str,
) -> None:
    """`targets`, each (object, (x, z) in metres on the room's ground, turn in degrees about +Y),
    seen from the room's `cam_main` as the game sees it: for props content will place."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(
        filepath=os.path.join(REPO, "frontend/public/models/scenes", f"{room}.glb")
    )
    imported = set(bpy.data.objects) - before
    for mat in bpy.data.materials:
        if mat.node_tree and any(node.type == "BSDF_PRINCIPLED" for node in mat.node_tree.nodes):
            toon(mat)
    cam = next(obj for obj in imported if obj.type == "CAMERA")
    for obj, (x, z), turn in targets:
        obj.location = Vector((x, -z, 0))
        obj.rotation_euler = (0, 0, math.radians(turn))
    render(path, cam, 2 * SIZE, SIZE)
    for obj, _, _ in targets:
        obj.location = (0, 0, 0)
        obj.rotation_euler = (0, 0, 0)
    for obj in imported:
        obj.hide_render = True
