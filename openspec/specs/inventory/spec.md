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
- THEN that other item is selected instead

### Requirement: Starting inventory
A new game SHALL start with the broken guitar in the inventory.

#### Scenario: New game
- WHEN a new game starts
- THEN the inventory contains the broken guitar
