"""The Wall of Fame's band pictures (frontend/public/pictures/pub/fame-*.webp), shown by the
picture view (frontend/src/presentation/ui/picture.ts) when the cat looks at the Wall of Fame.

How they were made, 2026-12-03:

1. generate: each band's prompt below, with STYLE (docs/design/STYLE.md in words), through Requesty's
   `vertex/gemini-3-pro-image` at 4:3, a few variants each. Requesty returns 1200 x 896 whatever
   size is asked for. Katty Purry came out in the flat, outline-free look of STYLE.md; the other
   three were then made again with her picture attached as a style reference (`--style <png>`),
   since without one they came out with ink outlines.
       REQUESTY_API_KEY=... python3 wall_of_fame.py generate <band> <variant> <out-dir> [--style <png>]
2. look at every variant, pick one per band (no real musicians' faces, logos or covers; the text
   spelled right), and upscale it 4x with Real-ESRGAN's realesrgan-x4plus-anime model
   (realesrgan-ncnn-vulkan, github.com/xinntao/Real-ESRGAN, BSD-3-Clause), which suits flat art:
       realesrgan-ncnn-vulkan -i <picked>.png -o <up>.png -n realesrgan-x4plus-anime
3. encode: down to 2048 x 1536 (Lanczos) as WebP at quality 78, about 170-300 KB each:
       python3 wall_of_fame.py encode <up>.png ../../frontend/public/pictures/pub/fame-<band>.webp

The bands are animals and vegetables, like Punland's cast, with pun names: the Rolling Stones,
the Beetles, the Romaines and Katty Purry. Their order is the order of the Wall of Fame's lines in
the pub room (Annie), one picture per line (frontend/src/assets/pictures.json).

2026-12-04: the Rolling Stoats (stoats) lost the Rolling Stones pun, so that band is the Rolling Stones
again, drawn as stone fruit (a peach, a plum, a split apricot, cherries) whose fruit stones roll
down the hill after them: same steps, Katty Purry as the style reference, variant b of three.
"""

import base64
import json
import os
import sys
import urllib.request

STYLE = (
    "Composition: FULL-BLEED, the scene fills the entire canvas edge to edge. No picture frame, no border, no white mat, no wall, no room or pub around it, no lamps, no other posters: only the band scene itself. "
    "Style: a painted band promo picture in the look of "
    "an indie point-and-click adventure game (Return to Monkey Island, indie travel-poster art). Flat shapes with exactly two "
    "tones per material (a base and a slightly darker violet-leaning shade on the right), light from the upper left like a "
    "low dusk sun, hard-edged flat cast shadows thrown down and to the right, NO outlines on characters (shapes read by tone), "
    "angular characters with long tapered limbs, pointed snouts and big confident silhouettes, a fine printed paper grain over everything. "
    "Muted indie dusk palette leaning violet-grey: dusk blue #2E3A52, haze violet #6E6478, horizon clay #C98A6C, brick #6E4038, "
    "warm window glow #E8B566, sign gold #E3C58A, spray teal #5FA39A, poster red #C8483B, poster violet #8A7FA8, leaf green #3E5E44, "
    "ink #2A1C1A. No primaries, no candy pastels, no photorealism, no 3D render look. "
    "All characters are original cartoon animals or vegetables, never real people and never resembling any real musician; "
    "no real logos, no real album covers. Funny, cheeky, for teens and up. Landscape composition with a clear focal point "
    "and enough detail to reward zooming in and panning slowly across it."
)

BANDS = {
    "rolling-stones": (
        "THE ROLLING STONES: a rock band of four stone fruits, each a round fruit body with a face, long tapered arms and legs: "
        "a fuzzy peach singer, a dark purple plum guitarist, an orange apricot bassist and a pair of red cherries joined at the stalk "
        "on drums. They are tumbling head over heels down a grassy hill at dusk in one big rolling heap, and still playing: the plum "
        "guitarist is upside down mid-solo, the singer peach rolls past belting into a microphone whose cable has wrapped round all of "
        "them, and the drum kit bounces down the hill ahead of them, a cymbal rolling away like a wheel. The pun must read at a glance: "
        "the apricot bassist has split open in the tumble and its big wrinkled brown fruit stone has popped out and rolls down the hill "
        "on its own with a grin, and a trail of bare wrinkled fruit stones (pits) bounces and rolls down the slope behind the band. "
        "A startled hedgehog fan holds up a lighter at the bottom of the hill. "
        "Across the top, a hand-painted wooden band sign in tall condensed capitals reads exactly: THE ROLLING STONES"
    ),
    "beetles": (
        "THE BEETLES: four glossy shiny beetles (a stag beetle, a ladybird, a dung beetle and a green jewel beetle), each with a huge "
        "floppy brown mop-top fringe haircut covering their eyes, wearing matching tiny collarless grey suits on their six legs, "
        "playing on a stage made of a big upturned flowerpot in a back garden at dusk: two guitars, a bass, and a drum kit made of acorn caps "
        "and a bottle top, with NO writing or logo on any drum. The dung beetle drummer is pushing a giant dung ball he uses as a bass drum. The ladybird guitarist has fallen "
        "on its back and is kicking all six legs in the air while still playing. A crowd of tiny screaming ants holds up a banner. "
        "The ants' banner reads exactly: WE LOVE THE BEETLES"
    ),
    "romaines": (
        "THE ROMAINES: a four-piece punk band of tall romaine lettuces, each one's head is the green leafy top of a romaine lettuce, its crisp pale-green leaves flopping forward over its eyes like a messy fringe (green leaves, NOT hair, nothing black on the heads), wearing black leather jackets, ripped jeans and battered high-top sneakers, playing a sweaty "
        "basement gig against a brick wall: every band member is entirely a lettuce with a leafy lettuce head and no human hair or human face shape; the singer lettuce grips the mic stand and shouts, leaves flying off him in the mosh, the "
        "guitarist plays a battered guitar with his leaves standing on end, the drummer is a stubby little iceberg lettuce, and the bassist "
        "is losing leaves everywhere. A crowd of carrots and turnips pogo-dance in front, one turnip crowd-surfing, and a snail fan wears "
        "earmuffs. Spray-painted graffiti on the brick wall behind them reads exactly: THE ROMAINES"
    ),
    "katty-purry": (
        "KATTY PURRY: a glamorous pop-star cat (lilac-grey and cream fur, a dramatic violet-dyed fringe, a sparkly sequinned full-length stage jumpsuit (tasteful, not revealing), "
        "a jewelled headset microphone) on a big pop stage at dusk, mid-power-pose and mid-song, but her eyes have locked onto a red laser "
        "dot on the stage floor and her whole body is crouched, wiggling her bottom, about to pounce on it while still singing. "
        "Behind her, backing dancers who are giant balls of wool unravel across the stage, a spotlight operator mouse in the rigging "
        "points the laser pointer with a grin, and the front row of fish fans in a giant fishbowl hold up glowsticks. "
        "Above the stage a glowing marquee sign of light bulbs reads exactly: KATTY PURRY"
    ),
}


STYLE_REFERENCE = (
    "Match the attached reference image's art style exactly: the same flat vector shapes with NO black outlines or ink "
    "line art anywhere (shapes read only by two flat tones each and hard-edged shadows), the same angular characters, the same "
    "muted dusk palette and fine grain. Do not copy its content, only its style. Draw this instead:\n\n"
)


def generate(band: str, variant: str, out: str, style: str | None = None) -> str:
    prompt = BANDS[band] + "\n\n" + STYLE
    content: object = prompt
    if style:
        with open(style, "rb") as f:
            ref = "data:image/png;base64," + base64.b64encode(f.read()).decode()
        content = [{"type": "image_url", "image_url": {"url": ref}}, {"type": "text", "text": STYLE_REFERENCE + prompt}]
    body = {
        "model": "vertex/gemini-3-pro-image",
        "messages": [{"role": "user", "content": content}],
        "modalities": ["image", "text"],
        "image_config": {"aspect_ratio": "4:3", "image_size": "4K"},
    }
    req = urllib.request.Request(
        "https://router.requesty.ai/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + os.environ["REQUESTY_API_KEY"], "Content-Type": "application/json"},
    )
    reply = json.load(urllib.request.urlopen(req, timeout=300))
    url = reply["choices"][0]["message"]["images"][0]["image_url"]["url"]
    path = os.path.join(out, f"{band}-{variant}.png")
    with open(path, "wb") as f:
        f.write(base64.b64decode(url.split(",", 1)[1]))
    return path


def encode(src: str, dst: str) -> None:
    from PIL import Image

    Image.open(src).convert("RGB").resize((2048, 1536), Image.LANCZOS).save(dst, "WEBP", quality=78, method=6)


if __name__ == "__main__":
    if sys.argv[1:2] == ["generate"]:
        args = sys.argv[2:]
        style = args[args.index("--style") + 1] if "--style" in args else None
        print(generate(*args[:3], style=style))
    elif sys.argv[1:2] == ["encode"]:
        encode(*sys.argv[2:4])
    else:
        sys.exit(__doc__)
