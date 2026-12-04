# worlds

## Purpose

The three worlds the player moves between: the street (the real city), online (the band's social media, shown visually) and the dream (songwriting, where things done in the street turn up as parts of songs).

## Requirements

### Requirement: Switching worlds
The game SHALL show the three worlds and let the player switch to any world that is unlocked.

#### Scenario: Switching
- WHEN the player chooses an unlocked world
- THEN the game shows that world's rooms

#### Scenario: Locked world
- WHEN a world is locked
- THEN it is shown as locked and cannot be entered

#### Scenario: The dream opens
- GIVEN a new game
- THEN the dream world is locked
- AND WHEN the dog has played the Song Master's song on the pub stage
- THEN the dream world unlocks

### Requirement: Things cross worlds
Items and facts from one world SHALL be usable in the others where the story allows.

#### Scenario: Something done in the street turns up in the dream
- GIVEN the player did something in the street that the story marks as dream material
- WHEN the player enters the dream
- THEN that thing appears there and can be used in a song

### Requirement: A song from the dream
A `compose` effect SHALL show, in its room, the characters and things the player came across (talked to, held, or saw in a room they were in), strongest encounter first, one per spot, filled up from its essentials when fewer were met. The player SHALL pick as many as it asks for, and the effects after it SHALL wait for a song composed from the picks, which a `sing` effect sings later.

#### Scenario: The song is composed from the picks
- GIVEN the player is in a room whose cutscene composes a song
- WHEN the player picks the characters and things it asks for
- THEN the backend's AI composes a song from the picks and what happened with each in this game, the player sings it, and the story goes on

#### Scenario: Without the AI, the game composes the song
- GIVEN the AI is unavailable, or the player's turns or the day's model budget are spent
- WHEN the player has picked the characters and things
- THEN the game composes a song from the picks itself, the same picks always giving the same song, and the story goes on

#### Scenario: The dreamed song is sung on the stage
- GIVEN the player composed a song in the dream
- WHEN a `sing` effect runs, as on the stage at the first show
- THEN the player sings that song, two lines at a time

### Requirement: Placeholder worlds
In the skeleton, the online and dream worlds SHALL each have at least one placeholder room.

#### Scenario: Visiting a placeholder world
- WHEN the player enters the online or dream world
- THEN a placeholder room is shown
