# models

## Purpose

The game's 3D look. Every scene, character and object is a 3D model, defined once in a model registry and reused wherever it appears, drawn in the Tune Story look (docs/design/STYLE.md). Placeholder models stand in until the designer delivers the real ones, which follow the asset contract in docs/ARCHITECTURE.md and drop in without code changes.

## Requirements

### Requirement: 3D rooms
Rooms SHALL be drawn in 3D from their scene model, seen through that room's fixed camera, in the Tune Story look: flat two-tone shading with a hard terminator, light from the upper left, hard cast shadows, no outlines and a fine grain.

#### Scenario: Opening scene in 3D
- WHEN a new game starts
- THEN the coach station is drawn from its scene model, with the player character's model standing on its floor

### Requirement: A set beyond the frame
An interior's scene model SHALL be a closed set: a back wall, both side walls, a ceiling or walls high enough to close the view, and a front wall behind its camera, every surface the camera sees carrying on at least 3 m past the frame's sides. So a view of the room from another angle, such as a conversation's close-up, SHALL show the set and not the sky past it, except through a window.

#### Scenario: A close-up in an interior
- WHEN a conversation's close-up frames a character placed in an interior
- THEN walls, floor or set fill the frame over the conversation panel, and the sky shows only through a window

### Requirement: One model per entity
Each scene, character and object SHALL have exactly one entry in the model registry, giving its model file and metadata (kind, anchors, hit areas, animations), and content SHALL refer to models only by that entry's id, so a model is defined once and reused in every room it appears in.

#### Scenario: The same model in two rooms
- WHEN a character or object appears in two rooms
- THEN both rooms show the model from its one registry entry

### Requirement: Asset contract
Model files SHALL follow the asset contract in docs/ARCHITECTURE.md: format, units, axes, origin, node names, anchors, animation names and budgets. A model file that breaks the contract MUST fail the unit tests.

#### Scenario: A model that breaks the contract
- WHEN a model file lacks a required node or animation, uses a forbidden glTF extension, or is over its budget
- THEN the unit tests fail, naming the file and the rule it breaks

### Requirement: Placeholder models
Every registry entry SHALL have a placeholder model that follows the asset contract and uses the Tune Story palette, until the designer's model replaces it. An entry still marked placeholder MAY use its kind's shared stand-in (an object's is a crate) instead of a file of its own. Replacing a model MUST NOT require a code or content change.

#### Scenario: Replacing a placeholder
- WHEN a placeholder model file is replaced by a model that follows the contract
- THEN the game shows the new model, and its hotspots and exits still work

#### Scenario: A model asked for before it is made
- GIVEN a new object model marked placeholder, on the shared stand-in, with an art prompt for the real one
- WHEN a room places an object with that model
- THEN the game plays, showing the crate there, with its hotspot working
- AND WHEN the model's own file is made, the entry points at it and is no longer a placeholder

### Requirement: Picking in 3D
Clicks and hovers SHALL hit what is drawn: the pointer over an entity's model or hit area hovers its hotspot, a click on it activates the hotspot, and a click on the floor walks the player there.

#### Scenario: Hovering a model
- WHEN the player moves the pointer over a hotspot's model
- THEN the hotspot's name is shown

#### Scenario: Clicking a model
- WHEN the player clicks a hotspot's model
- THEN the character walks to it and the hotspot's action happens

#### Scenario: Walking on a 3D floor
- WHEN the player clicks a walkable spot of a 3D room's floor
- THEN the character walks there

#### Scenario: A pick-only proxy
- WHEN a part of a scene that is a hotspot has a pick-only proxy (`proxy_<name>`, asset contract), such as the space between a railing's balusters
- THEN a click on the proxy picks the hotspot, and the proxy is never drawn

#### Scenario: A mirror
- WHEN a scene has mirror glass (`mirror_<name>`, a flat mesh, asset contract)
- THEN the glass draws the room reflected in it, the player too, tinted a little by the glass's colour, with the scene's cracks and frame still drawn over it

### Requirement: Character animation
Characters SHALL play the animation that matches what they are doing: walking while they walk, idle while they stand, and talking while they speak. The animation the player character plays SHALL be mirrored on the `#game` container as `data-player-animation`.

#### Scenario: Walking animation
- WHEN the player character walks
- THEN its walk animation plays, and its idle animation once it stops

#### Scenario: A walk at the walker's pace
- WHEN a character walks or runs over the floor
- THEN its walk or run clip plays at its pace over the ground divided by the ground speed the clip steps at (the clip's glTF `extras.speed`, or else reckoned from its hip height), so its feet don't slide

### Requirement: Interactions fit what they reach
The player SHALL act an interaction out once as it runs (#500): a look with `look`; a pickup or a use with `pickup`, `reach_mid` or `reach_high` by the top of what the hotspot draws against their height (below 0.35 of it, below 0.8, above), or a model's `pickup` or `use` without the reach; or the interaction's own `clip` (schema 1.41). Each plays as long as the model's clip.

#### Scenario: The map on its stand
- WHEN the player picks up the coach station's map
- THEN they play `reach_mid`, and `data-player-animation` reads it

#### Scenario: Looking
- WHEN the player looks at something
- THEN they play `look` once, then talk while their line is up

### Requirement: Props in hand on contact
What the player picks up SHALL show in their hand from the moment their clip's hand meets it (its glTF `extras.contact`) until the clip ends; what they use, from the start.

#### Scenario: Taking the map
- WHEN the player picks the map up with a clip whose contact is 0.4 s in
- THEN the map shows in their hand 0.4 s in, and not before

### Requirement: Hand-overs
In a conversation, an item handed to the player (`give`) SHALL be given by the character (its upper body's `give`) as the player plays `take`; an item taken from the player, the other way round.

#### Scenario: Handed something
- WHEN a character gives the player an item while they talk
- THEN it plays `give` and the player `take`

### Requirement: Interaction clips, checked
The content check SHALL name the file and field of an interaction `clip` that is not one of `knock`, `open_door`, `give`, `take`, `reach_high`, `reach_mid`, `pickup`, `use`, `point` or `look`.

#### Scenario: A dance
- WHEN an interaction has `clip: dance`
- THEN the content check names the file and the field
