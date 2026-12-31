# dialogue

## Purpose

Conversations with characters, improvised by AI: the character replies in character and the player picks one of three suggested replies or types their own.

## Requirements

### Requirement: A cutscene's chat
A cutscene SHALL be able to start a chat with a character (`chat`): from there until the cutscene ends, its lines SHALL show in the conversation panel under the scene, the character's name above them and with no replies to pick, Leave or box to type in, and not over the speakers; the room SHALL be drawn close up on the character, as in a conversation. The chat SHALL end with the cutscene, or when the room changes.

#### Scenario: The cop's chat on arrival
- WHEN a cutscene starts a chat with the beetroot cop and then says lines between him and the player
- THEN each line shows in the conversation panel in turn, close up on the cop, and the panel closes when the cutscene ends

### Requirement: One place for a chat
Every line of a chat SHALL show in the chat drawer, none over the speakers: the lines of an interaction that goes on to talk or chat with a character, from its first line, and whatever a trigger, a deal, a shown item or an offer sets off while the drawer is up. A line by someone other than the character the drawer is with SHALL be headed with the speaker's name.

#### Scenario: Lines that lead into a chat
- WHEN the player talks to the bartender, whose talk first has the cat and the bartender say two lines each
- THEN the drawer opens with the first line and shows all four, the last one opening the chat, and none shows over their heads

#### Scenario: A trigger's lines mid-chat
- WHEN the character's answer sets off a trigger that has the character and the cat say a line each
- THEN both lines follow the answer in the drawer, not over the speakers

#### Scenario: A line said to a character before their chat opens
- WHEN a room's cutscene has the cat say a line to the cop ("Hi, I'm Paws Anka, and I want to be a star!") and then opens the cop's written chat on his answer
- THEN the cat's line heads the talk in the drawer, above the cop's answer

### Requirement: A chat's drawer until the player moves on
A cutscene's chat that a talk with the same character follows SHALL stay in the drawer's log as the talk opens. Once a chat is over, its drawer SHALL stay up as it was, with the close-up held, until the player leaves, walks or does something else; lines said after that, such as the cat's goodbye as he leaves, SHALL show in the room.

#### Scenario: A cutscene's chat that turns into a talk
- WHEN a cutscene's chat with a crow ends in a talk with the same crow
- THEN the cutscene's lines stay in the drawer's log above the talk

#### Scenario: Doing something else after a chat
- WHEN a chat is over and the player looks at something in the room
- THEN the drawer closes and the cat's line shows over him

### Requirement: A cutscene may close the chat
A `closeChat` effect (schema 1.91) SHALL end the conversation the player is in and close its drawer at that point of the cutscene, so what follows (characters moving, close-ups) is seen in the room and its lines show over the speakers. Where no chat is up it SHALL do nothing. An interaction that goes on to talk or chat but has a `closeChat` before it SHALL NOT lead into that chat: what comes before the talk plays in the room, and the drawer opens with the talk.

#### Scenario: A cutscene that closes the chat
- GIVEN a trigger whose cutscene has the character say a line, wait a second, close the chat and then say another (Gordon's munchies, then "CHEESE!!")
- WHEN the character's answer sets it off
- THEN the first line shows in the drawer, the drawer then closes and the conversation ends, and the next line shows over the character

#### Scenario: An interaction that closes the chat before its talk
- GIVEN an interaction that closes the chat, has the cat carry the glasses back to the bar with lines on the way, and then talks with the bartender
- WHEN the player sets it off
- THEN no drawer opens as it starts: the lines show over the speakers and the walk is seen in the room, and the drawer opens when the talk comes

### Requirement: A written chat that closes stays closed
A conversation's `action` node with a `closeChat` SHALL end the conversation where it would go on to a choice: the drawer SHALL NOT open again with the choice's options.

#### Scenario: A written chat's answer that closes the chat
- GIVEN a conversation whose action node closes the chat and goes on to the choice it started from
- WHEN the player picks the option that leads there
- THEN the drawer closes and stays closed, with no options offered

### Requirement: The prompt from the NPC model
An improvising character SHALL be told its holding goals, the open questions it can answer or point him on with, and what he already knows of what it can tell (docs/CONVERSATIONS.md). His other open questions SHALL be left out, covered by one rule: never invent, admit not knowing. The browser SHALL name questions and knowledge only by id; their words come from the sheet. Only the parts of a sheet whose conditions hold SHALL be in the prompt, and common knowledge MAY be limited to acts.

#### Scenario: An open question the character can answer
- GIVEN the cat has an open question that the character's knowledge answers
- THEN the model is offered that answer as a trigger, with the fact it may say
- AND the character's objective is not done while it can still answer one

#### Scenario: An open question the character can't answer
- GIVEN the cat has an open question that none of the character's knowledge answers, and the character has no one to point him to for it ("Knowledge spread around town")
- THEN its prompt doesn't list the question, and the general rule has it say it doesn't know rather than invent an answer

#### Scenario: Already told
- GIVEN the cat knows an item of the character's knowledge
- THEN the character is told it was told already, and it is not offered again

#### Scenario: Act-aware sheet parts
- GIVEN a character sheet with `situation` for act 1 and act 3
- THEN only the entry whose `when` holds is in its prompt

#### Scenario: Act-limited common knowledge
- GIVEN common knowledge limited to act 1
- THEN an act 2 character is not offered it and does not get it as already told

### Requirement: The game says what applies
The game SHALL work out which parts of a character's sheet, which deals and in what state, and which world facts apply, and send them by id; the backend SHALL turn them into the prompt from the character's sheet, adding only its persona, the answer format and the tools, and SHALL refuse ids the sheet doesn't have.

#### Scenario: Ids the sheet doesn't have
- GIVEN a turn that names a part, a deal or a world fact by an id the backend doesn't have
- WHEN the game sends it
- THEN the backend refuses it, naming the ids, without calling the model or spending one of the day's turns
- AND the game sends the turn once more without those ids

#### Scenario: A game that sends no plan
- GIVEN a page opened before the game sent what applies, whose turns carry the game's state alone
- WHEN the player talks to a character
- THEN it gives its canned line with the reason "unavailable", without calling the model or spending one of the day's turns

### Requirement: Showing a character an item
In a conversation the player SHALL be able to show any carried item at any turn. Showing is a fact of the game: a trigger or deal that takes the item fires at once without the AI's judgement, and the character voices its reaction (its line without the AI). Using an item on a character in the room that no interaction or trigger of the character takes SHALL open the character's conversation with the item shown.

#### Scenario: Showing an item mid-chat fires a matching trigger
- GIVEN the cat is in a conversation with Billy Gruff carrying the dirty plate
- WHEN the player chooses Show and picks the plate
- THEN `licked-plate` fires at once without the AI's judgement, and the character voices his reaction (or says his trigger line without the AI)

#### Scenario: Showing an unrelated item mid-chat
- GIVEN the cat is in a conversation with a character carrying an item none of its triggers takes
- WHEN the player chooses Show and picks the item
- THEN no trigger fires, and the character reacts in character (or the cat says the item's refusal line without the AI)

#### Scenario: An item nothing takes
- GIVEN a character the cat can talk to, and an item none of its interactions or triggers takes
- WHEN the cat uses the item on the character
- THEN the character's conversation opens, and its first turn tells it what the cat shows it

#### Scenario: Without the AI
- WHEN a turn showing an item is not answered by the AI
- THEN the character says the fired trigger's line, or with no match the cat says the item's refusal line in the panel and, in a written chat, the character takes a look and hands it back, and the panel offers what it always does

### Requirement: Conversations as graphs
A conversation SHALL be content: a graph of lines, choices, actions, branches and an improv turn with one character (docs/CONVERSATIONS.md), started by a `converse` effect and played in the conversation panel. Lines SHALL be held up while they are said, a choice SHALL offer only the options whose conditions hold, numbered, and the effects after the `converse` SHALL wait until the conversation ends.

#### Scenario: Picking an option
- GIVEN a conversation that says a line and then offers a choice
- WHEN the player picks an option
- THEN they say it, the conversation goes on from that option, and the room's other input is refused until it ends

#### Scenario: A branch on the game
- WHEN a conversation reaches a branch
- THEN it goes on one way while every condition holds and the other way otherwise

#### Scenario: A reply that takes the player elsewhere
- GIVEN a conversation in the chat window whose action takes the player to another room, as the last crow's yes leads down to the show
- WHEN it plays
- THEN the conversation ends there, and the new room's own cutscene plays without it

#### Scenario: An item shown to open a written conversation
- WHEN the player shows an item nothing takes to a character whose conversation is written
- THEN the conversation opens on its replies, and the item isn't held up again in a later talk

#### Scenario: Handing over to improv
- WHEN a conversation reaches an improv node
- THEN the character's improvised conversation opens, with its brief and triggers
- AND what comes after the conversation waits until the player leaves it

#### Scenario: A conversation the character ends
- GIVEN a `converse` with `stay`
- WHEN its improvised conversation is open
- THEN the panel offers no Leave, no option leaves and Escape does nothing, and the character is told it decides when the talk is over
- AND once the character sets off a trigger, the AI is not answering or the turns run out, the player may leave as usual

#### Scenario: An improv node's offline fallback
- GIVEN an improv node with a fallback
- WHEN the AI does not answer one of its turns
- THEN, once a conversation, the character says the fallback's line and its effects run
- AND the conversation goes on at the fallback's next node, or, with none, the improvisation stays open offering the node's outcomes as choices

#### Scenario: An improv node's outcomes
- GIVEN an improv node with several outcomes
- WHEN the character judges one of them met, or the player takes it without the AI by its item or an offer
- THEN its effects run and the conversation goes on at its next node, once each game
- AND outside that node, it is not one of the character's triggers

### Requirement: Conversations in the room and as cutscenes
A conversation SHALL play in one of three modes (docs/CONVERSATIONS.md, "Play modes"): `chat`, in the conversation panel (the default); `room`, its lines over the speakers, the last not held; `cutscene`, its lines over the speakers, each held while said. A `converse` MAY name the mode, and a node MAY switch it from there on. In the room and in a cutscene a choice SHALL open the panel for that node only.

#### Scenario: A cutscene with a choice
- GIVEN a conversation played as a cutscene with a line, a choice and another line
- WHEN it plays
- THEN the first line is said in the room while the player waits, the choice is offered in the panel, and the line after the pick is said in the room again

#### Scenario: A cutscene that ends in a chat
- GIVEN a cutscene whose last node plays in the chat
- THEN that node and what follows it play in the conversation panel

### Requirement: Asking around
The player SHALL have open questions, from game state or an `ask` effect, listed under the goals as "Ask around: <question>" (docs/CONVERSATIONS.md). A character SHALL be able to give a knowledge item that answers one when the item is in its `knows`, or is common and not in its `doesNotKnow`. Giving it SHALL make it known, close its questions and run its effects, once a game.

#### Scenario: A question opens from the game
- GIVEN a question whose `opensWhen` holds
- THEN the goals panel lists it under the goals as "Ask around: <question>"

#### Scenario: Asking someone who knows
- GIVEN an open question and a character who can give an item that answers it
- WHEN the character judges it asked and answered in a conversation
- THEN the item is known, the question leaves the goals panel, and the item's effects run

#### Scenario: Asking without the AI
- GIVEN an open question and a character who can answer it, when the AI does not answer
- THEN the conversation offers "<question>"
- AND picking it, or using one of the item's `useItems` on a character with the item in its own `knows`, has the character say the item's line and gives it as the AI would

#### Scenario: A character who doesn't know
- GIVEN an open question that a character can't answer: not in its `knows`, or common but in its `doesNotKnow`
- THEN it is not offered, and the character can't give it

#### Scenario: Answered once
- WHEN one character has given a knowledge item
- THEN no character offers it again, and the questions it answers stay closed

### Requirement: Knowledge spread around town
A knowledge item that is not common MAY be `spread` (schema 1.58). From the game's seed, each game SHALL pick `holders` of its `among`, who give it as if it were in their `knows`, and `pointers` of the rest, who instead name a holder and where to find them, once a game. A save SHALL keep the same picks.

#### Scenario: Someone on the street knows
- GIVEN a spread item and a character this game made one of its holders
- WHEN the player asks it the question the item answers
- THEN the character gives the item as any character with it in its `knows` would

#### Scenario: Someone knows who knows
- GIVEN a spread item and a character this game made one of its pointers
- WHEN the player asks it the question, with the AI or by the "<question>" offer without it
- THEN the character says it doesn't know, naming the holder and where to find them, the question stays open, and the goals panel lists "Try <holder>." by it

#### Scenario: Most people shrug
- GIVEN a spread item and one of its `among` characters that this game made neither holder nor pointer
- THEN it can't give the item and is offered no referral

### Requirement: Asking about an objective
Every shown goal not reached SHALL be a topic the player can ask any character about, unless its `ask` is `false`, until it is reached. A character SHALL be able to help with it when it can give a knowledge item that `answers` the goal or point him to who can, or a trigger of its reaches or adds the goal or one under it. Of these goals, its prompt SHALL list only those it can help with or gives hints for ("Hints"), and SHALL tell it never to invent a way.

#### Scenario: A goal is a topic until it is reached
- GIVEN a shown goal not reached, whose `ask` is not `false`
- THEN it is a topic with every character, and the prompt of one who can help with it names it
- AND once it is reached it is no longer one

#### Scenario: Asking someone who can help
- GIVEN an open goal and a character who can give a knowledge item that answers it
- WHEN the character judges it asked in a conversation, or the player asks about the goal (its `ask` words, or its name as a question: "How do I <goal>?") without the AI
- THEN the character says the item's line, the item is known and its effects run

#### Scenario: A clue with a question of its own
- GIVEN a knowledge item that answers both a goal and one or more questions
- WHEN none of those questions is open, not yet or no longer
- THEN no character offers the item for the goal either

#### Scenario: Asking someone who can't help
- GIVEN an open goal and a character with no knowledge, trigger or hints for it, and no one to point the cat to ("Knowledge spread around town")
- THEN no offer asks about it, and the character's prompt doesn't list it
- AND asked about it all the same, the character says it doesn't know, or shrugs it off, and invents no way

#### Scenario: Asking a hint-giver too early
- GIVEN an open goal whose `ask` is not `false`, with hints, none unlocked yet, and a character that gives hints but can't otherwise help with it
- THEN the character's prompt names the goal, and has it encourage the cat to keep looking without solving it

#### Scenario: A goal kept out of chats
- GIVEN a goal whose `ask` is `false`
- THEN it is never a topic

### Requirement: Improvised conversations
Each reply to the character SHALL be answered with an AI-written line from that character, in character, using what that character knows and what has happened so far.

#### Scenario: Answering the player
- WHEN the player says something to a character
- THEN the character answers with an improvised line that fits who they are

### Requirement: A line shows before the replies are ready
When a client asks for a turn as a stream, the backend SHALL send the character's line as soon as it is written, in pieces where it can, and the whole turn once the suggested replies are ready too. The conversation panel SHALL ask for it so and show the line as it comes, and the whole turn's line SHALL take the place of what came before it. A client that doesn't ask SHALL get the whole turn at once.

#### Scenario: Waiting for the replies
- WHEN the character's line is written and the suggested replies are not
- THEN the panel shows the line, and the replies follow

#### Scenario: Not asking for a stream
- WHEN a client asks for a turn as plain JSON
- THEN it gets the line and the replies together

### Requirement: Characters pun on who they are
An improvising character SHALL now and then, not in every line, pun on its own nature (the beetroot cop on root vegetables, a crow on birds and cawing, the bartender on cats), in character, as part of what it says and never instead of it, within the same line length. Each character's sheet MAY name its pun territory. The cat's suggested replies SHALL stay plain: he is from Literal Village.

#### Scenario: A crow's line
- WHEN the player talks to a crow with the AI available
- THEN the model is told to pun lightly on what the character is, in its own line, and to keep the cat's three suggested replies plain

### Requirement: Lines are plain speech
A character's improvised line and the cat's suggested replies SHALL be plain spoken words: no markdown, no actions or stage directions, and no list of replies inside the line. The model SHALL be asked for that, and what it sends anyway SHALL be cleaned before the player sees it.

#### Scenario: A line with an action and a list
- WHEN the model answers "*Leans in.* Let me see it **properly**. 1. Strum it 2. Refuse"
- THEN the player sees "Let me see it properly." and the replies are only the three options

### Requirement: The player speaks first
A conversation SHALL open with no line from the character: the view moves in and the player is offered three improvised ways to begin, or their own.

#### Scenario: Starting a conversation
- WHEN the player talks to a character
- THEN the character says nothing yet, and the player picks or types the first line

#### Scenario: Starting a written chat
- GIVEN Character AI "Offline"
- WHEN the player talks to a character
- THEN the character says nothing yet, and the player is offered the chat's own questions, as later in the chat
- AND the character answers the one picked with that question's reply, with no greeting

#### Scenario: A character who has just said a line opens the talk
- GIVEN a cutscene where the character says a line just before the conversation starts (an interviewer's first question)
- WHEN the conversation opens
- THEN that line opens it, and the three ways to begin answer it
- AND the character remembers having said it
- AND the AI is given that line as the character's own speech, never as part of its instructions

#### Scenario: The cat introduces himself
- GIVEN the cat meets a character for the first time before Act 3, when the whole town comes to know his face, and is not in a disguise
- WHEN the conversation opens with nothing said yet
- THEN one of his ways to begin is a fresh take on "Hi, I'm <his name>, and I want to be a star!" (the beet cop's opener): his name and his dream of being a star, in new words each time

#### Scenario: The player has just said a line to the character
- GIVEN the player says a line to the character (a `say` with `to`, schema 1.89) just before a conversation with them starts (the beet cop's "Hi, I'm Paws Anka, and I want to be a star!")
- WHEN the conversation opens
- THEN that line is the player's first in it, and the character answers it

### Requirement: Three options or your own
Each turn SHALL offer three suggested replies, or two when a third would only ask again what the cat has asked in the chat or for a name he knows, and a box of several lines to type a reply of the player's own: Enter sends it, Shift+Enter starts a new line.

#### Scenario: Picking an option
- WHEN the player picks a suggested reply
- THEN the cat says it and the character answers

#### Scenario: Typing a reply
- WHEN the player types and sends their own reply
- THEN the cat says it and the character answers

#### Scenario: One option asks what the cat needs most
- GIVEN an open question or objective the cat has not asked the character about in this chat
- THEN one suggested reply asks the first there is of: an open question or objective the character's own knowledge answers or points him on with, an objective it helps with (deepest first), an open question or objective that common knowledge answers, an objective something in the room the chat is in helps with (deepest only, e.g. the egg in the Co-op), or his first open question
- AND what the room helps with is asked only of a character with nothing of its own to answer or help with, so that its own story comes first
- AND of a goal and one under it, only the one under it is asked
- AND a question he has passed over twice in the chat makes way for the next one the character can help with, and what it has nothing to say on isn't put again
- AND when the model's replies leave it out, the game puts it in place of the first that neither leaves nor shows an item, except on a turn that answered a question

#### Scenario: A character's own answer is in the first person
- GIVEN a knowledge item whose words name the character giving it (the townsfolk's line about the landlord)
- WHEN that character gives it
- THEN it says it as itself, never in the third person and never where to find itself, and the cat's next options don't ask it again

### Requirement: Options that leave or show
The game SHALL play a suggested reply marked to leave by having the cat say it as he goes and ending the conversation with no further turn, and one marked to show an item he carries by holding that item up as he says it, played as Show with that line. The mark SHALL show on the reply's button. A show of an item the cat does not carry SHALL be a plain reply. The model SHALL be asked for a goodbye once the chat has run its course.

#### Scenario: Picking an option that shows an item
- WHEN the player picks "Here's my broken guitar (Show: Broken guitar)"
- THEN the cat says it as he holds up the broken guitar, and the character answers to seeing it

#### Scenario: Picking an option that leaves
- WHEN the player picks "OK, I'm going to go write my own song (Leave)"
- THEN the cat says it, the conversation ends, and the character gives no further turn

### Requirement: Written replies that leave
A written conversation's option that ends it SHALL carry the leave mark on its button, unless what waits for the conversation goes on to talk, and once the cat has said it the drawer SHALL close, on the dev site too.

#### Scenario: Picking an option that ends the conversation
- GIVEN the beet cop's written chat, playing on the dev site
- WHEN the player picks "I'll move along. (Leave)"
- THEN the cat says it and the drawer closes

### Requirement: Which goodbyes leave
An unmarked goodbye that isn't a question SHALL leave too, unless it is marked to show an item, or is a reply of the kind `talk`, or an object with no kind, item or trigger, its words kept as written, beside one of the kind `leave`. A mark written in a reply's text, such as "(leave)", SHALL NOT hold another goodbye back. In a `stay` chat no reply SHALL leave, marked or not; nor, while a goodnight trigger may still fire, SHALL one suggested on a turn that only answers the cat's words.

#### Scenario: An unmarked goodbye
- WHEN the model suggests "I'll be back." without marking it to leave, and marks no other reply to leave
- THEN the reply is still offered as one that leaves

#### Scenario: A goodbye beside one marked to leave
- WHEN the model gives one reply the kind `leave` and another goodbye the kind `talk`, or only its text in an object
- THEN only the marked one leaves, and the other is a plain reply the character answers

#### Scenario: A goodnight the character answers
- GIVEN a character with a goodnight trigger that may fire now
- WHEN the cat says something to it, showing it nothing, and the model suggests a goodbye for his next reply, marked to leave or not
- THEN it is a plain reply, so that saying it can set the trigger off

### Requirement: Options know what they set off
What picking a suggested reply sets off SHALL be worked out when the reply is made: the model SHALL mark a reply with the trigger or deal the character sets off on hearing it, and a reply asking a stranger's name SHALL be known to bring the name back. A marked reply picked word for word SHALL fire its trigger on that turn, if it may still fire, voiced by the character with or without the AI; a typed reply SHALL set nothing off by a mark.

#### Scenario: Asking for the rules
- WHEN the model offers "What are the rules?" marked as setting off the crow's explained-rules trigger, and the player picks it
- THEN the trigger fires on that turn, and the crow says the rules

#### Scenario: Asking a stranger's name
- WHEN the player picks "What's your name?" from a character he hasn't heard named
- THEN the character's answer says its name, and the game calls it by that name from then on

### Requirement: The cat's replies come from what he knows
In a turn the server's AI writes, the cat's suggested replies SHALL be written in a call of their own, given only what the cat knows, what the two have said, how the character seems to feel and what it remembers of him, what a reply can set off, and any directions the sheet gives for his replies; never the character's other notes, what it knows or its secrets. A reply that addresses the character by a name he hasn't heard SHALL lose the name.

#### Scenario: A secret on the character's sheet
- GIVEN a character's sheet holds a secret it has not said
- WHEN the cat's suggested replies are asked for
- THEN the secret is not in what the model is given for them

#### Scenario: A name he hasn't heard
- GIVEN Nina hasn't told the cat her name
- WHEN the model suggests "Thanks, Nina."
- THEN the cat is offered "Thanks."

#### Scenario: No replies come
- WHEN the character's line is written and the call for the replies fails
- THEN the line still shows, with stock replies

### Requirement: Speaker colours
Each character's lines SHALL show in one fixed colour, the same in every room, over the speaker and in the conversation panel with its name. Characters MAY share a colour, but those who talk together SHOULD have different ones. The player's lines SHALL keep the UI's own white, so it is clear who is speaking.

#### Scenario: The dog and the shop owner
- WHEN the dog and the shop owner say lines one after another
- THEN each line shows in its speaker's colour, and the two colours differ

### Requirement: Close-up
While the player is in a conversation, and while lines go between the player and another character, in a cutscene or on a click, the room SHALL be drawn close up from behind the player's head, at the other character's face, the two turned to face each other. The room SHALL keep its own view for a line of the player's alone, while both sit on seats, and for a character a cutscene has turned away. Floor points SHALL still go by the room's camera.

#### Scenario: Talking to a character
- WHEN the player starts a conversation
- THEN the view moves in behind the player's head, facing the character, until the player leaves or the character ends the conversation

#### Scenario: Two characters talking
- WHEN a cutscene's lines go between two characters, such as the dog and the shop owner
- THEN the room stays in its own view, the two turn to face each other, and a character walking to its place keeps walking until it gets there

#### Scenario: A companion keeps the room's view
- GIVEN a character whose sheet says `closeUp: false`, such as a companion who goes everywhere with the player
- WHEN lines go between the two in passing or in a cutscene, or a cutscene starts a chat with it
- THEN the room stays in its own view and the two turn to face each other, unless the player is lying, who stays as they lie

#### Scenario: Close up while lying
- GIVEN the player lies on a bed or a sofa
- WHEN a character talks with them, close up or in the room's own view
- THEN the player stays as they lie, and only the character turns

#### Scenario: Chatting with a companion
- GIVEN a character whose sheet says `closeUp: false`
- WHEN the player opens a chat with it, by clicking it or showing it something
- THEN the view moves in behind the player's head, facing the character, as for any conversation

#### Scenario: Side by side on a sofa
- GIVEN the player sits on a seat and the character on another
- WHEN the two talk
- THEN the room stays in its own view and the two turn to face each other

#### Scenario: Muttering with its back turned
- GIVEN a cutscene has turned a character away from the player
- WHEN the character says a line
- THEN the room stays in its own view, until the character is turned back to the player, moves, or the cutscene is over

#### Scenario: A cutscene exchange
- WHEN a cutscene has the player say a line that a character answers
- THEN the view is close up from that line until the exchange ends, then goes back to the room

#### Scenario: Talking to several characters at once
- GIVEN a conversation in which several characters speak, such as the three crows at their table
- WHEN the player starts it, by clicking any of them
- THEN the view holds one shot with all of them and the player in it, clear of the conversation drawer, from wherever the most of their faces show, for the whole conversation
- AND the drawer is headed with the conversation's `title` (schema 1.111), such as "The Three Crows", or with their names when it has none

### Requirement: A clear close-up
A close-up's camera SHALL stay inside the room. Where its usual place is in or past a wall, or something there hides the character's face or covers part of the frame, it SHALL stand elsewhere round the player, wherever the view is clear, else least covered.

#### Scenario: A conversation with a wall behind the player
- GIVEN the player stands with a wall close behind them, such as at the kitchen's stove
- WHEN they talk to a character
- THEN the camera is on the room's side of the wall, and both of them are in view with nothing over them

#### Scenario: Someone stops before the camera
- GIVEN a close-up is held on a character
- WHEN somebody else stops in front of the character's face for more than a moment
- THEN the view cuts to a place where the face shows again

#### Scenario: Someone passes right before the camera
- GIVEN a close-up is held on a character
- WHEN somebody else comes between the camera and the player and would fill part of the frame, such as a waitress on her round
- THEN they aren't drawn until they are out of the way

### Requirement: Facing each other
While the player and a character have lines together, in a chat, an exchange or a passing line, each SHALL face the other until they are over: a character on its rounds stays turned to the player, and one with company at its table looks at the player, not at its company or at whoever speaks nearby. A character lying down or facing a wall for the story is left as placed.

#### Scenario: Talking to someone with company
- GIVEN a character sits at a table with a companion they chat with
- WHEN the player talks to them
- THEN they look at the player until the lines are over

### Requirement: Close-up movement
The view SHALL cut into and out of a close-up, with no camera move between the room's view and the shot, and while held SHALL sway only a little with the characters' idle movement.

#### Scenario: Cutting to a close-up
- WHEN a conversation starts
- THEN the next frame is already the close-up over the player's shoulder, and the frame after it ends is the room's own view

#### Scenario: Holding a close-up
- WHEN the characters move about while the close-up is held
- THEN the view follows them only a small part of the way

### Requirement: What the character knows now
A character's sheet MAY gate brief, must-say, goal and trigger lines on the engine's conditions. Each turn SHALL carry the player's game state, briefing the character with exactly the lines whose conditions hold; the state SHALL only choose among the sheet's lines, never add one. Only the game SHALL work out whether a condition holds; a character sheet with a condition the backend doesn't know SHALL be refused when loaded.

#### Scenario: After the guitar is fixed
- GIVEN Sheryl's sheet briefs her that the guitar works once the goal "working-guitar" is reached
- WHEN the player talks to her after reaching it
- THEN she is briefed that it works, and not that it is broken

#### Scenario: Briefs that change with the story
- GIVEN a character with one improv instruction for before the guitar is fixed and one for after
- WHEN the player talks to it while carrying the broken guitar
- THEN it is given the first instruction, and not the second

#### Scenario: A sheet with a rank condition
- GIVEN a character sheet with a brief line gated on a ranking place
- WHEN the player talks to it with the ranking's placed entries in the turn's facts
- THEN the brief line holds if and only if the entry is placed at that rank or better

#### Scenario: A sheet with an unknown condition
- GIVEN a character sheet with a `when` condition the backend does not know
- WHEN the backend loads the sheet
- THEN loading fails with a clear error naming the condition

### Requirement: The game in words
Each turn SHALL tell the character in words what it could have seen or heard: where the cat is, what he wears, his band, the charts and what has happened between the two. The model SHALL NOT be told flag names or values. Each game-wide `says` line whose conditions hold SHALL be told to every character as the world's truth, in its own words; stats and hidden scores reach the model only through such lines, never as numbers.

#### Scenario: Coming back after being turned down
- GIVEN Sheryl Caw has turned the broken guitar down
- WHEN the player talks to her again
- THEN she is told that this already happened

#### Scenario: Flags stay out of the prompt
- GIVEN the game state holds story flags
- WHEN a dialogue turn builds the prompt for a character
- THEN no flag name or value appears in the prompt

#### Scenario: The newest song is told by its lines
- GIVEN the player has written a song in the dream
- WHEN a dialogue turn builds the prompt for a member of his band, for the Song Master, or for a character whose talk with the cat holds a word of his about songs or dreams, such as "song", "wrote" or "sing", even inside a longer word ("missing"); what he says while showing an item counts only on that turn
- THEN the character is told the song's lines, the memories it is about and how good it is in words, never as a number

#### Scenario: A song the character hasn't heard of
- GIVEN the player has written a song in the dream
- WHEN a dialogue turn builds the prompt for any other character
- THEN the prompt doesn't give it the song's lines, the memories it is about or the dream's verdict on it
- AND a game-wide `says` line that holds is still told to it, even one that says there is a new song and how good it is

#### Scenario: Game-wide `says` lines
- GIVEN a game-wide `says` line in `content/says.json` gated on a stat
- WHEN the stat is below its threshold
- THEN the line does not appear in a character's prompt
- AND WHEN the stat reaches the threshold
- THEN the line appears in every character's prompt as the world's truth, without the stat's number

### Requirement: What only the cat knows
The character's line and the cat's suggested replies SHALL each have a prompt. The character's SHALL NOT list the cat's open goals, beyond "Asking about an objective", or what he carries, beyond what he wears; other parts, such as its sheet, the talk so far, a hint, a game-wide line or an offered trigger, MAY still name one. The replies' SHALL list them, as far as its length allows, where the turn has a use for them.

#### Scenario: Turns with no use for them
- WHEN the replies are written in a `stay` chat
- THEN their prompt doesn't list what the cat carries
- AND WHEN his business with the character is settled, or a scene directs his replies
- THEN their prompt doesn't list his open goals

#### Scenario: One prompt for both
- WHEN one prompt writes both the line and the replies, as for a model on the player's device
- THEN it holds the cat's goals and what he carries, marked as private to him, and may name the questions and goals the character can't help with, marked so

#### Scenario: An item the cat hasn't shown
- GIVEN a chat the cat may leave, and an item he carries but doesn't wear, that the character's sheet, hints and game-wide lines don't name and no trigger offered to it needs
- WHEN the player says something to the character that isn't about it
- THEN the prompt for its line doesn't name the item, and the prompt for the cat's replies lists it, as far as its length allows

### Requirement: Room for the game-wide lines
The `says` lines that hold SHALL count towards the limit on how much of the game's state a prompt holds. The rest of the state SHALL be shortened to make room for them, down to half its own limit, and a `says` line SHALL NOT be shortened or left out for length. A malformed `says` line SHALL be left out alone and logged, and the others still told.

#### Scenario: More `says` lines than fit
- GIVEN the `says` lines that hold are longer than the prompt's limit on the game's state
- WHEN a dialogue turn builds the prompt for a character
- THEN every one of those lines is told whole, and the rest of the game's state is shortened, to no less than half its own limit

#### Scenario: A malformed `says` line
- GIVEN a `content/says.json` in which one line has no text or a condition the backend does not know
- WHEN the backend loads it
- THEN that line is left out and logged, and the other lines are still told

### Requirement: Objectives and triggers
A character MAY be told the player's objective and MAY have triggers: each an id, a condition in plain words it judges in the conversation, engine conditions, the effects it sets off, and optionally a line and an item. In a conversation the character SHALL be offered exactly its triggers whose conditions hold and that have not fired, and MAY set one off when it judges its condition met.

#### Scenario: Ordering a Milktini
- GIVEN the player is talking to the bartender
- WHEN the player asks her for a glass of milk
- THEN she pours one, setting off her trigger, and the cat carries a Milktini

### Requirement: Not yet
While an unspent trigger's engine conditions do not hold, its first `notYet` text whose conditions hold SHALL be told to the character, so it refuses in character and never promises what the game won't do; the text describes what is needed, never the solution item or a number, and while it holds the character's objective remains open.

#### Scenario: A trigger whose conditions do not hold yet
- GIVEN a character has a trigger gated on a score threshold with a `notYet` entry describing what is needed
- WHEN the player talks to the character while the score is below the threshold
- THEN the trigger is not offered in `fire_trigger` and the prompt carries the `notYet` text instructing the character to refuse kindly and never promise it
- AND WHEN the score reaches the threshold
- THEN the trigger is offered in `fire_trigger` and the `notYet` text is omitted

### Requirement: What is settled stays settled
A character's trigger SHALL be spent once it has fired, once every goal its reactions reach is reached (even another way, such as the item used on the character), or once the act it is gated to is over. Each turn SHALL say which triggers are spent and which are pending (not spent, reaching a goal still to reach). A spent trigger SHALL NOT be offered again, and the character SHALL be told it is done and never to ask for it again.

#### Scenario: Talking to Sheryl after her yes
- GIVEN Sheryl Caw has agreed that the cat may play, by her trigger or by the guitar used on her
- WHEN the player talks to her again
- THEN she is not offered her trigger, is told her yes is settled, is not told the cat's objective, and is not asked to see the guitar

#### Scenario: Sheryl in Act 2
- GIVEN the first show is played and Act 2 has begun, its goals not reached, and the cat still carries the guitar
- WHEN the player talks to Sheryl Caw
- THEN her yes is still spent, and she is briefed about the show, not about seeing the guitar

### Requirement: After a character's objective
Once none of a character's triggers is left (each spent, or neither able to fire now, pending, nor holding a `notYet` entry), it SHALL NOT be told the player's objective but to chat as a friend, and its canned line SHALL NOT ask for anything. When what is spent for it changes, the talk before SHALL be kept as past, not sent as turns. Each improvised character SHALL have a brief for each state after its objective, and none of its earlier asking briefs SHALL hold then.

#### Scenario: Talk from before the yes
- GIVEN the player talked to Sheryl Caw before her yes
- WHEN the player talks to her after it
- THEN that talk is not sent to the model as turns, and she is told it is past

#### Scenario: The AI unavailable after the yes
- GIVEN Sheryl Caw has agreed and none of her triggers is left
- WHEN a turn falls back without the model
- THEN her line doesn't ask for a working guitar

### Requirement: The game checks a trigger
The game SHALL run a trigger only if it is the character's being talked to, its conditions hold and it has not fired before in the game, and SHALL never trust the model beyond that. A character MAY set off up to three triggers in one reply; the game checks and runs them in the order given, each against the state the previous one left.

#### Scenario: A trigger fires once
- GIVEN a trigger that has fired
- WHEN the model sets it off again, or sets off one that is not offered
- THEN nothing happens

#### Scenario: Several triggers in one reply
- GIVEN a character with two triggers whose conditions hold
- WHEN the model sets off both in one reply
- THEN both run in the order given, each checked against the state the previous one left, with one line shown

### Requirement: Triggers without the AI
Using a trigger's item on its character SHALL set the trigger off too, the character saying its line, so the story never depends on the AI.

#### Scenario: Without the AI
- GIVEN the AI is unavailable
- WHEN the player uses the broken guitar on Sheryl Caw
- THEN she says it is broken, and the goal "Fix the guitar" appears

#### Scenario: The cop without the AI
- GIVEN the AI is unavailable and the cat carries an unmarked map
- WHEN the player uses the map on the beetroot cop
- THEN he says he has drawn three little crows on it, and the way out opens the map

#### Scenario: The bartender without the AI
- GIVEN the AI is unavailable and the cat has met all three crows
- WHEN the player uses the broken guitar on the bartender
- THEN she points him to the music shop on the High Street

#### Scenario: Bob Marrow without the AI
- GIVEN the AI is unavailable
- WHEN the player asks Bob Marrow whether he can busk with him, or plays at his pitch without a busking permit
- THEN he says it takes a permit from City Hall, and the map marks City Hall

#### Scenario: The Mayor and Mr P. Ano without the AI
- GIVEN the AI is unavailable
- WHEN the player uses the broken guitar on the Mayor, or asks her in the conversation to vouch for him
- THEN she asks for the key to a flat of the cat's own
- AND WHEN the player uses that key on her, she gives the cat her approval
- AND WHEN the player uses the broken guitar on Mr P. Ano, he takes it in for a repair ticket; WHEN the player uses the Mayor's hair on him, he strings the guitar with it, whether the cat left the guitar with him first or brought it with the hair; WHEN the player then pays him twenty, he hands it back, mended

### Requirement: Act 1 conversations
The beetroot cop, the three crows, the bartender, the Mayor, Mr P. Ano, Lionel Rent-chie, Gordon Ram-sey and Bob Marrow SHALL be characters the cat can talk to. In Act 1 all of them but the bartender SHALL have written conversations (graphs, "Conversations as graphs"), whose replies decide what they ask for and agree to; using an item on one of them SHALL still set off its trigger ("Triggers without the AI"). The bartender's decisions come through her triggers.

#### Scenario: Talking to the beetroot cop
- WHEN the player asks the beetroot cop in the coach station where the musicians go
- THEN he names The Three Crows, but only ever shows the way on a map
- AND only while the cat has no map, he tells him to grab one from the stand
- AND asked the way by a cat who carries a map, he marks The Three Crows on it, and the way out opens the map

#### Scenario: Talking to a crow
- WHEN the player talks to one of the three crows
- THEN the conversation opens, and one crow is Sheryl Caw
- AND until one of them has explained it, the crow he talks to tells him in the conversation, once he asks how playing there works, that all three must agree, and names all three; after that he is offered to ask what all three want for their yes instead, and once told, to hear it again

#### Scenario: Sheryl asks for a guitar that works
- GIVEN the cat carries the broken guitar
- WHEN the player asks any of the crows what it takes to get their yes
- THEN Sheryl Caw wants a guitar that works, Edgar Allan Caw an original song and Russell Caw a long-standing Punlander's approval in writing, and the goals for all three appear, "Fix the guitar" among them

#### Scenario: The Mayor gives her approval
- GIVEN the cat has no flat in Punland
- WHEN he asks the Mayor to vouch for him
- THEN she asks for the key to a door of his own, and the goal "Rent a room in Punland" appears
- AND WHEN he later tells her of his key to a room on Gutter Lane
- THEN she gives him her gold seal, and the goal of getting a long-standing Punlander's approval is reached

#### Scenario: Mr P. Ano mends the guitar
- WHEN the player asks Mr P. Ano, the music shop's owner, to fix his broken guitar
- THEN Mr P. Ano takes it in for a repair ticket and says it needs a string
- AND WHEN the cat later brings him the Mayor's hair
- THEN he strings the guitar with it and says it is twenty to collect
- AND WHEN the cat pays him
- THEN he hands the guitar back, mended, and "Fix the guitar" is reached

#### Scenario: Asking Lionel for the room without a job
- GIVEN the cat has no job
- WHEN he asks Lionel Rent-chie whether he can rent the room
- THEN Lionel wants proof of a steady job, and the goal of getting a job appears

#### Scenario: Haggling Lionel down to the room on Gutter Lane
- GIVEN the cat has the job at The Three Crows
- WHEN he asks Lionel Rent-chie to rent a room, turns down the dearer flats and lets him tick the monitoring box
- THEN Lionel guesses what the cat has on him and takes exactly that as the rent, or puts it on his tab when the cat has nothing
- AND he gives him the key to the room on Gutter Lane, and "Rent a room in Punland" is reached

### Requirement: The bartender's hints
The bartender SHALL give what she knows a little at a time, and answer what the cat asks outright: the music shop once he needs a guitar string, and a job trial when he asks for work. She SHALL hire him only once its chores are done: connecting the Holding Pen's amps, cleaning its bathroom and passing Gordon Ram-sey's cooking test. Without the AI, the broken guitar used on her gets the music shop, and the conversation offers lines asking for the trial and the job.

#### Scenario: The bartender lets it slip as the cat chats
- GIVEN the cat has met Russell Caw
- WHEN he makes small talk with the bartender
- THEN she gossips, and says nothing of the Mayor
- AND WHEN he asks whether she is a long-standing citizen
- THEN she says she is more of a leaning citizen, and still names nobody he should ask

### Requirement: Characters remember
Characters SHALL remember earlier conversations with the player in the same game.

#### Scenario: Coming back
- WHEN the player talks to a character again
- THEN the character can refer to what was said before

### Requirement: How a character feels about the player
In AI chats a character SHALL keep an attitude to the player (cold, annoyed, guarded, neutral, warm, impressed or fond) and its six latest short memories of them, kept with the conversation and told to it in later turns and chats. The panel SHALL show any attitude but neutral by the character's name. The character SHALL be told that its attitude colours how it talks and never holds back what the story needs.

#### Scenario: Winning someone over
- WHEN the AI answers a turn with the attitude "warm"
- THEN the panel shows "Warm" by the character's name, and the character is told of it when the player talks to it again

#### Scenario: Something worth remembering
- WHEN a turn answered by the server's AI notes that the player made a promise
- THEN the character is told of the promise in a later chat

### Requirement: Leaving and failure
The player SHALL be able to leave a conversation at any time, and if the AI is unavailable the game MUST say so in character and let the player keep playing. While a conversation or a cutscene's chat is open, the game SHALL ignore clicks on other characters, hotspots, the floor and doors: only the conversation panel and Leave SHALL be played until the player leaves or the character ends the conversation.

#### Scenario: Clicking elsewhere during a conversation
- WHEN the player is in a conversation with one of the Three Crows and clicks another crow
- THEN nothing happens: the conversation stays open with the same crow
- AND after the player clicks Leave, clicking the other crow talks to it

#### Scenario: AI unavailable
- WHEN the AI cannot be reached
- THEN the character gives a canned in-character line, the panel says why, and offers what the character can still do without the AI (Show, Say, Ask); otherwise the conversation ends without breaking the game (see "Never silent while a character holds what you need")

#### Scenario: The beetroot cop with the AI unavailable
- WHEN the AI cannot be reached and the player talks to the beetroot cop in Act 1
- THEN nothing changes: his conversation is a written one

#### Scenario: The bartender with the AI unavailable
- WHEN the AI cannot be reached and the player talks to the bartender
- THEN she says "Busy night, kid. Show me what you've got, or come back later."

### Requirement: Spending limits
The game MUST limit how many AI dialogue turns one player (a signed-in Google account) can use in a period, and say so in character when the limit is reached.

#### Scenario: Limit reached
- WHEN a player reaches the turn limit
- THEN the character gives a canned in-character line and the panel says the player's improvised chat is over for today, offering what the character can still do without the AI (Show, Say, Ask); otherwise the conversation ends (see "Never silent while a character holds what you need")

#### Scenario: A player's AI calls for the day are spent
- WHEN one player's turns and songs have called the AI as many times as one account may in a day (a turn can call it more than once: a trigger's follow-up, or a retry after a quick failure)
- THEN that player's characters answer as when the day's budget is spent, and other players are not affected

#### Scenario: The day's budget is spent
- WHEN the AI dialogue turns for all players together reach the day's budget
- THEN every character gives a canned in-character line until the day turns over, offering what the character can still do without the AI (Show, Say, Ask), otherwise ending the conversation; the panel says the improvised chat is resting for today, and the game goes on

#### Scenario: Playtesting on the dev site
- WHEN a collaborator plays on the dev site
- THEN their turns and AI calls there are counted apart from the live site's, with ten times the live site's allowances for one account and for the day, and spending them neither uses up nor is held to the live site's

### Requirement: The day's AI counts outlast a restart
The backend SHALL keep the live site's AI calls of the day, for everyone together and for each account, in the database: written about once a minute and as it stops, and read back when it starts. The dev site's counts SHALL be kept in memory only, so a restart begins its day afresh.

#### Scenario: A deploy after the day's budget is spent
- GIVEN the live site's AI calls for the day are used up
- WHEN the backend restarts the same day
- THEN they are still used up until the UTC day ends

### Requirement: Never silent while a character holds what you need
When the AI does not answer a turn, the character SHALL still say something and the panel SHALL say why. While the character still holds something for the player, the conversation SHALL stay open offering it: "Show: <item>" for a carried item it reacts to with more than words, "Ask for: <item>" for an item a trigger of its may give, or the trigger's own words for asking (`ask`) where it has them. Picking one SHALL play as using the item on the character, or fire the trigger with its line.

#### Scenario: The cop when the AI is out for the day
- GIVEN the day's AI budget is spent and the cat carries an unmarked map
- WHEN the player talks to the beetroot cop
- THEN he says his canned line, the panel says the improvised chat is resting for today, and it offers "Show: Map"
- AND WHEN the player picks it, he marks The Three Crows on the map, and the way out opens the map

#### Scenario: A trigger with its own words for asking
- GIVEN the AI can't answer, and a trigger of the character's that may fire now gives an item and has an `ask`
- THEN the panel offers the words of the `ask`, and no "Ask for: <item>" for that trigger

#### Scenario: Showing an item from the Show tray
- GIVEN a carried item that no line of the character's answers, but that does something used on them
- WHEN the player picks it from the Show tray
- THEN it plays as the "Show: <item>" offer does

#### Scenario: The backend out of reach
- WHEN the backend can't be reached and the player talks to the bartender
- THEN she is lost in thought for a moment, the panel says the game can't reach the improvised chat and that the conversation is over, and the player keeps playing

### Requirement: Fallbacks are tried once and logged
Before answering a turn without the model, the backend SHALL ask it once more after a quick failure (an error, or an answer that isn't one), not after a timeout or a spent budget, and SHALL log every fallback with its reason (unavailable, turns or budget).

#### Scenario: A quick failure is tried again
- WHEN the model fails quickly, or answers with no line (a thinking model that spent its tokens), on a turn
- THEN the backend asks it once more; if that fails too, the character gives its canned line with the reason "unavailable", and both failures are in the backend's log

### Requirement: The end of a conversation is clear
When a conversation ends, because the character ended it or the AI didn't answer and the character holds nothing more for the player, its last line SHALL stay up with "The conversation is over." under it, and the suggested replies and the reply box SHALL go, leaving Leave. The drawer SHALL keep its size and the talk so far, and the close-up SHALL hold while it is up.

#### Scenario: The character ends it
- WHEN a turn ends the conversation
- THEN the character's line stays up, "The conversation is over." shows under it, and only Leave is left

#### Scenario: The drawer stays until Leave
- WHEN a conversation is over
- THEN the drawer is as tall and wide as it was, with the talk in it, and Leave closes it

#### Scenario: What ended it is still playing
- WHEN the last turn also plays lines or moves in the room
- THEN "The conversation is over." shows only once they have played out

### Requirement: Milk at the bar
The bartender SHALL pour the cat a Milktini, on the house, when he orders one in Act 1 or 2 (her trigger `serve-milk`), once a game; without the AI the conversation offers the order as a line to say. Using it on its own SHALL drink it. Act 1 needs one for Gordon Ram-sey's omelette: once Gordon has asked for it, the cat SHALL NOT drink one until it passes, and if he has none left she SHALL pour one more (`milk-for-omelette`). Otherwise, asked for another, she SHALL pour nothing.

#### Scenario: Ordering milk
- GIVEN the cat is talking to the bartender
- WHEN he orders a Milktini
- THEN she pours one, setting off her trigger, and "Milktini" is in the inventory

#### Scenario: Milk without the AI
- GIVEN the player's AI turns for the day are used up
- WHEN the player talks to the bartender and picks the line ordering a Milktini
- THEN she says she pours it, on the house, and "Milktini" is in the inventory

#### Scenario: Drinking the milk
- GIVEN Gordon has not asked the cat for an omelette
- WHEN the player uses the Milktini
- THEN it is gone from the inventory and the cat remarks on the drink

#### Scenario: A repeat order
- GIVEN the bartender has poured the cat his Milktini, and Gordon has not asked him for an omelette
- WHEN he orders another
- THEN she pours nothing, nodding at the one he holds or, once it's drunk, teasing him that it's one a night, and no second one is offered without the AI

### Requirement: NPCs show how they feel
A character's line SHALL be said with its `gesture` and `mood` where it has them: from a conversation's line node, a `say` effect, or the AI's turn (which the backend keeps only when valid). The gesture, else the mood's clip, else a beat (a nod for "Yes", a headshake for "No", sometimes a shrug for a question) SHALL play as the line starts; `surprised` shows on the face while the line is up.

#### Scenario: NPCs show how they feel
- GIVEN the AI answers a turn with the mood "smug"
- WHEN the character's line comes up
- THEN it plays `smug` over its talk, and an answer with the mood "angry" is played with no mood

### Requirement: Listening and varied talk
A character SHALL play a talk loop only while a line of its own is up: in a conversation with the player it SHALL `listen` otherwise. Each line SHALL be said with one of the talk loops its model has (`talk`, `talk_b`, `talk_c`), chosen by the line's text so it plays the same each time, and an exclamation with `talk_c`.

#### Scenario: Listening while the player chooses
- GIVEN the player is in a chat with a character
- WHEN the player's options are shown
- THEN the character plays `listen` or `idle`, not a talk loop

#### Scenario: Varied talk
- WHEN one character says three different lines
- THEN more than one talk loop can be played for them

### Requirement: Talking mouths
A character's mouth, and the player's, SHALL open and shut a few times a second while a line of theirs is up, in the room or in a chat, and SHALL be shut otherwise. A model's mouth is the open mouth its face makes, its own `face_mouth_open`, or a `jaw` node (asset contract); a model with none of them keeps its face.

#### Scenario: The mouth moves while the line is up
- WHEN the player says a line
- THEN their mouth moves while the line is up, and is shut once it is gone

### Requirement: Deals
A character MAY offer deals: what it asks, what it gives and what it needs first. A deal's state (unrevealed, stated, ready, done) SHALL follow the game and the goal it reaches, so nothing about it needs a flag. What it asks and why not yet describe what is needed, never the item or a number.

#### Scenario: A deal follows the game and its goal
- GIVEN a character with a deal that reveals a hidden goal and reaches it once its conditions hold
- WHEN the deal is evaluated across its lifecycle from unrevealed through stated, ready and done
- THEN its state is unrevealed before stating, stated while its requirements fail, ready once they hold, and done once given, its goal is reached, or its act is over

#### Scenario: Qualities, never answers or numbers
- GIVEN a deal whose `asks` or `notYet` names an item from its `show` or `requires`, or contains digits
- WHEN the content is validated
- THEN validation refuses the deal with a clear problem

### Requirement: Deals in play
A deal SHALL be stated and given through the character in a conversation, or without the AI through its face: Ask while unrevealed, Show for an engine-judged deal that is ready, Say for one the character judges; while stated and not ready yet without the AI, its first holding `notYet` text SHALL be shown. A done deal is never offered again.

#### Scenario: Model reveal and Show
- GIVEN a character with an engine-judged deal that has a reveal step and takes an item
- WHEN the model states the deal in conversation and the player then shows the item
- THEN the deal's reveal effects run first, showing gives the deal deterministically, and the done deal is never offered again

#### Scenario: Without the AI
- GIVEN the AI is unavailable and a character has a deal
- WHEN the player talks to the character in each deal state and picks the offered face
- THEN the panel offers Ask while unrevealed, Show for a ready engine-judged deal, and Say for a ready model-judged deal, and picking each face plays the reveal or give with its authored line

### Requirement: Deals with a choice
A deal MAY let the player choose what it gives from what the character plays; the character SHALL agree to the choice in conversation, or the player SHALL be able to pick it without the AI. With or without the AI, the panel SHALL offer such a band deal as buttons: "Will you join my band?" until it is ready, answered with the deal's reveal or its first holding `notYet`, then "Ask to join: on <instrument>". A repeatable deal SHALL be able to be given again.

#### Scenario: Recruiting a musician on a chosen instrument
- GIVEN a musician character with a `choose` deal drawn from what they play
- WHEN the model agrees with an instrument choice, or the player picks "Ask to join: on <instrument>" without the AI
- THEN the musician joins the band on that chosen instrument

#### Scenario: Asking a musician to join
- GIVEN a musician character with a `choose` band deal that is not ready yet, in a conversation where the AI answers
- WHEN the player picks "Will you join my band?"
- THEN the musician says the deal's first holding `notYet` text and does not join, and once the deal is ready the panel offers "Ask to join: on <instrument>"

#### Scenario: Asked back too soon
- GIVEN a musician who joined the band and has just left it, with a repeatable band deal that is not ready again
- WHEN the player asks the musician to come back
- THEN the musician refuses with the deal's first holding `notYet` text, and does not say yes or repeat what it first asked for

#### Scenario: A repeatable deal
- GIVEN a character with a `repeat` deal
- WHEN the deal is given
- THEN it does not move to done and can be given again

### Requirement: Hints
A goal or deal MAY have hints in steps, each unlocked after a number of story steps since the goal appeared or after asking about it. Time alone SHALL never skip a step: the first ask gives the first step, however long the goal has been open, and each further ask at most one step more, unless a step's own number of asks is reached. Characters that give hints SHALL be told the steps reached, and give them in conversation or without the AI. Only the last step MAY name the solution item.

#### Scenario: Steps and asks reach a hint-giver's prompt
- GIVEN an open goal or deal with step 1 after 5 story steps and step 2 after 2 asks, and a character with `givesHints`
- WHEN 5 story steps pass after the goal appeared
- THEN the hint-giver's prompt includes step 1 as "If he seems stuck on <goal>, you may say: <text>"
- AND WHEN the player asks a hint-giver about the goal twice
- THEN the hint-giver's prompt includes step 2 instead, while non-hint-givers never get hints

#### Scenario: The first ask gets the vaguest hint
- GIVEN an open goal with three hint steps, open long enough for story steps to unlock them all
- WHEN the player asks a hint-giver about it for the first time
- THEN the hint-giver says the first step
- AND the second ask gives the second step, and the third ask the third

#### Scenario: Hint without the AI
- GIVEN the AI is unavailable, a hint step is unlocked for an open goal or deal, and the player talks to a hint-giver
- THEN the conversation offers "Any idea how to <goal>?"
- AND picking it has the hint-giver say the highest unlocked hint step as a canned line
- AND the conversation goes on, with the same replies to pick from
- AND hints never take the place of a reply that moves the story on: with more to offer than fits, one hint comes before the replies that only add colour, and no more

### Requirement: Town questions leave room for the character's own
In a written chat with more to offer than fits, questions that several townsfolk can answer (spread knowledge) SHALL NOT take every place: when two or more of them are offered and none of the character's own topics is, the last of them SHALL give way to the character's first own topic.

#### Scenario: The fox and the Co-op's ban
- GIVEN the NO FOXES sign is up, and the player has three open questions that the fox and others in town can answer
- WHEN the player talks to the fox in a written chat
- THEN one of the replies offered is about the fox going into the Co-op

### Requirement: One question, offered once
A written chat SHALL NOT offer two replies that ask the same, as a reply or as a button, and once one of them is asked SHALL NOT offer the others until a new conversation. The story's own question SHALL be the one kept, else a topic that gives something, else the one of the most particular stage. A topic that gives something SHALL never be left out for this.

#### Scenario: What asks the same
- GIVEN two replies in other words
- WHEN they are about nearly the same things and the same names, for the same kind of answer
- THEN they ask the same
- AND a topic asks the same as one of the story's own questions when it is about most of what that question is, for the same kind of answer, whatever names or words it adds

#### Scenario: Two wordings of one question
- GIVEN Billy can answer the objective's question "How do I set up my page online?", and his written chat has "How do I set up a page on The Bird Place?"
- WHEN the player talks to him
- THEN only the objective's question is offered
- AND once he has answered it, the other is not offered either

### Requirement: Nothing new left to ask
In a written chat, with nothing left that the player hasn't heard, the topics offered again SHALL be the ones of the character's most particular stage, never what always holds.

#### Scenario: The cop, a third time
- GIVEN the player has asked the cop everything, some of it about the map he marked and some about himself
- WHEN the player talks to him again
- THEN only the questions about the map are offered

### Requirement: Replies read after the answer
What the cat can say under a written reply SHALL be read from the story as the reply leaves it: with a trigger it sets off fired, and what it gives given.

#### Scenario: A condition just told
- GIVEN asking the crow how to convince him makes him lay down his condition
- WHEN the player asks it
- THEN a question that only holds before the condition is told is not among the replies under his answer

### Requirement: Somebody else's business
A suggested reply that stands for one of the cat's open goals or questions SHALL NOT name a character other than the one he talks to, unless this one can answer it or help with it.

#### Scenario: Edgar's song and the onion
- GIVEN the open goal of bringing Edgar an original song, which the onion at the bar knows nothing about
- WHEN the player talks to the onion
- THEN no reply asks the onion whether he can bring Edgar a song

### Requirement: One story, told once
In a written chat, a topic whose reply tells again, in other words, what the character told already in the conversation SHALL NOT be offered in it, nor in a later one while there is something new to ask. A topic that gives something SHALL never be left out for this.

#### Scenario: The same story under another question
- GIVEN a character has two topics whose replies tell the same story in other words, and a third that tells something else
- WHEN the player asks one of the two
- THEN the other is not offered again in that conversation, and the third is
- AND in the next conversation neither of the two is offered while the third has not been asked

### Requirement: Everyone's pronouns
A character MAY have `pronouns` (`he`, `she` or `they`, schema 1.87). A character's conversation SHALL be told the pronouns of every other character its prompt mentions (by name, first name or role), and the cat's, so it never guesses anyone's gender.

#### Scenario: Talking about the bartender
- GIVEN the bartender Nina has `pronouns: "she"` and another character's prompt mentions the bartender
- WHEN the player talks with that character
- THEN its prompt says to refer to Nina (the bartender) as she/her, and leaves out characters it doesn't mention

#### Scenario: Pronouns are he, she or they
- WHEN a character's `pronouns` is anything else
- THEN the content is refused with a problem on that field

### Requirement: Prompt inspection and device reply evaluation
The backend SHALL expose `POST /dialogue/prompt` (a turn's exact messages and tools, no model call) and `POST /dialogue/evaluate` (a device reply judged by the server's rules). With a conversation sent in the body they SHALL serve dev and local sessions only. With the account's own conversation (`use_store`, `record`), as the game uses them, they SHALL serve any signed-in session.

#### Scenario: Building a prompt without calling the model
- GIVEN a dev-site session or local development server
- WHEN a client posts a character, game state, reply and conversation history to `POST /dialogue/prompt`
- THEN the backend answers with the exact chat messages and tool definitions `POST /dialogue/turn` would send to the model, without calling the model, spending turn allowance, or storing history
- AND a production-site session posting a conversation of its own is refused with 403

#### Scenario: Evaluating a device model reply through the server's rules
- GIVEN a dev-site session or local development server
- WHEN a client posts a device model's raw output and tool calls to `POST /dialogue/evaluate`
- THEN the backend runs `parse_answer` and `fired_triggers` against that turn's offered triggers, returns whether the JSON parsed, the cleaned line, options, mood, gesture, accepted triggers, rejected tool calls, and updated stateless history, without storing anything
- AND unparseable raw output sets `parsed` to false and returns the scripted fallback with `reason` `"unavailable"`

#### Scenario: Recording device turns in the conversation store
- GIVEN any signed-in session playing the game with a device model
- WHEN a turn requests `POST /dialogue/prompt` with `use_store: true` and posts a valid device reply to `POST /dialogue/evaluate` with `record: true`
- THEN the backend persists the concluded turn in `DialogueStore` so subsequent server or device turns see the full conversation history
- AND an unparseable device reply with `record: true` leaves `DialogueStore` unchanged so a fallback `POST /dialogue/turn` runs cleanly
- AND a memory note in the device's reply is not kept

### Requirement: The AI lab
On the dev site, in the dev Android app and in local builds, `?ai-lab` SHALL open, once signed in, a page that plays the same turn with a character through the server's AI and each on-device model available there, side by side, from a chosen character and game state. A model that isn't available SHALL say so in its own column. The production site and app SHALL have no such page.

#### Scenario: Comparing the models on one turn
- WHEN a collaborator opens `?ai-lab` on the dev site, picks a character and says something
- THEN each available model's reply to it shows in its own column

#### Scenario: On the production site
- WHEN a player opens the production site with `?ai-lab`
- THEN the title screen is shown as usual

### Requirement: Character AI setting
The game's Settings menu SHALL offer a kept "Character AI" choice: the server's AI ("AI chat") by default, a model on the player's device, or "Offline" (written chats, no AI). Options the device can't run SHALL be disabled with their reason, and one that must be downloaded SHALL offer Load. Device turns SHALL run `/dialogue/prompt`, the device model, then `/dialogue/evaluate`, falling back to `/dialogue/turn` on failure, with a badge on the dialogue panel naming the model that answered.

#### Scenario: Playing a turn with a selected device model
- GIVEN the player selects an available device model under "Character AI" in the Settings menu
- WHEN the player talks to a character
- THEN the turn runs through `/dialogue/prompt`, the device model, and `/dialogue/evaluate` (recording history), applies the result identically to a server turn, and shows a badge naming that device model on the dialogue panel

#### Scenario: Falling back to the server when a device model fails
- GIVEN a device model is selected under "Character AI"
- WHEN the device model is unavailable, throws an error, times out, or emits unparseable output on a turn
- THEN that turn falls back to `/dialogue/turn` on the server and the dialogue panel's badge names Server and why the device model fell back

#### Scenario: Only the models a build can run
- GIVEN the production web build
- THEN the Character AI choice offers AI chat (the server), Browser and Offline only, the Android app adds On-device, and only builds with dev tools add WebGPU Gemma
- AND with AI chat selected no badge is shown

#### Scenario: Talking offline with written chats
- GIVEN the player selects "Offline" under "Character AI" in the Settings menu
- WHEN the player talks to a character
- THEN no AI is asked: the character opens with its written line for where the story is (the stage whose conditions hold, most particular first), the cat's replies are the written questions, each answered by its written reply and not offered again in that conversation, and a goodbye
- AND on a later visit a question already answered is offered again only once nothing new is left to ask, or when its reply has changed or gives something, also after the page is loaded again
- AND what moves the story on is offered as the game's own buttons (Show, Ask for, deals, answers, hints), as when the AI can't answer, without saying anything went wrong
- AND songs, the week's news and a board's story are the game's own, as when the AI can't answer
- AND a question still on a button is answered with its own reply, even once the reply before it moved the story to another stage of the chat
- AND the written chats are the engine's, with the game's own stages (`content/chats.json`, schema 1.94, the ones fixed in Annie) in place of the engine's with the same id

#### Scenario: A written reply closes the conversation
- GIVEN the player talks offline to a character with a written question whose reply `ends` the conversation (schema 1.101)
- WHEN the player asks it
- THEN the character says the reply, the conversation is over and only Leave remains, whatever else was on offer
- AND when the question is one that moves the story on, the reply is said in place of the game's own line for it, and the story still moves on

#### Scenario: A written question only shows when it fits
- GIVEN a written question has conditions of its own (`when`, schema 1.103)
- WHEN the player talks offline to the character
- THEN the question is offered only while they hold, besides its stage's
- AND a question the story itself asks and answers is offered only when the story offers it, though a chat kept from the dev site has it among its lines
- AND a hint asked for in a kept chat is offered only while its objective is open: shown, and not reached yet

#### Scenario: A written reply gives something
- GIVEN a written question whose reply `gives` an item, an objective, a fact or a place on the map (schema 1.103)
- WHEN the player asks it offline
- THEN the player gets it as the reply is said, an item only if they never had it
