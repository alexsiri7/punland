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
- THEN that use happens (the Mayor's hair on the broken guitar: the cat says the music shop could mend it)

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

### Requirement: The bag
The inventory SHALL be a bag button on the UI bar, showing how many items are carried, that opens a panel of the items over the scene, each with its name, and closes it. A click or tap outside the open panel, its close button and Escape SHALL close it too, and that click SHALL do nothing else. On a phone held sideways the bag, the items and the panel's buttons SHALL be at least 44 px each way.

#### Scenario: Opening and closing the bag
- WHEN the player presses the bag
- THEN the panel opens with the items carried
- AND WHEN the player presses the bag again, clicks outside the panel, presses its close button or presses Escape
- THEN it closes, and a click outside does not walk

### Requirement: Holding an item
Picking an item in the inventory panel SHALL use it as before and close the panel. An item held, waiting to be used on a hotspot or a character, SHALL show by the bag with a button that puts it away.

#### Scenario: Holding an item
- WHEN the player picks an item in the panel that waits to be used
- THEN the panel closes and the item shows by the bag, held
- AND WHEN the player puts it away there
- THEN nothing is held

### Requirement: Starting inventory
A new game SHALL start with the broken guitar in the inventory.

#### Scenario: New game
- WHEN a new game starts
- THEN the inventory contains the broken guitar
