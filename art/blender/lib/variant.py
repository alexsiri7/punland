"""Rooms built as a variant of another room's script: the same floor, `cam_main` and hit nodes,
redressed. The ending rooms' placeholders (punland #767) are made this way, so a room that used to
borrow another room's model keeps every position it was laid out with."""

import importlib.util
import os
from collections.abc import Callable

from lib.scene import Room

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sibling(script: str):
    """The module of another script in art/blender/ (by file name, hyphens allowed)."""
    name = script.replace("-", "_").removesuffix(".py")
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, script))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def relabel(room: Room, texts: dict[str, str]) -> None:
    """Swap the lettering the base room's script writes: each sign whose text is a key of `texts`
    says its value instead."""
    sign: Callable = room.sign

    def renamed(name: str, text: str, *args, **kwargs):
        return sign(name, texts.get(text, text), *args, **kwargs)

    room.sign = renamed  # type: ignore[method-assign]


def recoloured(base_script: str, model: str, colours: dict[str, str], what: str) -> None:
    """Build a character as another character script's body in new colours (#pub patrons): the
    same sculpt, rig and clips as `base_script`, its parts in `colours` over the base's own.
    Writes `--out`, and the previews with `--previews`."""
    import os

    from lib.export import arguments, empty_scene, export_glb
    from lib.palette import material

    base = sibling(base_script)
    args = arguments(f"Build {what} ({model}).")
    empty_scene()
    palette = {**base.COLOURS, **colours}
    unknown = set(colours) - set(base.COLOURS)
    if unknown:
        raise SystemExit(f"{model}: {base_script} has no parts {sorted(unknown)}")
    rig = base.build({k: material(k, v) for k, v in palette.items()})
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(rig, os.path.abspath(args.previews), base.HEIGHT, room="pub", clips=("idle", "walk", "talk", "sit"))
