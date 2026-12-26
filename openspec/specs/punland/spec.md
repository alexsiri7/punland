# Tune Story (working title)

## Purpose

Monkey Island-style point-and-click adventure game played in the browser. A cat in his mid-twenties from Literal Village, Paws Anka (a placeholder name chosen 2026-10-24 that may change), arrives in Punland, a city of animals and plants, to make it as a musician. AI-improvised dialogue, puzzles across three worlds (street, online, songwriting dream), four acts with the last act branching into different endings. Working title: Tune Story.

## Requirements

### Requirement: Playable in the browser
The game SHALL be playable in a desktop web browser at a public URL, with no install.

#### Scenario: Opening the game
- WHEN a player opens the game's URL in a desktop browser
- THEN a title screen is shown with the working title and a New game button

### Requirement: A browser that can't draw the game
Where the browser has no WebGL 2, the game SHALL say that it can't draw the game in 3D and why, in place of the room, never an empty screen.

#### Scenario: WebGL turned off
- WHEN a game is started in a browser with WebGL turned off or unavailable
- THEN a message says that this browser can't draw the game in 3D

### Requirement: Production is behind but always working
The production site SHALL only deploy a build whose game (its content, model registry and model files) holds together with the code it is built with: the build SHALL fail when the game's content or models don't validate, so the site stays on the last build that passed.

#### Scenario: Content the code can't play
- WHEN a commit's content names something the code or the models don't have
- THEN its build fails and the production site keeps the build before it

### Requirement: New game and continue
The title screen SHALL offer New game, and SHALL offer Continue when this browser has a saved game.

#### Scenario: Starting a new game
- WHEN the player chooses New game
- THEN the game starts with the Arrival, in the coach station

#### Scenario: Continuing
- GIVEN this browser has a saved game
- WHEN the player chooses Continue
- THEN the game resumes where the save left off

### Requirement: The Android app offers its updates
As the production Android app starts, the game SHALL ask Google Play for a newer version and, where there is one, offer "Update", which opens Play's update or its store page, and "Later", which puts the offer away until the next start. Where Play has none or can't be asked, nothing SHALL be offered. The dev app and the website SHALL never offer it.

#### Scenario: A newer version on Play
- WHEN the production app starts and Google Play has a newer version
- THEN the game offers to update, and "Update" opens Play's update

#### Scenario: Later
- WHEN the player picks "Later"
- THEN the offer goes, and comes again at the next start
