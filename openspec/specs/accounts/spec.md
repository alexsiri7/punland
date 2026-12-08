# accounts

## Purpose

Who is playing: every player signs in with Google before playing, so saves follow the Google account across devices, and spending and storage can be limited per person. The dev site is for Annie's collaborators only.

## Requirements

### Requirement: Sign-in to play
The game SHALL ask the player to sign in with Google before anything can be played, on the production site, in the Android app, and on the dev site alike. The game SHALL key the player's save and conversations to the Google account's stable id (`sub`), never to its email, and SHALL store neither the email nor the name. While sign-in is not set up, the game SHALL say so instead of offering anything to play.

#### Scenario: Signing in
- WHEN a player opens the game and signs in with Google
- THEN the title screen offers New game, and Continue when the account has a saved game, and shows who is signed in

#### Scenario: Not signed in
- WHEN a player opens the game without signing in
- THEN the title screen offers only "Sign in with Google", and no game can be started

#### Scenario: The same save on another device
- WHEN a player signs in with the same Google account on another device
- THEN Continue resumes the game saved on the first

#### Scenario: Sign-in not set up
- WHEN the backend has no Google client id
- THEN the title screen says sign-in isn't set up yet, and offers nothing to play

### Requirement: Sign-in in the Android app
In the Android app, the game SHALL sign in natively via Android Credential Manager using the backend's web client id and a nonce, and exchange the ID token at `POST /auth/google/idtoken` for a production session (`site=prod`). The backend SHALL verify the ID token and allow `https://localhost` for production sessions only, never as the dev site.

#### Scenario: Signing in from the Android app
- WHEN a player signs in with Google inside the Android app with a valid ID token and matching nonce
- THEN the backend returns a production session (`site=prod`) for that Google account, sharing saves with the production site

#### Scenario: Invalid ID token refused
- WHEN `POST /auth/google/idtoken` receives a token with the wrong audience, wrong nonce, expired timestamp or invalid signature
- THEN the backend refuses the request with 401 and issues no session

### Requirement: Signing out
The game SHALL let a signed-in player sign out from the title screen; this browser then keeps none of that account's game.

#### Scenario: Signing out
- WHEN a signed-in player signs out
- THEN the title screen asks to sign in again

### Requirement: Bringing a game from before sign-in
On a player's first sign-in in a browser that holds a game played before sign-in existed, the game SHALL offer to bring that game into the account, saying when it would replace a game the account already has. Declining keeps the old game in the browser.

#### Scenario: Importing the old game
- WHEN a player with a game saved before sign-in signs in for the first time and accepts the offer
- THEN Continue resumes that game, and the characters remember their conversations

### Requirement: Dev site for collaborators
The dev site SHALL let only the Google accounts on Annie's list of collaborators (its ALLOWED_EMAILS, asked of Annie, not copied) sign in. Anyone else SHALL see a polite page saying dev access is for collaborators. The dev site's sessions and saves SHALL be its own, apart from the production site's.

#### Scenario: A collaborator on the dev site
- WHEN a Google account on Annie's list signs in on the dev site
- THEN the title screen offers the game

#### Scenario: Someone else on the dev site
- WHEN a Google account not on Annie's list signs in on the dev site
- THEN the page says dev access is for collaborators, and nothing can be played

### Requirement: Limits per account
The backend SHALL limit each Google account's AI dialogue turns a day, save writes a minute, save size and save slots, on top of the limits per client address and the day's model budget for everyone; each is set by an environment variable.

#### Scenario: Too many saves in a minute
- WHEN one account writes its save faster than its limit allows, from any number of addresses
- THEN the backend refuses the extra writes, and the copy in the browser keeps the game
