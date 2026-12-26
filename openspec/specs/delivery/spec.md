# delivery

## Purpose

How the game gets from its sources to where it is played, by jobs that run on their own: the story from Annie, the nightly check of the AI's conversations, the Android app and the recorded videos. The website's own deploys are in the punland spec.

## Requirements

### Requirement: Story changes come from Annie by themselves
A change to the game in Annie SHALL reach the repository by itself: a job that runs every hour SHALL start a story sync when Annie's version of the game is one it has not handed on yet, and a daily sync SHALL put Annie's export in one pull request, opened or added to, that merges by itself only once the required checks pass. With nothing changed, there SHALL be no pull request.

#### Scenario: The story changed in Annie
- WHEN the hourly job finds a version of the game it has not handed on yet
- THEN it starts a story sync, once for that version

#### Scenario: An export that differs
- WHEN a daily sync's export differs from the repository
- THEN a pull request holds the difference, and merges only once the required checks pass

#### Scenario: Nothing new
- WHEN the export is what the repository holds
- THEN no pull request is opened

### Requirement: The AI's conversations are checked every night
Every night on main, and by hand, the character chats and songs written as test cases SHALL be played against the real model, within a fixed number of model calls (500 unless asked otherwise, never over 800), and the results published with the run. A case that fails SHALL be reported without failing the run, and no merge SHALL wait on it. Without the model's key, the run SHALL be skipped.

#### Scenario: A night's run
- WHEN the nightly run is over
- THEN its report and transcripts are kept with the run, saying which cases passed

#### Scenario: The calls run out
- WHEN a run reaches its number of model calls
- THEN it makes no more, and reports what it has

### Requirement: Android builds go to internal testing
Every pull request that touches the frontend SHALL build the Android app. When such a change lands on main, and the signing key and the Google Play credentials are set, a signed build of the production app SHALL be uploaded to Play's internal testing track. Without the signing key the build SHALL be a debug one, and without the credentials nothing SHALL be uploaded.

#### Scenario: A frontend change on main
- GIVEN the signing key and the Google Play credentials are set
- WHEN a frontend change lands on main
- THEN a signed build is uploaded to the internal testing track

#### Scenario: No credentials
- GIVEN no Google Play credentials are set
- WHEN a frontend change lands on main
- THEN the build is kept with the run, and nothing is uploaded to Play

### Requirement: The videos are recorded again
When the story's content, the frontend's app, presentation or asset code, the models, the textures, the title screen's art or the recording itself changes on main, and by hand, the intro and the promo video SHALL be recorded again from the game and kept with the run for 30 days. No merge SHALL wait on it.

#### Scenario: The story changes
- WHEN a change to the story's content lands on main
- THEN a new intro and a new promo video are recorded from it and kept with the run
