"""Extra townsfolk — Celery, character/extra-celery (pub patrons): a tall pale-green celery in a lamp-amber cardigan and red tie for The Three Crows, the leek regular's sculpt.

    timeout 900 blender -b --factory-startup --python art/blender/extra-celery.py -- \\
        --out frontend/public/models/characters/extra-celery.glb \\
        [--previews docs/screenshots/blender/extra-celery]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.variant import recoloured

COLOURS = {
    "skin": "#D4DCB8",
    "stalk-pale": "#C8D6A4",
    "stalk-mid": "#9DB87E",
    "leaf-mid": "#4E7E46",
    "leaf-dark": "#3E5E44",
    "top": "#C99A54",
    "top-trim": "#A86C3C",
    "tie": "#C8483B",
    "trousers": "#2E3A52",
    "cuff": "#232C40",
    "brows": "#3E5E44",
}

if __name__ == "__main__":
    recoloured("extra-leek.py", "character/extra-celery", COLOURS, "extra townsfolk: Celery")
