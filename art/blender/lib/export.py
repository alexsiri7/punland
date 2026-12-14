"""The scene a script builds in, and the glb export the asset contract wants.

The contract is docs/ARCHITECTURE.md, section 8.
"""

import argparse
import json
import struct
import sys

import bpy

_STATE_PREFIX = "state_"
_STATE_ORDER = {
    "state_plain": 0,
    "state_full": 0,
    "state_half": 1,
    "state_some": 2,
    "state_empty": 4,
}


def _state_rank(name: str) -> tuple[int, str]:
    """Canonical order for `state_<name>` prop variants: full first, empty last.

    The engine shows the first `state_*` child in glTF node order when no state is given
    (docs/ARCHITECTURE.md §8; three3d/room.ts `stateNodesOf`), whereas Blender's glTF
    exporter sorts children alphabetically (which puts `state_empty` before `state_full`).
    """
    return (_STATE_ORDER.get(name, 3), name)


def _reorder_state_nodes(path: str) -> None:
    """Reorders `state_*` sibling references in a glb's JSON chunk so `state_full` comes first
    (then `state_half` / `state_some`, then `state_empty`), and checks that `state_full` is
    first in scene traversal order whenever one exists."""
    with open(path, "rb") as f:
        data = f.read()
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2 or total_len != len(data):
        return
    json_len, chunk_type = struct.unpack_from("<II", data, 12)
    if chunk_type != 0x4E4F534A:  # "JSON"
        return
    gltf = json.loads(data[20 : 20 + json_len].decode("utf-8"))
    nodes = gltf.get("nodes", [])

    def sort_states(indices: list[int]) -> bool:
        positions = [
            i
            for i, idx in enumerate(indices)
            if isinstance(idx, int)
            and 0 <= idx < len(nodes)
            and (nodes[idx].get("name") or "").startswith(_STATE_PREFIX)
        ]
        if len(positions) < 2:
            return False
        ordered = sorted(
            (indices[i] for i in positions),
            key=lambda idx: _state_rank(nodes[idx].get("name") or ""),
        )
        if ordered == [indices[i] for i in positions]:
            return False
        for pos, idx in zip(positions, ordered):
            indices[pos] = idx
        return True

    changed = False
    for scene in gltf.get("scenes", []):
        if isinstance(scene.get("nodes"), list) and sort_states(scene["nodes"]):
            changed = True
    for node in nodes:
        if isinstance(node.get("children"), list) and sort_states(node["children"]):
            changed = True

    if changed:
        raw_json = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        pad = (-len(raw_json)) % 4
        if pad:
            raw_json += b" " * pad
        rest = data[20 + json_len :]
        new_total = 12 + 8 + len(raw_json) + len(rest)
        header = struct.pack("<4sIIII", b"glTF", 2, new_total, len(raw_json), 0x4E4F534A)
        with open(path, "wb") as f:
            f.write(header)
            f.write(raw_json)
            f.write(rest)

    # Check scene traversal order (matching three3d/room.ts `stateNodesOf`).
    scenes = gltf.get("scenes", [])
    default_scene = scenes[gltf.get("scene", 0)] if scenes else None
    roots = default_scene.get("nodes", []) if isinstance(default_scene, dict) else []
    found: list[str] = []

    def walk(idx: int) -> None:
        if not (0 <= idx < len(nodes)):
            return
        name = nodes[idx].get("name") or ""
        if name.startswith(_STATE_PREFIX) and len(name) > len(_STATE_PREFIX):
            found.append(name)
            return
        for child in nodes[idx].get("children", []):
            walk(child)

    for root in roots:
        walk(root)
    if "state_full" in found and found[0] != "state_full":
        raise RuntimeError(f"{path}: expected first state_* node to be state_full, got {found}")


def arguments(description: str) -> argparse.Namespace:
    """The script's own arguments: the ones after `--` on Blender's command line."""
    parser = argparse.ArgumentParser(
        prog=f"blender -b --factory-startup --python {sys.argv[sys.argv.index('--python') + 1]} --",
        description=description,
    )
    parser.add_argument("--out", required=True, help="the glb to write")
    parser.add_argument("--previews", help="a folder to render the preview images into")
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    return parser.parse_args(argv)


def empty_scene() -> None:
    """Removes the factory startup's cube, camera and light."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for block in list(collection):
            collection.remove(block)
    bpy.context.scene.render.fps = 24


def export_glb(path: str, cameras: bool = False) -> None:
    """Writes every object in the scene as a glb: untextured, skinned with at most four joints a
    vertex, every action a clip named after it, and no lights or extensions. Custom properties are
    glTF extras: a clip's (`speed`, `contact`), and a scene's nodes' (a seat's `kind`, a door leaf's
    `swing`). Cameras only for a scene, which has its `cam_main`."""
    props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    options = {
        "filepath": path,
        "export_format": "GLB",
        "export_yup": True,
        "export_apply": True,
        "export_texcoords": False,
        "export_normals": True,
        "export_tangents": False,
        "export_materials": "EXPORT",
        "export_image_format": "NONE",
        "export_vertex_color": "NONE",
        "export_colors": False,
        "export_attributes": False,
        "export_cameras": cameras,
        "export_lights": False,
        # Custom properties as extras: a clip's `speed` or `contact` (lib/clips.py), and a scene
        # node's, such as a seat's `kind` and a door leaf's `swing`.
        "export_extras": True,
        "export_skins": True,
        "export_influence_nb": 4,
        "export_all_influences": False,
        "export_def_bones": False,
        "export_leaf_bone": False,
        "export_animations": True,
        "export_animation_mode": "ACTIONS",
        "export_force_sampling": True,
        "export_frame_step": 2,
        "export_optimize_animation_size": True,
        "export_optimize_animation_keep_anim_armature": False,
        "export_optimize_animation_keep_anim_object": False,
        "export_frame_range": False,
        "export_anim_slide_to_zero": True,
        "export_reset_pose_bones": True,
        "export_rest_position_armature": True,
        "export_morph": False,
        "export_draco_mesh_compression_enable": False,
    }
    bpy.ops.export_scene.gltf(**{k: v for k, v in options.items() if k in props})
    _reorder_state_nodes(path)
