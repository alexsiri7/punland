# worlds

## Purpose

The three worlds the player moves between: reality (the real city, the world `street`, its button named Reality), online (the band's social media, shown visually) and the dream (songwriting, where things done in the street turn up as parts of songs).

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
- AND WHEN the dog has sung the Song Master's song on the Holding Pen's stage and the cat has steadied himself at the bathroom mirror after it
- THEN the dream world unlocks

### Requirement: A world's button answers first
A world MAY list `press` reactions (schema 1.63), checked as a hotspot's interactions are: pressing its button in the world switcher SHALL run the first whose conditions hold instead of going in, and go in when none holds. A `press` may use the effects a hotspot's interaction may, `talk`, `pickUp`, `compose` and `converse` aside.

#### Scenario: Not checked in months
- WHEN the online world's `press` says a line and sets a flag while that flag is unset, and the player presses Online
- THEN the player says the line and stays where they are; pressing Online again goes in

### Requirement: Into a world by an effect
An `enterWorld` effect SHALL take the player into that world as its button in the world switcher would: where they left it, or its start the first time, the world left keeping where they stood. The room arrived in SHALL play its cutscene after the rest of the effects. A locked world, or the one they are in, SHALL leave them where they are. Like `goTo`, it SHALL go only in a hotspot's interactions, a room's or act's `onStart` and the other places a `goTo` may.

#### Scenario: A cutscene takes the player into another world
- WHEN a cutscene in the village ends with the player going online
- THEN they are in the online world's room, and the effects after it run there

### Requirement: The map from any world
Using the map from the bag in any world but reality SHALL take the player back into reality, as its button would, and open the map there, once the map can be opened at all. Closing the map SHALL leave them where they were in reality; the world they left SHALL keep where they stood in it.

#### Scenario: The map opens in reality
- GIVEN the player carries the marked map and is online or in the dream
- WHEN the player uses the map from the bag
- THEN they are in reality, looking at the map
- AND WHEN they close it
- THEN they stand where they were in reality

### Requirement: Things cross worlds
Items and facts from one world SHALL be usable in the others where the story allows.

#### Scenario: Something done in the street turns up in the dream
- GIVEN the player did something in the street that the story marks as dream material
- WHEN the player enters the dream
- THEN that thing appears there and can be used in a song

### Requirement: Checking things online
In the online world, what the player looks at SHALL come up as a post: a photo of it with the player's line as its caption, instead of a line over the player's head. Each of the look's lines SHALL be the caption in turn, for as long as it would be up over a head, and the post SHALL go with its last line, when the lines are hushed, or when the room changes. Looks in the other worlds SHALL be unchanged.

#### Scenario: Checking something online shows a photo with a caption
- GIVEN the player is in an online room
- WHEN the player looks at something there
- THEN a post comes up with a photo of it and the player's line as its caption, and no line shows over the player's head
- AND once the lines are over, the post goes

### Requirement: Online screens follow the game
While shown, the online world's screens SHALL follow the game's state: the band's page its followers, posts, likes and up to four faces, the player's first in what he wears, and nobody at all in Act 3, in its frames, beside them or in its posts; the inbox its unread count, 42 in Act 3 from when the band's messages arrive until they are read, otherwise 0, and the phone's Inbox badge the same number; and Act 3's timeline its scrolling, faster with each clue found there.

#### Scenario: The band's page grows
- WHEN a musician joins the band and the followers go up
- THEN the band's page shows the musician's face, and more followers and likes

#### Scenario: Reading the band's messages
- GIVEN Act 3's inbox showing 42 unread
- WHEN the player reads the band's messages
- THEN it shows 0
- AND the badge on the phone's Inbox shows 0

#### Scenario: Clues on the timeline
- WHEN the player finds another clue on Act 3's timeline
- THEN the timeline scrolls faster

### Requirement: A post's photo
A post's photo SHALL show who or what the post is about, never just the room around it, nor what holds a message. Its subject SHALL be, in order: the character looked at; the band's group chat ("A group in a post"); the characters the first naming line names, together; the object looked at, drawn on its own; the band, as its faces, when a line is about the band; whoever the same spot's other looks in that act are about; else the part of the scene looked at.

#### Scenario: A story about someone shows them
- GIVEN the player looks at the Stories online
- WHEN a line of it names Bark Anthony
- THEN the post's photo is Bark Anthony, not the stories rack

#### Scenario: A message shows who it is from
- GIVEN a message from the bartender is in the player's pigeonhole
- WHEN the player checks the pigeonholes
- THEN the post's photo is the bartender, not the pigeonholes

#### Scenario: A post about two characters shows both
- GIVEN the detectives' ad is suggested to the player online
- WHEN the player looks at it
- THEN the post's photo shows Starchy and Husk together, from its first line, though that line names nobody

### Requirement: How a post's subject is drawn
A character SHALL be named by name, by what the player calls it before its name (the bartender), by online handle (`@RubyRadish`) or inside a hashtag (`#FindTheSongMaster`), and drawn as a portrait. A part of the scene SHALL be its first picture in the picture registry, else the renderer's photo of it without the player, from straight above when it lies flat on the floor. On a part of the scene, a later line naming someone else SHALL show them.

#### Scenario: Something flat on the floor is photographed from above
- GIVEN the player looks online at something that lies flat on the floor and names nobody
- WHEN its post comes up
- THEN its photo looks straight down on it

#### Scenario: A post shows the renderer's photo
- GIVEN the thing looked at online names nobody and has no picture in the registry
- WHEN its post comes up
- THEN its photo is one the renderer took of it

#### Scenario: Every online post has a subject
- GIVEN the game's content, in every act
- WHEN each look in the online world is checked
- THEN each has a subject, and one whose lines name a character never shows just the scene

### Requirement: A group in a post
Several characters in a post SHALL stand together in one photo, above any message written in it. A post of the band's group chat SHALL show the members in it, without the player and whoever else is named, or, once the band has broken up, those the story took out of it.

#### Scenario: The band's group chat shows the members who left
- GIVEN the band has left the player for Bark Anthony
- WHEN the player reads the band's group chat in the inbox
- THEN the post's photo shows the members who left, together, not Bark Anthony

### Requirement: A message is in its post
In the online world, a message in a look (a `caption`: an ad, headline or comment; or a line someone else says, which is them posting it) SHALL be written in the post's picture, with its poster as the photo, and not said aloud nor captioned under it. The player's own lines in that look SHALL be said over his head, and the post SHALL stay up while he says them.

#### Scenario: An ad's text is written in its photo
- GIVEN the detectives' ad is suggested to the player online
- WHEN the player looks at it
- THEN the ad's text is written in Starchy and Husk's photo, the caption under it is empty, and no title card shows
- AND the player's reaction is said over his head while the post is still up

#### Scenario: A message someone sent is in the picture, not said aloud
- GIVEN a message from the bartender in the player's pigeonhole online
- WHEN the player looks at it
- THEN the post shows the bartender with her message written in the picture, and nobody says it aloud

### Requirement: A song from the dream
A `compose` effect SHALL show met characters and objects (or, with `memories: true` in schema 1.48, the newest learned memory knowledge items, as many as it has spots) at its spots. With memories, clicking one SHALL make the player reminisce and a separate "Add to the song" action SHALL add or remove it; the song is composed once three are added, and a memory used before MAY be used again while it stands there. A `write` verb MAY open the dream to write a new song; `sing` sings the latest song.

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

#### Scenario: A song sung as a duet
- GIVEN the player composed a song, and a character stands in the room
- WHEN a `sing` effect with `with` naming that character runs (schema 1.82)
- THEN the player and the character sing the song a line each in turn, the player first

#### Scenario: Writing a song from memories
- GIVEN the player has learned three or more memory knowledge items
- WHEN a `compose` effect with `memories: true` runs in the dream
- THEN the newest of the known memories stand in the dream, one at each spot
- AND WHEN the player clicks a memory
- THEN the player says its reminisce line without adding it to the song
- AND WHEN the player uses "Add to the song" on three memories
- THEN the song is composed and the effects after `compose` run

#### Scenario: The dream plays the same in every act
- GIVEN the player is in the dream to write a song, in Act 1 or Act 2
- WHEN the player writes in the dream's songbook
- THEN the song is written the same way in each act: from three learned memories, reminisced and added to the song, and the player wakes once it is sung

#### Scenario: Reusing memories in a later song
- GIVEN the player composed a song from three memories
- WHEN the player opens the dream again (such as via a `write` action at their place to stay)
- THEN the memories standing in the dream, the newest known ones, can be added whether or not an earlier song used them, and `sing` sings the latest song

### Requirement: The three aspects of a song
A memory MAY say its `topic`, its `feeling` and its `listener` (the crowd, one person, or the player himself), all three or none (schema 1.109). A knowledge item MAY teach one of them with `aspect`: the dream SHALL show an aspect of a memory only once the player knows an item that teaches it, and always when no item does. On a memory's card each aspect SHALL be a picture, one of its own for every topic, feeling and listener, whose name shows under the pointer or on a tap.

#### Scenario: The dream shows only what the player has learned
- GIVEN the player knows a song sticks to one topic, and nothing of feelings or listeners
- WHEN the player clicks a memory in the dream
- THEN its card shows a picture of what it is about, and "?" for how it feels and who it is for

#### Scenario: Memories glow with their feelings
- GIVEN the player has learned that feelings matter in a song
- WHEN the memories stand in the dream
- THEN each has a light round it in the colour of its feeling, and its card shows that feeling's face on the same colour

### Requirement: Townsfolk teach what to weigh in a song
In Tune Story the Song Master SHALL teach the topic in his Act 1 lesson and the feeling the first time Paws meets him in the Co-op, and the bartender SHALL teach the listener when asked. From the row with the Song Master at the end of Act 2 on, Paws SHALL know all three.

#### Scenario: The lesson in the Co-op
- GIVEN Paws has never talked feelings with the Song Master
- WHEN he meets him in the Co-op in Act 2
- THEN the Song Master tells him a song in one mood is only weather, and the feelings show in the dream from then on

#### Scenario: Asking the bartender
- GIVEN Paws has had the Song Master's lesson
- WHEN he asks the bartender what makes a song stay with her
- THEN she says the ones that know who they are singing to, and the listeners show in the dream from then on

### Requirement: A song is scored by its aspects
A song of three memories with aspects SHALL be scored from 1 to 5 by the game from them alone, whatever the model answers: one topic, a different feeling in each, and one listener. Nothing in the dream or in the Song Master's advice SHALL name the memory to use instead.

#### Scenario: The best song
- WHEN the player writes a song from three memories with one topic, three different feelings and one listener
- THEN the song has the highest score, whatever the model makes of it

### Requirement: Song quality from memory coherence
A song of memories without the three aspects SHALL be scored 1 to 5 for how well its three memories hang together by the model on a fixed rubric, or, when the model fails or answers out of shape, deterministically from their affinity tags.

#### Scenario: The model rates how the memories hang together
- WHEN the model returns valid lyrics and an integer score from 1 to 5 for memories without the three aspects
- THEN the song keeps that score

### Requirement: What a song of memories is worth
Every song of memories, with the three aspects or without, SHALL add its score times a tunable factor to `compose.quality`, never shown as a number; repeating the same three memories SHALL add nothing. When the model fails or answers out of shape, its lyrics SHALL come from the memories' authored lines.

#### Scenario: The score goes into a stat
- GIVEN a `compose` with `memories: true` and `quality` naming a stat
- WHEN the song is written
- THEN the score times the quality factor is added to the quality stat, and the song keeps its score, memories and source

#### Scenario: Offline coherence score and authored lines
- GIVEN the AI is unavailable, fails, or returns an out-of-range or malformed score
- WHEN three memories are added to the song
- THEN the game builds the lyrics from the three memories' authored lines, scores them from 1 to 5 by their aspects, or by their affinity tags without them, adds the score times the quality factor to the quality stat, and carries on

#### Scenario: Repeat memories add nothing
- GIVEN the player already composed a song from a set of three memories
- WHEN the player composes another song from the exact same three memories (in any order)
- THEN nothing is added to the quality stat

### Requirement: Walking while a song is written
While a `compose` waits for the player's picks, the player SHALL still walk the room, by click or keys, to reach spots further off; other hotspots wait.

#### Scenario: Walking while the song is written
- GIVEN a `compose` is waiting for the player's picks
- WHEN the player clicks the floor
- THEN the player walks there, and clicking a hotspot that is not a pick still does nothing

### Requirement: Songs written count and onWritten
The game SHALL track the count of songs actually written (`songsWritten`), saved with the game and incremented only when a `compose` succeeds, never when too few memories are known. A `{ "songs": { "atLeast": N } }` condition SHALL test the count in both the engine and backend. A `compose` MAY specify `onWritten` effects that run only on success; trailing effects keep their existing behaviour.

#### Scenario: Too few memories does not increment songs or run onWritten
- GIVEN a `compose` with `memories: true` and `onWritten` effects, and fewer than three known memories
- WHEN the `compose` runs
- THEN `songsWritten` stays unchanged, `onWritten` does not run, and trailing effects still run as before

#### Scenario: Writing a song increments songs and runs onWritten
- GIVEN a `compose` with `onWritten` effects
- WHEN the player finishes composing a song
- THEN `songsWritten` increases by 1, `{ "songs": { "atLeast": 1 } }` holds, and `onWritten` runs before trailing effects

#### Scenario: Songs count survives a reload
- WHEN a game with written songs is saved and resumed
- THEN `songsWritten` is preserved and `{ "songs": { "atLeast": N } }` holds

### Requirement: New things flash in the online world
In the online world, a hotspot that offers something new SHALL flash a NEW tag until the player tries it: one that came into the room by its own conditions, or one that offers an interaction with conditions the player has never seen it offer. Something seen before that is ready again, such as a daily action, is not new. What the player has seen and tried is saved.

#### Scenario: A daily action ready again does not flash
- GIVEN the player tagged the superfan on the band's page yesterday
- WHEN he is ready to be tagged again today
- THEN the superfan does not flash, and nor does the Online world's button for him

#### Scenario: What was always there does not flash
- WHEN the player is in an online room
- THEN a hotspot whose only interactions have no conditions does not flash

#### Scenario: Nothing flashes during a cutscene
- WHEN a cutscene plays in an online room, such as the band turning up for a photo shoot
- THEN no hotspot in the room flashes until it is over

### Requirement: Doors to new things flash
A door SHALL flash while the room it leads to, or any online room beyond it, holds something new; the Online world's button SHALL flash while the player is in another world and the online world holds something new that the player can reach from the room they would come into.

#### Scenario: Doors and the world lead to what is new
- GIVEN something new two rooms away in the online world
- WHEN the player is on the band's page, or on the street
- THEN the door on the way to it flashes, or the Online world's button does

### Requirement: A band photo shoot
In Act 2, with at least one musician in the band, clicking the photo place's camera SHALL ask the player "Should we do a photo shoot?" (a `prompt`, schema 1.73). Saying yes SHALL bring the whole band into the picture with the player, strike a few poses to the camera's shutter, and post the result: it counts as a post on the band's page (the `posts` stat, added to the songs written), raises followers and online presence, and takes the day. "Not now" (or Escape) SHALL do nothing.

#### Scenario: The camera asks, and the band poses
- GIVEN the player is in the photo place in Act 2 with musicians in the band
- WHEN the player clicks the camera
- THEN "Should we do a photo shoot?" is asked, "Not now" leaves everything as it was, and "Yes" brings every band member in to pose for the shots, each shown as an instant print of the band, and the shoot is posted

### Requirement: Placeholder worlds
In the skeleton, the online and dream worlds SHALL each have at least one placeholder room.

#### Scenario: Visiting a placeholder world
- WHEN the player enters the online or dream world
- THEN a placeholder room is shown
