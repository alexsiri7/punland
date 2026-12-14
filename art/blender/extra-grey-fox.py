"""Extra townsfolk — Grey fox, character/extra-grey-fox (pub patrons): an older silver-grey fox for The Three Crows, the fox regular's sculpt in a haze-violet field coat and a gold scarf.

    timeout 900 blender -b --factory-startup --python art/blender/extra-grey-fox.py -- \\
        --out frontend/public/models/characters/extra-grey-fox.glb \\
        [--previews docs/screenshots/blender/extra-grey-fox]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.variant import recoloured

COLOURS = {
    "fur": "#8E8B98",
    "cheek": "#E8E4DC",
    "eyelids": "#6E6A78",
    "top": "#6E6478",
    "coat-trim": "#4A4A5E",
    "scarf": "#E3C58A",
    "trousers": "#2F2D35",
    "shoes": "#3A2520",
}

if __name__ == "__main__":
    recoloured("extra-fox.py", "character/extra-grey-fox", COLOURS, "extra townsfolk: Grey fox")
