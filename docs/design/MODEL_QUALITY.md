# Model quality bar

Every model that ships in the game gets one proper look against this bar before it ships, and the
models already in the game get it in the quality pass (issues #624 to #636, from the owner's
2026-12-08 note: "I am seeing a lot of blocky NPCs"). The look is in [STYLE.md](STYLE.md) and the
file rules are in [ARCHITECTURE.md](../ARCHITECTURE.md) section 8. This page is what "good enough to
ship" means on top of them.

## The record: `art/quality.json`

Each model in `frontend/src/assets/models.json` has an entry in `art/quality.json`:

- `{"status": "pending", "issue": 627}`: shipped before the bar, waiting on the quality pass issue named.
- `{"status": "passed", "date": "2026-12-09", "previews": "docs/screenshots/blender/husk"}`: looked
  at against this bar on that date, with the renders it was judged by in that folder.

`frontend/tests/unit/model-quality.test.ts` fails when a registry model has no entry, when an entry
names a model the registry doesn't have, when a passed model's previews folder has no picture, or
when a passed character is under 2,500 triangles. **A new model is added as `passed`**, so its PR
carries its previews and has been looked at. `pending` is only for models that shipped before the
bar, and never gets a new entry. A placeholder (`"placeholder": true` in the registry) needs no entry.

## Reference

Judge against the best models we have, side by side:
`docs/screenshots/blender/bartender/`, `protagonist/`, `jimi-hendricks/` and `song-master/`.
The townsfolk extras as they were on 2026-12-08 (`extras/lineup.png`) are what to avoid.

## Characters

- **Angular, not blocky.** STYLE.md wants angular, faceted forms. The facets are planes someone
  chose: a tapered snout, a cheekbone, a jaw. An unmodified cube or cylinder for a head, a hand, a
  foot or a torso is blocky, and fails.
- **A head with a species.** Snout or beak, muzzle, cheeks, ears or crest, horns, leaves, read in
  silhouette from the front and from the side. A vegetable has its real form (a crown of leaves, a
  tapered root, a skin's ridges), not a box with a face on it.
- **Hands and feet.** Paws, mittens with a thumb, feathers or fingers: not cubes. Shoes have a toe
  and a heel; bare feet have toes or claws.
- **A body with a shape.** A waist, shoulders, lapels, a hem, folds or a belt. Long tapered limbs.
- **A silhouette of its own.** Height, build, posture and one or two props or details make it
  recognisable as a black shape at game size. Crowd extras differ from each other too.
- **A face that works.** The face materials (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`,
  `mouth`) so `three3d/face.ts` can make the expressions and the open mouth.
- **A mouth that talks.** Look at the talking previews: the mouth must read as opening at the room's
  distance. Where the made oval doesn't (a mouth under a moustache or a long muzzle, a beak), give
  the model its own `face_mouth_open` mesh or a hinged `jaw` node (asset contract, ARCHITECTURE.md §8).
- **Clips look right.** Look at `idle`, `walk`, `talk`, `sit` and the instrument loops it uses: no
  limb through clothing, feet planted, nothing popping at the loop.
- **Detail lands at 256 px.** A character stands about 256 px tall at the front of the walk line.
  Detail smaller than a few pixels there is wasted; detail that changes the silhouette is not.
- About **2,500 to 8,000 triangles** (the test checks the floor, the contract the ceiling).

## Objects

- Reads at the size it is seen: on a shelf from `cam_main`, in a hand, or in the inventory.
- Bevelled or chamfered edges where the toon ramp should catch them; no raw boxes for things that
  are round or soft (a glass, a bun, a bag).
- `anchor_grip` sits in the hand in a held preview, the prop the right size against its holder.

## Scenes

- No raw box slabs in the view: walls, counters and furniture have trims, edges and depth.
- Dressed enough to read as a lived-in place, with the depth ramp on the far pieces.
- The closed set holds from every close-up (`closeup-<character>.png`, `reverse.png`).

## Shipping order: Punland first, Annie last

The owner's rule (2026-12-08): **never point Annie at a model until it is live on -dev**, because
-dev plays Annie's live export and a missing model stops him playtesting. So, in this order:

1. The model's PR (script, glb, previews, registry entry, `art/quality.json` entry) merges to
   Punland's `main`.
2. The dev site's Pages build of that commit (`punland-dev`) finishes, and the model is served there:
   its path is in the dev site's `/models/index.json` and the glb itself loads.
3. Only then does anyone change Annie to use it (a character's or object's model, a location's scene).

A quality pass that keeps a model's id and contract changes nothing in Annie, so it needs no step 3.

## What to look at before passing a model

1. The previews from its script's `--previews`: the turnaround, the clip frames, the shot from its
   room's `cam_main` and, for a room, the close-ups.
2. The model in the game, in a room it is placed in, at 1280 × 640.
3. Side by side with a reference model above.

Commit the previews with the model, and set its entry in `art/quality.json` to `passed`.
