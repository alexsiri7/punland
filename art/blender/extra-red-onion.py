"""Extra townsfolk — Red onion, character/extra-red-onion (pub patrons): a violet red onion in a moss-green coat for The Three Crows, the onion regular's sculpt.

    timeout 900 blender -b --factory-startup --python art/blender/extra-red-onion.py -- \\
        --out frontend/public/models/characters/extra-red-onion.glb \\
        [--previews docs/screenshots/blender/extra-red-onion]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.variant import recoloured

COLOURS = {
    "skin": "#8A7FA8",
    "onion-band": "#6E6478",
    "onion-hi": "#A9A6C2",
    "top": "#3E5E44",
    "lapel": "#2F4A36",
    "eyelids": "#6E6478",
    "brows": "#2A1C1A",
}

if __name__ == "__main__":
    recoloured("extra-onion.py", "character/extra-red-onion", COLOURS, "extra townsfolk: Red onion")
