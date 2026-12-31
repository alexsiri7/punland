# bundle-loading

## Purpose

The engine plays any game that Annie exports, not just Tune Story. A bundle is a folder with a manifest, the content files, the model registry and models, and the characters' AI sheets. The engine loads it, checks it and refuses what it cannot play, so the game's content lives in Annie and the engine holds none of it.

## Requirements

### Requirement: Loading a bundle
The game SHALL load its worlds, rooms, items, characters, objects, stats, acts, model registry and character sheets from a bundle named by a manifest, and play it.

#### Scenario: Playing an exported bundle
- WHEN a bundle exported by Annie is loaded
- THEN the game starts in the first world's start room and plays as the same content did when it lived in this repository

### Requirement: Manifest and schema version
The bundle's manifest SHALL name the game and the schema version of its files. The game MUST refuse a bundle whose major schema version it does not support, and say which version it needs.

#### Scenario: An unsupported major version
- WHEN a bundle names a major schema version the game does not support
- THEN nothing is played and the game says which version it supports and which the bundle has

#### Scenario: A newer minor version
- WHEN a bundle names a newer minor version of a supported major version
- THEN it loads, and optional fields the game does not know are ignored

### Requirement: Checked before playing
A bundle MUST be checked with the same validators as content kept in the repository, and any problem MUST be listed with its file and field before anything is played.

#### Scenario: A broken bundle
- WHEN a bundle's room names an item that does not exist
- THEN the game lists the file and the field and does not start

### Requirement: No game content in the engine
The engine's code SHALL not depend on the content of any one game. Its unit tests MUST use fixture content of their own, and a bundle for a different game MUST play with no code change.

#### Scenario: A different game
- WHEN a small bundle for another game is loaded
- THEN it plays through the same rules and renderer with no code change

### Requirement: Saves belong to a game
A save SHALL record which game it was made for. The game MUST NOT load a save made for a different game, and MUST say so instead of loading a wrong state.

#### Scenario: A save from another game
- WHEN the player continues and the save was made for a different game
- THEN the game does not load it, and starts a new game or says why it cannot continue

### Requirement: Playing from Annie

The dev site (https://punland-dev.pages.dev) SHALL play a game straight from Annie's export, read with a game-export token the author connected the browser with, and its conversations SHALL talk from the sheets in that export. Only the dev build's CSP SHALL let the page reach Annie.

#### Scenario: A plain visit to the dev site
- WHEN the author opens the dev site with no Annie link, after this browser has played a project from Annie
- THEN the dev site plays that project live from Annie, and says so on the title screen; with `?builtin` it plays the built-in game

#### Scenario: Playing from Annie
- WHEN the dev site opens with an Annie project and a connected token
- THEN the game is read from Annie's export and offered on the title screen, and the token is no longer in the address

#### Scenario: Playing a conversation from Annie with its sheet
- WHEN a conversation is played in a game from Annie
- THEN the character talks from its sheet in Annie's export, and a rewording of it shows within seconds
- AND a changed condition, or a new trigger, `notYet` or knowledge entry, shows from the next time the game is loaded

#### Scenario: Two projects from Annie with the same character
- WHEN the author talks with a character in a game from one Annie project, then with the character of the same id in another project's game
- THEN the second remembers nothing of the first conversation, and the first goes on where it was

#### Scenario: A token revoked in Annie
- WHEN a conversation is played in a game from Annie and its token has been revoked there
- THEN from the next turn the character no longer talks from that project's sheets, even ones read moments before
- AND while Annie cannot say whether the token stands, sheets already read are used for a few seconds at most

#### Scenario: Playing an act from Annie
- WHEN the dev site opens with an Annie project and an act, with or without a room
- THEN a new game starts in that act, in that room or else the act's own `start` room (at its point, or the room's start) or else the game's start room, with every goal of the acts before it on its path reached, what the act's `startWith` says it begins with and nothing else an earlier act gives, and the act's opening (its `onStart`) first when the link names no cutscene; an act the game hasn't, or a `startWith` that contradicts itself, is refused

#### Scenario: Connecting to Annie
- WHEN the dev site has no token for Annie, or Annie refuses it
- THEN the title screen says so and links to Annie's page that connects the browser, carrying the start through

#### Scenario: A link that would replace the connection
- WHEN the dev site opens with an Annie link whose project or token differs from the one this browser keeps
- THEN the person is asked first; confirmed, the link's project and token are kept and played; declined, what was kept stays as it was and the page opens as a plain visit
- AND a token that is not in Annie's token format is never kept, and the token leaves the address in every case

