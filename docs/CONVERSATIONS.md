# Conversations as graphs

Status: design (Phase 2 of the "everything is a conversation" direction, 2026-12-04).
Phase 1, a goal's `onReach` (schema 1.13), is in. This document covers the rest.

## Why

Today one story moment is written in several places, each in a different form:

- **Hotspot interactions:** `say` lists, with `talk` to open the AI panel and `chat` to put a cutscene's lines in it.
- **Room cutscenes:** `onStart` reactions.
- **Characters' improv:** `playerObjective`, `briefs` and `triggers`, with a `useItem` per trigger as the way forward without the AI.
- **The "offers"** that PR 284 adds to a conversation the AI did not answer.

Each moment that can happen more than one way was copied into each form. "All three crows agree" had about 12 copies. Phase 1 removes those copies for consequences of a goal. This design removes the rest by making each moment one thing: a **conversation**. A conversation is a graph of scripted lines, player choices, AI improv turns and effects. It plays in the room, as a cutscene, or in the chat window.

The owner added a structure for what characters say in improv (2026-12-04). Each NPC has a personality, goals of its own, knowledge it can give, and outcomes it can set off. The player carries open questions that are generated from game state, and asks them of everyone until someone who knows the answer gives it. That structure replaces the hand-written briefs and hints, and it is part of the same graph: answering a question is an improv outcome, and the offline fallback offers it.

Annie already models this. A `conversation` game object has `entry` and `nodes` of five kinds: `line`, `choice`, `action`, `branch` and `improv`. An improv node has `outcomes` and a `fallback`. Today Annie's export refuses everything but a single improv node (schema 1: "plays improvised conversations only"). So most of the work is in the engine, and in letting Annie export what it can already author.

## The model

A conversation lives in `content/conversations/<id>.json`, one file per conversation, so story-sync diffs stay small:

```jsonc
{
  "id": "sheryl-talk",
  "character": "sheryl-caw",        // whose conversation it is: its chat window, its improv sheet
  "entry": "hello",                  // the node it starts at
  "play": "chat",                    // default play mode: "chat" | "room" | "cutscene"
  "nodes": [ ... ]
}
```

### Nodes

Each node has an `id` that is unique in its conversation. `next` names a node of the same conversation; `null` ends the conversation.

| Node | Fields | What the engine does |
| --- | --- | --- |
| `line` | `speaker` (a character, or `"player"`), `text`, `next` | Says the line, held up for `speechMs` (the room or cutscene), or shown in the panel until the player continues (chat). |
| `choice` | `options: [{ text, when?, next }]` | Offers the options whose conditions hold, numbered, as the panel does today. With none, it goes to the first option without `when`, or ends. |
| `action` | `effects`, `next` | Runs the effects through `runEffects`: every effect of today, `reachGoal` with its `onReach` included. A `goTo` ends the conversation, as it does now. |
| `branch` | `if: Condition[]`, `then`, `else` | Goes on to `then` when every condition holds, otherwise to `else`. |
| `improv` | `persona`, `knows`, `mustNotReveal`, `brief: [{ text, when? }]`, `mustSay`, `outcomes`, `fallback`, `canned`, `turnLimit` | AI turns with the character (below). |

### Improv nodes and their outcomes

An improv node is one stretch of free conversation with an AI character. Its **outcomes** are what that stretch can lead to. They replace a character's `triggers`:

```jsonc
{
  "id": "own-song",
  "when": "the cat has actually sung you a song and sworn it is his own",  // judged by the model (today's trigger `condition`)
  "requires": [{ "has": "master-song" }, { "not": { "goal": "own-song" } }], // the engine's own check (today's trigger `when`)
  "line": "Now that's a song of your own. I agree.",                       // said when it is taken without the model's words
  "useItem": "master-song",                                                 // the way to this outcome without the AI (below)
  "effects": [{ "reachGoal": "own-song" }],
  "next": null                                                              // or a node to go on to; null leaves the improv node running
}
```

- **Several outcomes:** a node may have any number of them. The backend offers the model the ones whose `requires` hold (the fire tool, as for triggers today), and the rules check `requires` again before running one. Each outcome is taken at most once a game; `GameState.fired` keeps `<conversation>/<node>/<outcome>`.
- **`next`:** an outcome can move the conversation on to a scripted node, such as a line, a choice or a cutscene beat. With `next: null` the improv goes on.
- **Fallback, per improv node:** the node's `fallback` is what happens when the model can't be used. That covers no network, being signed out, a spent budget, an unusable answer, or `turnLimit` reached. It is:

  ```jsonc
  "fallback": {
    "line": "Lost in thought, the crow taps the guitar case. Show me, honey.",  // said in the character's voice
    "offer": "outcomes",            // offer the outcomes whose requires hold as choices: "Show: guitar", "Ask about: the stage"
    "effects": [],                  // optional, run once
    "next": null                    // or a scripted node to go to instead
  }
  ```

  `offer: "outcomes"` generalises PR 284's offers. Each outcome whose `requires` hold becomes a choice: "Show: <item>" when it has a `useItem`, otherwise its `line`. Picking one takes the outcome exactly as the model would, saying its `line`. So progress never waits on the AI, and the way forward without it is written on the node, next to the outcome itself.

### The NPC model

Each character gets the same structured model in Annie. Today's free-text `briefs`, `playerObjective`, persona and knows strings are replaced by four fields in `content/characters.json`:

```jsonc
{
  "id": "bartender",
  "personality": "Dry, unhurried and quietly kind, with a soft spot for the new cat. Gossips a little at a time.",
  "goals": [                                   // what the NPC wants, steering its improv
    { "text": "Keep the bar running and the kitchen staffed", "when": [] }
  ],
  "knows": ["mayor-office", "shop-strings", "russell-trusts-mayor"],   // knowledge items it can give
  "outcomes": [ ... ]                          // what it can set off: today's triggers, as improv outcomes
}
```

- **`personality`:** how the character talks. It is always in the prompt.
- **`goals`:** what the character itself wants, with optional `when` conditions. They give the improv somewhere to go once the player's business with this character is done. That is the general form of the "improv after objectives" fix: with no open question to answer, the NPC pursues its own goals instead of re-asking for what it already has.
- **`knows`:** the knowledge items this character can give (below).
- **`outcomes`:** the character's triggers, now improv-node outcomes (see "Improv nodes and their outcomes").

The NPC model is the character's own, wherever it talks. An improv node in any of the character's conversations inherits it: its `personality`, `goals`, `knows` and `outcomes`. The node adds a situational `brief`, `mustSay` or outcomes of its own on top. So the Annie conversation's `persona` and `knows` strings become the character's `personality` and knowledge items, and a character with only one improv node writes nothing on the node itself.

### Knowledge and the player's open questions

A new content file, `content/knowledge.json`, holds two lists:

```jsonc
{
  "questions": [
    {
      "id": "where-mayor",
      "text": "Where do I find the Mayor?",
      "opensWhen": [{ "flag": "mayor-lead" }],               // generated from game state; or opened by an effect
      "closesWhen": [{ "flag": "mayor-office-marked" }]       // optional: closed by state as well as by an answer
    }
  ],
  "knowledge": [
    {
      "id": "mayor-office",
      "answers": ["where-mayor"],
      "fact": "The Mayor's office is off the High Street.",  // what the model is told it may say
      "line": "Her office is off the High Street, kid. I'll mark it on your map.",  // offline and fallback wording, in the giver's voice (it may be overridden per NPC)
      "common": true,                                         // anyone who isn't a stranger to Punland can give it
      "effects": [{ "set": "mayor-office-marked", "to": true }]  // what learning it does: mark the map, add goals...
    }
  ]
}
```

**Questions.**
- A question is **open** while its `opensWhen` conditions hold and it is neither answered nor closed by `closesWhen`. A new effect, `{ ask: QuestionId }`, also opens one: for example, Russell's "Prove you live here" opens "How do I prove I live here?".
- **The player model** is the list of open questions, in priority order. They are listed in the goals panel under the current goals, as "Ask around: Where do I find the Mayor?".
- **In conversation:**
  - the suggested replies include the open questions that this NPC has not been asked yet;
  - the improv prompt tells the model which open questions the player has;
  - the player asks pretty much everyone until someone answers.

**Objectives are topics too (schema 1.31, #443).** Every goal of the current act that is shown and not reached is something the player can ask any character about, as an open question is, until it is reached. A goal's `ask` gives the player's words ("Is there any work going?"); left out, the option asks its name as a question ("How do I convince Russell Caw?"), and put to the character it names, that name reads "you" ("How do I convince you?"); `ask: false` keeps the goal out of chats (a parent goal, "Arrive in Punland"). A character **can help** with one when it can give a knowledge item that answers the goal, or one of its triggers or outcomes reaches or adds the goal or a goal under it (its own triggers, and interactions on its hotspots, of the act being played count even while they wait for something else). The improv prompt lists the open objectives it can help with, with the item's `fact`, and those it can't, which it must not invent a way for: it may shrug, or say who might know. Only a question or objective it can answer or help with is suggested as the player's first reply: a question it answers first, then an objective it answers, then the deepest goal it helps with. A trigger of another act is never told as "not yet", and one spent without firing is told as no longer to do, never as something that happened. Without the AI, a character with an item answering the goal offers the goal's question (its `ask` words, or "How do I <goal>?"), which says the item's `line` and runs its effects. The game sends the objectives by id with their names (rules `openGoals`), and those the character's triggers help with (`helpsWith`).

**Knowledge items.**
- A knowledge item **answers** one or more questions, or goals (by the goal's id; no question has a goal's id).
- It is **unique** when it is in exactly one character's `knows`, and **common** (`common: true`) when any character may give it. A character can opt out with `doesNotKnow`, for example the Song Master's dog, who knows nothing of Punland.
- **When a character who knows an answer gives it:**
  1. The answer can be given by the model (an outcome `answer:<knowledge>` offered like a trigger), by a scripted node, or offline.
  2. The question closes.
  3. The knowledge item's `effects` run: the map is marked, goals open, flags are set. They go through `runEffects`, so a `reachGoal` among them runs the goal's `onReach` (Phase 1).
  4. `GameState.known` keeps the item.

**Knowledge spread around town (schema 1.58).** A knowledge item that isn't common can be `spread` among townsfolk, so the people on the street differ from game to game:

```jsonc
"spread": {
  "among": ["snoop-hog", "tina-turnip", "dolly-partridge", "melonia"],  // who might know
  "holders": 1,                                                          // how many of them know it, this game
  "pointers": 2,                                                         // how many of the rest know who does
  "refer": "Not me, sugar. {name} would know. Try {where}."              // optional; {name} the holder, {where} their room's place name
}
```

- The game's seed (`GameState.weekSeed`, saved) picks the holders and pointers (domain/spread.ts), so a save keeps its town.
- Holders and pointers name characters who talk freely. A character whose chat of the act is a written conversation says only what is in it, so keep them out of the `among` of an item with pointers: a neighbour could send the player to somebody who has no such reply (`tests/unit/pointers.test.ts`).
- A **holder** gives the item as if it were in its `knows`: answer trigger, question offer, effects.
- A **pointer** gets a `refer-<knowledge>` trigger while a question the item answers is open: it names the holder and where they are, with the model's words or the `refer` line offline. Nothing becomes known, and the goals panel adds "Try <name>." to the question.
- Anyone else in `among` shrugs, as any character without the answer does.
- The backend gets `holds` and `refers` (ids) for the character talked to; Annie's export puts a spread item on each `among` character's sheet with `spread: true`, and the backend names the holder from its sheet.

**Offline fallback, per question.** Without the AI, a character who knows the answer to an open question offers it as a choice, "Where do I find the Mayor?". Picking it says the item's `line`, in that character's voice or a per-NPC override, and runs the same effects. A character who doesn't know says its personality's shrug line. The game stays playable with no AI, and the answer is written once, on the knowledge item.

**How the prompt is built.** The TypeScript engine (`frontend/src/domain/prompt.ts`) is the only evaluator of conditions (#547). Before a turn, it compiles a `PromptPlan` of ids — holding condition ids (8-hex FNV-1a over canonical JSON) for each sheet list and world `says`, each trigger's state (`open`, `notYet` with its holding `not_yet` condition id, or `later`), answerable and already-told knowledge ids, and unlocked hint steps (plus `DealFact.not_yet` on stated deals) — and sends it in `state.plan`. The backend renders the prompt purely from the character's sheet and those ids, never evaluating conditions itself, and refuses unknown ids with HTTP 400 (the client drops them and retries once):
1. The character's `personality` and `situation`/`knowsText`/`mustNotReveal` entries whose condition id is in the plan.
2. Its `goals` and `brief`/`must_say` lines whose condition id is in the plan.
3. The player's open questions **that this character can answer** (`plan.answers`), with the knowledge item's `fact`. The model may answer them; answering is an outcome that it reports.
4. The open questions it **can't** answer. The model must not invent an answer; it may say who might know, a common-knowledge hint.
5. **What's already done:** the knowledge items already told (`plan.told`), its fired outcomes, and the reached goals in words (today's `story`). With this the character never asks for something again or repeats a hint, which is what the hand-written "never ask again" briefs do today.
6. Its `open` triggers (`plan.triggers`), `notYet` refusal reasons, and active deals (`state.deals`), plus any unlocked hints (`plan.hints`) and holding `says` (`plan.says`).

Briefs stay readable during the migration as `extra` text, for any situation the structure can't express. The target is none.

**Lint (Annie).**
- An open question nobody can answer is an error: no character knows an item that answers it, and it isn't common. That's a dead end.
- A unique knowledge item held by a character who can't be reached while its question is open is a warning.
- A question that never opens, and a knowledge item that answers nothing, are warnings.

### What everyone knows: `says.json`

`content/says.json`, which a game may leave out, holds facts about the world that every character is told, in the prompt, while their conditions hold (dialogue spec, "The game in words"):

```jsonc
{
  "says": [
    { "text": "Money in Punland is the Pund." },            // no `when`: always told
    {
      "when": [{ "act": "2" }, { "stat": "score", "atLeast": 200 }],
      "text": "The cat from Literal Village is a rising name."
    }
  ]
}
```

- **Stats in words, never numbers.** A line is how a stat or a hidden score reaches the characters, so its text says what the number means. A digit in a `text` is a content warning, not an error: the game still plays, and on the dev site and in local builds dev mode lists the warning in its Warnings tab.
- **Keep them short, and few at once.** Lines that hold are always told whole. They count towards the limit on the game's state in the prompt (`STATE_MAX_CHARS` in the backend's `conversation.py`, less for on-device models), so long ones shorten the rest: the band, the charts, the newest song.
- **A malformed line** makes the browser refuse the game, as any content problem does. The backend, which reads a bundle on its own, leaves out that line alone and logs it.
- **Not a knowledge item.** A `common: true` item in `knowledge.json` answers a question the player asks and may have effects. A `says` line answers nothing and does nothing: it only keeps characters right about the world.
- **Two copies for Tune Story.** The backend deploys with its own, `backend/src/punland_api/content/says.json`, which must be identical to `frontend/src/content/says.json` (`backend/tests/test_content_packaging.py` checks it).

### Play modes

A conversation plays in one of three modes. The node graph and the rules are the same in all three; only presentation and pacing differ.

| Mode | Where the lines go | Input | Today's equivalent |
| --- | --- | --- | --- |
| `room` | speech over the speaker in the room | The player keeps the room. Lines are clicked or wait their time. A choice or improv node opens the panel only for that node. | interaction `say` lists |
| `cutscene` | speech in the room, the camera free to `zoom`, `move` and so on in `action` nodes | No input, paced (`wait` after every line). `.` skips a line. | room `onStart`, an exchange |
| `chat` | the conversation panel, close up | Only the panel is played. | `talk`, `chat` |

The conversation's `play` is the default. An effect may override it: `{ "converse": "sheryl-talk", "play": "cutscene" }`. A node may set `play` to switch mode mid-conversation, for example a cutscene that ends in a chat. That is what a `chat` effect followed by `talk` does today.

**Overheard chatter is not a conversation graph.** What characters in a room say to each other as the player comes by is written on the room (`Room.chatter`, schema 1.104, scenes spec "Overheard chatter"). It has no choices, effects or improv, and it must never take the player's input, whereas a `room` conversation holds it between lines. It is still written once: a moment that does something, or that the player takes part in, is a conversation.

### Starting a conversation

- **New effect** `{ converse: ConversationId, at?: NodeId, play?: Mode }`. It replaces `talk` (a character's improv) and `chat` (a cutscene in the panel). A hotspot's `talk` interaction becomes `converse`.
- **Character default:** `Character.conversation?: ConversationId`. Talking to a character with no matching interaction opens it.
- **Item on a character opens their chat:** using an item on a character's hotspot, when none of its own interactions takes the item, opens the character's default conversation in chat mode, with the item as context.
  - The engine goes to the entry node with `GameState.conversation.item = <item>`.
  - An improv node is told "The cat shows you: <item name>". The backend gets `shown: item`, and an outcome whose `useItem` is that item may fire at once. Without the AI, that outcome is taken directly, saying its `line`, as `useItem` triggers work today.
  - With no outcome for the item, the model answers in character. Without the AI, the item's `noUse` line is the fallback.

  So "show the guitar to Sheryl" and "tell Sheryl about the guitar" are the same moment, written once on her outcome.
- **Room cutscenes:** `Room.onStart` keeps its reactions, but a reaction may be a single `converse` with `play: "cutscene"`. The engine plays it once per its `when`, as it does now.

### Engine state and commands

```ts
GameState.conversation?: {
  id: ConversationId; node: NodeId; play: Mode;
  item?: ItemId;            // the item it was opened with
  turns: number;            // in the current improv node, for turnLimit
}
```

Commands:

| Command | What it does |
| --- | --- |
| `converse` | Begin, also from an effect. |
| `choose` | Pick a choice option, by its index among those shown. |
| `continue` | Past a `line` in chat. |
| `improvTurn` | The backend's turn: the outcome id it took, or none. |
| `takeOutcome` | Take an outcome without the AI: an offer, or a `useItem`. |
| `leave` | Leave the conversation. |

Rules:
- The rules walk `line`, `action` and `branch` nodes on their own until they stop at a `choice`, an `improv` node, a held line, or the end.
- They emit `conversationNode` events that the UI and the 3D renderer follow.
- `say` events still come for each line, so the mirror, animation, song memories and the e2e tests keep working.

### Backend

- **Turn request:** `POST /dialogue/turn` takes `{ conversation, node }` instead of `character`. The sheet for an improv node is built from the node: persona, knows, brief and so on. Annie's export already writes these sheets for a single improv node (`characters/<id>.json`); it moves to `conversations/<id>/<node>.json`.
- **Outcomes:** `fired` becomes `outcome`.
- **Old games:** a character sheet is still read for a bundle that names no conversations.

## Migration path

Each step is its own PR, or a punland and Annie pair, and keeps main green and the game playable. Content moves in Annie: re-read before saving, never delete acts, and carry each export in the punland PR.

**1. Graphs in the export format (schema 1.14). Engine only; no content moves.**
- **Engine:**
  - reads `content/conversations/*.json` with the validator;
  - plays `line`, `choice`, `action` and `branch` nodes in chat mode;
  - plays an `improv` node by today's machinery: the character's sheet, with its triggers as the node's outcomes.
- **Annie:**
  - lifts the "one improv node" refusal for 1.14 and exports the graph;
  - the linter walks node effects (it already does);
  - the validator pin is bumped.

**2. The offline fallback per improv node.**
- **Engine:** `fallback` with `line`, `offer: "outcomes"`, `effects` and `next`. PR 284's computed offers become the default when a node gives no fallback, so behaviour doesn't change until content writes one.
- **Annie:** the fallback editor (the schema has `fallback`; add `line` and `offer`), and a lint warning for an improv node without one.

**3. Item on a character opens their chat.**
- **Engine:** the `item` context, `useItem` on outcomes, and `noUse` as the last resort.
- **Content:** each character gets a default conversation: an entry improv node whose outcomes are its triggers, with `playerObjective`, `briefs` and `triggers` moved onto the node. Its hotspot's `talk` interactions become `converse`.
- **Removed copies:** the crows' and the bartender's `use <item>` interactions that only fire a trigger, about 10 today. Characters' `triggers` stay readable until every one has moved; then the validator rejects them, with a schema minor bump.

**3b. The NPC model, knowledge and open questions.** This step replaces briefs and hints.
- **Engine:**
  - `content/knowledge.json`;
  - `GameState.known` and the open questions derived from state;
  - the `ask` effect and the `answer` outcome;
  - the offline question choices.
- **Backend:** builds the prompt from personality, the NPC's goals, the questions it can answer and what's done.
- **Annie:**
  - editors for knowledge items, questions, and who knows what (a matrix of characters by knowledge);
  - personality and goals per character;
  - lint for unanswerable questions.
- **Migration, character by character:**
  - **Bartender:** her hint triggers (`shop-tip`, `mayor-tip`, `mayor-tip-ticket`) become knowledge items: "Where do I get a string?" (the music shop, common) and "How do I prove I live here?" (the Mayor, unique to the bartender). Her "never ask again" briefs become "what's done".
  - **Beet cop:** "Where are the musicians?" becomes a common answer whose effect marks The Three Crows on the map.
  - **The crows:** their conditions are questions they open (`ask`), and their yeses stay outcomes.
  - **Mayor, shop owner, Song Master and the dog:** their facts and refusals become knowledge items (unique) plus personality and goals.

  Each character moves in one Annie save, with its matching export carried in a punland PR, keeping the walkthrough tests green.

**4. Scene mode for cutscenes.**
- **Engine:** `play: "room" | "cutscene"`, with the renderer drawing speech in the room and the camera effects in `action` nodes.
- **Content, moved conversation by conversation:**
  - room `onStart` cutscenes: the Arrival, the dog's song, the stolen song, the first show;
  - the crows' introductions (`chat` + lines + `talk`), each becoming one conversation that starts as a cutscene and continues in chat;
  - multi-line `say` interactions.

  `chat` and `talk` stay valid effects until nothing uses them.

### What stays

- **Hotspot interactions** stay for what is not a conversation: doors (`goTo`), picking things up, looking at the scenery. A look with one line is still a `say`.
- **`onReach`** on goals, from Phase 1: the consequence of reaching a goal, wherever it was reached.
- **Items' `uses`** (combining items) and `onUse` (the map).

## Open points (decided by default; flag if wrong)

- **Open questions are shown in the goals panel**, under the goals, as "Ask around: …". The alternative, keeping them only in the chat's suggested replies, hides the player model.
- **Step 3b waits for the "improv after objectives" fix.** It changes the prompt pipeline, so it starts only after PR 284 and the "improv after objectives" fix have merged.

- **One file per conversation**, under `content/conversations/`, matching how rooms are stored.
- **Outcome ids** are kept as the trigger ids they come from, so saves that fired a trigger map to the outcome. The migration writes a `GameState.fired` alias: `<character>/<trigger>` is read as the default conversation's entry node outcome.
- **The model's line and an outcome's `line`:** in chat, when the model takes an outcome, its own words stand, and the outcome's `line` is said only without the model, as triggers work today.
