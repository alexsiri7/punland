# Punland Writing, Comedy & Puzzle Rules

Every player-facing string in Punland — room descriptions, hotspot interactions, item text, scripted chats, AI character briefs/triggers, knowledge entries, and act narration — must follow these nine rules.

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

## 8. Monkey Island conversations (hidden agendas, banter, not transactions)

Conversations are comedy scenes first, information delivery second. Players should click dialogue options because they want to hear what happens next, not because they are filling out a quest form.

- **Player speaks first (no NPC self-intros):** People don't introduce themselves to strangers before they speak. Start multi-turn `converse` trees (`play: "chat"`) on a `choice` node so Paws opens the conversation, rather than having the NPC deliver a greeting monologue.
- **Hidden agenda leaking through:** Every character has their own selfish or petty agenda — and **tries to hide it a little**. The comedy comes from seeing their real motive slip through the cracks, never from them confessing it openly like a cartoon villain.
  - **Before (open cartoon confession):** *"Couldn't afford the rent. I raised it while he was out."*
  - **After (agenda slipping out):** *Paws:* *"I'm going to be a famous musician!"* → *Rent-chie:* *"Lovely. Call me when you're famous and I'll charge you eighty."*
- **Non-verbose & zero sitcom anecdotes:** Keep every line short and tight (1 crisp sentence where possible). Avoid multi-sentence stand-up anecdotes (*"One time in 2004..."*) or cartoonish exclamation-mark sales patter. Stay grounded in what is happening right now in the room.
- **Multi-turn friction over flat FAQs:** Use branching `converse` graphs (`line` / `choice` / `action` / `branch`) for flagship scenes so NPCs can push back, dodge, or get defensive while Paws earnestly doubles down.
- **Never transactional:** Never turn dialogue topics into quest checklists (*"To get X, go do A, B, and C"*). Let useful clues fall out sideways while characters pursue their own agendas.
- **Include a pure-laugh option:** Give Paws at least one *"click it just for the laugh"* option per NPC — a deadpan literal question or blunt observation that exposes the NPC's agenda or blind spot.

---

## 9. Warm, lived-in voice (species wordplay, back-and-forth beats, living rooms)

Punland should feel warm, breezy, and lived-in — never like a room full of brittle, sarcastic quip-machines.

- **Species & character wordplay over generic sarcasm:** Anchor jokes in *what the character physically is* (and let the pun land at the end rather than telegraphing it).
  - **Before:** *"Looks busy. Lets me listen in without anyone noticing."*
  - **After (cat bartender):** *"I need to keep my hands busy. Otherwise I claw the rug."*
  - **Before:** *"A resident has a door, and its key."*
  - **After (horse Mayor):** *"I only vouch for residents. Someone stable."*
  - **Before:** *"Twenty years on these roots. Same spot."*
  - **After (beetroot cop):** *"Twenty years on these boots. Same spot. It's good to set roots."*
- **Warm, plain speech over performative cynicism:** Cut world-weary, AI-quippy one-liners (*"Three birds, three opinions, none of them cheap."*, *"That's most of my paperwork."*) in favor of plain, human warmth (*"They own the pub. They're nice, not too strict."*, *"There was a chair once. That was a beautiful summer."*).
- **Split two-thought bubbles into back-and-forth beats:** Whenever an NPC delivers a setup and a follow-up in one bubble, split it so Paws reacts (*"What?"*, *"And if I can't find any?"*, *"I'm an artist!"*) and draws the second half out.
- **Ground lines in what just happened (and give real motives):** Let Paws reference context naturally (*"The bartender said there is a job going?"*, *"Here's the map..."*), give NPCs a real reason for their rules (*"I want the stage to support more locals."*), and auto-close chats (`closeChat: true`) when an NPC sends Paws to grab something in the room.
- **Let nearby characters chime in:** In rooms with multiple NPCs (like The Three Crows), let bystanders interrupt or react to what's said about them so the room feels alive.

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
8. **Monkey Island banter?** Does Paws speak first (no NPC self-intro), does the NPC's hidden agenda leak through without cartoon confessions, is every line short and non-verbose, and are clues sideways instead of checklists?
9. **Warm, lived-in voice?** Are jokes rooted in the character's species/nature rather than brittle cynicism, are multi-thought NPC turns broken into back-and-forth beats with Paws, do lines reference what just happened, and do nearby characters chime in where natural?
