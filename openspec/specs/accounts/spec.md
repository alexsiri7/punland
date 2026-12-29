# accounts

## Purpose

Who is playing: every player signs in with Google before playing, so saves follow the Google account across devices, and spending and storage can be limited per person. The dev site is for Annie's collaborators only.

## Requirements

### Requirement: Sign-in to play
The game SHALL ask the player to sign in with Google before anything can be played, on the production site, in the Android app, and on the dev site alike. The backend SHALL key the player's save and conversations to the Google account's stable id (`sub`), never to its email, and SHALL store neither the email nor the name; the browser MAY keep both with its own session, to show who is signed in. While sign-in is not set up, the game SHALL say so instead of offering anything to play.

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
In the Android app, the game SHALL sign in natively via Android Credential Manager and exchange the ID token at `POST /auth/google/idtoken`. The backend SHALL verify the ID token and allow `https://localhost` for production sessions (`site=prod`) only. For dev origins such as the dev Android app (`https://punland-dev-app.interstellarai.net`), it SHALL check Annie's collaborator allow-list and issue a dev session (`site=dev`).

#### Scenario: Signing in from the Android app
- WHEN a player signs in with Google inside the production Android app (`https://localhost`) with a valid ID token and matching nonce
- THEN the backend returns a production session (`site=prod`) for that Google account, sharing saves with the production site

#### Scenario: Signing in from the dev Android app
- WHEN a collaborator signs in with Google inside the dev Android app (`https://punland-dev-app.interstellarai.net`) with a valid ID token and matching nonce
- THEN the backend checks Annie's collaborator allow-list and returns a dev session (`site=dev`) whose saves stay apart from production and which can call dev-only routes
- AND a non-collaborator signing in from `https://punland-dev-app.interstellarai.net` is refused with 403 `dev-collaborators-only`

#### Scenario: Invalid ID token refused
- WHEN `POST /auth/google/idtoken` receives a token with the wrong audience, wrong nonce, expired timestamp or invalid signature
- THEN the backend refuses the request with 401 and issues no session

### Requirement: Only the Android app's own tokens
At `POST /auth/google/idtoken` the backend SHALL refuse an ID token that Google did not issue to an Android app: one whose `azp` is missing or is the web client.

#### Scenario: A token from a website sign-in refused
- WHEN `POST /auth/google/idtoken` receives a valid ID token that a website using the same Google client obtained, used or not
- THEN the backend refuses the request with 401 and issues no session

### Requirement: A Google sign-in works once
A Google sign-in SHALL give a session at `POST /auth/google/idtoken` at most once: the backend SHALL refuse an ID token whose sign-in it has already accepted there or at `POST /auth/google`, whether or not a session came of it, and one issued before the running backend could have been taking sign-ins.

#### Scenario: Used Google sign-in refused
- WHEN `POST /auth/google/idtoken` receives an ID token whose sign-in was already used, in the app or on the website, on any origin, or before the backend restarted
- THEN the backend refuses the request with 401 and issues no session
- AND a new sign-in by the same player succeeds, from a minute after the backend starts

### Requirement: Signing out
The game SHALL let a signed-in player sign out from the title screen; this browser then keeps none of that account's game.

#### Scenario: Signing out
- WHEN a signed-in player signs out
- THEN the title screen asks to sign in again

### Requirement: Bringing a game from before sign-in
On a player's first sign-in in a browser that holds a readable save played before sign-in existed, the game SHALL offer to bring that save into the account, saying when it would replace a game the account already has, or might because the account couldn't be checked. The backend SHALL keep no game from before sign-in, and SHALL NOT accept an old anonymous id as proof of whose a game is. Declining keeps the old game in the browser.

#### Scenario: Importing the old game
- WHEN a player with a readable game saved in the browser before sign-in signs in for the first time and accepts the offer
- THEN Continue resumes that game

#### Scenario: The account's save can't be checked
- WHEN the old game is offered and the check for the account's own save fails or gets no answer
- THEN the offer says that bringing the old game in replaces any game saved in the account

#### Scenario: The old game in the browser can't be read
- WHEN a player signs in for the first time in a browser whose copy of the old game is unreadable or holds only the old id
- THEN nothing is offered, and the browser's copy is left as it is

#### Scenario: Only the old id is left
- WHEN a request names an old anonymous id from before sign-in
- THEN it brings in, returns and deletes nothing of that game

### Requirement: The offer is for the account it was made to
Once the account has left this browser, or its data is deleted, answering an offer of the old game made before then SHALL bring nothing in, and SHALL load the title screen afresh.

#### Scenario: The account leaves while the offer waits
- WHEN the old game is offered, another tab signs the player out, signs in as someone else or deletes the player's data, and the player then answers the offer
- THEN nothing is sent or saved for any account, the old game stays in the browser, and the title screen loads afresh for whoever is signed in now

### Requirement: Dev site for collaborators
The dev site SHALL let only the Google accounts on Annie's list of collaborators (its ALLOWED_EMAILS, asked of Annie, not copied) sign in. Anyone else SHALL see a polite page saying dev access is for collaborators. The dev site's sessions and saves SHALL be its own, apart from the production site's.

#### Scenario: A collaborator on the dev site
- WHEN a Google account on Annie's list signs in on the dev site
- THEN the title screen offers the game

#### Scenario: Someone else on the dev site
- WHEN a Google account not on Annie's list signs in on the dev site
- THEN the page says dev access is for collaborators, and nothing can be played

### Requirement: How long a sign-in lasts
A sign-in's session SHALL last a set time, 168 hours unless the backend is configured otherwise, and SHALL be accepted only for the site it was issued for, dev or production. Once it is over, the title screen SHALL ask the player to sign in again, and a conversation SHALL say that they have been signed out.

#### Scenario: Coming back after the session is over
- WHEN a player opens the game after their session's time is over
- THEN the title screen asks them to sign in, and offers no game until they do

#### Scenario: The session ends during play
- WHEN a player talks to a character once their session is over
- THEN the panel says they have been signed out and to sign in again, and the game goes on

#### Scenario: A session for the other site
- WHEN a request from the dev site carries a production session, or the other way round
- THEN the backend refuses it with 401

### Requirement: Limits per account
The backend SHALL limit each Google account's AI dialogue turns a day, save writes a minute, save size and save slots, on top of the limits per client address and the day's model budget for everyone; each is set by an environment variable.

#### Scenario: Too many saves in a minute
- WHEN one account writes its save faster than its limit allows, from any number of addresses
- THEN the backend refuses the extra writes, and the copy in the browser keeps the game

#### Scenario: A deploy in the middle of the day
- GIVEN an account has used its AI dialogue turns for the day on the live site
- WHEN the backend restarts the same day
- THEN the account has no more turns until the UTC day ends

#### Scenario: Many addresses of one network
- WHEN requests come from different IPv6 addresses in the same /48 block
- THEN they count as one client address for the limits on requests, model calls and new players

### Requirement: Your data
A signed-in player SHALL be able to download a copy of everything the backend keeps under their account, and to delete it, whichever site or save slot it is from. The title screen, the Settings menu and the privacy page SHALL each lead there. A readable game from before sign-in found in this browser SHALL be included only when the player says so.

#### Scenario: Downloading my data
- WHEN a signed-in player downloads their data
- THEN they get one file with their saves, conversations, play events, feedback and usage counts from both sites, and nothing of another account's

#### Scenario: A game from before sign-in
- WHEN the browser holds a game from before sign-in and the player downloads or deletes their data
- THEN that game is included only if the player ticked it, and stays in the browser otherwise

### Requirement: Deleting your data
Deleting SHALL ask for confirmation first, and SHALL then sign the deleted account out of this browser and remove its copy of the save; someone else signed in since stays signed in. A game left open in this browser from before the deletion SHALL NOT save again, even after the player signs back in, and once the data is deleted the player SHALL be told to reload it. The day's usage counts SHALL stay until the UTC day ends, so deleting doesn't reset the limits per account.

#### Scenario: Deleting my data
- WHEN a signed-in player deletes their data and confirms it
- THEN their saves, conversations, play events and feedback are gone from the backend, this browser keeps no save of theirs, and the title screen asks to sign in again

#### Scenario: Changing my mind
- WHEN the player is asked to confirm the deletion and keeps their data
- THEN nothing is deleted, and they stay signed in

#### Scenario: Someone else signed in from another tab
- WHEN "Your data" is open for one account, another tab signs in as someone else, and the player then downloads or deletes the data
- THEN it is the data of the account it was opened for, and the other account's data, session and save in this browser are untouched

#### Scenario: A game still open in another tab
- WHEN a player deletes their data while a game of theirs is still open in another tab of the browser, and that game saves after they are signed out or someone else is signed in
- THEN the save is kept neither in the browser nor behind the backend, under either account, and nothing that game sends carries the new session

#### Scenario: Signing back in after deleting
- WHEN a player deletes their data while a game of theirs is still open in another tab, signs in again, and plays on in that tab
- THEN that game brings the deleted save back neither to the browser nor to the backend

#### Scenario: Deleting during a chat turn
- WHEN a player's data is deleted while a character is still answering them, or they start talking to a character while the deletion runs
- THEN that conversation is not kept once the answer is done

#### Scenario: Deleting doesn't reset the day's limits
- WHEN a player deletes their data after using some of the day's AI turns
- THEN the turns used that day still count

### Requirement: The privacy page
The site SHALL have a public privacy page, open without signing in. It SHALL describe the saves, conversations and usage counts the game stores, what stays on the device, what is sent to the AI, which services handle the data, how long saves and conversations are kept, and how to have data deleted. A player SHALL be able to ask for that at the contact address on the game's Google Play listing, and the operator SHALL delete their saves and conversations within 30 days of being asked.

#### Scenario: Reading the privacy page
- WHEN anyone opens the privacy page without signing in
- THEN it shows, with how to ask for one's data to be deleted and a link to Your data

#### Scenario: Asking for deletion
- WHEN a player asks at the contact address for their data to be deleted
- THEN their saves and conversations are deleted within 30 days
