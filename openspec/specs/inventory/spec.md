# inventory

## Purpose

The items the cat carries and how they are used to solve puzzles.

## Requirements

### Requirement: Picking up items
The player SHALL be able to pick up items from rooms into the inventory.

#### Scenario: Picking up
- WHEN the player clicks an item that can be picked up
- THEN it disappears from the room and appears in the inventory

### Requirement: Using items
The player SHALL be able to use an inventory item on a hotspot or on another item in the inventory, and an item the story gives a use of its own (the map) on its own; the game MUST respond whether or not a use on a hotspot does anything.

#### Scenario: A use that works
- WHEN the player uses an item on a hotspot that accepts it
- THEN the puzzle step happens

#### Scenario: Using an item on another item
- WHEN the player uses an item on an inventory item that accepts it
- THEN that use happens (the Mayor's hair on the broken guitar: the cat says he would only make a knot of it)

#### Scenario: Using the map
- WHEN the player uses the map
- THEN the Map opens

#### Scenario: A use that does not work
- WHEN the player uses an item on a hotspot that does not accept it
- THEN the cat says something to show it does not work

#### Scenario: Two items that do not go together
- WHEN the player uses an item on an inventory item that does not accept it
- THEN that other item is selected instead, unless it has a use of its own (the map), which then happens

### Requirement: Items with a use of their own
An item with a use of its own (the map) SHALL be used on its own when clicked or tapped in the inventory panel, whatever is held, unless the held item has a use with it. It SHALL have a second button under it, "Use on…", that holds it to use on a hotspot or a character, at least 44 px each way on a phone held sideways. Picking the held item again SHALL put it away when no use of its own holds.

#### Scenario: Opening the map with a tap
- WHEN the player taps the map in the inventory panel on a touch screen, with the pub marked on it, whatever is held
- THEN the Map opens

#### Scenario: Handing the map over
- WHEN the player taps "Use on…" under the map in the inventory panel
- THEN the map is held, and tapping the beetroot cop hands it to him

### Requirement: The map within reach
While the cat carries the map, a Map button SHALL sit on the UI bar beside the bag, and pressing it or the M key SHALL use the map on its own, as picking it in the inventory panel does, whatever is held. The map SHALL stay in the inventory too. Where a world names its own map room, the button and the key SHALL instead open that room, and close it when already there, whether or not the cat carries the map, unless the story holds the player where they are.

#### Scenario: Opening the map from the bar
- GIVEN the cat carries the map, with The Three Crows marked on it
- WHEN the player presses the Map button beside the bag
- THEN the Map opens
- AND WHEN the player presses it again, or M
- THEN the Map closes, back where it was opened
- AND WHEN the player is back in a room and presses M
- THEN the Map opens

#### Scenario: Still in the bag
- WHEN the player opens the bag while the cat carries the map
- THEN the map is in it, with "Use on…" to hand it over

#### Scenario: A world with its own map room
- GIVEN the player is in a world that names its own map room, such as online, with or without the map
- WHEN the player presses the button, which reads "Phone" there, or M
- THEN that world's map room opens
- AND WHEN the player presses it again
- THEN it closes, back where it was opened

#### Scenario: Held by the story
- GIVEN the story holds the player in a room of such a world until they have done something there
- WHEN the player presses the button or M
- THEN they stay in the room, and a line says why

#### Scenario: No map yet
- WHEN the cat carries no map, in a world with no map room of its own
- THEN there is no Map button on the UI bar, and M does nothing

#### Scenario: The Map button on a phone
- WHEN the game is played on a phone held sideways and the cat carries the map
- THEN the Map button is at least 44 px each way, beside the bag

#### Scenario: Not while talking or typing
- WHEN a conversation is open, or the player is typing a reply
- THEN the Map button takes no input, and M types or does nothing

#### Scenario: A new place on the map
- WHEN a place comes onto the map
- THEN the Map button glows with the bag

### Requirement: The bag
The inventory SHALL be a bag button on the UI bar, showing how many items are carried, that opens a panel of the items over the scene, each with its name, and closes it. A click or tap outside the open panel, its close button and Escape SHALL close it too, and that click SHALL do nothing else. On a phone held sideways the bag, the items and the panel's buttons SHALL be at least 44 px each way.

#### Scenario: Opening and closing the bag
- WHEN the player presses the bag
- THEN the panel opens with the items carried
- AND WHEN the player presses the bag again, clicks outside the panel, presses its close button or presses Escape
- THEN it closes, and a click outside does not walk

### Requirement: Holding an item
Picking an item in the inventory panel SHALL use it as before and close the panel, unless the item is now held and can combine with another in the bag: then the panel SHALL stay open to pick the other. An item held, waiting to be used on a hotspot or a character, SHALL show by the bag with a button that puts it away.

#### Scenario: Holding an item
- WHEN the player picks an item in the panel that waits to be used and combines with nothing else in the bag
- THEN the panel closes and the item shows by the bag, held
- AND WHEN the player puts it away there
- THEN nothing is held

#### Scenario: Holding an item that combines with another
- GIVEN two items in the bag that can combine
- WHEN the player picks one of them in the panel
- THEN it is held and the panel stays open
- AND WHEN the player picks the other
- THEN the two are combined and the panel closes

### Requirement: Wearing an item
A `wear` effect SHALL put on an item the player carries (schema 1.36), and do nothing for one they don't carry; a `takeOff` effect SHALL take it off. An item that leaves the inventory, dropped or given away, SHALL come off with it. While it is worn, a `wearing` condition on it SHALL hold, each conversation turn's facts SHALL list it, and a save SHALL keep it.

#### Scenario: The disguise
- GIVEN the cat carries the cap and glasses
- WHEN an effect puts them on
- THEN a `wearing` condition on them holds, the next conversation turn says he wears them, and a saved game resumes with them on
- AND WHEN he gives them away
- THEN he no longer wears them

#### Scenario: Wearing what is not carried
- WHEN a `wear` effect names an item the cat doesn't carry
- THEN nothing is put on

#### Scenario: Wearing what the game lacks
- WHEN content wears, takes off or asks about wearing an item the game lacks
- THEN the content check names the file and the field, and the game does not start

### Requirement: Instant photos
An item MAY be an instant photo of a picture (its `photo`, a `.webp` under `pictures/`, schema 1.98). When one goes into the bag the game SHALL show it over the room as an instant print, developing, until the player puts it in the bag; the bag SHALL show its picture, and inspecting it SHALL show the print again.

#### Scenario: Starchy's photo of the paw print comes out as an instant print and goes into the bag
- GIVEN Act 3, in the Song Master's flat with Starchy
- WHEN the cat looks at the red puddle and Starchy's camera clicks
- THEN the print of the paw print is shown over the room
- AND WHEN the player puts it in the bag
- THEN the bag holds the photo, showing its picture

#### Scenario: A photo that isn't there
- WHEN an item's `photo` is not a `.webp` under `pictures/`, or no such file is under `public/`
- THEN the content check names the file and the field

### Requirement: Inspecting an item in 3D
Inspecting a carried item that is not an instant photo SHALL show its 3D model over the game, turning slowly by itself (not with reduced motion), which the player can turn by dragging it or with the arrow keys. Where the model can't be drawn, a still picture of the item SHALL show in its place. Close, Escape and a click outside it SHALL close it.

#### Scenario: Turning an item round
- WHEN the player inspects an item from the bag and drags it, or presses an arrow key
- THEN its 3D model turns that way

#### Scenario: No 3D
- WHEN the player inspects an item and its model can't be drawn
- THEN a still picture of the item is shown, with its name

### Requirement: Starting inventory
A new game SHALL start with the broken guitar in the inventory.

#### Scenario: New game
- WHEN a new game starts
- THEN the inventory contains the broken guitar
