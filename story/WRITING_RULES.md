# Punland Writing, Comedy & Puzzle Rules

Every player-facing string in Punland — room descriptions, hotspot interactions, item text, scripted chats, AI character briefs/triggers, knowledge entries, and act narration — must follow these eight rules.

---

## 1. Deadpan locals

Residents of Punland live in a pun-based world completely straight-faced. Puns are literal civic reality, not jokes the locals are telling. Never wink at a pun, italicize it for emphasis, add rimshot reactions, or explain why something is funny.

- **Before:** *"I'm the Mayor — get it, because I'm a *mare*? Haha, welcome to Punland!"*
- **After:** *"I'm the Mayor. Make it quick, I have a council meeting at four."*

- **Before:** *"You need a bass line — and I mean a real *bass* fish, wink wink!"*
- **After:** *"A flat gig needs a solid bass line. Bring me one fresh."*

---

## 2. Paws's arc (Literal → Catching on)

Paws grew up in Literal Village. His voice evolves across the game:

- **Act 1:** Strictly literal. He takes idioms, wordplay, and visual puns at face value, completely earnestly — never snarky, never "in on it."
  - *"I don't think it needs to learn how to sing."*
  - *"No chairs. I guess the Mayor prefers standing."*
- **Acts 2–3:** He gradually starts catching on to how Punland works and occasionally lands a pun himself — still grounded, never turning into a stand-up comic.

---

## 3. Zero omniscience & zero 4th-wall breaks

Characters only know what they personally witnessed, were told in-scene, or could plausibly hear through town gossip. Never let an NPC react to off-screen player actions, inventory internals, or game mechanics.

- **Before:** Gordon says *"Wait, you whipped this with a bicycle pump? Genius!"* (He wasn't in the alley or watching Paws pump air into the batter.)
- **After:** Gordon tastes the omelette and reacts strictly to the result: *"Lightest omelette I've had all year. Whatever you did back there, don't tell the health inspector."*

- **Before:** The bartender says *"Gordon wants an herb omelette, so grab his recipe card."* (She hasn't spoken to Gordon about Paws's test.)
- **After:** The bartender only knows Gordon is strict about kitchen trials, not what dish he assigned.

---

## 4. Strict timeliness (`when` gates)

Every line, offer, and hotspot description must match the exact world state at the moment the player sees it.

- **Never premature:** Never mention a requirement, item, or problem before the player has encountered it.
  - **Before:** Gordon opens with *"Bring me a cooked omelette on a clean plate"* before Paws has even tried cooking or handing him the pan.
  - **After:** Gordon only objects to the hot pan when Paws actually tries to serve straight from the pan.
- **Never stale:** Once a goal is reached, an item is given, or a room changes, gate out old dialogue and hotspot lines with `when` / `presentWhen` so characters never repeat solved problems or ask for things they already have.

---

## 5. Punchy 1–2 sentence turns

Keep dialogue and narration crisp — 1 to 2 short sentences per turn. No multi-sentence exposition dumps, no wall-of-text backstories, and no mechanical checklists.

- **Before:** *"Welcome to The Three Crows! If you want to play here, you'll need to convince all three crows: Sheryl wants a working guitar, Edgar wants an original song, and Russell wants proof you're a local. First, you should fix your guitar, then write a song, and then..."*
- **After:** *"Three crows run the stage here. Win all three over and you're on the bill."*

---

## 6. Never spoil puzzles & keep lore coherent

### Never tell the player "go do this"
NPCs may drop atmosphere, opinions, or oblique gossip, but must **never** tell the player where a specific puzzle item is hidden, who to talk to next, or what action to take to solve a puzzle.

- **Before:** *"Mr P. Ano keeps the amp manual at the music shop — go grab it."*
- **Before:** *"Try the Mayor, she'll give you a string."*
- **Before:** *"Check the specials board by the kitchen door."*
- **After:** Let the world, room details, and natural character remarks create curiosity so the player makes the leap themselves.

### Keep lore coherent
Every line must make sense inside Punland's lived-in reality. Check that throwaway jokes don't contradict established facts about the setting.

- **Before:** *"The amps in The Holding Pen have been broken since 2012."* (Contradicts the pub running live shows every night.)
- **After:** *"Our last sound hand walked out before doors. The rig's fine, it's just unpatched."*

---

## 7. In-character blockers (never show the game's seams)

Whenever a door, map, world-switch, or action is blocked to protect story flow or prevent a softlock, the refusal must sound like **the character's own desire or motivation in the moment** — never like the game designer enforcing a rule or explaining a quest constraint.

- **Before:** *"Not yet — I can't wake up until I finish this song."* (Sounds like the game blocking the player until a flag flips.)
- **After:** *"I'm in the zone, I want to finish it."* (Sounds like Paws actually wanting to stay and finish what he's doing.)

- **Before:** *"I can't leave this room until I talk to everyone."*
- **After:** Give a concrete, in-character reason Paws wants to stay right now.

---

## 8. Monkey Island conversations (banter, not transactions)

Conversations are comedy scenes first, information delivery second. Players should click dialogue options because they want to hear what happens next, not because they are filling out a quest form.

- **Never transactional:** Never turn greetings or dialogue topics into quest checklists (*"To get X, go do A, B, and C"*). Let useful clues fall out sideways while characters argue, complain, or pursue their own fixations.
  - **Before:** *"If you want the gig, you need a working guitar, a band, and the crows' approval. Ask me about each one."*
  - **After:** *"You're on the bill when the three crows stop glaring at you. Good luck — Edgar hasn't blinked since Tuesday."*
- **Include a pure-laugh option:** Give Paws at least one *"click it just for the laugh"* option per NPC — a deadpan literal question, an earnest misunderstanding, or a sideways jab that earns a genuine comedic turn even when it doesn't advance a puzzle.
- **Give every NPC an Inflexible Comic Perspective (John Vorhaus):** Each character has **one** specific delusion, obsession, or professional blind spot they apply to *everything* with 100% sincerity — whether Paws asks about a gig, a missing item, or the weather.

---

## Comedy Craft Toolkit

Use these mechanics when drafting and editing dialogue, hotspot descriptions, and item reactions:

### 1. Setup → Assumption → Shatter (Greg Dean)
Every real joke leads the listener into a normal **First Story** (the obvious assumption), then logically reinterprets the same premise into a surprising **Second Story** (the shatter). Cut *"random quirky"* lines that are weird for weirdness's sake with no logical turn.

- **Weak (random quirky):** *"I keep a spoon in my pocket because Tuesdays smell purple."* (No assumption, no logical reinterpretation.)
- **Strong (Setup → Shatter):** *"I've been playing this pub for ten years. One of these nights they'll let me plug in."* (First Story: seasoned headliner → Second Story: ignored amateur.)

### 2. Core Funny Filters (Scott Dikkers)
When a beat feels flat, run it through one of four reliable filters:

- **Misplaced Focus:** Obsess over a trivial detail while ignoring the obvious elephant in the room (e.g., complaining about a crooked napkin while a literal horse runs a town council meeting).
- **Anachronistic Mundanity:** Treat absurd Punland realities with deadpan corporate, bureaucratic, or customer-service seriousness (forms in triplicate, union breaks, HR policy).
- **Rule of Three:** Establish a clear pattern in beats 1 and 2, then shatter it logically on beat 3.
- **Irony:** Say or frame the opposite of what the situation actually proves, delivered completely straight-faced.

### 3. Inflexible Comic Perspective (John Vorhaus)
Before writing an NPC's lines, name their single unwavering obsession in one phrase (e.g., *"everything is a health-code violation"*, *"every visitor is an unpaid roadie"*). Filter every reply through that lens with zero self-awareness.

### 4. Clown Brain → Editor Brain
Write in two separate passes:

1. **Clown Brain (draft):** Generate 3–4 different comedic angles per beat using the filters above. Don't self-censor yet.
2. **Editor Brain (cut):** Kill anything that is merely "quirky," wordy, or transactional. Keep only the single tightest line with a clean comedic turn.

---

## Quick Audit Checklist

1. **Deadpan?** Any italicized pun, wink, or self-explanation?
2. **Paws's arc?** Literal in Act 1, gradually catching on in Acts 2–3?
3. **No omniscience?** Could this NPC actually know what they just said?
4. **Timely?** Properly `when`-gated — neither premature nor stale?
5. **Punchy?** 1–2 sentences max, no exposition dump or checklist?
6. **No spoilers & coherent lore?** No "go to X / check Y / talk to Z" hand-holding, and consistent with Punland's world?
7. **In-character blockers?** Do refusals and locked exits sound like Paws's own impulse, not the game enforcing a rule?
8. **Monkey Island banter?** Does every NPC have one inflexible comic perspective, at least one pure-laugh option, sideways clues instead of checklists, and real Setup → Shatter turns (not random quirkiness)?
