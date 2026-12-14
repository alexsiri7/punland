"""Extra townsfolk — Black goat, character/extra-black-goat (pub patrons): a black goat with amber horns in a poster-red jumper for The Three Crows, the goat regular's sculpt.

    timeout 900 blender -b --factory-startup --python art/blender/extra-black-goat.py -- \\
        --out frontend/public/models/characters/extra-black-goat.glb \\
        [--previews docs/screenshots/blender/extra-black-goat]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.variant import recoloured

COLOURS = {
    "fur": "#3A3C46",
    "fur-shade": "#26272E",
    "skin": "#26272E",
    "horn": "#C99A54",
    "horn-ring": "#A86C3C",
    "beard": "#5E5A62",
    "nose": "#1C1D22",
    "top": "#C8483B",
    "knit-rib": "#9C343C",
    "patch": "#26272E",
    "trousers": "#26262C",
    "cuff": "#1C1D22",
    "eyelids": "#26272E",
    "brows": "#8E8B98",
}

if __name__ == "__main__":
    recoloured("extra-goat.py", "character/extra-black-goat", COLOURS, "extra townsfolk: Black goat")
