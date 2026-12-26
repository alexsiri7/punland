# telemetry

## Purpose

What players do, so the team can see where they get stuck, and a way for players to tell the team what they think. Both go to the game's own backend under the signed-in account's id, never its email, and neither ever gets in the way of playing.

## Requirements

### Requirement: Play events
While a game is played, the game SHALL send the backend play events in small batches: what happens in the game (rooms, acts, goals, items, conversations, the band) and each hotspot the player clicks or item they try, with what came of it. The backend SHALL keep each event under the signed-in account's id and SHALL prune events older than 180 days. A failed send SHALL never be shown to the player; the events wait and go later.

#### Scenario: Playing sends play events
- WHEN a signed-in player starts a new game, picks up an item and walks into another room
- THEN the backend keeps a start event, a pick-up event, the click on the item with what came of it, and the room entered, under the player's account

#### Scenario: Trying an item that does nothing
- WHEN the player uses an item on something that does not take it
- THEN the play event for the click names the hotspot and the item, and what came of it holds no progress

#### Scenario: Not signed in
- WHEN play events are sent without a signed-in session
- THEN the backend refuses them with 401 and keeps nothing

### Requirement: Active play and errors
Every minute of active play (the page shown and the player doing something), the game SHALL send a heartbeat naming the act, the room and the goals still open, so time spent stuck on a goal can be counted. Page errors SHALL be sent as play events too, by their type and where in the code they came from, never with their text, which can quote what the player typed.

#### Scenario: A minute of play
- WHEN the player plays for a minute with the page shown
- THEN a heartbeat names the act, the room and the open goals

#### Scenario: A page error
- WHEN an error whose text quotes what the player typed reaches the page
- THEN the play event names the error's type and where in the code it came from, and holds none of its text

### Requirement: Sharing play data is the player's choice
The Settings menu SHALL offer "Share play data", on unless the player turns it off. While it is off, the game SHALL send no play events. The choice SHALL be kept for the next visit.

#### Scenario: Turning sharing off
- WHEN the player unticks "Share play data" in Settings
- THEN no play events are sent from then on, also after a reload

### Requirement: Feedback
The Settings menu SHALL offer "Send feedback", which opens a report where the player writes a message. Unless the player unticks "Include where I am in the game", the report SHALL carry the act, the room, the open goals, the items carried, the player's recent actions and the save. The backend SHALL keep each report under the signed-in account's id, refuse an empty one, and accept at most 30 a day from one account. The report SHALL say when it was sent, and when it could not be.

#### Scenario: Sending feedback
- WHEN the player opens Send feedback in Settings, writes "I can't find the map" and sends it
- THEN the backend keeps the message with where the player is in the game, and the report thanks the player

#### Scenario: An empty report
- WHEN the player sends the report with nothing written
- THEN nothing is sent, and the report asks them to write something first

### Requirement: Bounded play data
The backend SHALL bound the play events and the feedback it keeps from all accounts together, each on its own, in a day and in total. Past a bound it SHALL drop new play events without telling the player, and refuse new feedback. Saves and conversations SHALL be unaffected. The backend SHALL prune feedback older than 365 days.

#### Scenario: Play event storage is full
- WHEN play events are sent while the backend holds as many as it keeps
- THEN the new events are dropped without an error, and a new player's save is still stored

#### Scenario: Feedback storage is full
- WHEN the player sends a report while the backend holds as much feedback as it keeps
- THEN the backend keeps nothing of it, and the report says it could not be sent

### Requirement: Reading playtests and where players get stuck
To a dev site session, or a holder of the read-only token, the backend SHALL give the dev site's recorded play sessions, listed or one at a time as text or JSON, and a report on either site's play over a number of days that ranks its goals by how much trouble players had with them: goals not reached, hints asked for, dead ends and time taken. It SHALL refuse anyone else.

#### Scenario: Ranking the goals
- GIVEN play events in which players reached one goal at once, and asked for hints on another they never reached
- WHEN a dev site session asks for the report
- THEN the second goal ranks above the first

#### Scenario: A production session
- WHEN a player's production session asks for the playtests or the report
- THEN the backend refuses it with 403

### Requirement: Taking the play log away
With dev mode on, the dev column SHALL offer to copy the play session's log, or download it, as Markdown: what the player did and what came of it, the chats' lines included, with the game, act, room and open goals.

#### Scenario: Copying the log
- WHEN dev mode is on and the player presses "Copy Log"
- THEN the clipboard holds the session's play so far as Markdown

#### Scenario: Downloading the log
- WHEN dev mode is on and the player presses "Save .md"
- THEN the browser downloads it as a Markdown file
