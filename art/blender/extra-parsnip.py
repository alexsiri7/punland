"""Extra townsfolk — Parsnip, character/extra-parsnip (pub patrons): a cream parsnip in a dusk-blue waistcoat and red scarf for The Three Crows, the radish regular's sculpt.

    timeout 900 blender -b --factory-startup --python art/blender/extra-parsnip.py -- \\
        --out frontend/public/models/characters/extra-parsnip.glb \\
        [--previews docs/screenshots/blender/extra-parsnip]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.variant import recoloured

COLOURS = {
    "radish-red": "#D9CDB4",
    "radish-shade": "#B8B0A0",
    "top": "#2E3A52",
    "waistcoat-trim": "#232C40",
    "scarf": "#C8483B",
    "eyelids": "#B8B0A0",
}

if __name__ == "__main__":
    recoloured("extra-radish.py", "character/extra-parsnip", COLOURS, "extra townsfolk: Parsnip")
