"""Extra townsfolk — Teal badger, character/extra-teal-badger (pub patrons): a badger in a spray-teal jacket and cord trousers for The Three Crows, the badger regular's sculpt.

    timeout 900 blender -b --factory-startup --python art/blender/extra-teal-badger.py -- \\
        --out frontend/public/models/characters/extra-teal-badger.glb \\
        [--previews docs/screenshots/blender/extra-teal-badger]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.variant import recoloured

COLOURS = {
    "top": "#5FA39A",
    "lapel": "#467F78",
    "shirt": "#E8E4DC",
    "trousers": "#6E4628",
    "cuff": "#58371F",
    "shoes": "#2A1C1A",
}

if __name__ == "__main__":
    recoloured("extra-badger.py", "character/extra-teal-badger", COLOURS, "extra townsfolk: Teal badger")
