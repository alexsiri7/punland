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
