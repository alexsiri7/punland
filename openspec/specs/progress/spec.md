# progress

## Purpose

Saving the game, the career stats that steer the story, and the acts the game is divided into.

## Requirements

### Requirement: Autosave
The game SHALL save progress automatically, for the signed-in Google account (accounts spec), with a copy in the browser. While a sequence of effects plays by itself (a scene, or a line and the reward after it), the save SHALL stay as it was before it, until it ends or waits for the player (a question, a chart or a board).

#### Scenario: Closing in the middle of a scene
- GIVEN a character is halfway through the lines that end in a gift
- WHEN the player closes the browser and opens the game again
- THEN the scene can happen again, and the gift is not lost

#### Scenario: Closing and coming back
- WHEN the player closes the browser and opens the game again
- THEN Continue resumes from the last autosave

#### Scenario: Server storage is full
- WHEN the backend's storage for saves is full and a new player's game autosaves
- THEN the save is kept in the browser only, and players already saved on the backend keep saving there

### Requirement: The newer save wins
Where the browser and the backend both hold a save of the account's game, Continue SHALL resume the newer one. When the backend doesn't answer within about 3 seconds, or can't be reached, Continue SHALL go by the browser's copy.

#### Scenario: Played further on another device
- GIVEN this browser holds an older save than the backend does
- WHEN the player chooses Continue
- THEN the game resumes from the backend's save

#### Scenario: The backend is down
- GIVEN this browser holds a save
- WHEN the title screen can't reach the backend
- THEN Continue is offered, and resumes this browser's save

### Requirement: Playing on while saves can't be stored
While the backend or its database is unavailable, the game SHALL go on, each autosave kept in the browser. A save the backend refused for now or never got SHALL be sent again later, the wait growing with each failure in a row; after six failures it SHALL wait for the next autosave. Characters SHALL go on answering, their conversations held in the backend's memory meanwhile. Once the database answers, the backend SHALL store saves again without a restart.

#### Scenario: The database goes away while playing
- WHEN the database can't be reached while the player plays
- THEN the game goes on, saving in the browser, and characters still answer

#### Scenario: The backend comes back
- GIVEN the backend refused the last save for now
- WHEN it takes saves again
- THEN the latest save reaches it without the player doing anything but play on

### Requirement: A new game replaces the old one
Choosing New game SHALL remove the account's save in this browser, and SHALL have the backend delete the save and the conversations with characters it has stored for the account on that site. The account's game on the other site (dev or production) SHALL stay as it is.

#### Scenario: Starting again
- GIVEN the backend stores a player's save and what a character remembers of them
- WHEN the player chooses New game
- THEN the backend deletes both, and the character talks to them as someone new

### Requirement: Career stats
The game SHALL track career stats, at least followers, musicians, practice and instruments, and show the player those that are not hidden ("Hidden stats"). A `changeStat` MAY add an amount worked out from another stat (times a factor, plus an offset, up to a cap), so rewards grow with the band, the slot or a post's gain.

#### Scenario: A stat changes
- WHEN a story event changes a stat that is not hidden
- THEN the new value is shown and saved

#### Scenario: A stat changes by a computed amount
- WHEN a `changeStat` adds an amount worked out from another stat with a factor, offset and cap
- THEN the target stat rises by that computed amount, capped at the maximum

### Requirement: Hidden stats
A stat MAY be hidden (schema 1.19). A hidden stat SHALL change, be saved and be read by conditions like any other, and SHALL never be shown to the player.

#### Scenario: A hidden stat changes
- WHEN a story event changes a hidden stat
- THEN the stats panel still leaves it out, and conditions on it see the new value

### Requirement: Stats that add others up
A stat MAY be the sum of other stats (`sumOf`, schema 1.20) instead of having a start of its own. Its value SHALL always be the sum of its parts' values, however deep; it SHALL not be saved, and no effect SHALL change it. A change to a part SHALL change the total too. A sum that comes back to itself SHALL be refused.

#### Scenario: A total follows its parts
- WHEN a story event changes a stat that a total adds up
- THEN the total changes by the same amount, is shown if it is not hidden, and is left out of the save

#### Scenario: A sum that never adds up
- WHEN a stat is part of its own sum, or two sums add each other up
- THEN the content is refused, naming the file and field

### Requirement: Stats that add what is carried
A stat with a start of its own MAY add, for each item the player carries now, a number given per item (`plusCarried`, schema 1.93), such as the item's weight. Its value SHALL be its own value plus those numbers, wherever it is read: lines, conditions and the sums it is part of. Only its own value SHALL be saved, and effects SHALL change only that. An unknown item, an amount that is not a number, or `plusCarried` on a sum SHALL be refused.

#### Scenario: Weighing the cat with his shopping
- WHEN the player steps on the Co-op's scale carrying a pumpkin
- THEN the scale says his own weight plus the pumpkin's

#### Scenario: A carried item the content doesn't know
- WHEN a stat's `plusCarried` names an item the game doesn't have
- THEN the content is refused, naming the file and field

### Requirement: Fame that turns heads
One stat MAY have `notice: { from, full, when? }` (schema 1.85). Below `from` no character SHALL turn to look at the player walking by; at `full` every character SHALL; in between, a share that grows with the stat, each character keeping its seeded place for the game. While `when` does not hold, none SHALL. Without such a stat, every character SHALL look.

#### Scenario: Nobody knows him yet
- WHEN the player walks past the pub's regulars with no followers
- THEN none of them turns to look at him

#### Scenario: Famous, then in disguise
- WHEN the player is famous and walks past the regulars, then again in Act 3 or wearing his disguise
- THEN they turn to look at him the first time, and none does the second

#### Scenario: Pointing at someone
- WHEN the player, unknown, points at a character, speaks near it, or comes up to one he has talked to
- THEN it still looks at him, or greets him

A stat condition SHALL compare a stat with a number, or with another stat plus an offset (`atLeast: { stat, plus? }`, schema 1.21): it holds while the stat is at least the other's value plus the offset.

#### Scenario: Ahead of another
- WHEN a condition says one stat is at least another plus 1
- THEN it holds once the first is ahead of the other, and not while they are level

### Requirement: The highest stat
A condition `{ highest, among }` (schema 1.22) SHALL hold while that stat is at least every other stat of `among`. On a tie, the stat listed first in `among` SHALL count as highest, so exactly one of them is highest at any time. With `tie: recent`, of stats tied for highest the one raised most recently SHALL count as highest; if none of them was ever raised, the first listed.

#### Scenario: A tie
- WHEN two stats of `among` are level and higher than the rest
- THEN only the one listed first counts as highest

#### Scenario: A tie broken by the most recent gain
- GIVEN two stats of `among` that are level and higher than the rest
- WHEN the second listed was raised more recently than the first
- THEN with `tie: recent`, the second listed counts as highest

### Requirement: Rankings
The story SHALL rank the player among others as content data (`content/rankings.json`). An entry's score SHALL be the first score row whose conditions hold: a number, or a stat plus an amount; while none holds, it is off the chart. A score row MAY give the entry another name while it is the row in force. Entries SHALL be placed by score, highest first, ties to the first listed. A `rank` condition SHALL hold while an entry is at a given place or better.

#### Scenario: Overtaking on the charts
- GIVEN a rival whose score is the player's stat plus 50 until a flag is set
- WHEN the player's stat rises
- THEN the rival stays ahead of the player
- AND WHEN the flag is set, the player overtakes the rival and a condition on the player's place holds

#### Scenario: A tie on the charts
- WHEN two entries have the same score
- THEN the one listed first is placed higher

#### Scenario: An entry's name changes with its score row
- GIVEN a ranking entry whose active score row gives a different name
- WHEN the chart is opened
- THEN the board shows the score row's name instead of the entry's default name

### Requirement: Ranking boards
A hotspot SHALL be able to be a board of a ranking (`board`; `size`, ten places unless it says): looking at it SHALL play its own look, if any, then show the chart as things stand, the player's line below the top places when lower. A `showRanking` effect SHALL show a chart, the effects after it waiting until the player closes it. While a chart is open the room SHALL take no other input.

#### Scenario: Reading the charts
- GIVEN a hotspot that is a board of the charts
- WHEN the player looks at it
- THEN its own look plays and the chart shows the places, the player's own line marked

#### Scenario: The charts in a cutscene
- GIVEN a cutscene with a line, a `showRanking` and another line
- WHEN it plays
- THEN the first line is said and the chart shows
- AND only when the player closes the chart is the last line said

### Requirement: The night's bill
`{lineup:<ranking>}` in a line SHALL read as the acts on after the player: the three entries of that ranking placed nearest above the player, topped up with those nearest below when fewer are above, said smallest act first and the top act last ("A, B and C"). The player's own entry SHALL never be in it. A `{lineup:<id>}` that names no ranking SHALL be refused as content loads.

#### Scenario: Next up after the show
- GIVEN the MC's line "Don't go! Next up, {lineup:charts}!" and three acts placed just above the player on the charts
- WHEN the line is said
- THEN it names those three acts, the highest placed last

#### Scenario: Near the top of the charts
- GIVEN the player is placed second on the charts
- WHEN a line with `{lineup:charts}` is said
- THEN it names the act at the top last, after the two acts placed just below the player

### Requirement: Acts
The game SHALL be divided into acts. Acts 1 to 3 SHALL be the same for every player; the last act SHALL be chosen from the player's decisions and stats, leading to different endings.

#### Scenario: Finishing an act
- WHEN the player completes an act's goals
- THEN the next act starts

#### Scenario: Reaching the last act
- WHEN the player finishes the act before the last
- THEN the last act that matches their decisions and stats starts

### Requirement: Every act can be finished without the AI
From each act's start, an act SHALL be finishable using only what the game offers without the AI.

#### Scenario: Finishing an act without the AI
- GIVEN an act started from its own start
- WHEN played using only offline moves (interactions, item uses, travel, written conversation choices, prompts, offline offers, and song picks)
- THEN the act finishes without issuing any AI-only command

#### Scenario: A goal only the AI can reach
- GIVEN an act with a goal whose only progress trigger has no offline face
- WHEN checked for no-AI completion
- THEN the check fails and names the unreachable goal

### Requirement: The finale and credits
Once every top-level goal of an act with no next act is reached, and no conversation or cutscene is under way, the game SHALL show that ending's finale with the credits, offering "Keep exploring" and "Back to title". Escape SHALL do as "Keep exploring". It SHALL show once each time the game is loaded, unless one of those goals is undone and reached again.

#### Scenario: Reaching an ending
- WHEN the player reaches the last goal of the last act, and the scene it ends in is over
- THEN that ending's finale and the credits come up over the game

#### Scenario: Keep exploring
- WHEN the player picks "Keep exploring"
- THEN the finale closes, the player has control in the room, and it does not come up again as they play on

#### Scenario: Back to title
- WHEN the player picks "Back to title"
- THEN the title screen is shown

### Requirement: Goals of finished acts
A goal reached in an act that is over SHALL still count for the rest of the game: the game SHALL keep the goals of finished acts, a condition on such a goal being reached, or shown, SHALL hold, and a save SHALL keep them. A game started in a later act SHALL have every goal of the acts before it on its path (from the first act by `next`, the shortest way) reached.

#### Scenario: A goal of the act before
- GIVEN content gated on a goal of an act that is over, reached or not
- WHEN the next act is being played
- THEN the goal still counts as reached, and as shown, and its `not` does not hold

#### Scenario: Across a reload
- WHEN the player reloads in a later act
- THEN the goals of the acts that are over still count
- AND a save from before they were kept loads with every goal of the acts before its act on that act's path reached

#### Scenario: Playing from a later act
- WHEN a new game starts in a later act
- THEN every goal of the acts before it on its path counts as reached

### Requirement: An act's opening
An act MAY say what plays the moment it begins, as effects on the act (`onStart`, schema 1.35). Started in play, they SHALL play after the rest of the effects that began it, each line held up while it is said; in a new game started in that act, first, before the room's own cutscene. As a goal's `onReach`, they SHALL NOT `pickUp`, `talk` or `compose`.

#### Scenario: Reached in play
- GIVEN a cutscene that reaches the last goal of an act and then says a line
- WHEN it plays
- THEN the line is said, and then the next act's opening plays

#### Scenario: A new game in that act
- WHEN a new game starts in an act with an opening, from the title screen or played from that act
- THEN the opening plays first, and the room's own cutscene after it
- AND a game resumed from a save does not play it again

### Requirement: Goals as a tree
An act's goals SHALL form a tree that grows during play: a goal MAY hold child goals, at any depth, and MAY be hidden until an effect adds it. Goal ids SHALL be unique across the game, nested ones included. A parent SHALL be reached the moment its last child is reached, hidden children included, and an act SHALL end when all its top-level goals are reached. A goal MAY name goals of its act that it opens: once it is reached, each of them is added.

#### Scenario: Reaching a goal that opens others
- GIVEN a hidden goal that a reached goal opens
- WHEN that goal is reached
- THEN the hidden goal is added and shown, as an effect adding it would

#### Scenario: A goal reached before all its children
- GIVEN a goal with several shown children, reached by an effect while some of them are not
- WHEN the player looks at the goals, or asks a character about them
- THEN the children left are neither counted as still to do nor asked about

#### Scenario: One question put to several characters
- GIVEN a goal whose children all ask the same question in the same words, one of each character
- WHEN they are shown
- THEN the player is shown the goal and none of the children, in the list, the count, the news and the cat's thoughts
- AND each of those characters can still be asked

#### Scenario: Adding a hidden goal
- GIVEN a hidden goal whose parents are hidden too
- WHEN an effect adds it
- THEN it is shown with its hidden parents, and their goals that are not hidden
- AND adding it again does nothing

#### Scenario: Reaching a hidden goal
- WHEN an effect reaches a goal that is still hidden
- THEN it is shown at the same moment, already ticked

#### Scenario: A parent reached by its last child
- GIVEN a parent with a hidden child that was never added
- WHEN all its other children are reached
- THEN the parent is not reached
- AND WHEN that last child is reached too
- THEN the parent is reached

#### Scenario: A chain of parents
- WHEN reaching a goal completes its parent, and that parent its own
- THEN they are reached child first, upward
- AND what happens after the goal, and the next act starting, come once the whole chain is reached

#### Scenario: A condition on a shown goal
- WHEN content gates something on a goal being shown, or not
- THEN it holds once the goal and every goal above it is shown, or the goal is reached, and not before

#### Scenario: Goals across a reload
- WHEN the player reloads after goals were added and reached
- THEN the same goals are shown, and the reached ones are not listed
- AND a save from before goal trees loads with only the act's goals that are not hidden shown

### Requirement: What reaching a goal does
A goal MAY say what reaching it does, once, as reactions on the goal: lines, cutscene steps, goals, items, flags, stats or another room. However the goal is reached, the game SHALL run the first reaction whose conditions hold, once, right after the effect that reached it, each line held up while it is said. The reaction SHALL be chosen as the goal is reached, before a next act starts.

#### Scenario: The same moment however it comes
- GIVEN a goal that says what reaching it does
- WHEN it is reached by an interaction, an item used on a character, the character's trigger in a conversation or by its item without the AI, a conversation's goal, a cutscene, or its last child
- THEN the same effects run, once, in each case

#### Scenario: A line before it
- WHEN the effect before the one that reaches the goal is a line, and reaching the goal says lines too
- THEN the line before is held up for its time first, and each of the goal's lines after it

#### Scenario: Leaving a conversation
- WHEN reaching the goal in a conversation takes the player to another room
- THEN the conversation ends, the character's later triggers are refused while the goal's lines are held up, and the room changes

### Requirement: The goals panel
The game SHALL show the current act's shown goals still to reach as an indented tree in the act's order, with no trace of a hidden goal not yet added, and SHALL announce each goal added and reached. A goal reached SHALL be shown ticked for a moment (about 2.5 seconds) and then fade out of the panel, its children with it.

#### Scenario: A goal tree that grows
- GIVEN an act with a hidden parent holding three hidden children
- WHEN the player plays it
- THEN the panel shows nothing of them until they are added, then shows them as an indented tree
- AND WHEN the three children are reached
- THEN the parent is reached, folds into one ticked line, and one announcement names it
- AND a moment later that line fades out of the panel

#### Scenario: The same announcement once
- GIVEN goals of the same name in two acts, as the acts before Act 1 have
- WHEN the second one is added or reached after the first
- THEN its announcement is not shown again: the same message is announced once in a session

#### Scenario: An act that ends at once
- GIVEN an act with a single goal
- WHEN an effect reaches it and the next act starts
- THEN the panel shows the finished act with its goal ticked for a moment
- AND then the next act's goals take its place

### Requirement: Folding the goals panel
The goals panel SHALL fold into its header, which shows the goal to work on now with its icon and how many are still to reach, and which opens and folds the panel. The goal to work on now is, of the shown goals still to reach with none still to reach under them, the nearest that isn't blocked (something can be done for it now), or the first when all are. The player's choice SHALL be kept in the browser; with none kept the panel SHALL start folded on a touch screen and open with a mouse.

#### Scenario: Folding and keeping it folded
- GIVEN a game played with a mouse and no choice kept
- WHEN the player presses the goals panel's header
- THEN the panel folds to its header, and it is still folded after reloading the page

#### Scenario: The first goal is blocked
- GIVEN two goals still to reach, the first of which nothing can be done for yet
- WHEN something in the room can be done for the second
- THEN the header shows the second

### Requirement: The goals panel folds by itself
An open goals panel SHALL fold to its header by itself once about 8 seconds pass with nothing in it changing and neither the pointer nor the keyboard's focus on it, without changing the choice kept. A goal added or reached while it is open SHALL start that wait over.

#### Scenario: Left open
- GIVEN the goals panel open, and the pointer off it
- WHEN about 8 seconds pass
- THEN the panel folds to its header

#### Scenario: Read with the pointer on it
- GIVEN the goals panel open, and the pointer on it
- WHEN more than 8 seconds pass
- THEN the panel stays open, and folds about 8 seconds after the pointer leaves it

### Requirement: What a goal is about
A goal MAY have a `description` (schema 1.88): what it is about, in a sentence or two, in the cat's own words, never the solution. In the goals panel the player has opened from its header, a goal still to reach with a description SHALL show it under its name while the pointer or the keyboard's focus is on the name, and a click or tap on the name SHALL open it, or close it again. A panel open by itself SHALL let clicks through to the scene.

#### Scenario: Pointing at a goal
- GIVEN a goal with a description in the goals panel, opened from its header
- WHEN the player points at its name
- THEN its description shows under it

#### Scenario: Tapping a goal
- GIVEN a goal with a description in the goals panel
- WHEN the player clicks or taps its name
- THEN its description stays open under it until the name is clicked or tapped again

### Requirement: Thinking of what to do next
When the player has done nothing (no click, tap or key) for about 45 seconds of play, and nothing else goes on (no cutscene, chat, walk, prompt, board or line up), the cat SHALL think of the goal to work on now, the one the folded panel's header shows, as a thought over his head ("I should find a new string."). Each later thought SHALL wait twice as long, up to 3 minutes, until the player does something again.

#### Scenario: Standing about
- GIVEN the cat in a room with a goal to work on, and the player doing nothing
- WHEN about 45 seconds pass
- THEN the cat thinks of that goal, over his head

#### Scenario: Busy
- GIVEN the cat in a chat
- WHEN 45 seconds pass with no input
- THEN he thinks nothing

### Requirement: Goals seen while folded
While the goals panel is folded, a goal added or reached, or a musician joining or leaving the band, SHALL open it by itself long enough for a reached goal's tick and fade to be seen, and then fold it again, without changing the choice kept. Opened by itself, it SHALL show only what is new, with the goals that is under.

#### Scenario: A goal reached while folded
- GIVEN the goals panel folded
- WHEN a goal is reached
- THEN the panel opens with the goal ticked, and folds again once it has faded

#### Scenario: A goal reached by showing an item in a chat
- GIVEN the goals panel folded, and the cat in a chat
- WHEN he shows an item that reaches a goal, and the character's line for it is still to come
- THEN the panel stays as it was until that line is up
- AND then it opens with the goal ticked

#### Scenario: A goal the next act goes on with
- GIVEN Act 1's top goal "Become a star", and Act 2 opening with a top goal of the same name
- WHEN the first show under it ends Act 1
- THEN "Play my first show" is ticked and announced as complete
- AND "Become a star" is neither ticked nor announced as complete, and Act 2 shows it still to reach

### Requirement: Faces before goals
A conversation that starts SHALL fold an open goals panel, without changing the choice kept, and while one is up what is announced about goals SHALL stand at the foot of the scene, clear of the faces.

#### Scenario: A chat with the panel open
- GIVEN the goals panel open
- WHEN the player starts a chat
- THEN the panel folds to its header
- AND a goal added in the chat is announced at the foot of the scene

### Requirement: News in the goals panel
Something new the player gets SHALL show in the goals panel as a ticked line that fades as a reached goal does: an item going into the inventory ("Got: Map"), and a place coming onto the map ("New on the map: The Three Crows"). The bag SHALL glow with it, and for the map the item that opens it is marked new in the bag until the panel next closes. At most three such lines SHALL show at once, and the same news only once.

#### Scenario: Getting the map, and a place on it
- WHEN the cat takes a free map and the cop marks The Three Crows on it
- THEN the goals panel shows "Got: Map", then "New on the map: The Three Crows", each ticked for a moment
- AND the bag glows, and the map is marked new in it

### Requirement: Calling out something new
An `announce` effect SHALL call out a button with its text for a few seconds: the bag ("bag"), the goals panel's header ("goals") or a world's button (its id). The button SHALL flash while the call-out is up, and a new call-out SHALL take the place of one already up.

#### Scenario: The dream opens
- WHEN the cat steadies himself in the bathroom and the dream unlocks
- THEN the Dream button flashes with the call-out "Now you can dream!"

### Requirement: The band
The game SHALL keep a band with no fixed line-up: content lists the instruments, and what each character plays, with a skill from 1 to 5 and the stats it raises. A `join` effect SHALL put a character in the band on an instrument they play, and a `leave` SHALL take them out; what a member raises SHALL count in the stats only while they are in it. The band SHALL be saved, and the goals panel SHALL list who plays what, at what skill.

#### Scenario: A musician joins
- WHEN a musician joins the band on an instrument they play
- THEN they are in the band on it, and the stats it raises go up by its amounts
- AND the goals panel lists them on that instrument, at their skill on it

#### Scenario: A member leaves
- WHEN a member leaves the band
- THEN they are no longer in it, and what they raised is taken back off the stats

#### Scenario: A join on an instrument the character doesn't play
- WHEN content has a character join on an instrument they don't play
- THEN the content check names the field and refuses it

#### Scenario: The band is saved
- WHEN a game with a band is saved and resumed
- THEN the same members play the same instruments, and the stats are as they were

### Requirement: How the band is doing, in words
A line that asks for the band's critique (`{bandCritique:nina}` or `{bandCritique:pano}`) SHALL say in Nina's or Mr P. Ano's words what goes well in the band and what doesn't: who shines, struggles or is unhappy, what is missing. The AI SHALL be told such notes for Nina only once Nina agrees to watch rehearsals or lend the basement, and for Mr P. Ano only once the band has practised. None SHALL give a stat's number. In a game with weeks, the goals panel SHALL mark an unhappy member "restless".

#### Scenario: A rehearsal with someone on the wrong instrument
- GIVEN a band member on an instrument they play badly
- WHEN the band rehearses with Mr P. Ano
- THEN he says who isn't pulling their weight, with no number in it

#### Scenario: An unhappy member
- WHEN a band member becomes unhappy
- THEN their line in the goals panel says "restless"

#### Scenario: Talking to Mr P. Ano before any practice
- GIVEN a band that has not practised yet
- WHEN the player talks to Mr P. Ano
- THEN the AI is told no notes on how the band is doing

### Requirement: An instrument's stage loop
An instrument MAY name the stage loop it is played with (`clip`, schema 1.37): `strum`, `sing`, `drum`, `keys`, `trumpet`, `bass`, `tambourine` or `bongos`, which a band member placed in the pose `play` plays (scenes spec, "Playing on stage"). The content check SHALL refuse any other.

#### Scenario: An instrument's stage loop that isn't known
- WHEN content gives an instrument a `clip` that isn't one of the stage loops
- THEN the content check names the field and refuses it

### Requirement: Watches
The story SHALL be able to make things happen by themselves, as content data (`content/watches.json`): once a watch's conditions come to hold after a change, its effects SHALL run after whatever is playing ends, once a game unless it repeats. A band member SHALL be able to have terms (`stays`): once they stop holding, the member leaves the band and their `onQuit` runs. Loading a game SHALL set nothing off.

#### Scenario: Something happens by itself
- GIVEN a watch for the player's fame reaching 3
- WHEN a look raises the fame to 3
- THEN the look's line is said, and then the watch's

#### Scenario: A band member quits
- GIVEN a band member who stays while the player's fame is 2 or more
- WHEN the fame drops below 2
- THEN the member leaves the band and their `onQuit` line is said

#### Scenario: A loaded game sets nothing off
- GIVEN a save in which a watch's conditions already hold
- WHEN the game is loaded and played on
- THEN the watch does not run

### Requirement: A run sets things off
A watch MAY wait for `ran` (schema 1.105): the player ran, by a double click or tap on the floor or by Shift with the arrow keys, at least 1 m in the room it names, wherever he ran to, and however he turned or slowed on the way. It SHALL hold only as the run ends, in rooms whose floor is in metres, and only a watch may ask it. A watch with several lines SHALL hold each up while it is read.

#### Scenario: Running in a room
- GIVEN a watch for the player running in the coach station
- WHEN the player double-clicks the floor or a character and runs there
- THEN the watch runs once he stops, but not when he walks there or runs only a step or two

#### Scenario: Running to a hotspot
- GIVEN a watch that plays once, for the player running in the coach station
- WHEN the player runs to a character
- THEN the watch plays and the conversation does not open, and running to the character again opens it

### Requirement: Shortcuts to fame
Act 2 SHALL have four puzzles that each raise one of the four things the charts score by a lot, at once: the Boss's jacket (looks), the Baa-nksy portrait (online presence), the Long Lunch (music quality, and some online presence) and the complaints wall (lyrics). Each SHALL be optional, pay once, and never show in the goals list; the slow climb SHALL be enough without them. Each SHALL be solvable without the AI, and a wrong try SHALL only cost time.

#### Scenario: The Boss's jacket
- GIVEN the player has asked Bruce Sproutsteen whose jacket is over his arm
- WHEN the player runs anywhere in the coach station while he watches
- THEN Bruce gives him the jacket, the player wears it, and his looks rise

#### Scenario: The lookout sends the cop the wrong way
- GIVEN the player is Baa-nksy's lookout in the back alley
- WHEN he asks the beet cop the way
- THEN the cop goes, and the next morning the wall shows the player instead of the sheep, with a crowd taking photos

#### Scenario: The lookout gives Baa-nksy away
- GIVEN the player is Baa-nksy's lookout in the back alley
- WHEN he answers the beet cop anything else
- THEN Baa-nksy runs, and is back the next day for another try

#### Scenario: The Long Lunch
- GIVEN the player showed Kim Kar-dachshund the flyer for Gordon's hot dog
- WHEN the band rehearses in the basement
- THEN she comes down from her lunch and films it, once

#### Scenario: The complaints make a verse
- GIVEN the notes on the lobby wall
- WHEN the player puts the three that complain about each other in order
- THEN he sings them as a verse and his lyrics rise; in any other order he sings what he picked and may try again

### Requirement: Band conditions
The `inBand`, `bandHas` (someone on the instrument, at a skill or better when one is given) and `bandSize` (at least, at most, or both; the protagonist not counted) conditions SHALL read the band.

#### Scenario: Conditions read the band
- WHEN the band has two members, one on drums at skill 3
- THEN a size of at least 2 holds, and drums at skill 3 holds, but drums at skill 4 does not

### Requirement: Naming the band
The player SHALL be able to name and rename the band by clicking the `[BAND NAME]` banner on the feed or via a `nameBand` effect (schema 1.50). Input SHALL be trimmed, 1 to 24 characters of letters, digits, spaces and basic punctuation, rejecting empty values, and SHALL be saved in `bandName`. A `{ "bandNamed": true }` condition (and its `not`) SHALL test whether the band is named.

#### Scenario: Naming and renaming on the feed
- GIVEN the player is on the band's online feed with no band name set
- WHEN the player clicks the `[BAND NAME]` banner and enters a valid name
- THEN `bandName` is saved, `{ "bandNamed": true }` holds, and the player may rename the band later

#### Scenario: Rejecting invalid band names
- GIVEN the band-name prompt is open
- WHEN the player submits empty text, whitespace only, more than 24 characters, or disallowed symbols
- THEN the prompt rejects the input and leaves `bandName` unchanged

#### Scenario: A name already on the chart
- GIVEN the band-name prompt is open
- WHEN the player submits "The Beetles"
- THEN the prompt says that they are taken and leaves `bandName` unchanged

#### Scenario: Band name survives a reload
- WHEN a game with `bandName` set is saved and resumed
- THEN `bandName` is kept and `{ "bandNamed": true }` holds

### Requirement: Band name substitution and context
`{band}` in spoken lines, notices, news and feed text SHALL be replaced with `bandName`, falling back to "the band" while unnamed. The feed's `band-name` banner SHALL use `{band}` substitution (showing "the band" until named, never the literal `[BAND NAME]`), and its `follower-sub` sign SHALL show the live follower count (schema 1.56). When set, `bandName` SHALL be included in AI chat prompts.

#### Scenario: Substituting {band} before and after naming
- GIVEN content text containing `{band}`
- WHEN the band is unnamed
- THEN `{band}` reads as "the band", the feed banner shows "the band", and the subtitle shows the live follower count
- AND WHEN the player names the band
- THEN `{band}` reads as the chosen name and the feed banner shows it

#### Scenario: AI chat context receives the band name
- GIVEN the player has named the band
- WHEN a character chat prompt is built on the backend
- THEN the prompt includes the band's name and substitutes `{band}` in sheet lines

### Requirement: Conditions
A `talked` condition SHALL hold once the player has talked with the character (a conversation, a cutscene's chat, a trigger fired by them). An `any` condition SHALL hold when at least one of its conditions holds; an empty `any` is refused. Both SHALL hold the same in the game and in the backend.

#### Scenario: Gated on talking to a character
- GIVEN a hotspot gated on `talked` for a character
- WHEN the player has only seen the character in the room
- THEN the hotspot does not open
- AND WHEN the player talks with the character
- THEN the condition holds and the hotspot opens

#### Scenario: Matching any of several conditions
- GIVEN a trigger gated on `any` of two item conditions
- WHEN the player holds either item
- THEN the condition holds and the trigger can fire
- AND WHEN the player holds neither item
- THEN the condition does not hold

#### Scenario: An empty any is refused
- WHEN content writes an `any` condition with an empty list
- THEN the content check refuses it

#### Scenario: Starting an act having talked to a character
- GIVEN an act whose `startWith` includes a `talked` condition
- WHEN a game starts in that act
- THEN the character counts as talked to and the condition holds

### Requirement: Facts the player finds out
A knowledge item that answers no question or goal SHALL be a fact the player finds out by himself: it needs no `line`, no character offers it, a `learn` effect gives it, and the `known` condition holds for it from then on, in the save too. Any knowledge item MAY list `mentions`, the words that give it away, so that content using them can be checked against when the fact is known.

#### Scenario: Finding something out
- WHEN the player does something whose effects learn a fact, and a hotspot's `names` hold only once that fact is known
- THEN the hotspot goes by its own name before, and by the name for the known fact after

### Requirement: A name is a fact
A `named` condition SHALL hold for a character once the player knows its name: it has no `stranger` description, or a line he heard said its name. Like a fact, a name is obtained, so content that uses it can hold on it.

#### Scenario: Holding on a name
- WHEN a character has a `stranger` description and the player has not heard its name
- THEN a `named` condition for it does not hold
- AND once a line the player hears says its name, the condition holds

### Requirement: Story steps
The game SHALL count story steps (actions taken) and remember at which step each flag was set, each character talked with and each goal shown, and the value then of each counter stat, week and day. An `ago` condition SHALL hold once that happened at least the given number of steps ago, counted in actions, in weeks (`of: week`), in days (`of: day`), or on the named counter stat.

#### Scenario: Neglected after story steps
- GIVEN a watch whose condition checks a band member was last talked with at least 10 story steps ago
- WHEN the player takes 9 other actions after talking to the member
- THEN the watch does not fire
- AND WHEN the player takes the 10th action
- THEN the watch fires
- AND talking to the member again resets the count

#### Scenario: Counting on a counter stat
- GIVEN a condition checking that a flag was set at least 3 steps ago on the `gigs` stat
- WHEN other actions happen without raising `gigs`
- THEN the condition does not hold
- AND WHEN `gigs` has risen by 3 since the flag was set
- THEN the condition holds

#### Scenario: Story steps survive a reload
- WHEN a game with story steps and stamps is saved and resumed
- THEN the step count and stamps are kept

### Requirement: Weeks
From a set act or flag, the game SHALL run in weeks of a set number of actions, each closed by a show. Closing a week SHALL run the week's results: effects chosen for that week, saved with the game before they are shown so a reload does not change them, then the week's news. The act SHALL go on, week after week, until its goal.

#### Scenario: Completing a week with a show
- GIVEN weeks of 6 actions starting in Act 2
- WHEN the player takes 6 actions
- THEN the show is due and the game nudges the player to play it
- AND WHEN the player plays the show
- THEN the week closes, the week's results run once and are saved before the news is shown, and the week number rises

#### Scenario: Playing a show early
- GIVEN a week with actions still remaining
- WHEN the player plays the show
- THEN the week closes and the week number rises

#### Scenario: Reloading after a week closes
- WHEN the player reloads after a week's results have been saved
- THEN the results' effects are not run again and the same week's news is kept

### Requirement: Days in a week
When `content/weeks.json` sets `unit` to `"days"` (schema 1.51; default `"steps"`), only `endDay` effects SHALL advance the week toward its show. Wandering, looking and chatting SHALL NOT burn days. Both `startDay` and `endDay` SHALL respect `weeks.from` and `weeks.until` gates, doing nothing before `from` or after `until`.

#### Scenario: Six day actions make the show due while chatting does not
- GIVEN weeks with `unit: "days"` and `actions: 6`
- WHEN the player wanders, looks and chats freely without triggering `endDay`
- THEN the week's remaining days do not decrease
- AND WHEN the player completes 6 interactions or outcomes with `endDay`
- THEN the show becomes due and playing the show closes the week
- AND once its news is dismissed the show night ends as a day does, and the next week starts the next morning with all 6 days

#### Scenario: Respecting from and until gates
- GIVEN weeks gated by `from` and `until`
- WHEN `startDay` or `endDay` runs before `from` holds or after `until` holds
- THEN the day counter does not advance and no sleep sequence plays

### Requirement: Day-end sequence and first sleep
An `endDay` effect SHALL run after its reaction (or open conversation) finishes, increment `day`, and play `weeks.day`. A `startDay` effect SHALL run `startWith` and sleep to begin day 1 without counting toward the week. Only one day action SHALL run per day: while a day end is pending (`dayOver`) or the show is due (`showNight`), triggers, deals and interactions with `endDay` SHALL be unavailable and `endDay` SHALL do nothing.

#### Scenario: First sleep begins day 1
- GIVEN Act 2 weeks configured with `weeks.day`
- WHEN the opening chat ends with `startDay`
- THEN `startWith`, the sleep transition and morning reactions play, `day` becomes 1, and 0 days of the week are used

#### Scenario: Day action plays day-end sequence after its reaction
- GIVEN a hotspot or deal outcome with `endDay`
- WHEN the player triggers it
- THEN the reaction's own effects finish first, `day` increments, and `endLine`, `onEnd`, fade out, sleep move, fade in and morning reactions play

#### Scenario: Only one day action runs per day and none on show night
- GIVEN two deals or triggers whose effects include `endDay`
- WHEN the first fires in a conversation so a day end is pending
- THEN `{ dayOver: true }` holds and the second is refused without applying its effects
- AND WHEN the week's days are used up so the show is due
- THEN `endDay` actions are unavailable and `endDay` does nothing until the show closes the week

#### Scenario: Waking in bed
- GIVEN `weeks.day.sleep` names a seat of its room to sleep on (`lie`, schema 1.96)
- WHEN a day ends, or the first sleep begins day 1
- THEN the view fades in on the player lying on that seat, and they get up, walk to the sleep spot and stand there before the morning reactions play

### Requirement: The eve before show night
When `weeks.day.eve` names a room (schema 1.72), the day whose end brings show night SHALL end there, not in sleep: after `endLine` the view fades to the eve's room and its `onArrive` reactions run, with `day` unchanged and `{ dayOver: true }` holding, until a `{ sleep: true }` effect lets the day end as any other does, without `endLine` again. Elsewhere `sleep` SHALL do nothing. The eve SHALL survive save and load.

#### Scenario: The last day of the week ends at the bar
- GIVEN Act 2 weeks of six days with `weeks.day.eve` in the pub and an `onArrive` that sets a flag
- WHEN the sixth day's big action ends the day
- THEN `endLine` is said, the player is in the pub with the flag set, `day` is still six, `{ dayOver: true }` holds and show night is not yet due
- AND the eve waits however long the player plays it

#### Scenario: Sleep ends the eve
- GIVEN the player on the eve
- WHEN an interaction's effects include `sleep`
- THEN once it finishes, `onEnd` plays, the player wakes in the sleep room on day seven and `{ showNight: true }` holds

#### Scenario: Ordinary days and other sleeps
- GIVEN `weeks.day.eve`
- WHEN any day but the week's last ends
- THEN it ends in sleep as before
- AND a `sleep` effect when no eve is being played does nothing

### Requirement: Show night
A `{ showNight: true }` condition (schema 1.51) SHALL hold in both engine and backend once the week's actions or days are used up and the show is due (`weekActionsLeft === 0`), until the show closes the week. Characters gated on `showNight` SHALL be absent on ordinary days and placed on show night, while the show hotspot remains usable.

#### Scenario: Holding Pen crowd appears only on show night
- GIVEN a Holding Pen character with `presentWhen: [{ showNight: true }]` and a show hotspot
- WHEN it is an ordinary day with days remaining in the week
- THEN the character is not placed in the room
- AND WHEN the week's days are used up so the show is due
- THEN `{ showNight: true }` holds, the character is placed, and the show hotspot stays usable until it closes the week

### Requirement: Day conditions and HUD
A `day` condition (`atLeast`, `atMost`, or both), `dayOver`, and `ago` with `of: "day"` SHALL evaluate the same way in engine and backend. Day state (`day`, `weekStartDay`, pending day transitions and stamps) SHALL survive save and load. When `weeks.unit` is `"days"`, the HUD SHALL show the current day of the week alongside remaining days, or show due.

#### Scenario: Day conditions and ago of day
- GIVEN a flag set on day 1
- WHEN `endDay` runs twice so `day` reaches 3
- THEN `{ day: { atLeast: 3 } }` and `{ ago: { flag }, steps: 2, of: "day" }` both hold in engine and backend

#### Scenario: Day state survives save and load
- WHEN a game mid-week with `day`, `weekStartDay` and stamps is saved and loaded
- THEN the day count, remaining days in the week and `ago` stamps are preserved

### Requirement: The week director
At each week's results the game SHALL offer the director only the moves its rules allow (members leaving or joining, the rival poaching an unhappy member while ahead on the chart, and small score swings) and SHALL apply only legal moves within the bounds, saved with the game so a reload gives the same result. Without the AI a seeded random pick SHALL choose from the same moves and bounds.

#### Scenario: Illegal moves are dropped and legal ones applied
- GIVEN a director proposing an illegal move (poaching a happy member, joining an ineligible musician, or a score swing over the bound) alongside a legal move
- WHEN the engine validates the proposal
- THEN the illegal move is dropped and only the legal move is applied

#### Scenario: Malformed or unavailable director falls back deterministically
- GIVEN the director is offline or returns malformed output
- WHEN the week closes
- THEN the seeded random fallback chooses legal moves within the same bounds and writes canned news
- AND the same game seed and week always produce the same fallback result

#### Scenario: A new member settles in
- GIVEN a musician joined the band less than two days ago (when weeks count days)
- WHEN the week director's moves are gathered
- THEN that member counts as happy, whatever their terms or the chart, and can neither leave nor be poached
- AND once settled, neglect counts days without talking to them, not conversations
- AND a member who left is not brought back by the director for two days, and content can gate a rejoin on the `left-<id>` flag the director sets

### Requirement: Act 1: the first show
Act 1 SHALL end with the cat's first show, which he gets to play once the three crows of The Three Crows all agree to let him perform, each for its own condition. Its goals SHALL be a tree that grows as the cat learns what he has to do.

#### Scenario: Act 1's goals
- WHEN the cat walks into the pub
- THEN Act 1 shows arriving in Punland and going there reached, and becoming a star: getting a slot to play there, with talking to the three crows under it
- AND playing the first show is not shown until getting a slot to play is reached
- AND WHEN a crow first tells him that all three must agree
- THEN that is reached and a goal per crow is added under it: convincing Sheryl Caw, Edgar Allan Caw and Russell Caw
- AND each crow's condition shows only once that crow asks for it, in a conversation once the cat asks to play, or when shown his guitar: fixing the guitar (Sheryl Caw), a song of his own (Edgar Allan Caw), proving he lives here (Russell Caw)
- AND fixing the guitar shows getting it mended at the music shop under it only once the cat has talked to the shopkeeper, and finding a new string once the cat knows he needs one
- AND proving he lives here shows getting the approval of a long-standing Punlander with it, renting a room once the Mayor asks for his key, and getting a job once he learns he needs one or the bartender offers him her trial, with the trial's chores under it once she has offered it
- AND bringing Sheryl Caw the working guitar shows once the guitar is fixed
- AND there is no open mic or late slot goal

#### Scenario: A working guitar
- GIVEN the dog bought the last string at the music shop
- WHEN the cat leaves his broken guitar with Mr P. Ano, the shop's owner, for a repair ticket, and Mr P. Ano says it needs a string
- AND the cat takes a hair of the Mayor's mane from her hairbrush and hands it to Mr P. Ano
- THEN Mr P. Ano strings the guitar with her hair, and keeps it until he is paid twenty
- AND WHEN the cat pays him, out of his own money or the money the chef gave him for ingredients
- THEN Mr P. Ano hands the guitar back: he has a working guitar, and the guitar is fixed
- AND WHEN he shows it to the first crow
- THEN that crow agrees, and convincing her is reached

#### Scenario: The guitar and the hair together
- GIVEN the cat has the Mayor's hair and his broken guitar
- WHEN he hands both to Mr P. Ano
- THEN Mr P. Ano strings the guitar with her hair there and then, and hands it back, fixed, once he is paid
- AND the cat can't string it himself: with the hair used on the broken guitar, he says he would only make a knot of it

#### Scenario: A song of his own
- GIVEN the second crow has asked the cat for an original song
- WHEN the cat plays him one
- THEN that crow agrees, and convincing him is reached
- AND once the Song Master has taught the cat his song, he stops answering his intercom
- AND WHEN all three crows have agreed and the cat hears the dog sing the Song Master's song on the Holding Pen's stage
- THEN he can't play that song now: he runs to the bathroom, the dream world opens there, and in it he writes the song he plays at his first show

#### Scenario: Someone who lives here
- WHEN the third crow is asked
- THEN he won't vouch for the cat without the approval of a long-standing Punlander
- AND WHEN the cat asks the Mayor for hers
- THEN she wants to see the key to a flat of his own first
- AND WHEN he has done the bartender's trial chores and she has hired him
- THEN the landlord, who only lets to folk with a job, rents him a room and gives him its key
- AND WHEN he shows the Mayor the key
- THEN she gives him her official approval
- AND WHEN he shows the third crow the Mayor's approval
- THEN that crow agrees, and convincing him is reached

#### Scenario: The first show
- WHEN all three crows have agreed and the cat plays the song he wrote in the dream on the Holding Pen's stage
- THEN Act 1 ends with that first show and Act 2 starts
- AND whichever crow agrees last, and however (shown the item, in a conversation, or by the conversation's offer), "All three crows agree" is said once and the cat goes down to the Holding Pen for it

### Requirement: Story as content
Rooms, hotspots, items, characters, puzzles, cutscenes and acts SHALL be defined as content data, so story can be added or changed without changing game code.

#### Scenario: Adding a puzzle
- WHEN a new puzzle is added to the content data
- THEN it is playable without code changes
