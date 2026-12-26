# architecture

## Purpose

How the game's code is organised, so that story, rules and the look can each change without the others: a pure game model, rules that turn player commands into new state and events, content checked against schemas, and presentation behind a renderer interface that a 2D or a 3D renderer can fill. It also says what the browser is never given, and what it may load and call. The layers, the asset contract and the reasons are in docs/ARCHITECTURE.md. The acceptance tests for how the code is organised are unit tests (vitest) rather than browser tests, because what those requirements promise is about the code, not about what the player sees.

## Requirements

### Requirement: Layered code
The frontend SHALL be split into the layers named in docs/ARCHITECTURE.md (domain, rules, content, assets, services, presentation, app), and each layer MUST import only the layers it is allowed to. The domain and rules layers MUST NOT import a rendering engine, the DOM, browser globals, the network or any layer above them.

#### Scenario: An import that breaks the layering
- WHEN code in the domain or rules layer imports a rendering engine, the DOM, a browser global, the network or a layer above it
- THEN the unit tests fail, naming the file and the import

#### Scenario: One engine per renderer
- WHEN code outside a renderer's own folder imports that renderer's engine (Phaser or Three.js)
- THEN the unit tests fail, naming the file and the import

### Requirement: Rules as commands and events
Every player action SHALL be a command that the rules layer applies to the game state, giving the new state and a list of events, without a renderer or the DOM. Presentation MUST only send commands and show events; it MUST NOT change the game state itself.

#### Scenario: Playing without a renderer
- GIVEN a new game's state
- WHEN the commands for taking the map to the High Street, picking up the Song Master's flyer in the music shop and pressing his intercom are applied in order
- THEN the resulting state and events are the ones the game shows for those actions, and no renderer or DOM was needed

#### Scenario: Use X on Y
- WHEN an item is used on a hotspot
- THEN the rules give the hotspot's response for that item when it accepts it, and the item's refusal when it does not

### Requirement: Serialisable game state
The game state SHALL be plain data that can be saved and restored, and saves made by earlier versions of the game MUST still load.

#### Scenario: Saving and restoring
- WHEN a game state is saved and the save is loaded again
- THEN the restored state equals the saved one

#### Scenario: An older save
- WHEN a save written before this change is loaded
- THEN the game resumes in the saved room with the saved inventory and journey

### Requirement: Validated content
Content data (worlds, rooms, hotspots, items, characters, objects and the model registry) SHALL be checked against its schema, and content that does not hold together MUST be reported with the file and the field.

#### Scenario: A broken content file
- WHEN a content file names an unknown room, item, entity or model, or lacks a required field
- THEN the unit tests fail, naming the file and the field

### Requirement: Interactions as data
What a hotspot does SHALL be content data: for each verb (and, for using an item, each item) a list of conditions and effects, so a new puzzle step needs no code change.

#### Scenario: Adding a puzzle step
- WHEN a content file gives a hotspot a new response to an item, with effects the rules already know
- THEN using that item on that hotspot plays the new response, with no code change

### Requirement: Replaceable renderer
The presentation SHALL sit behind a renderer interface, so a renderer can be added or replaced without changing the domain, rules or content layers. Whatever the renderer, the game MUST keep the same public interface: the `#game` data attributes (`data-scene`, `data-world`, `data-player` as the floor point in the room's units, `data-hover`, `data-say`) and the DOM controls (hotspot buttons, inventory, world switcher, UI bar).

#### Scenario: Swapping the renderer
- WHEN the game runs with a different renderer
- THEN the same content plays the same, and the data attributes and DOM controls are the same

### Requirement: Keys stay on the backend
The keys for the server's AI models and the database SHALL never reach the browser: the backend is given them as environment variables, as the nightly check of the AI is the models' key, and no key SHALL be in the repository, in anything the site serves or in the Android apps. The browser SHALL reach those models and the database only through the backend. A model on the player's own device needs no key.

#### Scenario: A conversation with the server's AI
- WHEN the player talks to a character with the server's AI
- THEN the browser calls the game's own backend, which calls the model with its key

### Requirement: Only the game's own origins
The backend SHALL let pages read its answers across origins only from a list of allowed ones: the production site and its preview deployments, the dev site and the Android apps, and localhost outside production; never from any origin.

#### Scenario: A page from somewhere else
- WHEN a page on an origin that is not on the list calls the backend
- THEN the answer carries no CORS permission for that origin, and the browser keeps it from the page

### Requirement: No inline code
The site and the Android apps SHALL run under a content security policy that allows scripts and styles only from the game's own files, with nothing inline, and connections only to the game itself and its backend. The builds with dev tools MAY also allow what those tools need, never inline code.

#### Scenario: Playing under the policy
- WHEN the game is played on the production site
- THEN nothing it does is blocked by the policy

#### Scenario: Inline code in the page
- WHEN an inline script is put into the page
- THEN the browser refuses to run it

### Requirement: Floor points in metres
A room's floor points SHALL be metres on its scene's ground plane, written `{x, z}`, so that any camera can show them. While content moves to metres the engine SHALL also read a room written in scene pixels of its fixed camera, `{x, y}`. Every point of a room SHALL be written as its floor is, and an exit's landing point as the floor of the room it leads to. A save SHALL write each point as its room does.

#### Scenario: A room in metres
- WHEN a room's file writes its floor points `{x, z}`
- THEN each model stands on the ground where its point says, and the player walks it round the same things as in scene pixels, at a pace in metres a second on its floor

#### Scenario: Mixed forms in one room
- WHEN a room in metres has a point written `{x, y}`
- THEN content validation reports it with its file and field

#### Scenario: Moving a room to metres
- WHEN a room in scene pixels is converted through its camera
- THEN every point lands on the scene's floor, drawn within 2 scene px of where it was

#### Scenario: A save from before the move
- WHEN a save's point is in scene pixels and its room is now in metres
- THEN the game resumes in that room at its start
