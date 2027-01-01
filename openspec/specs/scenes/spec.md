# scenes

## Purpose

The places the player explores: rooms the cat walks around, things to look at and use, and exits between rooms.

## Requirements

### Requirement: Rooms
The game SHALL show one room at a time, with the player character in it.

#### Scenario: Opening scene
- WHEN a new game starts
- THEN the Arrival plays in the coach station: a coach arrives at a bay and leaves again
- AND the cat is glad to be in Punland at last, walks up to the beetroot cop and introduces himself by name
- AND the Arrival ends by opening a written conversation with the cop, who, asked where the musicians go, names The Three Crows and offers to mark it on a free map from the stand
- AND once the player leaves it they have control, in the coach station, by the cop

### Requirement: A room bigger than the view
A room in metres MAY be bigger than one view: its camera SHALL follow the player, panning along the ground from the room's own camera with its height and tilt kept, and SHALL NOT pan while the player is in the middle of the frame. It SHALL stay within the room's bounds, start on the player with no pan, and keep conversations' close-ups and the hotspot buttons where they are drawn while it pans. A room that does not follow keeps its fixed camera.

#### Scenario: Walking along a long room
- WHEN the player walks towards the edge of the view in a room whose camera follows
- THEN the view pans after them, and they stay on screen

#### Scenario: The end of the room
- WHEN the player walks on to the room's end
- THEN the view stops at the room's bounds, and the player walks on to the edge of the floor

### Requirement: Arrows at the edges of a wide room
While a room whose camera follows the player goes on past the view's left or right edge, the game SHALL show an arrow at that edge, and pressing it SHALL walk the player some way towards it. The arrows SHALL hide at the room's ends, and during a conversation, a cutscene or a view that holds the room's input: a picture, a photo print, a chart, a question, a string board, a week's results, the band's name, an item in 3D, the credits or the feedback form.

#### Scenario: More of the room to the right
- GIVEN a wide room with more of it past the view's right edge
- WHEN the player presses the arrow at that edge
- THEN the player walks right, and once the view reaches the room's end the arrow goes

### Requirement: Click to walk
The player character MUST walk to the point the player clicks on the floor of the room, or to the nearest reachable floor spot when they click elsewhere off any hotspot. In a room in metres the player SHALL walk at a real ground pace, measured on the floor whichever way they go (1.5 m/s; the room's characters 1.1 m/s), and a walker's walk clip SHALL play at the rate its feet keep to that pace, so the feet don't slide. A double click on a way out SHALL take the player out at once.

#### Scenario: Walking
- WHEN the player clicks a walkable spot
- THEN the character walks there

#### Scenario: Clicking off the path
- WHEN the player clicks a non-hotspot area outside the walkable floor (a wall, shopfront, furniture, kerb, or sky)
- THEN the character walks to the nearest reachable spot on the floor close to where they clicked

#### Scenario: Walking at a ground pace
- WHEN the player walks across a room in metres, into its depth or on the slant
- THEN they cover the floor at the same pace in metres a second each way, and their feet step at that pace (`data-player-stride` on `#game`)

#### Scenario: Walking round a dent in the floor
- WHEN the player clicks a spot the character can't reach in a straight line on the floor
- THEN the character walks the shortest way round, by the floor's corners

#### Scenario: Rounding a bend
- WHEN a walker's way in a room in metres bends round a corner
- THEN it walks a curve round the corner, never through what it goes round, easing up to pace as it sets off and slowing to a stop as it arrives

#### Scenario: Running
- WHEN the player double-clicks a walkable spot or a hotspot that is not a way out open to them
- THEN the character runs there, twice as fast as walking, its run clip keeping pace

#### Scenario: Straight out by an exit
- GIVEN the player holds no item
- WHEN they double-click a way out open to them, from across the room
- THEN the room changes at once, without the character walking or running there first

#### Scenario: Running on a touch screen
- WHEN the player taps the same walkable spot or hotspot twice within 300 ms
- THEN the character runs there, or goes straight out by a way out, as on a double click

### Requirement: Walking with the arrow keys
While the player holds arrow keys, the cat SHALL walk that way on screen (two keys at once: a diagonal), as far as the floor is clear in a straight line, running if Shift was down when an arrow key last went down or up. Letting go of them all SHALL stop him, unless he is on his way to a hotspot. An arrow key pressed while the player types, or in a conversation, a cutscene or a view that holds the room's input ("Arrows at the edges of a wide room"), SHALL NOT walk him.

#### Scenario: Holding an arrow key
- WHEN the player holds the right arrow key in a room, then lets it go
- THEN the cat walks right on screen while it is held, and stops where he is when it is let go

#### Scenario: Running with Shift
- WHEN the player holds Shift and then an arrow key
- THEN the cat runs that way

#### Scenario: An arrow key while typing
- WHEN the player presses an arrow key in a conversation's reply box
- THEN the cat stays where he is

### Requirement: Turning
A character or the player SHALL turn to a new way to face over a few frames, the shortest way round, never in one: about a third of a second for half a turn, easing out (#493). A walker setting off more than 100° from the way it faces SHALL turn on the spot first, then walk. Turning is drawing only; the rules are not held up by it. The way the player faces as drawn SHALL be mirrored on `#game` as `data-player-yaw`, in degrees.

#### Scenario: Turning round
- WHEN the player walks back the way he came
- THEN he turns on the spot over at least a quarter of a second, no more than 40° a frame, then walks

#### Scenario: Turning to what he deals with
- WHEN the player arrives at a hotspot facing away from it
- THEN he turns round to it over a few frames, not in one

### Requirement: Walking round characters and props
The player character SHALL NOT walk through a character or prop that a present hotspot places in the room: each stands on a footprint of floor, where it stands now, that the player walks round the shortest way, also in a cutscene's move of the player. Characters and objects moved by a cutscene need not keep clear of each other. Furniture is a dent in the room's floor.

#### Scenario: A character in the way
- WHEN the player clicks a spot beyond a character standing between them and it
- THEN the character walks round it, the shortest way, and stops on the spot

#### Scenario: Clicking on a character's footprint
- WHEN the player clicks a spot of floor a character or prop stands on
- THEN the character walks to the nearest spot beside it

#### Scenario: A walk-to point beside someone
- WHEN the player activates a hotspot whose walk-to point is on a character's footprint
- THEN the character stops at the nearest spot beside that footprint, not on it, and the hotspot's interaction runs

#### Scenario: Not in a seated character's lap
- WHEN the player walks up to a character seated in a room
- THEN the player stops clear of its knees and the seat's front, which its footprint covers

#### Scenario: Where a move left it
- WHEN a cutscene has moved a character elsewhere in the room
- THEN the player walks round where it stands now, and no longer round where it stood before

#### Scenario: No way past
- WHEN characters or props block every way to the clicked spot
- THEN the character walks as near to it as it can get and stops there, never passing through them

#### Scenario: A counter
- WHEN a counter or stand is in the room
- THEN the room's floor has a dent round it, and the character walks round both the dent and whoever stands in front of it

### Requirement: A clear spot to talk from
When the player goes to talk to a character, the player SHALL stop at a reachable spot at talking distance with no other character standing between the two, and not pressed against one, where the room has such a spot; already at one, the player SHALL stay. A character on its rounds or serving MAY step to a clearer spot to meet the player.

#### Scenario: A customer sits between them
- GIVEN a customer between the player's usual spot and the character to talk to
- WHEN the player goes to talk to that character
- THEN the player stops to one side, with nobody between the two of them

#### Scenario: Nobody in the way
- WHEN the player stands at talking distance with a clear view of the character and starts talking to it
- THEN the player stays where they are

### Requirement: Skipping a line
Pressing "." SHALL end the line being spoken and show the next one, also in a cutscene, which goes on at once. In a cutscene it SHALL also cut short whatever the cutscene waits for to play out (a walk, a door, a fade, a title card, a pause): that is over at once, everyone where it would have left them. It SHALL do nothing while the player is typing. On a touch screen, a tap on the room while a line is up SHALL do the same, and nothing else, unless the line is only overheard.

#### Scenario: Skipping
- WHEN a line is up and the player presses "."
- THEN the next line, or what comes after, follows at once

#### Scenario: Skipping a walk in a cutscene
- WHEN a cutscene waits while someone walks, and the player presses "."
- THEN they are where the walk ends at once, and the cutscene goes on

### Requirement: Skipping a cutscene
While a cutscene plays, a Skip button SHALL show over the scene, beside the conversation drawer when that is open. Pressing it SHALL skip every line and wait of the cutscene, one after another, until the cutscene is over or hands over to the player (a conversation, a choice, a panel), with everything it did done as if it had played.

#### Scenario: Skipping a cutscene
- WHEN a cutscene plays and the player presses Skip
- THEN the cutscene is over at once, its effects done, and the player can play

#### Scenario: Skipping with a tap
- WHEN a line is up that is not only overheard, also in a cutscene, and the player taps the room on a touch screen
- THEN the next line, or what comes after, follows at once, and the tap neither walks nor activates anything

#### Scenario: Tapping while a line is overheard
- WHEN a line of an overheard chatter is up and the player taps the room on a touch screen
- THEN the tap walks or activates as ever, and skips nothing

### Requirement: Hotspots
Rooms SHALL contain hotspots (objects and characters) that show their name on hover and react when clicked.

#### Scenario: Hovering a hotspot
- WHEN the player hovers over a hotspot
- THEN its name is shown

#### Scenario: Naming a hotspot on a touch screen
- WHEN the player taps a hotspot on a touch screen, which has no hover
- THEN its name is shown in the UI bar while the character walks to it and its action happens

#### Scenario: A shopkeeper behind the counter
- WHEN a character is placed on the room's floor behind a counter, where the player cannot walk
- THEN the room is drawn with the character there, and the player talks to them from their walk-to point in front

#### Scenario: Clicking a hotspot
- WHEN the player clicks a hotspot
- THEN the character walks to it and the hotspot's action happens (a description, picking it up, talking, or using it)

#### Scenario: A finger-sized target
- WHEN the player clicks or taps within 22 CSS pixels of a hotspot drawn narrower or shorter than 44 CSS pixels, such as a pin on the map, at whatever size the game is drawn
- THEN that hotspot is picked, the nearest first, even where a wide hotspot (the map's streets) is drawn right there
- AND a click just beside a wide hotspot, such as a door, still walks there

#### Scenario: A part of the scene comes and goes
- WHEN a hotspot on a part of the scene (its scene model's `hit_<node>`) stops being present, by its conditions
- THEN that part is no longer drawn, unless another present hotspot is on the same part; and it is drawn again once one is present

#### Scenario: A photo pinned to a board
- WHEN the player clicks a part of the scene whose hotspot has nothing to do on it (no interactions), in front of another hotspot
- THEN the click is for the hotspot behind it, and the part has no name or button of its own

#### Scenario: The last pack of strings
- WHEN the player first walks into the music shop and the dog buys the last guitar string
- THEN the last pack of strings hanging on the rack is gone as he buys it, and stays gone

### Requirement: Showing the hotspots, with a hint
While Space is held, or for 2.5 seconds after H or the eye button, the game SHALL name every hotspot in view, and the cat, unless walking, SHALL think of a goal to work on. What that needs next, if known (a hotspot, the map, a world's button or the bag), SHALL blink until the player gets an item, reaches a goal, talks, changes room or presses that map or bag. The three SHALL give no hint in a conversation, a cutscene or a view that holds the room's input ("Arrows at the edges of a wide room").

#### Scenario: Pressing the eye button
- GIVEN an open goal that something in the room helps with
- WHEN the player presses the eye button
- THEN the room's hotspots are named for a moment, the cat thinks of the goal, and the hotspot that helps goes on blinking after the names go

#### Scenario: Holding Space
- WHEN the player holds Space, not in a text box or on a button
- THEN the hotspots' names stay up until it is let go

#### Scenario: What blinks is out of view
- WHEN the hotspot a hint points to is past the edge of a wide room's view
- THEN the arrow at that edge blinks instead

#### Scenario: A cutscene starts while a hotspot blinks
- GIVEN a hint's hotspot, or the arrow towards it, is blinking
- WHEN a cutscene starts, or a view that holds the room's input opens
- THEN the names and that blinking hide while it lasts

### Requirement: Strangers until they say their name
A character with a `stranger` description SHALL be called by it (on hover, on its button and over the conversation panel) until a line the player hears says its name or first name, and by its name from then on, also when the game is resumed. A character without one SHALL be called by its name from the start. In a conversation, a character whose name the player hasn't heard SHALL be told so, so that it introduces itself.

#### Scenario: Talking to someone for the first time
- WHEN the player hovers over, and starts talking to, a character with a `stranger` description whose name they haven't heard
- THEN the character is called by its description, not its name

#### Scenario: Hearing the name
- WHEN a line the player hears says the character's name
- THEN the character is called by its name from then on, and still after the game is saved and resumed

### Requirement: A thing goes by what the player knows it as
A hotspot MAY have `names`, each a name with conditions. It SHALL be called (on hover and on its button) by the first of them whose conditions hold, and by its own name while none does, so that a thing is named only as the player could know it by then.

#### Scenario: A door before the player knows whose it is
- WHEN the player hovers over a hotspot whose `names` say "Song Master's door" once he has the flyer, and he hasn't
- THEN it is called by its own name, "Door", and by "Song Master's door" once he has picked the flyer up

### Requirement: Playing on a phone
On a phone held sideways the room SHALL fill the screen, with the UI over its foot at sizes a finger can use: text at least 12 px (a conversation's line 14 px, its reply box 16 px), and controls at least 44 px each way. On a phone held upright the game SHALL ask for it to be turned sideways, and wait. The page SHALL NOT scroll under the finger, and the game SHALL draw at most two pixels per CSS pixel each way. A conversation's reply box SHALL stay on screen with the on-screen keyboard up.

#### Scenario: Held sideways
- WHEN a room is shown on a phone held sideways
- THEN it covers at least 90% of the screen each way, and the page does not scroll

#### Scenario: Held upright
- WHEN a room is shown on a phone held upright
- THEN a prompt asks for the phone to be turned sideways, and it goes once it is

#### Scenario: Typing a reply
- WHEN the player focuses a conversation's reply box on a phone and the keyboard takes 45% of the screen
- THEN the reply box, the replies and the line keep their sizes, and the reply box is on screen

#### Scenario: The title screen held sideways
- WHEN the title screen is shown on a phone held sideways, with a save
- THEN New game and Continue both show without scrolling

### Requirement: Full screen
Where the browser can put the page full screen, the first tap on a touch screen SHALL put the game full screen with the browser's bars hidden, locked sideways where the browser can. A button SHALL put the game full screen and take it out, on any screen, and a mouse click SHALL NOT put it full screen by itself. Added to the home screen, the game SHALL open with no browser bars. The page SHALL fill the visible screen, inside the notch and the home bar.

#### Scenario: Going full screen on a phone
- WHEN the player taps New game or Continue, or the room, on a phone whose browser can put the page full screen
- THEN the game goes full screen with the browser's bars hidden, locked sideways, and fills the whole screen

#### Scenario: The full-screen button
- WHEN the player presses the full-screen button
- THEN the game goes full screen, or leaves it when it is full screen

#### Scenario: Full screen from the home screen
- WHEN the game is added to the home screen of a phone with no Fullscreen API for a page (iOS Safari)
- THEN it opens with no browser bars, and upright still asks for the phone to be turned (iOS ignores the manifest's orientation)

#### Scenario: The full-screen button on iPhone Safari
- WHEN the player presses the full-screen button on a phone whose browser has no Fullscreen API for a page (Safari on iPhone), not opened from the home screen
- THEN it says how to add the game to the home screen (Share, then Add to Home Screen) and play it from there, with no browser bars

#### Scenario: Opened from the home screen
- WHEN the game is opened from the home screen of a phone with no Fullscreen API for a page
- THEN there is no full-screen button, since the game is full screen already

### Requirement: Music and sound
A room SHALL play its music and its ambience while the player is in it, looping, and cross-fade to the next room's; the same music SHALL carry on uninterrupted. A cutscene or interaction SHALL be able to change or stop the music until the room changes, and play a one-shot sound. Nothing SHALL sound before the player's first click or key press, and a sound that can't load SHALL be silence, never an error.

#### Scenario: A room's music
- WHEN the player, having clicked, goes into The Three Crows
- THEN its jukebox music plays, looping; outside, where there is none, no music plays

### Requirement: Muting
A button beside the full-screen button SHALL turn all sound off and on again, and the choice SHALL be kept for the next visit.

#### Scenario: Muting the game
- WHEN the player presses the mute button
- THEN the game falls silent, the button shows it is pressed, and it is still muted on the next visit until pressed again

### Requirement: Volumes and voice blips
The Settings menu SHALL offer a volume each for music, ambience and sound effects, and "Voice blips", the short sounds as a character's line comes up, on unless turned off. Each SHALL apply at once and be kept for the next visit. While the page is hidden, the game's sound SHALL pause.

#### Scenario: Turning the music down
- WHEN the player moves the Music slider down in Settings
- THEN the music is quieter at once, the ambience and effects are as they were, and it is still so on the next visit

#### Scenario: Turning voice blips off
- WHEN the player unticks "Voice blips"
- THEN characters' lines come up without them, also on the next visit

#### Scenario: Looking at another tab
- WHEN the page is hidden while music plays, and then shown again
- THEN the sound pauses, and goes on once the page is shown

### Requirement: Exits
Rooms SHALL have exits that take the player to other rooms. The outdoor places (the coach station, outside The Three Crows and the High Street) SHALL have no exits, signposts or other markers to one another: the map is the way between them (requirement "The map"). Doors SHALL join an outdoor place to the rooms inside it, and those rooms to one another: outside The Three Crows, the pub door and the steps down to The Holding Pen.

#### Scenario: Entering the pub
- WHEN the player clicks the pub door outside The Three Crows
- THEN the player enters the pub interior room

#### Scenario: The Holding Pen from the street
- WHEN the player clicks the basement steps outside The Three Crows
- THEN before all three crows have agreed, the cat says the Holding Pen isn't for him yet, and stays outside, unless the bartender has offered him her job trial, whose chores take him down there
- AND once they have, he goes down to The Holding Pen (the dog's song plays the first time)
- AND its stairs up lead back to the steps, except while the crowd waits for his first show

#### Scenario: The High Street, by the map
- WHEN the player opens the map outside The Three Crows and picks the High Street
- THEN the High Street is shown, with the music shop and the Song Master's intercom, and no signposts
- AND the Song Master's flyer is not out on the street: it is inside the Co-op
- AND the way back to The Three Crows is the map

#### Scenario: City Hall, by the map
- GIVEN Bob Marrow has told the cat about busking permits, so City Hall is marked on the map
- WHEN the player opens the map and picks City Hall
- THEN the cat is in City Hall, with its permits counter and the grand door in to the Mayor's office
- AND the Mayor's door out leads back to City Hall, whose own door out opens the map, and the High Street has no door to either

### Requirement: Room cutscenes
A room's cutscene SHALL play whenever its conditions hold as the player comes into the room: when play starts there, through an exit, by entering a world, or at the end of another room's cutscene. Its conditions, not the engine, SHALL decide whether it plays again. A cutscene MAY end by leaving the room.

#### Scenario: Walking into a room with a cutscene
- WHEN the player goes through an exit into a room whose cutscene's conditions hold
- THEN that cutscene plays, after the rest of the effects that took the player there

#### Scenario: Coming back after the cutscene has played
- WHEN the player comes back into that room and the cutscene's conditions no longer hold
- THEN no cutscene plays

#### Scenario: A cutscene that leads on
- WHEN a room's cutscene ends by sending the player to another room with a cutscene of its own
- THEN that room's cutscene plays next

### Requirement: Cutscenes hold the player's input
While a cutscene plays, the game SHALL ignore the player's clicks and the pointer SHALL be an hourglass over the whole game. An exchange of two lines or more said on a click SHALL play as a cutscene, each line held while it is up; a single line SHALL still be clicked away.

#### Scenario: Clicking during a cutscene
- WHEN the player clicks the floor or a hotspot while a cutscene's lines are up
- THEN nothing happens, and the pointer shows an hourglass until the cutscene ends

#### Scenario: A click's exchange
- WHEN the player clicks a character whose interaction says two lines or more
- THEN the lines play one after another as a cutscene, and the player's clicks wait until the last is over

### Requirement: A question with options
A `prompt` effect (schema 1.73) SHALL show its question over the room with a button for each option whose conditions hold, and the room SHALL take no input until one is picked. Picking one SHALL run its effects, then those after the prompt. Escape SHALL pick the last option shown. With no option that holds, the question SHALL be skipped.

#### Scenario: Picking an option
- WHEN a prompt asks a question and the player picks an option
- THEN the question closes, that option's effects run, and then the effects after the prompt

#### Scenario: Pressing Escape
- WHEN the player presses Escape while a prompt is up
- THEN it is answered with its last option

### Requirement: A line that waits for the player
A `prompt` written with one option only is no question: it SHALL show no card, the cat SHALL say its text, and the line SHALL stay up until a click anywhere on the view (or Enter or Escape) picks the option.

#### Scenario: A line that waits for a click
- WHEN a prompt with a single option opens, such as the cat in the cheese sack saying he can get out
- THEN no card shows, his line stays up, and a click anywhere climbs him out

### Requirement: Beats one at a time
In a cutscene or an interaction, a beat that is over at once (a sound, a gesture, an expression, a pose, a camera zoom in or out) SHALL be followed by a short pause (`BEAT_MS`, 0.7 s) before the next thing seen or heard. A run of poses, or of the same gesture by several people, SHALL be one beat, and no pause SHALL be added where the content already waits, before leaving the room, before a `snap`, or before singing's lines.

#### Scenario: A sound, then a line
- WHEN an interaction plays a sound and then a line
- THEN the line comes up a moment after the sound, not with it

#### Scenario: A shutter, then its photo
- WHEN a cutscene plays the camera's shutter and then a `snap`
- THEN the flash goes off with the shutter, with no pause between

#### Scenario: Picking up a guitar and strumming
- WHEN a cutscene has a character hold a guitar and then perform a strum
- THEN they start strumming at once, and the next line or sound waits a moment

#### Scenario: The whole band waves
- WHEN a cutscene has several characters make the same gesture one after another
- THEN they make it together, and the next thing seen or heard waits a moment

### Requirement: A model on its own
The game SHALL draw one of its models on its own at `?model=<id>`, with the game's look: a scene from its own camera, a character or prop whole from the front. After each deploy the snapshot job SHALL post a picture of every model to Annie, where the author pins notes on it; a model it cannot post SHALL only warn.

#### Scenario: The dog on its own
- WHEN the snapshot job opens the game at `?model=character/rival`
- THEN the dog is drawn whole on a plain background, and its picture goes to Annie's dog model

### Requirement: Moves
A `move` effect SHALL send a character or object that a hotspot of the current room places, or the player, to a scene point, first putting it at a `from` point when given. A character walks along the floor, round what stands in its way, and an object glides straight at a steady pace; the effects after it run once it arrives. A placed entity's points MAY be off-screen, and where it ends up SHALL be kept in the save. The player's points stay on the floor.

#### Scenario: Driving in and out of the frame
- WHEN a room's cutscene moves an object from an off-screen point to a point in the room, says a line, and moves it past the frame's other edge
- THEN the object travels in, the line plays once it has arrived, and it travels out of the frame

#### Scenario: Walking, then speaking
- WHEN a room's cutscene moves a character to a point and then has it say a line
- THEN the character walks there, and the line plays once it has arrived

#### Scenario: Walking round what stands in the way
- WHEN a cutscene moves a character in a room in metres where another character or the floor's edge stands between it and where it goes
- THEN it walks round them on the floor, not through them

#### Scenario: Where it was left
- WHEN the player leaves a room after a move and comes back, or reloads the save
- THEN the moved entity stands where the move left it, except that a character with rounds is back on them when the player comes back

#### Scenario: On the road, off the floor
- WHEN an entity is moved to a point below the floor's front edge, where the scene model has a road
- THEN it stands on that road's surface, not floating at the floor's height

#### Scenario: Facing the way it goes
- WHEN a character or object moves
- THEN it turns to face the way it goes: every model's front is its +Z, the side a character shows the camera standing still

#### Scenario: Facing what he deals with
- WHEN the player walks up to a hotspot to pick it up, look at it, use something on it, talk to it or go through it, from whichever side
- THEN once he is there he turns to face it before the pickup, the use, his line or the conversation plays

#### Scenario: Moving what is not placed
- WHEN a room's content moves the player to a point off its floor, or moves something that is neither "player" nor a hotspot of the room that places a character or object
- THEN the content check names the file and the field, and the game does not start

### Requirement: Characters walk their rounds
A character's placement in a room MAY have a `patrol`: points on the room's 3D floor and a pause. The character SHALL walk from where it stands through each point and back, again and again, round the walkable floor's dents (its furniture), idle for the pause at each point. While the player points at it, goes to it, or talks with it, or its line is up, it SHALL stop and face the player, then walk on from there. A `move` of it ends its rounds for the visit; rounds are not saved.

#### Scenario: Moved off its rounds
- WHEN a cutscene moves a character with a patrol, and the player leaves the room and comes back
- THEN it stays where the move left it until the player leaves, and is back on its rounds when they return

#### Scenario: Walking the rounds
- WHEN a room is shown with a character whose placement has a patrol
- THEN after a pause the character walks to the patrol's points and back, at the characters' pace over the floor, and its hotspot follows it

#### Scenario: Stopping to talk
- WHEN the player points at a character on its rounds and clicks it
- THEN it stops where it is and turns to the player, the player walks up beside it there, and it stays put through the conversation; after the player leaves, it walks on

#### Scenario: Busy at each point
- WHEN a character's patrol has a clip, such as `use` for a shopkeeper tidying the shelves
- THEN at each point that gives no clip of its own it turns to the back of the room and plays that clip now and then, idle in between, until it walks on or the player comes to it

#### Scenario: A gesture at each point
- WHEN a character's patrol or stop has a gesture as its clip (schema 1.38), such as `bored`
- THEN at that point it plays the gesture now and then with its upper body, its legs standing idle

#### Scenario: Giving way
- WHEN the player or another character stands or walks in the way of a character on its rounds or coming and going
- THEN it steers smoothly round them without leaving the floor or coming within two footprints (`KEEP_APART_M`) of them, falling back to waiting up to a moment and a half (`GIVE_WAY_MS`) and re-planning only when steering cannot find a way

#### Scenario: Behind the counter
- WHEN a patrol point is off the walkable floor but on the room's 3D floor, such as behind a counter
- THEN the character walks straight to and from it

#### Scenario: Rounds off the floor
- WHEN a room's content gives a character a patrol point off the room's 3D floor, a patrol with no points, a clip other than `use`, `pickup`, `lean` or a gesture (the patrol's or a stop's), a stop that holds what is not an object, a stop that both holds and puts away, a stop facing anything but a point on the room's 3D floor or `camera`, or a patrol on an object
- THEN the content or asset check names the file and the field

### Requirement: Local avoidance
Every walker, the player included, SHALL steer smoothly round other moving characters while walking, keeping at least 0.8 m (`KEEP_APART_M`) apart on the floor without leaving the walkable floor or entering a static footprint. Walkers SHALL prefer a side-step and slight slowdown over stopping, and fall back to waiting up to 1.5 s (`GIVE_WAY_MS`) and re-planning only when steering cannot find a way. Avoidance SHALL bend the player's route, never cancel it.

#### Scenario: Two walkers crossing
- WHEN two characters walk across each other's routes in open space
- THEN both smoothly adjust velocity to side-step past each other at least 0.8 m apart without stopping, staying on the floor and reaching their goals

#### Scenario: Head-on in a corridor
- WHEN two walkers meet head-on in a corridor
- THEN where the corridor is wide enough they steer onto opposite sides and pass at least 0.8 m apart without leaving the floor; where it is too narrow to pass, they fall back to waiting up to `GIVE_WAY_MS` and re-planning round a bypass (or yielding if none exists) so both reach their goals

#### Scenario: The player crossing a patroller's route
- WHEN the player walks or runs across the path of a patrolling or visiting character
- THEN both steer clear of each other at least 0.8 m apart without leaving the floor or entering static footprints, and the player's route bends without cancelling so the player still reaches the clicked spot

#### Scenario: Walking through a crowd
- WHEN four or more walkers cross through the same area of floor
- THEN each steers locally around the others so all pairs keep at least 0.8 m apart, nobody leaves the floor, and every walker reaches its goal

### Requirement: The player's right of way
The player SHALL have the right of way over the characters: when the two meet, the character does the avoiding, and the player leans aside without slowing where there is room. A character that has waited its time and walks on regardless SHALL still stand still while the player passes right by it.

#### Scenario: Meeting a character head-on along the bar
- WHEN the player walks along the pub's bar and meets Dolly Partridge on her serving rounds
- THEN she makes way, and the player reaches the bar without being held up

### Requirement: Stops on the rounds
A point of a character's patrol MAY be a stop with its own clip, and an object the character picks up there (`hold`) or puts down (`putAway`). At a stop with a clip the character SHALL play it instead of the patrol's. It SHALL carry what it picks up on its rounds until a stop that puts it down, and put it down when it walks out of the room.

#### Scenario: A clip for each stop
- WHEN a point of a character's patrol gives its own clip, such as `pickup` at a kitchen hatch
- THEN at that point it plays that clip now and then instead of the patrol's

#### Scenario: Carrying something on the rounds
- WHEN a stop of a character's patrol holds an object, such as a plate at the kitchen hatch, and a later stop puts it away
- THEN from the first stop it carries the object in front of it, walking with it, until it reaches the later stop and puts it down; walking out of the room, it puts it down too

### Requirement: Where a stop faces, and loops at a stop
A stop MAY say where the character faces there (`faces`, schema 1.38: a point on the room's 3D floor, or `camera`). At a stop with a clip the character SHALL turn that way for it, or to the back of the room when the stop says nothing. A clip that loops (`lean`) SHALL play the whole time it stands at the stop.

#### Scenario: Leaning at a stop
- WHEN a stop of a character's patrol has the clip `lean` and faces a point, such as the bar
- THEN arriving there it turns to the point and leans the whole time it stands there, and walks on after

### Requirement: Props on places and states
A scene MAY have `place_<id>` nodes and an object `state_<name>` children (first default). A room's `props` entries MAY carry `presentWhen` conditions (schema 1.56): only the first matching entry per place is shown, updating on room entry and when conditions change in-room. Stops MAY `putDown`/`pickUp` props at places; an effect or stop MAY set `propState`; `becomes`/`afterMs` SHALL step via `half` if present, resetting on re-entry.

#### Scenario: Serving, emptying and clearing a prop
- WHEN a patrol places a prop with `becomes`, time passes, and another picks it up
- THEN it stays placed, turns empty, and is cleared

#### Scenario: Conditional room props
- WHEN a room's `props` entry has `presentWhen` conditions
- THEN the prop is placed only while all conditions hold, and is removed or replaced if conditions change while in the room

### Requirement: Checking what a patroller holds
The content check SHALL refuse a stop's `putDown` where the character may be holding, on any lap of its path, an object other than the one it names. A `once` errand has a single walk, unless a routine walks it. The check SHALL warn of a `putDown` with empty hands and of a `pickUp` with full ones.

#### Scenario: Putting down something else
- WHEN a patrol holds a glass and its next `putDown` names a plate
- THEN the content is refused, naming the stop's `putDown`

#### Scenario: An errand that holds something later
- WHEN a `once` errand that no routine walks puts down the plate it picked up, and holds a glass at a later stop
- THEN the content is accepted

### Requirement: Checking prop states
In a room's file, the content check SHALL refuse a `propState` unless something can come to stand on its place and everything that can has the state. Written elsewhere, where the room isn't known, a `propState` SHALL be refused only when no room could satisfy that.

#### Scenario: A state something on the place lacks
- WHEN an effect in a room's file sets a `propState` on a place where nothing is ever put, or to a state that any object that can stand there lacks
- THEN the content is refused, naming the effect

#### Scenario: A state that only one room can show
- WHEN an item's use sets a `propState` that everything on that place has in one room, but not in another
- THEN the content is accepted

### Requirement: Object hotspots on places
A hotspot that targets an object MAY name a `place` (schema 1.71): the object SHALL stand on the scene's `place_<id>` node, so it can sit on a table or a shelf, while `at` stays the floor point the player walks to and the rules use. Such a hotspot MAY name the object's `state` to show (`state_<name>`), else its first state. A hotspot that targets a character SHALL NOT name a `state`, and the assets check SHALL refuse a `place` the scene lacks or a `state` the object lacks.

#### Scenario: A glass left on a table
- WHEN a room's hotspot targets an object with `place` `table-1` and `state` `empty`
- THEN the object stands on the scene's `place_table-1` node showing its `state_empty`, and picking it up removes it like any object hotspot

### Requirement: Table service
A customer with `orders` (`consumeMs`, `place` or `seat`) opens an order once seated or leaning. A server with `serves` (`from`, `tables`, `back`, `tray?`) SHALL deliver open orders in arrival order (`give`), else clear empties, else idle; leaving cancels open orders, talk pauses, `move` takes over.

#### Scenario: Serving and clearing
- WHEN two customers order, eat and finish
- THEN the server serves them in order and clears the empties

### Requirement: Errands, queues and groups
A `patrol` with `once: true` SHALL walk its stops (including seeded `{ pick, from }` pools and `heldState` updates) once per visit, then leave. Stops with `queue` SHALL serve one character at a time (triggering any cashier clip) while others line up `KEEP_APART_M` behind facing it. A `visit` with `with` SHALL arrive, claim adjacent seats or bar spots facing each other with idle `chat`/`laugh`, hold on talk, and leave together.

#### Scenario: Shopping errand and till queue
- WHEN two shoppers enter to pick up a basket, visit seeded shelves and queue at the till
- THEN each basket goes `empty` → `some` → `full`, they queue without overlapping, and leave after paying

#### Scenario: A group sits together
- WHEN a group of three arrives with `visit.with`
- THEN they sit at one table facing each other with idle chatter and leave together

### Requirement: Town clock and daily routines
The game SHALL keep `townMinute` (0–1439, starting at morning `09:00`), stepped by room ticks and travel, paused in chat, choices, cutscenes and modal prompts, reset on `startDay`/`endDay`, and round-tripped in saves (older saves defaulting to morning). Optional `content/routines.json` MAY define per-character day slots resolved deterministically by `routineAt` from `(weekSeed, day, character)`.

#### Scenario: Clock advances, pauses and resets
- WHEN room ticks and travel pass outside chat and cutscenes
- THEN `townMinute` advances deterministically, freezes during chat or cutscenes, round-trips through saves, and resets to morning on `endDay`

#### Scenario: Resolving a character's routine
- WHEN a character has daily routine slots in `content/routines.json`
- THEN `routineAt` deterministically returns the matching slot's room, door, errand and progress for the current `townMinute`, `day`, `weekSeed` and conditions, or null when off-screen

### Requirement: Characters move between rooms on their routines
A character with a daily routine SHALL be in a room its routine names only while its routine puts it there; elsewhere its hotspots keep their own `presentWhen` (#733). Each routine room without a hotspot for it SHALL get one made from the character's defaults, walking its slot's `errand` by the slot's door. As the clock passes a slot's end it SHALL walk out by its door, and `whereIs` SHALL name the room its routine puts it in now.

#### Scenario: One character, made from its defaults
- WHEN a room in a character's routine has no hotspot for it
- THEN the room has one with the character's name that talks with it, walks the slot's errand and uses the slot's door

#### Scenario: One place at a time
- WHEN the town clock is in a character's slot for a room
- THEN its hotspot is in that room and in no other

#### Scenario: Walking out at the end of a slot
- WHEN the clock passes the end of a character's slot while the player is in its room
- THEN its hotspot is hidden and it walks out through its door

#### Scenario: Found mid-errand
- WHEN the player comes into a room part way through a character's slot there
- THEN it is already at the stop of its errand that far round, walking on from there

#### Scenario: Pointers name the live room
- WHEN a pointer line or AI fact names where a routine character is
- THEN it names the room its routine puts the character in now

#### Scenario: Rooms a routine doesn't name
- WHEN a routine character has a hotspot in a room none of its slots names
- THEN that hotspot is there while its own `presentWhen` holds, whatever the clock says

#### Scenario: Lines say where someone is
- WHEN a line, a hint or a pointer's `refer` holds `{where:<character>}`
- THEN it reads as the place its routine puts that character in now ("home" between slots), and a `{where:<id>}` naming no character refuses the content

#### Scenario: Anyone can say where someone is
- WHEN the player chats with a character while others have routines
- THEN the turn tells the backend where each of those others is right now, by name and place, and the character's prompt says so

### Requirement: Townsfolk come and go
A character's placement MAY have a `visit`: a point on the room's 3D floor it comes in from and goes out to, and how long it stays and is away. Such a character SHALL be in the room or away by chance as the room is shown, walk in from its point, stay (on its rounds if it has a patrol), walk back out and be away a while, and again. While it is away its hotspot is not in the room. It is for townsfolk, never a character the story needs; who is away is not saved.

#### Scenario: Coming in
- WHEN a room is shown while a character with a visit is away
- THEN it is not in the room, and once its time away is over it walks in from its visit's point to where it stands, and can be clicked

#### Scenario: Going out
- WHEN a character with a visit has stayed its time
- THEN it walks out to its visit's point and is gone from the room

### Requirement: Doors
A hotspot of a part of the scene MAY be a `door` (schema 1.40), its scene having a `leaf_<node>` and a `spawn_<node>` behind it. Whenever the player or a character goes through it, its leaf SHALL swing open (0.35 s) and shut a second after (0.5 s), except when a double click from elsewhere in the room takes the player out at once ("Click to walk"); the #game mirror's `data-doors` lists the doors open.

#### Scenario: Leaving by a door
- WHEN the player goes out by a door hotspot's own `goTo`, having walked to it
- THEN the door opens and the player walks through it (DOOR_MS) before the room changes

### Requirement: Coming in by a door
A `goTo` MAY have a `via`, a door hotspot of the room arrived in: the player SHALL come in from behind it as it opens and walk to `at`, or to the door's `walkTo` with no `at`. A click on the floor meanwhile walks them there from where they are.

#### Scenario: Into the music shop
- WHEN the player goes into the music shop from the High Street
- THEN the High Street's shop door opens as they go through it, and the shop's door as they come in

### Requirement: Characters by a door
The effect `{exit, via}` SHALL walk a placed character to the door's `walkTo` and out through it, away for the rest of the visit, and `{enter, via, to?}` SHALL bring one whose `presentWhen` holds in from behind the door to `to` (where it is placed when left out); the effects after wait for it. A placement's `via` SHALL bring its character in and out by that door as its `presentWhen` changes while the room is shown.

#### Scenario: The dog leaves the shop
- WHEN the music shop's cutscene has the dog `exit` by the door
- THEN he walks to the door, it opens, and he goes through it and is gone

### Requirement: Townsfolk by a door
A visit MAY have a `via`, a door hotspot of the room, in place of `from`: its character SHALL come in from behind the door as it opens, by its `walkTo`, and go out the same way.

#### Scenario: A visitor through the shop door
- WHEN a visitor by a door comes in
- THEN it is first seen behind the door as it opens, never on the floor before

### Requirement: Doors, checked
The content check SHALL name the file and field of a `door` on a hotspot that places something, a `via` (a `goTo`'s, an `enter`'s, an `exit`'s, a visit's or a placement's) that is not a door hotspot of its room, and an `enter` or `exit` of the player; the asset check, a door whose scene has no `leaf_<node>` or `spawn_<node>`.

#### Scenario: A door with no leaf
- WHEN a room makes a hotspot a door and its scene has no leaf for it
- THEN the asset check names the scene file and the missing node

### Requirement: Townsfolk stay for the player
A character with a visit SHALL never leave while the player points at it, goes to it or talks with it; its stay waits meanwhile.

#### Scenario: Not while talking
- WHEN the player talks with a character with a visit whose stay is over
- THEN it stays through the conversation, and leaves only after

### Requirement: Townsfolk come and go, checked
A visit SHALL only be on a character, with its point on the room's 3D floor and its times no less than 0; the content or asset check refuses any other.

#### Scenario: A visit on an object
- WHEN a room's content gives an object a visit, a visit's point off the room's 3D floor, or a time below 0
- THEN the content or asset check names the file and the field

### Requirement: Sitting and poses
A character's placement MAY have a `pose` (`sit`, `play`, `lean`, a stage loop, or a seated clip `eat`, `drink`, `chat`, `laugh`, schema 1.56): the character SHALL rest in that pose wherever it would stand idle. A seated placement MAY play `eat`, `drink`, `chat` or `laugh` over `sit` via `pose` or `clip`. Spoken to, a seated character stays in its seat and talks with its upper body ("Seated talk"). A model without the clip stands idle (or stays in `sit` when seated with `sit`).

#### Scenario: A crow on the banquette
- WHEN the pub is shown with a crow placed at a banquette's front edge with `pose: sit`
- THEN the crow sits on the banquette, and clicking it starts the conversation

#### Scenario: Carrying while walking
- WHEN a character or the player walks holding something
- THEN its legs walk and its arms keep still, not swinging through what it holds

#### Scenario: A pose that isn't known
- WHEN a room's content gives a character a pose other than `sit`, `play`, `lean`, a stage loop or a seated clip, or gives an object a pose
- THEN the content check names the file and the field

### Requirement: Seated talk
A seated character the player talks to SHALL stay in its seat, its hips at the seat, and talk with its upper body, turning its chest and head to the player, and afterwards turn them back as it was placed.

#### Scenario: Talking seated
- WHEN the player talks to a seated character
- THEN it stays seated and talks with its upper body, its chest and head turned to the player, and once the player leaves it turns them back as it was placed

### Requirement: Seats
A scene's seats are its `seat_<id>` nodes, facing their +Z (schema 1.39). A character's placement MAY name a `seat` (only with a seated pose, `sit` or a seated clip such as `eat`, or none): the character SHALL be drawn sitting on that node, its hips at the seat's height (lifted at most 0.3 m onto a high stool), turned the way the seat faces, and stand up with `stand_up` before a `move` takes it anywhere.

#### Scenario: A crow on its seat
- WHEN the pub is shown with a crow placed with `seat: banquette-2`
- THEN the crow sits on that banquette seat, facing out from it, and the #game mirror's `data-clips` shows it `sit`

### Requirement: The player sits
The effect `{sit: <seat>}` SHALL sit the player on that seat of the room's scene, sitting down with the model's `sit_down` and resting in `sit`; `{stand: true}`, a walk, a `move` of the player or hiding them SHALL stand them up first, with `stand_up`. A seat a character placed on it holds is refused. The verb `sit` ("Sit on") runs an interaction's effects like any verb. Being seated is not saved.

#### Scenario: Sitting on the bench
- WHEN the player sits on the coach station's bench
- THEN they walk to it, sit down on it, and `data-player-animation` reads `sit`

#### Scenario: Sitting down to talk
- WHEN the player activates a character whose interaction starts by sitting the player on a seat
- THEN they walk to the hotspot's walk-to point, by that seat, from wherever they stood, and sit down there

#### Scenario: Walking off a seat
- WHEN the seated player clicks the floor
- THEN they stand up, then walk there

### Requirement: A character sits down
The effects `{sit: <seat>, by: <character>}` and `{stand: true, by: <character>}` (schema 1.76) SHALL sit a character placed in the room on that seat of the room's scene from where it stands, stepping onto it, sitting down with `sit_down` and resting in `sit`, and stand it up again with `stand_up`. A seat the player sits on, or that another character's placement holds, is refused. A `move` of the character stands it up first. Its sitting is presentation, not saved.

#### Scenario: A guest takes the sofa
- WHEN a cutscene walks a character in through the door to the sofa's front and then sits it `by` that character on `sofa-2`
- THEN the character sits down on the sofa, and the player can sit on the cushion next to it

### Requirement: The player lies down
The effect `{lie: <seat>, stay?, allow?}` (schema 1.63) SHALL put the player on that seat of the room's scene at once, lying in `lie` (`sit` for a model without it). `{stand: true}`, a `move` of the player, hiding them or a room change SHALL get them up. Lying is not saved.

#### Scenario: In bed as the act begins
- WHEN a room's cutscene lies the player on its bed's seat
- THEN they are drawn on the bed at once, curled up, and `data-player-animation` reads `lie`

#### Scenario: Spoken to while lying
- WHEN somebody in the room speaks to the player while they lie on a sofa
- THEN they stay lying along it, not turned to who speaks

### Requirement: Clicks while lying
While the player lies, a click on the floor, an arrow key or a click on a hotspot not in the `lie`'s `allow` SHALL leave them lying and say its `stay` line (nothing without one), and a click on a hotspot in `allow` SHALL run its interaction where they lie, without walking to it.

#### Scenario: Too low to get up
- WHEN the player lies on a bed with `stay: "Don't want to move right now."` and clicks the floor
- THEN they stay lying, saying "Don't want to move right now.", and `data-player-animation` reads `lie`

#### Scenario: The phone on the bed
- WHEN the lying player clicks a hotspot the `lie` allows
- THEN its interaction runs where they lie, and they stay lying

### Requirement: Running in a cutscene
A `move` of the player MAY say `run: true` (schema 1.63): the player SHALL run there, as a double click runs, and the effects after it wait as long as the run takes. A `move` of a character placed in the room MAY say `run: true` too (schema 1.86): it SHALL run there, playing `run` (its `walk`, quicker, without one), in half the time its walk takes. `run` on an object is ignored.

#### Scenario: Running for the coach
- WHEN a cutscene moves the player to the coach with `run: true`
- THEN the player runs there, `data-player-animation` reading `run`, quicker than a walk

#### Scenario: The bartender runs out to stop him
- WHEN a cutscene moves the bartender to the player with `run: true`
- THEN she runs there, in half the time her walk would take, and the line after it waits till she arrives

### Requirement: Sitting on the rounds
A patrol stop MAY name a `seat` (with no `clip`, or with a seated clip `eat`, `drink`, `chat` or `laugh`, schema 1.56): a character on its rounds SHALL sit down there for the stop, playing any seated clip over `sit` while keeping the seat's facing, and stand up (`STAND_MS`) before it walks on.

#### Scenario: A crow sits at the table
- WHEN a crow's rounds reach a stop with `seat: stool-2`
- THEN it sits on the stool, then stands and walks on when the stop is over

#### Scenario: A regular drinks while seated on its rounds
- WHEN a patrol stop has both `seat` and a seated `clip` such as `drink`, `eat` or `chat`
- THEN arriving there the character sits and loops the clip over `sit` (falling back to `sit`/`idle` if the model lacks it) until the stop ends

### Requirement: Seats the scene has
The content check SHALL name the file and field of a `seat` (a placement's, a stop's or a `sit` effect's) that the room's scene has no `seat_<id>` node for, and of a placement `seat` on an object or with a pose that isn't a seated one.

#### Scenario: A seat that isn't there
- WHEN a room's content sits someone on `seat: throne` and its scene has no `seat_throne`
- THEN the content check names the file and the field

### Requirement: Leaning and playing in place
A character placed with the pose `lean` (schema 1.38) SHALL rest with its forearms on a counter in front of it, and one placed with a stage loop (`strum`, `sing`, `drum`, `keys`, `trumpet`, `bass`, `tambourine` or `bongos`) SHALL play it wherever it would stand idle, in the band or not.

#### Scenario: A regular leaning on the bar
- WHEN a room places a character with `pose: lean` facing the bar
- THEN it leans on the bar where it would stand idle, and stands to talk

### Requirement: Dancing
A character placed with a dance as its pose (`dance`, `disco` or `twist`, schema 1.100) SHALL dance wherever it would stand idle, its feet kept to the floor, and a `perform` MAY have the player or a character dance. Any biped SHALL dance without its model having a clip for it, and everyone dancing in a room SHALL keep the same beat, whenever each started.

#### Scenario: Everyone dancing
- WHEN a room places its characters with dances for their poses, and a cutscene has the player `perform: dance`
- THEN they all dance, on the same beat, until the player's `perform` of null

### Requirement: Playing on stage
A character placed with the pose `play` (schema 1.37) SHALL play, wherever it would stand idle, the stage loop (`clip`) of the instrument it plays in the band, and stand idle while it is not in the band or its instrument has no clip. In somebody else's show (a character performs, not the player), one who is not in the player's band SHALL play the first instrument it can play.

#### Scenario: A band member plays on stage
- WHEN a room places a character with `pose: play`, the character is in the band on an instrument whose `clip` is `trumpet`, and a show is on
- THEN the character plays the `trumpet` loop where it would stand idle; out of the band, or on an instrument without a clip, it stands idle

#### Scenario: Bark's band
- WHEN Bark Anthony plays the Holding Pen in Act 3, with the player's old band poached
- THEN every musician who was in the player's band is on the stage behind him, the Co-op's hens too, and plays along

### Requirement: The band waits for a show
In a room of the real world, a character in the pose `play` SHALL play only while a show is on, and stand idle before and after it. A show is on while the player holds something (their guitar), once they have walked up to where they play, and while the player or a character in the room performs. In a room of the online world it SHALL play all the time.

#### Scenario: The band waits for the player
- WHEN the player comes into the stadium with their band on its stage
- THEN the band stands idle, and plays from the moment the player stands on the stage with their guitar until they put it away

### Requirement: Playing to the whole crowd
On a stage with a band's places, a character who performs SHALL look over the crowd from one end to the other and back, rather than keep facing one corner of it; with reduced motion it SHALL face the middle. The player, standing by as they start, SHALL turn to watch them.

#### Scenario: Bark works the crowd
- WHEN Bark Anthony performs at the Holding Pen
- THEN he turns to one end of the crowd, its middle, the other end and back, and the player faces the stage

### Requirement: Gestures
A `gesture` effect (schema 1.38) SHALL play a gesture (`nod`, `headshake`, `shrug`, `point`, `wave`, `clap`, `look`, `bored`, `curious`, `smug`, `panicked`, `give` or `take`) once with the upper body of the player, or of the character `by` in the room, over whatever its legs do (standing, walking or seated), and then go back to what it played. A model without the clip SHALL ignore it.

#### Scenario: A clap
- WHEN a cutscene has a character `gesture: clap`
- THEN it claps once with its upper body and goes back to what it played

### Requirement: Performances
A `perform` effect (schema 1.38) SHALL have the player, or the character `by` in the room, play a stage loop wherever it would stand idle or talk, holding what it holds, until a `perform` of null for it, a move of it, or the room changes; musical notes rise from it meanwhile. The player's `sing` SHALL play `sing` through the song's lines. A model without the clip SHALL stand idle.

#### Scenario: The rival plays his song
- WHEN the Holding Pen's cutscene has the rival `perform: strum` through his song
- THEN he strums the guitar he holds, notes rising from him, and stops once the crowd calls for an encore

#### Scenario: Singing
- WHEN the player sings their song
- THEN the cat plays `sing` through its lines, not `talk`, and stands idle after

#### Scenario: Singing with a guitar
- WHEN the player performs `sing` while a `hold` effect has him holding a guitar
- THEN he strums it while he sings

#### Scenario: An unknown gesture or performance
- WHEN a room's content asks for a gesture or a performance the asset contract has not, or for one by someone who is not a character
- THEN the content check names the file and the field

### Requirement: Characters face a point
A character's placement MAY have `faces`, a point on the room's floor, or `camera` (the default): idle, it SHALL look at that point, also at a stop of its rounds without a clip of its own, in a pose and during a visit. Dealt with by the player, it turns to them, and afterwards back to its point. A `face` effect SHALL turn a character to a point, the player or the camera in a cutscene. A `move` leaves it facing the way it walked.

#### Scenario: The crowd watches the stage
- WHEN the Holding Pen is shown, its crowd placed with `faces` on the spot where the performer stands
- THEN each of them stands turned to the stage, not to the camera

#### Scenario: Turning to the player and back
- WHEN the player talks to a character that faces a point, and leaves
- THEN it turns to the player for the conversation, and afterwards looks at its point again

#### Scenario: A point that isn't on the floor
- WHEN a room's content gives an object `faces`, or gives a character a `faces` point off the room's 3D floor
- THEN the content check names the file and the field

### Requirement: Hiding the player
A `hide` effect SHALL take the player out of the scene and a `show` effect SHALL bring them back, at an `at` floor point when given, for a cutscene such as the cat stepping off a coach. While hidden, the player's clicks do nothing. Every `hide` SHALL be followed by a `show` in the same effects.

#### Scenario: Stepping off the coach
- WHEN a room's cutscene hides the player, moves a coach in, and shows the player at a point behind it
- THEN the player is not seen until the `show`, and then stands at that point facing the camera, whichever way they were moved there

#### Scenario: Not seen before the cutscene hides them
- WHEN a new game starts in a room whose cutscene hides the player before any line, wait or move
- THEN the room is drawn without the player from its first frame

#### Scenario: Never left out of the scene
- WHEN a room's content hides the player with no `show` after it in the same effects, hides anything but "player", or shows the player off the room's floor
- THEN the content check names the file and the field, and the game does not start

### Requirement: Zooming the camera
A `zoom` effect SHALL move the camera in on a hotspot of the current room, a part of the scene or a placed character or object, or on the player (`"player"`), looking the way the room's camera does, so it fills most of the frame; a `zoomOut` effect SHALL take it back to the room's view. The camera SHALL ease in and out, and a zoom SHALL outrank a conversation's close-up. Changing room ends a zoom. Every `zoom` SHALL be followed by a `zoomOut` in the same effects.

#### Scenario: A close look
- WHEN a cutscene zooms on the Wall of Fame, says its lines, and zooms out
- THEN the Wall of Fame fills the frame while the lines are up, and the room's view comes back after

#### Scenario: A singer keeps facing the crowd
- WHEN a cutscene zooms on a character on a stage, and that character sings lines the player then answers
- THEN the character keeps facing the camera: under a zoom, a close-up turns no one

#### Scenario: Both songs on the stage
- WHEN the dog sings on the Holding Pen's stage, and later the cat sings his own song there
- THEN the camera zooms in on each singer for their song, the dog and then the cat, and back out after the crowd's cheer

#### Scenario: Filming a song
- WHEN a zoom is held on a character or the player, such as a singer on a stage
- THEN the camera keeps moving in slowly and swings a few degrees round them and back, never faster than a few centimetres and degrees a second, so it is filmed and not dizzying

#### Scenario: In the mirror
- WHEN a zoom is on a hotspot whose part of the scene holds mirror glass, while the player is drawn, as when the cat steadies himself at the bathroom mirror after the dog's song
- THEN the camera films over the player's shoulder at the height of their face, the back of their head at one side of the frame and their face reflected in the glass in the middle, while they talk to themselves

#### Scenario: Never left zoomed in
- WHEN a room's content zooms with no `zoomOut` after it in the same effects, or zooms on something that is neither a hotspot of the room nor the player
- THEN the content check names the file and the field, and the game does not start

### Requirement: A zoom goes round whoever is in the way
Where the player or a character stands in the way of a thing zoomed on, the camera SHALL go round them, up to 110 degrees to either side of the room's camera, to where the thing is seen, clear of the walls and the furniture, and SHALL come back out the same way. A zoom on a character, the player or a mirror SHALL NOT go round anyone.

#### Scenario: Round whoever is in the way
- WHEN the cat rubs a pencil over the notepad on Bark's table, his back to the room's camera, and the camera zooms on the notepad
- THEN the camera goes round the cat and shows the notepad from beside him, held still there until it zooms back out

### Requirement: A dolly zoom
A `dollyZoom` effect SHALL cut to the face of the player (`"player"`) or of what a hotspot of the room places, then over its `ms` (default 3000) move the camera back while its field of view narrows, so the face keeps its size while the room behind it stretches, never backing past the room's own camera. Like a `zoom`, it is held until a `zoomOut`, which it needs after it in the same effects.

#### Scenario: The cat realises
- WHEN the dog has sung the Song Master's song on the Holding Pen's stage
- THEN the camera dolly-zooms on the cat's surprised face while he thinks that he can't play it now, and zooms back out before he leaves

#### Scenario: Never left in a dolly zoom
- WHEN a room's content dolly-zooms with no `zoomOut` after it, on something that is neither a hotspot of the room nor the player, or with an `ms` of 0 or less
- THEN the content check names the file and the field, and the game does not start

### Requirement: Pulling the camera back
A `pullBack` effect (schema 1.77) SHALL move the camera from wherever it is to one of the room's scene's own cameras, the node `cam_<name>` it names, easing in and out over its `ms` (default 8000), and hold it there until a `zoomOut`, which it needs after it in the same effects, or the room changes. The effects after it SHALL run at once; a `wait` holds the cutscene on the shot. A scene without that camera SHALL keep its view.

#### Scenario: The stage was a stadium all along
- WHEN the band has played its song on the Punland Bowl's stage
- THEN the camera pulls back and up, past the crowd in front of the stage, until the whole stadium shows, every stand full, and goes back to the room's view at the zoom out

#### Scenario: A pull back the engine can't play
- WHEN a room's content pulls back with no `zoomOut` after it, to a name that is not lowercase letters, digits and dashes, or with an `ms` of 0 or less
- THEN the content check names the file and the field, and the game does not start

#### Scenario: A pull back to a camera the scene lacks
- WHEN a room's content pulls back to a camera its scene has no `cam_<name>` node for
- THEN the asset check names the room's file and the field

### Requirement: Singing along

A `sing` with `along` (schema 1.92) SHALL have that character sing with the player from the first line, and keep singing after the lines until a `perform` of null for it or the room changes: a character placed in the room plays `sing`, and a part of the scene named after it (the stadium's crowd) bounces and sways to a beat, its far fans (`sway_crowd`) too. A `sing` with `chorus` SHALL sing only the song's last verse, as that character's lines when it is sung `along`.

#### Scenario: The stadium sings along
- WHEN the cat sings his song on the Punland Bowl's stage
- THEN the crowd sings along from the first line, `#game`'s `data-clips` showing `crowd:sing`, sings the last verse back as the camera pulls back over the whole stadium, and only stops after the cheer

#### Scenario: The stands sway from far off
- WHEN the camera has pulled back over the Punland Bowl while the crowd sings
- THEN the fans in the stands and on the pitch bounce and sway in a wave rolling round the ground, the farther ones the more, and a few close-up fans at a time sing out musical notes

### Requirement: Fading the view
A `fade` effect SHALL fade the whole view to its `colour` (`black`, the default, or `white`) and hold it there (`"out"`), or fade it back (`"in"`), over its `ms` (default 1000); the effects after it SHALL wait until it is done, as after a `wait`. A view still faded when the cutscene ends, or when the player leaves the conversation it opened, SHALL fade back in. With reduced motion asked for, the fade SHALL be a short cut instead.

#### Scenario: A smooth room change
- WHEN a cutscene fades out, goes to another room and fades in
- THEN the view goes dark before the room changes, the new room shows from under it as it fades in, and the effects after each fade wait for it

#### Scenario: Never left faded
- WHEN a cutscene fades out and ends without fading in
- THEN the view fades back in as it ends

#### Scenario: A fade the engine can't play
- WHEN a room's content fades a way other than `out` or `in`, to a colour other than `black` or `white`, or with an `ms` below 0
- THEN the content check names the file and the field, and the game does not start

### Requirement: A cloud of smoke
A `smoke` effect (schema 1.107) SHALL make a cloud of smoke and spray billow up over the hotspots of the room it names, one after the other, and hide them within its `ms` (default 2000); the effects after it SHALL wait until they are hidden, as after a `wait`, so what is there can change unseen. The cloud SHALL then clear by itself. It SHALL take no clicks. A skipped wait or a room change SHALL end it at once.

#### Scenario: Something changes in the smoke
- GIVEN Baa-nksy stands at his mural in the back alley
- WHEN he paints Paws, in a cutscene that puts smoke over the mural and him and then changes them
- THEN the cloud hides both before the mural turns into Paws, and he is gone as it clears

#### Scenario: A cloud the engine can't play
- WHEN a room's content puts smoke over no hotspots or over one the room does not have, or gives an `ms` of 0 or less
- THEN the content check names the file and the field, and the game does not start

### Requirement: A title card
A `caption` effect SHALL show its text as a title card in large sign letters in the middle of the view, over a fade and under the lines said, for its `ms` (default 2500); the effects after it SHALL wait until it is gone, as after a `wait`. It SHALL take no clicks. With reduced motion asked for, it SHALL cut in and out instead of fading.

#### Scenario: Time passes
- WHEN a cutscene fades out, shows "Three months later." and fades in
- THEN the words show over the dark view, go, and only then does the room fade in

#### Scenario: A title card the engine can't play
- WHEN a room's content gives a `caption` with no text, or an `ms` of 0 or less
- THEN the content check names the file and the field, and the game does not start

### Requirement: A photo taken in a cutscene
A `snap` effect (schema 1.106) SHALL take a photo of the player and every character in the room as they stand then: the view flashes, and an instant print of them develops over the room, with the effect's text (which may name `{band}`) under it. The effects after it SHALL wait for its `ms` (default 3000), when the print goes; it SHALL not go into the bag.

#### Scenario: Moving on sooner
- WHEN the player clicks the print, or presses Escape or Skip
- THEN the print goes and the cutscene goes on

#### Scenario: A photo with reduced motion
- WHEN a photo is taken with reduced motion asked for
- THEN there is no flash, and the print shows developed at once

#### Scenario: The band poses
- WHEN a cutscene snaps the band in front of the photo place's jet
- THEN a print of the band in those poses, its name under it, develops over the room, goes, and only then does the cutscene go on

#### Scenario: A photo the engine can't take
- WHEN a room's content gives a `snap` with no text, or an `ms` of 0 or less
- THEN the content check names the file and the field, and the game does not start

### Requirement: A string board
A `connect` effect SHALL open a board of photo pins over the whole view, the effects after it waiting until it closes. Picking one pin and then another SHALL tie red string between them: a pair one of its `links` names SHALL stay tied, any other SHALL snap and fall, with a sound for each. Nothing on the board SHALL say which pins go together, and while it is open nothing behind it SHALL take a click or a key.

#### Scenario: A right pair stays and a wrong one snaps
- WHEN the board is open and the player ties string between two pins a link names, and then between two pins no link names
- THEN the first string stays tied and the second snaps and falls

### Requirement: A solved string board
Once every link is tied the board SHALL hold a moment, close, and run its `onSolved` effects before the effects after it. Leave or Escape SHALL close it unsolved, and then only the effects after it SHALL run. The content check SHALL refuse a link to a pin the board lacks, a pin linked to itself, the same pair twice, a pin id twice, or a photo that is not a `.webp` under `pictures/`.

#### Scenario: Solved, the board closes and the story goes on
- WHEN the player ties the last link
- THEN the board closes by itself a moment later, and its `onSolved` effects run before the effects after it

#### Scenario: Left unsolved
- WHEN the player leaves the board before every link is tied
- THEN it closes, `onSolved` does not run, and the effects after it do

### Requirement: A string board judged at the end
A `connect` effect with `check: "end"` SHALL let every string stay as it is tied, right or wrong, each pin taking one string (tying a strung pin again moves its string). Only when there are as many strings as links SHALL they be judged, all at once: if every string is a link the board is solved; otherwise every string SHALL snap and fall, and the player may start again. The content check SHALL refuse any other `check`.

#### Scenario: No string snaps until the last is tied
- WHEN a board judged at the end is open and the player ties a wrong pair, then ties strings until there are as many as links, one of them wrong
- THEN the wrong pair stays until the last string is tied, and then every string snaps

#### Scenario: All right at the end, solved
- WHEN the player ties, on a board judged at the end, exactly the pairs its links name
- THEN the board is solved once the last is tied

### Requirement: A deduction board
A `connect` effect with `cards` SHALL be a deduction: its cards are the conclusions the player works out, and they SHALL never be shown: the story tells them. A string SHALL run only from one photo to another, a photo taking any number, so the strings tie the photos into groups; tying a pair already strung SHALL take its string off, and nothing SHALL snap. A `middle` photo (a name and a picture), allowed only with `cards`, SHALL hang in the middle of the board and take no string.

#### Scenario: Strings run from photo to photo, and the conclusions stay hidden
- WHEN a deduction board opens, and the player ties two photos, then ties the same two again
- THEN no card shows, the first tie strings them, and the second takes the string off

#### Scenario: The middle photo takes no string
- WHEN a deduction board has a `middle` photo
- THEN it hangs in the middle of the board with the other photos either side of it, and no string can be tied to it

### Requirement: A deduction board's photos are scattered
A deduction board's photos SHALL be shuffled and scattered over the board afresh each time it opens, round its `middle` photo, so that the photos that prove one card do not hang side by side.

#### Scenario: Opened twice, the photos move
- WHEN a deduction board opens, closes and opens again
- THEN its photos hang in a different order on different spots, none over the middle photo

### Requirement: A photo's line as it is picked up
A pin MAY give `says` (schema 1.80), a plain description of its photo of at most 140 characters. Each time the player picks that photo up, the board's story teller (else the player) SHALL say it over the board for a moment, with the teller's name.

#### Scenario: Starchy says what a photo shows
- WHEN the player clicks a photo whose pin says "A broken glass on the floor." on a board told by Starchy
- THEN "Starchy" and "A broken glass on the floor." show over the board for a moment

### Requirement: A right pair is answered as it is tied
A deduction card MAY give `says` (schema 1.81), at most 140 characters. When the player ties two photos that prove the same card, the board's story teller SHALL say that card's line over the board for a moment, with the teller's name. A tie of two photos that prove different cards SHALL get no line, so the player can make progress without being told which pairs are wrong.

#### Scenario: Starchy answers a right pair
- WHEN the player ties the broken glass to the carton of Beet It! on a board told by Starchy, whose card for both says "No blood, then."
- THEN "Starchy" and "No blood, then." show over the board for a moment

#### Scenario: A wrong pair gets no answer
- WHEN the player ties two photos that prove different cards
- THEN no line shows over the board

### Requirement: A right pair waits for its card's missing photos
While a photo of a deduction card is still missing from the board (schema 1.95), tying two of its other photos SHALL get no line, as the card's line speaks of them all.

#### Scenario: A right pair with a photo still to find gets no answer
- WHEN the player ties two photos that prove the same card, and a third photo of that card is still an empty slot
- THEN the string stays and no line shows over the board

### Requirement: A deduction board's content is checked
Each card's `links` SHALL name the photos that prove it. The content check SHALL refuse a link that is not a photo and a card, a photo in no link or in more than one, a card with fewer than two photos, and `cards` without a `story` or a `story` without `cards`.

#### Scenario: A photo that proves two cards is refused
- WHEN a deduction board links one photo to two cards
- THEN the content check refuses it

### Requirement: A patch bay
A `connect` effect with `look: "cables"` SHALL be drawn as a patch bay, not photos: pins with a `socket` shape SHALL be sockets on amps along the bottom, marked only with that shape, and the others SHALL be leads hanging from a rail, each a cable ending in a plug with its name on tape. Picking a lead and then a socket SHALL plug it in, its cable running down into the socket. No pin on a patch bay needs a picture.

#### Scenario: A lead goes into a socket
- WHEN a patch bay is open and the player picks a lead and then the socket a link names for it
- THEN the lead's cable runs down into that socket and stays there

### Requirement: A wrong plug on a patch bay
A lead plugged into a socket no link names for it SHALL spark and drop back to hanging. A second lead (or socket) picked SHALL be picked up in place of the first, so a lead never goes into a lead. Once every link is plugged in, the amps' lights SHALL come on.

#### Scenario: A wrong socket sparks
- WHEN the player plugs a lead into a socket no link names for it
- THEN the plug sparks and drops back to hanging from its hook

### Requirement: Dragging a string between pins
On a string board or a patch bay, the player SHALL be able to drag from one pin to another to tie them, as a click on each does, with the string drawn under the pointer as they drag. A drag that ends off any pin, or back on the pin it began on, SHALL put that pin down. A press that barely moves SHALL still be a click.

#### Scenario: A lead dragged onto a socket
- WHEN the player drags from a lead and lets go over a socket
- THEN the lead is plugged into that socket

### Requirement: A patch bay judged at the end
On a patch bay with `check: "end"`, a plug SHALL say nothing and stay in until every lead is in. Then, if any plug is wrong, every plug SHALL pop out with a spark and the board's `onWrong` line, so the player never learns which plug was wrong; if all are right, the board is solved and says its `onRight` line.

#### Scenario: Four plugs, one wrong
- WHEN the player puts the last of four leads in and one of them is wrong
- THEN every plug pops out and the wrong line is said

### Requirement: Coloured leads and a hook-up chart
A lead MAY name a `cable` colour (red, yellow, green, violet, amber or grey), else the leads take colours in turn. A patch bay with `chart: true` SHALL pin a paper chart beside the amps that shows each link as its lead's colour drawn in its socket's shape, with no words.

#### Scenario: The manual used on the amps
- WHEN the board opens with `chart: true`
- THEN a paper beside the amps shows a coloured shape for each link

### Requirement: A patch bay's content is checked
A socket's shape SHALL be one of triangle, square, circle, star, diamond or hexagon. The content check SHALL refuse a `socket` on a board without `look: "cables"`, an unknown shape or look, and a patch bay without both leads and sockets.

#### Scenario: A socket on a board of photos is refused
- WHEN a board without `look: "cables"` gives a pin a `socket`
- THEN the content check refuses it

### Requirement: A shuffled patch bay
A patch bay with `shuffle` SHALL show its sockets' shapes shuffled for each game, from the game's seed, and SHALL lay its sockets out on the amps in a shuffled order; the links SHALL stay as written. Every board with the same sockets SHALL shuffle them the same way.

#### Scenario: Another game, other shapes
- WHEN two games with different seeds open the same shuffled patch bay
- THEN the sockets show their shapes in a different order

### Requirement: A socket named in a line
`{socket:<pin id>}` in any line SHALL read as the shape that socket shows this game, so a manual's hook-up chart matches the amps. The content check SHALL refuse `shuffle` on a board without `look: "cables"`, and a `{socket:}` naming no socket of a patch bay.

#### Scenario: The manual matches the amps
- WHEN a line names `{socket:<pin id>}` in a game whose patch bay is shuffled
- THEN it reads as the shape that socket shows in that game

### Requirement: The player's lines on a board
A `connect` effect MAY give `onRight`, the player's line as a right pair is tied ("That's it!"), and `onWrong`, the line as strings snap ("Ouch! That wasn't it. I'll try again."); each SHALL be said over the board for a moment, once however many strings snap together. On a board judged at the end `onRight` SHALL be said once, as it is solved. The content check SHALL refuse either on a board with cards.

#### Scenario: Wrong, then right
- WHEN a board with both lines is open and the player ties a wrong pair, then a right one
- THEN the wrong line shows over the board as the string snaps, and then the right line as the right one is tied

### Requirement: A deduction board tells its story
Once every photo is strung the player SHALL be able to ask for the story, which its teller SHALL tell: the AI is sent only the groups of photos and whether all are right (each group's conclusion only when right), else the board's `right` or `wrong` lines are told. Right is every group being exactly one card's photos. Told right, the board SHALL be solved and say "That's it!"; told wrong, every string SHALL come off as the player tries again or leaves.

#### Scenario: A wrong board's story falls apart
- WHEN every photo is strung, into groups one of which is not exactly the photos of one card, and the player asks for the story
- THEN the teller tells a story that ends by saying it doesn't make sense, and as the player tries again every string comes off, the right ones too

#### Scenario: Left on a wrong story
- WHEN the player leaves the board while a wrong story is up, and opens it again
- THEN no string is on it

#### Scenario: A right board's story solves it
- WHEN every photo is strung into groups that are each exactly the photos of one card, and the player asks for the story
- THEN the teller tells it, the board says "That's it!", and once the player goes on the board closes solved

### Requirement: A deduction board shows what's missing
A deduction board's photo MAY give `when` (schema 1.95): it SHALL be pinned up only if those conditions hold as the board opens. Otherwise the board SHALL show an empty slot with its `missing` question pencilled in, no string SHALL run to it, its `hunt` goal SHALL be added, and no story SHALL be told until the board opens with no photo missing.

#### Scenario: Missing photos only on a deduction board
- WHEN a pin gives `when`, `missing` or `hunt` on a board without cards, or `missing` or `hunt` without `when`, or a `hunt` that is no goal
- THEN the content check names the file and the field, and the game does not start

#### Scenario: Putting the case up shows the gaps
- WHEN a deduction board opens with a photo whose conditions don't hold
- THEN that photo's slot is empty with its question in it, its hunt goal is added, and once the other photos are strung the board says there are gaps instead of offering the story

#### Scenario: Found, it goes up
- WHEN the board opens again once that photo's conditions hold
- THEN the photo is pinned up with the others, no hunt is added, and the story can be told

### Requirement: A look over an ending
An act MAY give a `filter`, `glitter` or `sepia`, that SHALL lie over the scene for as long as that act is played, and only then: `sepia` SHALL turn the scene into an old photograph, and `glitter` SHALL brighten it and let sparkles drift over it (still, with reduced motion asked for). The UI over the scene SHALL stay as it is. The `#game` mirror SHALL say the current act's filter as `data-filter`.

#### Scenario: The act's look follows the act
- WHEN the act that is played has a `sepia` filter, and its last goal is reached so the next act, which has none, begins
- THEN the scene shows as an old photograph until then, and plainly after

#### Scenario: A look the engine hasn't got
- WHEN an act's content gives a `filter` other than `glitter` or `sepia`
- THEN the content check names the file and the field, and the game does not start

### Requirement: Faces
An `expression` effect SHALL put an expression on the face of the player, or of the character `by` in the room, over a moment, until another one for them or the room changes. `surprised` SHALL open the eyes wide with smaller pupils, raise the lids and brows and open the mouth; `neutral` SHALL be the model's own face. A model without the face's materials (asset contract) SHALL keep its face.

#### Scenario: Surprised
- WHEN a cutscene makes the cat surprised and later neutral
- THEN his eyes open wide, his brows go up and his mouth opens, and then his face is as it was

#### Scenario: An unknown expression
- WHEN a room's content asks for an expression other than `neutral` or `surprised`, or for one on someone who is not a character
- THEN the content check names the file and the field, and the game does not start

### Requirement: Pictures
A `zoom` on a part of the scene that has pictures in the picture registry SHALL open them over the whole game, one picture for each line said while it is open, in order, with the line as its caption, each picture shown whole and still. A click on it, Escape or its Leave button SHALL close it and skip the rest of the lines up to the `zoomOut`, which closes it too. While it is open, nothing behind it SHALL take a click or the keyboard.

#### Scenario: The Wall of Fame up close
- WHEN the player looks at the Wall of Fame
- THEN its band pictures open one by one, each whole and still while its line is the caption, and the room comes back after the last

#### Scenario: Going back
- WHEN the pictures are open and the player clicks or taps anywhere, presses Escape or Leave
- THEN they close, the room's view comes back, and the click doesn't walk the player or use a hotspot

#### Scenario: Pictures a phone can load
- WHEN the picture registry lists a picture
- THEN it is a WebP under public/pictures/ of at most 2048 px on the long side and under 600 KB

### Requirement: Holding things
A `hold` effect or patrol stop SHALL have the player, or the character `by`, hold an object until `putAway` or room change, optionally in a named `state_<name>` variant (`state` on the effect, or `hold: { object, state }` / `hold` + `state` on a stop, schema 1.56; validated against the model). Its `anchor_grip` SHALL sit on the holder, hiding any matching `carried_<name>` node meanwhile.

#### Scenario: Holding a prop in a specific state
- WHEN a `hold` effect or patrol stop specifies `state: empty` for a multi-state object such as a basket
- THEN the held model shows `state_empty` instead of its default first state

#### Scenario: The dog takes the stage
- WHEN the Holding Pen's cutscene has the dog hold the electric guitar and walk up onto the stage
- THEN he stands on the stage, facing the crowd, the guitar in front of him, its neck up to his left

#### Scenario: The cat's own guitar
- WHEN the cat holds his guitar, and later puts it away
- THEN it is in front of him and the guitar on his back is gone, and once put away it is back on his back

#### Scenario: Holding what is not there
- WHEN a room's content holds an object the game lacks, has a character the game lacks hold one, or has a `putAway` that is not true
- THEN the content check names the file and the field, and the game does not start

### Requirement: What the player carries on them
Of the player's `carried_<name>` nodes, only those for an item `<name>` the player carries SHALL be drawn, and not while it is held: in every room, whatever they held and put away.

#### Scenario: The mended guitar on his back
- WHEN the cat mends his broken guitar, holds it on the stage and puts it away
- THEN the guitar on his back is the mended one from then on, not the broken one, there and in every room after

### Requirement: What the player wears
Of the player's `worn_<item>` nodes, only those for an item the player wears (a `wear` effect) SHALL be drawn: in every room, until it is taken off. A worn item with no such node SHALL draw nothing, and break nothing.

#### Scenario: Paws in disguise
- WHEN the cat puts on the cap and glasses, then takes them off
- THEN his `worn_cap-and-glasses` nodes are drawn on him while they are on, in every room, and not after

#### Scenario: A disguise with no art yet
- WHEN the cat puts on an item his model has no `worn_<item>` node for
- THEN nothing more is drawn on him, and the game goes on

### Requirement: What a character has on
A hotspot that places a character MAY say what it `wears` (schema 1.97): items, each with optional conditions. Of the character's `worn_<item>` nodes, only those for an item whose conditions hold now SHALL be drawn, following the story as it changes while the room is shown; a character's `worn_` nodes no entry names SHALL never be drawn. Only a hotspot that places a character MAY have `wears`, and each item SHALL be one the game has.

#### Scenario: The key round the dog's neck
- WHEN Bark Anthony sings in the Holding Pen in Act 3, wearing the stall key until the player has it
- THEN the brass key hangs round his neck, and it is gone from there the moment the key is the player's

#### Scenario: Not in other acts
- WHEN Bark is placed in a room whose hotspot says nothing of `wears`
- THEN no key is drawn on him

### Requirement: Raised floors
A scene MAY have raised floors over its `floor`: `floor_<name>` nodes, such as a stage and the steps up to it. In a room in metres, the player and each placed entity SHALL stand on the topmost floor under them, and a click on a raised floor SHALL walk to the point it shows.

#### Scenario: Up the steps onto the stage
- WHEN the cat or the dog walks from the Holding Pen's floor up the steps to the stage
- THEN they step up onto each step and stand on the stage's boards, not sunk into it

### Requirement: A voice from off-screen
A line of a character that no present hotspot of the room places SHALL show low in the middle of the scene, as a voice from the camera's side, in that character's colour. So SHALL a line of a speaker who is out of the shot while the camera is zoomed in on something else.

#### Scenario: Someone who isn't in the room
- WHEN a cutscene has a line of a character no present hotspot of the room places
- THEN the line shows low in the middle of the scene in that character's colour, not over the cat

#### Scenario: The crowd cheers
- GIVEN a room whose crowd is a part of the scene with a hotspot of its own, as in the Holding Pen
- WHEN the crowd cheers
- THEN its lines show over the crowd

#### Scenario: Looking closely at a thing
- WHEN the cat speaks while the camera is zoomed in on the cheese in the kitchen's pantry, with the cat out of the shot
- THEN his line shows low in the middle of the scene, and over his head again once the camera is back

### Requirement: Voices calling from a part of the room
A room MAY have `calls` (schema 1.102): a character the room does not place calls every so many seconds from one of its hotspots, its lines in turn, while the call's conditions hold. That character's lines in the room SHALL come up in the middle of that hotspot, and a call SHALL NOT come in on a line, a cutscene, a conversation or a panel, nor put off the cat's idle thoughts.

#### Scenario: Pspsps from the back alley
- GIVEN the cat on the High Street, having heard someone call from the back alley, and not been down it since
- WHEN he walks or stands about there
- THEN "Pspspsps" comes up from the back alley every so often
- AND once he has gone down the alley it is heard no more

#### Scenario: Calling from out of view
- WHEN a call comes while the camera is away from its hotspot
- THEN it shows at the view's edge on that side, with an arrow that way

#### Scenario: Calling during a chat
- WHEN a call is due while the cat is in a chat
- THEN it waits until the chat is over

### Requirement: Creeping up during a chat
A room in metres MAY have `creeps` (schema 1.108): while the player talks with one of its characters and the creep's conditions hold, another SHALL wait until the player speaks and then creep up slowly behind that one's back. Once it is close the one talked to SHALL turn round, and it SHALL stroll on past without a stop and wait until the player speaks again, until the chat is over and it walks back to its spot.

#### Scenario: Husk creeps up on the beet cop
- GIVEN Act 3, the detectives with the cat at the coach station, and the keys still on the beet cop's belt
- WHEN the cat speaks to the beet cop during their chat
- THEN Husk creeps up behind him, the beet cop turns round, Husk strolls away, and waits for the cat to speak again

#### Scenario: A cutscene takes over
- WHEN a cutscene moves the one creeping
- THEN it sets off from where it is then

#### Scenario: Talking to the one who crept
- GIVEN Husk on his way back to his spot after the chat with the beet cop
- WHEN the cat talks with Husk
- THEN he stands where he is until that chat is over, then walks on back

#### Scenario: Only for show
- WHEN someone creeps up
- THEN the close-up stays as it is, and nothing of it is saved

#### Scenario: Creeping with reduced motion
- GIVEN reduced motion
- THEN nobody creeps

### Requirement: Walking along with the player
A room in metres MAY have `follows` (schema 1.112): while a follow's conditions hold, one of the room's characters SHALL walk along with the player a few steps behind, stop where they stop, and step out of their way. It SHALL be beside the player each time they come into the room, and walk back to its spot once the conditions no longer hold.

#### Scenario: The fox comes along to the Co-op
- GIVEN the fox on the High Street, whom the cat has told that foxes can go in now
- WHEN the cat walks to the Co-op's door
- THEN the fox walks there a few steps behind him

#### Scenario: Talking to the one who follows
- WHEN the player clicks the one who follows
- THEN it stands where it is, and the player deals with it there

#### Scenario: Turning back on the one who follows
- WHEN the player walks back towards the one behind them
- THEN it steps out of the way, and follows on after

#### Scenario: A cutscene moves the one who follows
- WHEN a cutscene moves it
- THEN it sets off from where it is then, and follows again from there once the cutscene is over

#### Scenario: Following is only for show
- WHEN a character follows
- THEN nothing of it is saved

### Requirement: Overheard chatter
A room MAY have `chatter` (schema 1.104): written lines that characters placed in it say to each other, without the AI. One SHALL play while its conditions hold, all its characters are in the room within 3 m of each other, none walking or busy, and the player is within 6 m of each and in no chat, cutscene, choice or panel. They SHALL turn to each other, and stay where they are only until the last line is over.

#### Scenario: Overhearing two regulars
- GIVEN a chatter between two regulars at a table in the pub
- WHEN the cat walks near them
- THEN their lines come up over them in order, and nothing did while he was across the room

#### Scenario: Walking past
- WHEN the player walks on while a line is overheard
- THEN the line stays up, and the next follows while he is still near

#### Scenario: Talking to one of them
- WHEN the player sets off to one of those talking, or anything else is said
- THEN their chatter stops at once

### Requirement: Idle fidgets
A character standing with nothing to do, or sitting alone with nothing served to eat or drink, SHALL make a small gesture every 6 to 12 seconds (a nod, a shrug, a listening pose, seldom a point), but not in a cutscene, on stage, or while it talks. The gestures SHALL come the same for the same game, day and character. With reduced motion there SHALL be none.

#### Scenario: Standing about
- WHEN the player watches a character that stands with nothing to do for 15 seconds
- THEN it has made at least one small gesture

#### Scenario: Reduced motion
- GIVEN the player's system asks for reduced motion
- WHEN a character stands with nothing to do
- THEN it makes none of these gestures

### Requirement: Characters at one table
Characters seated together, in one of the room's seat groups or near each other, SHALL look as if they chat: every few seconds another of them talks to a neighbour, or the two laugh, and the rest look at whoever talks and now and then drink. No words SHALL show. It SHALL go the same for the same game, day and table, and pause in a cutscene. With reduced motion only the looks SHALL stay.

#### Scenario: Two regulars at a table
- GIVEN two characters seated at one table
- WHEN the room is shown for a while
- THEN they take turns to talk, each looking at the other, with no line shown

### Requirement: Overheard lines in the room's view
An overheard line SHALL show over its speaker in the room's own view, with no close-up. No chatter SHALL play, or be spent, while a chat's drawer is up, also once that chat is over, nor while an online post takes the lines of those in the room.

#### Scenario: No close-up on those overheard
- WHEN a line is overheard
- THEN the room keeps its own view, and nobody turns to the player

#### Scenario: Chatter beside a finished chat
- GIVEN a chat that is over, its drawer still up, beside two characters with a chatter
- WHEN the player leaves the drawer
- THEN their chatter plays from its first line, and none of it was spent before

#### Scenario: Chatter behind an online post
- GIVEN a post with a message up in the online world, beside two characters with a chatter
- WHEN the post goes
- THEN their chatter plays from its first line, and none of it was spent before

### Requirement: Which chatter is overheard
One chatter SHALL play at a time: of those that could, the one with the most conditions, and each again only its `everyMs` (45 s when left out) after it ended. One marked `once` SHALL be heard to its end once a game, which the save keeps. Overhearing a character SHALL NOT count as talking with them.

#### Scenario: The most specific first
- GIVEN two chatters that could play, one of them with more conditions
- WHEN the player comes near
- THEN the one with more conditions plays

#### Scenario: Heard once
- GIVEN a chatter marked `once`
- WHEN it is cut short
- THEN it may play again later, from its first line
- AND once its last line has come up it is not heard again in that game, also after the save is resumed

### Requirement: Playing a draft
The dev site SHALL play an author's draft from Annie carried in its link's fragment (`#draft=`), with no server between them: the bundle's files, checked as a bundle is and drawn with this site's models, and where to start. It SHALL start a new game in the start's room, past the title screen, and begin with the room cutscene the start names, or with the conversation it names open and no cutscene. A draft SHALL never write the player's save.

#### Scenario: Playing a cutscene from Annie
- WHEN a link carries a draft whose start names a room and one of its cutscenes
- THEN the game opens in that room with no title screen and plays that cutscene, not the first whose conditions hold

#### Scenario: Playing a conversation from Annie
- WHEN a link carries a draft whose start names a room and a character
- THEN the game opens in that room with the conversation with that character open, and the room's cutscene does not run

#### Scenario: A draft link on the production site
- WHEN a link carrying a draft is opened on the production site
- THEN the draft is ignored and the title screen shows the built-in game

#### Scenario: A draft leaves the save alone
- WHEN a draft is played
- THEN the player's save is as it was before

#### Scenario: A draft that does not hold together
- WHEN a link's draft fails the content checks, is damaged, or starts at a room, cutscene or character the draft does not have
- THEN the game is refused on the title screen with the problems, file and field named, as a bundle is

### Requirement: A draft's cutscene meets its conditions
When a draft starts with a room cutscene, its new game SHALL be changed as little as it takes for every condition of that cutscene to hold, as if the player had played that far: items in the bag or picked up, flags, stats, the act and its goals reached or shown, rooms visited, material gathered and knowledge given, and the opposite of each under a `not`. A cutscene whose conditions can't all hold at once SHALL be refused.

#### Scenario: A cutscene's conditions are met
- WHEN a link's start names a cutscene whose conditions are a flag and an item in the bag
- THEN that cutscene plays with the flag set and the item in the bag

#### Scenario: A cutscene whose conditions can't all hold
- WHEN a link's start names a cutscene whose conditions contradict each other, such as having an item and not having it
- THEN the game is refused on the title screen, saying the cutscene's conditions can't all hold

### Requirement: The coach station
The coach station SHALL be where every new game starts: a street room with the beetroot cop, a map stand with free maps, a departures board, and the way out, which opens the map.

#### Scenario: The coach station
- WHEN the player is in the coach station
- THEN the hint reads "Where every dreamer gets off. Free maps by the exit."
- AND its hotspots include the Beet cop, the Map stand, the Departures board, the Bench and the Way out, and the Coach while it stands at its bay

#### Scenario: Picking up a map
- WHEN the player picks up a map from the map stand
- THEN the cat reads "Punland city map" off it and the map is in the inventory
- AND after that, the map stand only gets the line "I've got one already. One map is plenty. Two maps is a library."

#### Scenario: Looking at the departures board
- WHEN the player looks at the departures board
- THEN the cat says "Next coach to Literal Village: tomorrow. Not that I'm going back."

#### Scenario: The way out
- WHEN the player takes the way out of the coach station, with The Three Crows marked on his map
- THEN the map opens, and picking The Three Crows takes him outside it, where the hint reads "Live music below. Everywhere else is on my map.", there is no beetroot cop and no signposts
- AND the way back to the coach station is the map

### Requirement: The map
Using the map SHALL open the Map, Punland seen from high above at a slant, with a pin over each place the cat knows about. It SHALL be the only way between the outdoor places, and SHALL open from any room of the street once The Three Crows is marked on it, except while the story holds the cat where he is: then the cat SHALL say why it stays shut, as in the pub before he has heard all three crows, or in the Holding Pen before his first show.

#### Scenario: Not before the pub is marked
- WHEN the player uses the map before the beetroot cop has marked The Three Crows on it
- THEN the map stays shut, and the cat says a map's no use until he knows which bit is The Three Crows, as taking the way out does
- AND the map's "Use on…" in the inventory panel (or "Show: Map" in a conversation with the cop) hands it to the cop

#### Scenario: Places always marked
- WHEN the player opens the map
- THEN the Coach station and The Three Crows are marked

#### Scenario: Places marked once known
- WHEN the player opens the map
- THEN the High Street is marked only once the player has been outside The Three Crows, which is on it
- AND City Hall is marked only once Bob Marrow has told the cat he needs a busking permit from it
- AND the Co-op is marked only once the player has been in it

#### Scenario: Going to a place
- WHEN the player clicks a marked place on the map
- THEN the player goes there

#### Scenario: Clicking a place's building
- WHEN the player clicks the building on the map of a place that is marked, such as The Three Crows
- THEN the player goes there, as by its pin
- AND the building of a place not marked yet is not drawn, and does nothing

#### Scenario: Pins with icons
- WHEN the player opens the map
- THEN each marked place's pin stands over its building and carries the place's icon: a bus on the Coach station's, a crow on The Three Crows', a mare on City Hall's

#### Scenario: The cat by his place's pin
- WHEN the player opens the map from a place that is marked on it, such as outside The Three Crows
- THEN the cat stands next to that place's pin, smaller than in a room

#### Scenario: Closing the map
- WHEN the player uses the map again while it is open, by its button beside the bag or the M key
- THEN the player is back in the room, and on the spot, the map was opened from

### Requirement: The Three Crows
The pub SHALL have three crows spread along it, Edgar Allan Caw in a booth at one end, Sheryl Caw by the fire at the other and Russell Caw in between, a pub floor of leather banquettes, round tables and stools that the player walks round, and a Wall of Fame. It SHALL have no stage: the first show is on the Holding Pen's stage downstairs.

#### Scenario: Looking at the Wall of Fame
- WHEN the player looks at the Wall of Fame
- THEN the cat describes its photos, bands of animals and vegetables: the Rolling Stones (stone fruit with their stones), the Beetles with 60s haircuts, the Romaines (punk lettuces), and Katty Purry
- AND the pub has no stage to look at

### Requirement: The kitchen
The pub SHALL have a kitchen, through a swing door at the end of the bar, where the cat and the dog will work: a range with pots on it, a prep counter, a sink, a dish rack and, against the bare wall past it, Gordon's pantry, clear of the chef's rounds between the range and the hatch, the cat able to look at the range, the sink and the dish rack, and a door back to the bar.

#### Scenario: Going into the kitchen
- WHEN the player goes through the kitchen door in the pub
- THEN the player is in the kitchen, can look at the range, the sink and the dish rack, and can go back out to the bar

### Requirement: Placeholder art
The skeleton SHALL work with placeholder art, and replacing a room's art MUST NOT require changing game logic. A room's art is its art layer files while rooms are drawn in 2D, and its scene model once they are drawn in 3D (models spec).

#### Scenario: Swapping art
- WHEN a room's art file (its art layers in 2D, its scene model in 3D) is replaced
- THEN the room shows the new art and its hotspots and exits still work

### Requirement: Dev mode
On the dev site, and in local builds, the game SHALL have a Dev button at the scene's top right that turns dev mode on and off, remembered in the browser. With dev mode on, everything dev mode shows SHALL be in a column of the page beside the game, outside the scene, so that none of it covers the room. With dev mode on, it SHALL list every item of the game with a checkbox, ticked while the player carries it; ticking or unticking one carries the item or puts it away.

#### Scenario: Carrying anything
- WHEN dev mode is on and the player ticks an item they don't carry
- THEN the item is in the inventory, and unticking it puts it away

#### Scenario: No dev mode in production
- WHEN the game is played on the production site
- THEN there is no Dev button, and a conversation's turns carry no internal state

### Requirement: Dev mode's tabs
The dev column SHALL show one part at a time, picked by tabs: the items, the places on the map, the objectives, the band, the character being talked to and, playing from Annie, the lines said. Its tools (Pause among them, and Report when playing from Annie) SHALL stay above the tabs whichever is open; going a step back and on is by keys ("Stepping back on the dev site", "Holding the scene on the dev site"). The tab picked SHALL be remembered in the browser.

#### Scenario: Going from one tab to another
- WHEN dev mode is on and the player picks the band's tab
- THEN the band's state is shown and the items are not, and the tools are still there

### Requirement: Dev mode shows content warnings
Where the game's content loads with warnings, the dev column SHALL list them in a tab of their own, each with its file and field, whether the game is the built-in one, a bundle or a Play from Annie. Without warnings there SHALL be no such tab.

#### Scenario: A line with a number in it
- GIVEN a game with a digit in a `says` line
- WHEN it is played with dev mode on and the Warnings tab is picked
- THEN the game plays, and the warning is listed with the line's file and field

### Requirement: Dev mode's chat tab opens by itself
When a conversation starts with dev mode on, the character's tab SHALL open by itself, and the tab before it SHALL come back once it is over, unless the player picked one meanwhile.

#### Scenario: A conversation starts
- GIVEN dev mode is on with the items' tab open
- WHEN the player talks with a character and then leaves
- THEN the character's state is shown during the conversation, and the items after it

### Requirement: Dev mode's lists by act
The items, places and objectives SHALL be filtered by act: the act being played unless the player picks another act or all of them, which SHALL be remembered in the browser. An item or place SHALL be of the acts in which the content can use it, worked out from the conditions that name an act or its goals, and of every act when none do. An item carried SHALL always be listed.

#### Scenario: Seeing another act's items
- GIVEN dev mode is on in Act 1
- WHEN the player filters by Act 3
- THEN Act 3's items are listed, and those only Act 1 uses are not

### Requirement: Another act's objectives
Dev mode SHALL show the objectives of an act that is not being played without letting them be ticked.

#### Scenario: Looking at another act's objectives
- GIVEN dev mode is on in Act 1
- WHEN the player filters the objectives by Act 3
- THEN Act 3's objectives are listed, and none can be ticked

### Requirement: Playtest presets
On the dev site, and in local builds, the title screen SHALL offer playtest presets: ready-made games that start at a point worth playtesting, each with a line on what it sets up. Starting one SHALL play the game set up as it says without saving over the player's game. The production site SHALL offer none.

#### Scenario: Starting from a playtest preset
- WHEN the player on the dev site opens the presets on the title screen and starts the case board one
- THEN the game starts in the detectives' office with the case board open, and the saved game is unchanged

### Requirement: Presets are the game's own
The presets SHALL be the game's own content (`content/presets.json`), edited in Annie and exported with the rest of the game, so a game offers the presets its bundle holds and none without the file.

#### Scenario: Presets come with the game
- WHEN the game's content has a presets file
- THEN the title screen offers exactly the presets it lists, in its order

### Requirement: Presets the game can't start
A playtest preset that the game being played can't start, because it names an act, room, item, goal or character the game no longer has, SHALL be offered disabled, saying why.

#### Scenario: A preset the story has moved past
- WHEN a preset names an item the game no longer has
- THEN the preset is shown disabled with the missing item named

### Requirement: Dev mode sets places and objectives
With dev mode on, the game SHALL also list the places on the map that show only once something has happened, each ticked while shown, and the objectives of the act being played as a tree, each ticked while reached. Ticking a place SHALL make what it needs hold; unticking it SHALL make one of those things not hold. Ticking an objective SHALL reach it as the game would, opening what it opens; unticking it SHALL take it and the objectives it completed back.

#### Scenario: Opening places on the map and reaching objectives
- WHEN dev mode is on and the player ticks a place on the map and an objective
- THEN the place is on the map to go to, and the objective is reached, with the objectives it opens shown

### Requirement: Dev mode shows a character's state
With dev mode on, while the player talks with a character, the game SHALL show what the backend says the character was told and holds that turn (its brief, the triggers offered and spent, whether the model answered), and its triggers' state in the game. The backend SHALL send it to the dev site only.

#### Scenario: Seeing a character's state
- WHEN dev mode is on and the player talks with a character on the dev site
- THEN the character's brief and triggers are shown beside the conversation

### Requirement: Dev mode shows the band's state
With dev mode on, the game SHALL show the band's state: the band's name, the week and day, where the band stands against the rival, every stat with its value (hidden ones too), each band member's mood and the reasons for it, how long since the player talked with them against the thresholds that make them uneasy and unhappy, whether they are still settling in, whether their terms hold, and who left the band and when they can come back.

#### Scenario: Seeing the band's state
- WHEN dev mode is on and a band member has gone unspoken to past the threshold
- THEN the band's stats are listed, and the member shows as unhappy, with the reason and how long since the player talked with them

### Requirement: Dev mode edits the band
With dev mode on, each stat that is not a sum of others or the band's size SHALL be a number the player can edit, and setting one SHALL change the stat as the game would, the stats that add it up with it. Everyone who can play in the band SHALL be listed, ticked while in it, with a choice of what they play; ticking one SHALL have them join the band on that instrument as joining would, and unticking one SHALL have them leave it as leaving would.

#### Scenario: Editing the band and its numbers
- WHEN dev mode is on and the player sets the followers to a number and ticks a musician on an instrument
- THEN the followers are that number, and the musician is in the band on that instrument, and unticking them takes them out

### Requirement: Fixing a chat
On the dev site, playing a game from Annie, dev mode on or off, the chat drawer SHALL offer "Edit chat": every line so far in a box to rewrite. In a chat, it SHALL keep the fixed lines in Annie as a written-chat stage that holds now, or a new one for the act. In a cutscene's exchange, which stays up once over, it SHALL send each changed line to Annie to fix where the game stores it. When Annie refuses, the editor SHALL say why.

#### Scenario: Fixing a chat and keeping it in Annie
- GIVEN the game is played from Annie, and the player has chatted with a character
- WHEN the player opens "Edit chat", rewrites a line and picks "Save to Annie"
- THEN the stage with the rewritten line is sent to Annie with the browser's token, and the editor says it is saved

#### Scenario: A fixed answer that moved the story on
- GIVEN the player asked a written question whose answer moved the story on, so the stage it is in no longer holds
- WHEN the player opens "Edit chat", rewords the answer, or empties it, and picks "Save to Annie"
- THEN the stage it was asked in is fixed too, or loses the question, so that having the chat again doesn't say the old line
- AND a line that can't be dropped, the chat's first or one of a question the story asks, is named in the editor as not removed

#### Scenario: Marking a reply as closing the conversation
- GIVEN the game is played from Annie, and a character has answered the player in a chat
- WHEN the player opens "Edit chat", ticks "Closes the conversation" under the answer and picks "Save to Annie"
- THEN the question is kept with its reply marked as ending the conversation, and the tick is there when the chat is next edited

#### Scenario: Saying when an option shows
- GIVEN the game is played from Annie, and the player has chatted with a character
- WHEN the player opens "Edit chat"
- THEN the editor lists the conditions the chosen stage plays under, to change, and offers under each of the player's lines, and for each other written option of the stages that hold, whether it shows any time, only while the conditions picked hold (each marked true now or not), or never
- AND an option the story sets off shows what the story requires instead
- AND "Save to Annie" keeps the conditions on that option in every stage that holds and offers it

#### Scenario: Saying what an option gives
- GIVEN the game is played from Annie, and the player has chatted with a character
- WHEN the player opens "Edit chat"
- THEN each option can be given an item, an objective to add or complete, a place on the map, a fact or a story flag, kept with it by "Save to Annie"
- AND while a condition, a gift or its number is not picked yet, "Save to Annie" saves nothing and asks for it

#### Scenario: Fixing a cutscene's line
- GIVEN the game is played from Annie, and a cutscene's exchange has played in the drawer
- WHEN the player opens "Edit chat", rewrites a line and picks "Save to Annie"
- THEN the line as it was and as fixed is sent to Annie, and the editor says it is saved

#### Scenario: Keeping a chat that moved the story on
- GIVEN the answer moved the story on, so the stage that holds now is a later one
- WHEN the chat is saved to that stage
- THEN the stage keeps its own opening, and a reworded opening goes to the stage the chat opened with

### Requirement: Changing what the story requires and gives
"Edit chat" SHALL show all the story requires and gives for each of the player's lines it answers, the game's own buttons included, and say when picking it closes the conversation, and SHALL list what else the story does in chats with the character. Each condition and gift SHALL be there to change, add or remove. "Save to Annie" SHALL send each changed list to where the game stores it, and the game being played SHALL follow it from then on. When Annie refuses, the editor SHALL say why.

#### Scenario: Asking for something with the game's own button
- GIVEN the game is played from Annie, and a character has a trigger that gives an item and has no words of the player's own for asking
- AND the player has picked its "Ask for: <item>" button in a chat with that character
- WHEN the player opens "Edit chat"
- THEN the line shows what the trigger requires, that it gives the item, and that it closes the conversation if it does, and the opening line is there once
- AND a condition added there is sent to Annie for that trigger, and no written option is made of the line

#### Scenario: Finding what the story does with a character
- WHEN the player opens "What the story does in chats with" the character
- THEN its triggers, deals, the facts it can tell, the outcomes of its improvised conversations and what its hotspots do are there, each with all it requires and gives

#### Scenario: Changing only what is given
- WHEN what a moment gives is changed
- THEN the lines, moves and sounds it plays stay as they were, and what is added comes before anything that ends the act, the day or the chat

### Requirement: Fixing a spoken line
On the dev site, playing a game from Annie with dev mode on, the dev column SHALL log the lines the game says outside a chat, newest first, those said before dev mode was turned on included. A line the content stores SHALL offer "Edit", which shows it as stored; any other SHALL offer none. Saving SHALL send it as it was and as fixed to Annie, and the game being played SHALL say the fix from then on. When Annie refuses, the log SHALL say why.

#### Scenario: Fixing a line said on picking something up
- GIVEN the game is played from Annie with dev mode on, and the player has said a line on picking something up
- WHEN the player presses Edit by the line in the dev column, rewrites it and picks "Save to Annie"
- THEN the line as it was and as fixed is sent to Annie, and the log shows the fix and says it is saved

#### Scenario: Fixing a line with the band's name in it
- GIVEN a line stored with `{band}` was said with the band's name filled in
- WHEN the player presses Edit by it
- THEN the box shows the line with `{band}` in it

### Requirement: Fixing a stored line in a chat
In a chat, the editor SHALL send a changed line the game stores to Annie, to fix where the game stores it: a line the game says by itself once something in the chat sets it off, whoever says it, and a question the story answers, without its button's "Ask: ". The game being played SHALL say it so from then on. A line the game says by itself SHALL never be kept in a written chat or offered as a question. A question made from an objective's name SHALL be refused, saying so.

#### Scenario: Fixing a line the game says by itself
- GIVEN the game is played from Annie, and the cop has marked the player's map in a chat
- WHEN the player opens "Edit chat", rewrites "Thanks! Now I can't get lost." and picks "Save to Annie"
- THEN the stored line is sent to Annie as rewritten, and the written chat kept has no such question

#### Scenario: Rewording a question the story answers
- GIVEN the game is played from Annie, and the player has asked "Can you show me on my map where the musicians play?"
- WHEN the player rewords it in "Edit chat" and picks "Save to Annie"
- THEN the stored question is sent to Annie as reworded

### Requirement: Fixing a finished chat
On the dev site, playing a game from Annie with dev mode on, the dev column's log of lines SHALL list each chat and cutscene exchange once it is over, with "Edit chat", which SHALL open it in the same editor as the chat drawer's. It SHALL be kept where it could have been when it ended, whatever has happened since. Once saved, the log SHALL hold the chat as fixed.

#### Scenario: Fixing a chat that is over
- GIVEN the game is played from Annie with dev mode on, and the player has left a chat
- WHEN the player presses "Edit chat" by it in the dev column, rewrites a line and picks "Save to Annie"
- THEN the stage with the rewritten line is sent to Annie, and the editor says it is saved

### Requirement: Reporting from the dev site
On the dev site, playing a game from Annie with dev mode on, the dev column SHALL offer "Report", which SHALL take a screenshot of the game as it is, the chat drawer included, and then ask what is wrong. Sending SHALL keep the report in Annie with the browser's token: the words, the screenshot unless left out, and where the player is (room, act, the chat open with its lines, the dev log's tail, a save), never the token. When Annie refuses, the box SHALL say why.

#### Scenario: Reporting from inside a chat
- GIVEN the game is played from Annie with dev mode on, and a chat is open
- WHEN the player presses Report, writes what is wrong and sends it
- THEN Annie gets the words, the screenshot and the chat's lines, and the box says it was sent

### Requirement: Stepping back on the dev site
With dev mode on, the dev column's log of lines SHALL list what played, newest first: lines, title cards, rooms, a cutscene's other beats and chats that are over. "Go" by one SHALL take the game to it and hold it there with the scene as it was then. The later ones SHALL stay in the list to go on to, until something new happens. The "," key SHALL go back one. Going SHALL NOT save the game or ask the AI anything.

#### Scenario: Going to a step picked from the list
- GIVEN dev mode is on and a cutscene is at its tenth line
- WHEN the player presses Go by its second line
- THEN the second line is up again, with everyone where and as they were, the camera and what is held included, and stays up until the player plays on
- AND the list marks it as where the game is

#### Scenario: Going on again
- GIVEN the player went back to the second line
- WHEN the player presses Go by the fifth
- THEN the fifth line is up, with all that happened up to it

#### Scenario: Going another way
- GIVEN the player went back to a step
- WHEN something new happens in the game
- THEN the steps that came after it can no longer be gone to, and their lines stay in the list to fix

#### Scenario: Stepping back out of a conversation
- WHEN the player goes back while talking with a character
- THEN the conversation is closed, and the game is held just before it began: at the line or beat before it in a cutscene, or with the cat about to talk where he walked up to it

### Requirement: Undoing a chat on the dev site
Going back to before a chat on the dev site SHALL undo all it changed: items, facts, goals and places, and what the character remembers of it. With dev mode on, the dev column SHALL offer Replay chat, and Replay by each chat in its log, which SHALL undo that chat (the last one, under way or over) and all since, and start it again the way it began, as it is written now, with lines and written chats fixed meanwhile. It SHALL NOT be offered when there was no chat to have again.

#### Scenario: Having a chat again
- GIVEN a chat gave the cat an item and is over
- WHEN the player presses Replay chat
- THEN the cat no longer has the item, and the chat starts again from its first line

#### Scenario: The character forgets it
- WHEN a chat with the AI is undone, something else happens, and the player talks with the character again
- THEN the character answers as if the undone chat never happened

#### Scenario: Replaying with a fixed line
- GIVEN the player fixed a line of a written chat with Edit chat
- WHEN the player presses Replay chat
- THEN the chat plays the fixed line, without a reload

### Requirement: Holding the scene on the dev site
With dev mode on, the dev column SHALL offer Pause, which SHALL hold the scene as it is at any moment, and Play, which SHALL let it go on. While held, the "." key SHALL go on one line or beat and hold again, and the Skip button SHALL NOT show.

#### Scenario: Pausing in the middle of a move
- WHEN the player presses Pause while someone walks
- THEN the picture stops with them mid-step, for a screenshot with no Skip button in it

#### Scenario: Playing on from there
- WHEN the player presses Play after stepping back
- THEN the cutscene goes on from that line, and ends as it would have

### Requirement: A room sets its own lighting
A room's content MAY name the mood its scene is lit in (`lighting`: street, pub, bright-interior, noir, dream, screen or party), and the game SHALL light the room in that mood. A room that names none SHALL be lit as the game picks for it, the street's indie dusk for a room it doesn't know, and a room in the online world SHALL always be lit as a screen.

#### Scenario: A room lit as noir
- WHEN a room's content names the `noir` lighting and the player enters it
- THEN the room is lit in the noir mood, whatever the game would have picked for it

#### Scenario: A room lit for a party
- WHEN a room's content names the `party` lighting (schema 1.100)
- THEN it is dim, and coloured lights go round the floor smoothly, with no flashing, and stand still for a player whose device asks for less motion
