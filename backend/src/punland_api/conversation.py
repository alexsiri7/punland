"""The rules of a conversation with a character, apart from HTTP and storage.

A turn is prepare (the prompt for the model), the model's answer, then conclude (the
conversation after the turn and what the player sees). Neither changes the conversation
it is given. The prompt tells the model the character's `must_say` lines that hold for
what the cat carries.

Asking around (docs/CONVERSATIONS.md, "Knowledge and the player's open questions"): the game sends
the cat's open questions by id; the character's sheet has their words and the knowledge it can
give. Each item it can give for an open question is offered as a trigger, `answer-<knowledge>`,
with its fact; the questions it can't answer are named so it never invents one; what it already
told the cat is done; and its own goals give the talk somewhere to go. The cat's open objectives
(shown goals not reached) are asked about the same way: by id and name from the game, a knowledge
item answering one by its id; those the character can help with (its knowledge, or its triggers,
as the game says) are told so, and the rest are marked as ones it must not invent a way for.

What is settled stays settled (dialogue spec): a trigger the game says is spent (fired, or the goal
it reaches reached some other way) is never offered again and is told to the character as done;
once none of a character's triggers is left for the cat, its objective gives way to a friendly
chat; and when what is settled changes, the talk before it is kept as past, not sent as turns.
"""

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import Any

from . import config
from .characters import (
    PRONOUNS,
    Character,
    Deal,
    HintLadder,
    HintStep,
    Knowledge,
    NotYet,
    Person,
    Says,
    Trigger,
    collect_hints,
)
from .facts import DealFact, GameFacts, LatestSong, Objective, all_hold
from .model import ATTITUDES, GESTURES, MOODS, OPTION_KINDS, Reply, ToolCall

# Up to MAX_FIRES triggers/deals may fire in one reply, in order (#536).
MAX_FIRES = 3
DEAL_REVEAL_PREFIX = "reveal:"
DEAL_GIVE_PREFIX = "give:"
MAX_MEMORIES = 6
MEMORY_MAX_CHARS = 140

HISTORY_LIMIT = 40
# Each model call is sent only the last HISTORY_SENT exchanges (a reply and its answer), so a long
# conversation costs no more per turn than a short one; a character's line is at most LINE_MAX
# characters (PUNLAND_HISTORY_EXCHANGES, PUNLAND_LINE_MAX_CHARS).
HISTORY_SENT = config.HISTORY_EXCHANGES
LINE_MAX = config.LINE_MAX_CHARS

THE_CAT = (
    "You are talking to a teenage cat from Literal Village, new in Punland, "
    "who wants to make it as a musician."
)
# A line is one line on screen (play-test 2026-12-10: Haiku wrote an answer, a restatement and a
# pun tag, over 140 characters in more than half its lines).
LENGTH = (
    "Stay in character. Say ONE short sentence, under 120 characters (strictly under 140 chars "
    "unless quoting a required trigger message), with any pun woven in."
)
SOFT_MAX = 150
# He is new in Punland only while he hardly knows anyone (play-test 2026-12-10: his own employer
# and, in Act 3, everyone heard "new in Punland" and greeted him as a stranger).
NEW_WHILE_TALKED = 3


def the_cat(facts: GameFacts) -> str:
    if len(facts.talked) < NEW_WHILE_TALKED:
        return THE_CAT
    return (
        "You are talking to a teenage cat from Literal Village who wants to make it as a musician."
    )


# Punland runs on puns (dialogue spec, "Characters pun on who they are"): each character puns on
# its own nature (a beetroot cop on root vegetables, a crow on birds), now and then, never at the
# cost of the conversation, and only in its own line: the cat is from Literal Village.
PUNS = (
    "Occasionally (not in every line) slip in a pun on who or what you are, naturally inside "
    "what you say. Vary your phrasing across turns: never repeat the same opening word, pet name, "
    "or pun you already used in your previous line. The cat is from Literal Village: his "
    "suggested replies stay plain (ZERO puns, never cat or 'nine lives' puns)."
)
# What picking an option also does (dialogue spec, "Options that leave or show"): an option that
# leaves says goodbye and ends the chat; one that shows holds up an item the cat carries as it is
# said, so the character never has to ask to see it.
OPTION_MARKS = (
    'Option actions (JSON kind or end mark): AT MOST ONE of the 3 options may have kind:"leave" / '
    '"(leave)" (for a goodbye, never on a question, and use one once the talk or deal is done or '
    'going nowhere); use kind:"show" / "(show: <item>)" with the carried item name when mentioning '
    "an item that matters to you."
)
# A conversation the character ends, not the cat (Alex 2026-12-13, the star ending's interview:
# "we don't need the leave option. She can decide when it is done"): a `converse` with `stay`.
STAY = (
    "You decide when this conversation is over, not the cat: he stays until you have finished. "
    "No option says goodbye, says he'll be back or goes off to do something, and none ends in "
    '"(leave)".'
)
# The cat's options are his words, so they hold only what he knows (play-test 2026-12-10: his first
# words to the cop asked for The Three Crows, which only the cop knew; he is looking for where the
# musicians play).
CAT_KNOWS = (
    "STRICT PERSPECTIVE RULE FOR OPTIONS: Each option is spoken BY THE CAT ('I'=the cat, "
    "'you'=this character — NEVER ask the NPC how the cat's own band/guitar/plan is going), "
    "short and punchy (UNDER 75 CHARACTERS each), 100% literal (no puns). "
    "The cat ONLY knows what appears under 'WHAT THE CAT KNOWS & WANTS' and lines already spoken "
    "out loud in this chat. He CANNOT read your character sheet, backstory, private feelings, "
    "'What you know', or unspoken brief notes. NEVER invent or pull in places, colours, names, "
    "jargon, jobs, rooms, items, or past events not spoken aloud (never claim a job, room, repair, "
    "or past argument the cat doesn't have; never use NPC jargon or names like other crows, "
    "rivals, or shops not spoken in this chat). Never use or invent a name/nickname for you "
    "before you say it out loud, never contradict what the cat just said, and NEVER ask a "
    "question ('how much?', 'where?', 'why?', 'what happens if?', 'can I still?') that your "
    "'line' just answered, explained, refused, or listed."
)
# The three options are three different things to say, not one said three ways (Alex 2026-12-12:
# the cop's opening offered "Where do the musicians play?" three times over): each takes the chat
# somewhere else, in intent and in tone.
DISTINCT_OPTIONS = (
    "The 3 options must be 3 distinct, short (<75 chars) replies spoken BY THE CAT, never one "
    "idea said three ways: "
    "(1) directly advance THE CAT's own active goal (ask/act on HIS goal — never small talk, "
    "never ask what YOU the NPC want, never repeat a question just asked/answered/settled), "
    "(2) a concrete follow-up reacting ONLY to something you JUST said in your 'line' above "
    "(never private sheet trivia, never re-asking what you just explained or refused), "
    '(3) a different tone (cheeky, warm, doubtful) OR a single goodbye with kind:"leave" '
    "(AT MOST ONE goodbye among all 3 options; never put two goodbyes; ALWAYS include a goodbye "
    "when a deal or main goal is settled or the character says they can't help)."
)
ANSWER_FORMAT = (
    "Answer only with JSON: "
    '{"triggers"?: [{"id": "<id>", "instrument"?: "<choice>"}], "line": "<speech>", '
    f'"mood": "{"|".join(MOODS)}", "gesture"?: "{"|".join(GESTURES)}", '
    f'"attitude"?: "{"|".join(ATTITUDES)}", "remember"?: "<short 1-sentence memory or null>", '
    '"option_check": "<max 20 words: spoken-only facts + what line just answered>", '
    '"options": [{"text": "<reply>", "kind": "talk|leave|name|show|trigger", '
    '"item"?: "<item>", "trigger"?: "<id>"}]}. '
    "Plain spoken words only: no markdown, asterisks, stage directions, or lists. "
    f"{DISTINCT_OPTIONS} {OPTION_MARKS} {CAT_KNOWS}"
)
# Slim JSON format brief for 4k-token on-device models (compact=True).
COMPACT_ANSWER_FORMAT = (
    'Answer only with JSON: {"line": "<1 short sentence>", '
    '"options": ["<reply1>", "<reply2>", "<reply3>"], '
    f'"mood": "{"|".join(MOODS)}", "gesture"?: "{"|".join(GESTURES)}"}}. '
    "Plain speech only (no markdown/asterisks). 3 distinct cat replies (goal, curiosity, "
    'other tone or goodbye) using only facts he knows; end goodbyes "(leave)" and shown '
    'carried items "(show: <item>)".'
)
# The cat's goals are his own business (play-test 2026-12-10: at the end of Act 3 everyone in
# the basement talked about the stolen keys and the backstage pass, which only the game's goal
# list told them): the lists keep a character from asking for what is done, not news it heard.
OWN_PLANS = (
    "Those two lists are the cat's own plans and deeds, not news you have heard: you know of "
    "them only what your notes say or what he tells you. Never bring one up first, and never "
    "say how he did something you didn't see."
)
# The player speaks first (dialogue spec, "The player speaks first"): the turn that opens a
# conversation has no line of the character's, only three ways for the cat to begin.
OPENING_FORMAT = (
    'The cat has not said anything yet: make "line" empty ("") and give 3 short, different ways '
    'THE CAT opens the conversation ("I"=the cat, "you"=this character): '
    "(1) the cat asks straight out for what he is trying to do right now (HIS OWN active goal "
    "under 'WHAT THE CAT KNOWS & WANTS' — NEVER ask what YOU the NPC are trying to do), "
    "(2) curiosity about you or this place, "
    "(3) a plain friendly hello that asks for nothing."
)

# A conversation the character opens itself (a cutscene's line just before a `converse`, e.g. an
# interviewer's first question): the cat's ways to begin answer what it said.
OPENING_AFTER_LINE = (
    'You have just said this to the cat, out loud: "{said}". He has not answered yet: make '
    '"line" empty ("") and make the options three short, different ways the cat could answer '
    "what you just said, in his own plain words."
)

# On an opening with someone the cat has talked to before (play-test 2026-12-10: "Hi, I'm the cat
# from Literal Village" to his own employer).
MET_BEFORE = (
    "You and the cat have talked before: he greets you as someone he knows, "
    "never introduces himself."
)

# The cat doesn't know the name of someone he hasn't met (Alex, 2026-12-10: "having a conversation
# for the first time with someone, we shouldn't know their name"): the game calls them by how they
# look until he hears it, so the character says it once, and his options never use it before then.
NAME_UNKNOWN = (
    "The cat doesn't know your name yet: introduce yourself naturally once (unless your notes "
    "say not to, or the cat already addressed you by name in this message — never awkwardly "
    "re-introduce yourself after being called by name); until then, his options NEVER use your "
    "name or invent a made-up name or nickname for you."
)

# An option asking a stranger's name is marked as it is made, so picking it is known to bring the
# name back (Alex 2026-12-13): the answer says it, and the cat knows it from then on.
NAME_OPTION = 'Mark an option asking your name with kind:"name" or "(name)".'
NAME_ASKED = (
    'The cat has just asked your name: your line tells him, saying "{name}" out loud. '
    "From now on he knows it."
)

# The first conversation with someone (play-test 2026-12-12: "Hello, Edgar. Nice to see you again."
# before the cat had ever talked to him): meeting is something the cat obtains when a talk is over.
# Alex 2026-12-14 (a Monkey Island homage): meeting someone new, the cat introduces himself with
# a take on his first words to the beet cop, "Hi, I'm Paws Anka, and I want to be a star!".
INTRODUCE = (
    "Meeting someone new, the cat introduces himself the way he always does: make one option "
    '(the hello) a fresh take on "Hi, I\'m {name}, and I want to be a star!": his name and his '
    "dream of being a star, in new words each time, never word for word."
)


def introduce(protagonist: str | None) -> str | None:
    """The cat's introduction on a first meeting, if the game names him."""
    return INTRODUCE.format(name=protagonist) if protagonist else None


FIRST_MEETING = (
    "This is the first time the cat has ever talked to you: his options greet you as someone new, "
    'never as someone he knows, and never say "again".'
)


@dataclass(frozen=True)
class OptionSpec:
    """Structured option metadata from ANSWER_SCHEMA before game-rule validation."""

    kind: str = "talk"
    item: str | None = None
    trigger: str | None = None
    instrument: str | None = None


@dataclass(frozen=True)
class Option:
    text: str
    # Picking it ends the chat once the cat has said it (an option that ends in "(leave)").
    leave: bool = False
    # The name of an item the cat carries, which picking it holds up as it is said ("(show: x)").
    show: str | None = None
    # What saying it sets off, worked out as the option is made (Alex 2026-12-13: "we're
    # calculating the options twice"): the trigger or deal the character sets off on hearing it
    # ("(trigger: <id>)"), which then fires as it is picked, the model only voicing it.
    fires: str | None = None
    # It asks a character the cat doesn't know the name of for it: the answer says the name.
    names: bool = False
    # Optional chosen instrument when a structured trigger option names one for a choice deal.
    instrument: str | None = None


# An option's mark at its end: "(leave)", "(show: <item>)", "(trigger: <id>)" or "(name)", any
# case, with or without spaces.
OPTION_MARK = re.compile(
    r"\s*[(\[]\s*(leave|name|show\s*:\s*([^()\[\]]+?)|trigger\s*:\s*([^()\[\]\s]+?))\s*[)\]]"
    r"\s*[.!?]*\s*$",
    re.I,
)
# A reply asking who someone is, which a stranger answers with its name.
ASKS_NAME = re.compile(
    r"\b(?:your\s+name|who\s+(?:are|r)\s+(?:you|ya)|what\s+(?:do|should)\s+(?:i|people|they)\s+call"
    r"\s+you|(?:what(?:'|’)?s|what\s+is)\s+your\s+name)\b",
    re.I,
)


# A goodbye the model left unmarked (play-test 2026-12-10: "I'll be back" that didn't leave): the
# cat taking his leave, saying he'll come back, or going off to do something. A question isn't one.
FAREWELL = re.compile(
    r"\b(?:good\s*bye|bye|good\s*night|see\s+(?:you|ya)|catch\s+you|take\s+care|cheerio"
    r"|talk\s+(?:to\s+you\s+)?(?:later|soon)|until\s+next\s+time|be\s+right\s+back"
    r"|i(?:'|’)?ll\s+(?:be|come)\s+back|i(?:'|’)?ll\s+(?:go|head\s+off|get\s+going|leave|be\s+off)"
    r"|i(?:'|’)?m\s+(?:off|leaving|heading\s+off|going\s+to\s+go)|i(?:'|’)?d\s+better\s+(?:go|get)"
    r"|i\s+(?:should|must|gotta|have\s+to|need\s+to|ought\s+to)\s+(?:go|get\s+going|be\s+off)"
    r"|(?:got|have)\s+to\s+go|let\s+me\s+go\s+(?:and|find|get|see|ask|try))\b"
    r"|\blater[.!]*$",
    re.I,
)


# A pure greeting or self-introduction (play-test 2026-12-15: "Hello, Sheryl Caw.(Leave)" and
# "Hi, I'm a cat from Literal Village aiming to be a star.(Leave)" mistakenly marked as leave).
GREETING = re.compile(
    r"^\s*(?:hi|hey|hello|howdy|good\s+(?:morning|afternoon|evening)|nice\s+to\s+meet)\b",
    re.I,
)


def asks_name(text: str) -> bool:
    """Whether a reply asks who the character is."""
    return ASKS_NAME.search(text) is not None


def says_name(name: str, line: str) -> bool:
    """Whether a line says a name: the whole name, its hyphens as spaces or dropped, or its first
    word capitalised as in the name, as the game hears it (frontend domain/names.ts saysName)."""
    full = name.strip()
    if not full:
        return False

    def whole(words: str, case: bool) -> bool:
        pattern = rf"(?<![\w'’-]){re.escape(words)}(?![\w-])"
        return re.search(pattern, line, 0 if case else re.I) is not None

    if any(whole(f, False) for f in {full, full.replace("-", " "), full.replace("-", "")}):
        return True
    first = full.split()[0]
    titles = {"the", "mr", "mrs", "ms", "miss", "dr", "sir", "lady", "lord", "colonel", "captain"}
    if first == full or len(first) < 3 or first.lower().rstrip(".") in titles:
        return False
    return whole(first, True)


def is_farewell(text: str) -> bool:
    """Whether an option takes the cat's leave, though it wasn't marked "(leave)"."""
    said = text.strip()
    return not said.endswith("?") and FAREWELL.search(said) is not None


def option_of(
    text: str,
    carried: Iterable[str] = (),
    triggers: Iterable[str] = (),
    stranger: bool = False,
) -> Option:
    """An option from the model's text, all trailing end marks taken off and played (OPTION_MARKS).

    Loops mark stripping so combined tags like "(name) (leave)" or "(trigger: x) (leave)" never
    leak raw tag text onto buttons. A "(show: <item>)" mark counts only for an item the cat
    carries; another item's mark is dropped. An unmarked goodbye ("I'll be back", "See you")
    leaves all the same. A "(trigger: <id>)" mark counts only for one of `triggers`. With the cat
    a `stranger` to the character, an option asking its name, marked "(name)" or not, `names` it.
    """
    said = text.strip()
    marks: list[re.Match[str]] = []
    while (mark := OPTION_MARK.search(said)) is not None:
        marks.append(mark)
        rest = said[: mark.start()].strip()
        if not rest:
            break
        said = rest
    if not marks:
        return Option(text=text, leave=is_farewell(text), names=stranger and asks_name(text))

    carried_list = tuple(carried)
    triggers_list = tuple(triggers)
    has_leave = False
    has_name = False
    has_show_mark = False
    show_item: str | None = None
    fires: str | None = None

    for mark in reversed(marks):
        kind = mark.group(1).lower()
        if kind == "name":
            has_name = True
        elif kind.startswith("trigger"):
            wanted_id = mark.group(3)
            if fires is None and wanted_id:
                fires = next((t for t in triggers_list if t.lower() == wanted_id.lower()), None)
        elif mark.group(2) is not None:
            has_show_mark = True
            if show_item is None:
                wanted = _item_key(mark.group(2))
                show_item = next((c for c in carried_list if _item_key(c) == wanted), None)
        else:
            has_leave = True

    if has_leave:
        # A question or pure greeting waits for an answer, so a "(leave)" on one is the model's
        # slip (play-test 2026-12-12 & 2026-12-15), unless it also says goodbye.
        leave = (not said.endswith("?") and not GREETING.search(said)) or bool(
            FAREWELL.search(said)
        )
    elif has_show_mark:
        leave = False
    else:
        leave = is_farewell(said)

    names = stranger and (has_name or (not has_show_mark and asks_name(said)))
    return Option(text=said, leave=leave, show=show_item, fires=fires, names=names)


def option_from_spec(
    text: str,
    spec: OptionSpec | None,
    carried: Iterable[str] = (),
    triggers: Iterable[str] = (),
    stranger: bool = False,
    *,
    allow_implicit_farewell: bool = True,
) -> Option:
    """Build a validated Option from plain text and optional structured OptionSpec metadata.

    Always runs `option_of` on `text` first so any legacy bracket tags accidentally included inside
    structured option text are stripped cleanly. When another option in the same turn already has
    an explicit `kind="leave"`, pass `allow_implicit_farewell=False` so an ordinary `kind="talk"`
    option ("I'll go find him.") isn't auto-promoted into a second goodbye.
    """
    carried_list = tuple(carried)
    triggers_list = tuple(triggers)
    base = option_of(text, carried_list, triggers_list, stranger)
    if spec is None:
        return base

    said = base.text
    leave = base.leave
    show = base.show
    fires = base.fires
    names = base.names
    instrument: str | None = None

    kind = spec.kind.lower()
    if kind == "leave":
        leave = (not said.endswith("?") and not GREETING.search(said)) or bool(
            FAREWELL.search(said)
        )
    elif kind == "talk" and not allow_implicit_farewell:
        if not re.search(r"[(\[]\s*leave\s*[)\]]", text, re.I):
            leave = False
    elif kind == "name":
        names = stranger
    elif kind == "show":
        if spec.item:
            wanted = _item_key(spec.item)
            matched = next((c for c in carried_list if _item_key(c) == wanted), None)
            if matched is not None:
                show = matched
        leave = False
    elif kind == "trigger":
        if spec.trigger:
            matched = next((t for t in triggers_list if t.lower() == spec.trigger.lower()), None)
            if matched is not None:
                fires = matched
                if spec.instrument:
                    instrument = spec.instrument
    # Also honour item/trigger fields if provided alongside kind="talk" by a sloppy model.
    if show is None and spec.item and kind != "show":
        wanted = _item_key(spec.item)
        show = next((c for c in carried_list if _item_key(c) == wanted), None)
    if fires is None and spec.trigger and kind != "trigger":
        matched = next((t for t in triggers_list if t.lower() == spec.trigger.lower()), None)
        if matched is not None:
            fires = matched
            if spec.instrument:
                instrument = spec.instrument
    return Option(
        text=said, leave=leave, show=show, fires=fires, names=names, instrument=instrument
    )


_TRIVIAL_MEMORIES = frozenset({"none", "null", "n/a", "nothing", "nothing new", "-"})


def sanitize_memory(raw: Any, *, secret_name: str | None = None) -> str | None:
    """Clean a candidate 1-line NPC memory, rejecting trivial notes or secret-name leaks."""
    if not isinstance(raw, str):
        return None
    text = " ".join(plain(raw).split()).strip(" \"'•-")
    if len(text) < 6 or text.lower().rstrip(".!") in _TRIVIAL_MEMORIES:
        return None
    if secret_name and says_name(secret_name, text):
        return None
    return _capped(text, MEMORY_MAX_CHARS)


def merge_memories(existing: tuple[str, ...], new_memory: str | None) -> tuple[str, ...]:
    """Append a non-duplicate memory, keeping the most recent MAX_MEMORIES entries."""
    items = list(existing)
    if new_memory:
        low = new_memory.lower().rstrip(".!")
        if not any(m.lower().rstrip(".!") == low or low in m.lower() for m in items):
            items.append(new_memory)
    return tuple(items[-MAX_MEMORIES:])


@dataclass(frozen=True)
class Conversation:
    # Each entry a speaker and text; one from before what is settled last changed has "past": True.
    history: tuple[dict[str, Any], ...] = ()
    # The character's spent triggers as of the last turn; None in conversations from before.
    settled: tuple[str, ...] | None = None
    # The options offered last turn that set something off when picked, as worked out when they
    # were made: each its text, and "fires" (a trigger id) and/or "names".
    options: tuple[dict[str, Any], ...] = ()
    # Persistent relational attitude toward the cat (one of ATTITUDES).
    attitude: str | None = None
    # Short memorable moments from earlier chats with the cat (capped at MAX_MEMORIES).
    memories: tuple[str, ...] = ()

    def to_state(self) -> dict[str, Any]:
        state: dict[str, Any] = {
            "history": [dict(entry) for entry in self.history],
        }
        if self.settled is not None:
            state["settled"] = list(self.settled)
        if self.options:
            state["options"] = [dict(o) for o in self.options]
        if self.attitude is not None:
            state["attitude"] = self.attitude
        if self.memories:
            state["memories"] = list(self.memories)
        return state

    @classmethod
    def from_state(cls, state: dict[str, Any]) -> "Conversation":
        settled = state.get("settled")
        raw_att = state.get("attitude")
        attitude = raw_att if isinstance(raw_att, str) and raw_att in ATTITUDES else None
        raw_mem = state.get("memories")
        memories: tuple[str, ...] = ()
        if isinstance(raw_mem, list):
            cleaned: list[str] = []
            for item in raw_mem:
                m = sanitize_memory(item)
                if m is not None:
                    cleaned.append(m)
            memories = tuple(cleaned[-MAX_MEMORIES:])
        return cls(
            history=tuple(
                {
                    "speaker": e["speaker"],
                    "text": e["text"],
                    **({"past": True} if e.get("past") else {}),
                }
                for e in state.get("history", ())
            ),
            settled=tuple(str(t) for t in settled) if isinstance(settled, list) else None,
            options=tuple(
                {
                    "text": str(o["text"]),
                    **({"fires": str(o["fires"])} if o.get("fires") else {}),
                    **({"instrument": str(o["instrument"])} if o.get("instrument") else {}),
                    **({"names": True} if o.get("names") else {}),
                }
                for o in state.get("options", ())
                if isinstance(o, dict) and isinstance(o.get("text"), str)
            ),
            attitude=attitude,
            memories=memories,
        )

    def picked(self, reply: str | None) -> dict[str, Any] | None:
        """The option offered last turn that `reply` is, word for word, if it set something off."""
        if reply is None:
            return None
        said = reply.strip().lower()
        return next((o for o in self.options if o["text"].strip().lower() == said), None)


# Fallback for `{band}` text substitution when the player hasn't named the band yet (#602).
BAND_FALLBACK = "the band"


def with_band_name(text: str, band_name: str | None, *, quoted: bool = False) -> str:
    """Replace `{band}` with the player's band name, or 'the band' while unnamed.

    Pass `quoted=True` on the AI-prompt path so player-chosen names are delimited as quoted data.
    """
    if "{band}" not in text:
        return text
    name = band_name.strip() if band_name else ""
    if not name:
        return text.replace("{band}", BAND_FALLBACK)
    replacement = f'"{name}"' if quoted else name
    return text.replace("{band}", replacement)


@dataclass(frozen=True)
class CatContext:
    """Strictly Cat-private context for Call 2 (Cat Brain) in two-brain isolation.

    Contains ZERO NPC sheet text, knowsText, mustNotReveal, brief, or unspoken answer facts.
    """

    character_id: str
    character_name: str
    hide_name: bool
    met: bool
    stranger: bool
    asked_name: str | None
    stay: bool
    opening: bool
    said: str | None
    reply: str | None
    showing: str | None
    at: str | None
    wearing: tuple[str, ...]
    disguised_felix: bool
    carried: tuple[str, ...]
    shows: tuple[str, ...]
    band: tuple[str, ...] | None
    band_name: str | None
    active_goals: tuple[str, ...]
    known_people: tuple[str, ...]
    known_facts: tuple[str, ...]
    suggest: str | None
    has_not_yet: bool
    done: bool
    remaining_trigger_ids: frozenset[str]
    safe_taggable: tuple[tuple[str, str], ...]
    history: tuple[dict[str, Any], ...]
    # Visible non-spoiler appearance on screen (e.g. "Gloomy crow in a scarf"), never a secret.
    appearance: str | None = None
    # Deepest open objectives this character specifically helps with: (goal_name, natural_ask).
    helps_goals: tuple[tuple[str, str], ...] = ()
    # The protagonist's name, for introducing himself on a first meeting.
    protagonist: str | None = None
    # Current act id (e.g. "1", "4", "4-star"), to gate Act-1-only intros and late-game familiarity.
    act: str | None = None
    # Authored Cat-option scene directions from active briefs (e.g. Act 4 Encore, Pidge interview).
    scene_notes: tuple[str, ...] = ()
    # Public world/story facts & discoveries Paws has made so far (from active `says`).
    world_facts: tuple[str, ...] = ()
    # Goals Paws has already accomplished in this act (`story.reached`).
    reached_goals: tuple[str, ...] = ()
    # Current Punland Charts standings (`story.charts`), when present.
    charts: tuple[str, ...] = ()
    # Compact summary of earlier visits with this person (`_past_summary(past)`).
    past_summary: str | None = None
    # Relationship closeness note (e.g. bartender bond tier across Acts 2-4).
    relationship_note: str | None = None
    # Concise canon recap of Paws's journey up to the current act.
    story_so_far: str | None = None
    # Stored per-NPC evolving attitude & memorable moments from earlier visits.
    attitude: str | None = None
    memories: tuple[str, ...] = ()


@dataclass(frozen=True)
class Prompt:
    reply: str | None
    messages: list[dict[str, Any]]
    # The triggers the model may set off this turn.
    offered: tuple[Trigger, ...] = ()
    # The character's spent triggers now (None when the game doesn't say), and whether none of its
    # triggers is left for the cat: its objective is done.
    settled: tuple[str, ...] | None = None
    done: bool = False
    # Item shown on this turn, trigger or deal already fired deterministically by the engine, and
    # whether the character still has unspent triggers or deals left afterward (for scripted chats).
    showing: str | None = None
    just_fired: Trigger | None = None
    triggers_left: bool = False
    # First holding `notYet` text of a deal in state `stated`, shown on the no-AI path instead of
    # only the canned line.
    not_yet_line: str | None = None
    # What the model was told the cat carries, by name, for options that show an item.
    carried: tuple[str, ...] = ()
    # On an opening, the line the character has just said leading into the talk, if any.
    said: str | None = None
    # The player's chosen band name when set (schema 1.50, #602), for `{band}` substitution.
    band_name: str | None = None
    # The "Ask about: ..." replies the cat really has (his open objectives): any other the model
    # makes up is swapped out (play-test 2026-12-10: "Ask about: Convince Russell Caw" from Lionel).
    asks: tuple[str, ...] = ()
    # Items the cat carries, by name, that a trigger of this character taking them could fire for
    # now: a reply always offers to show one (play-test 2026-12-10: Edgar never got the Song
    # Master's song, because no reply showed it).
    shows: tuple[str, ...] = ()
    # What the cat most needs to ask this character now (suggested_ask): one reply always asks it.
    suggest: str | None = None
    # The trigger the option the cat picked sets off, worked out when the option was made: it
    # fires now (also `just_fired`), and the game runs it with what the model set off.
    picked: Trigger | None = None
    # The triggers the model may mark an option with, by id, for what saying it sets off.
    taggable: tuple[str, ...] = ()
    # The cat doesn't know the character's name; and the option he picked asked it.
    stranger: bool = False
    asked_name: str | None = None
    character_name: str = ""
    # Optional instrument explicitly attached to the picked structured trigger option.
    picked_instrument: str | None = None
    # Whether this prompt was built in slim on-device mode (compact=True).
    compact: bool = False
    # True when the cat must not know the character's name (stranger or active secret-name rule).
    hide_name: bool = False
    # True when the cat has met this character in an earlier conversation.
    met: bool = False
    # True when a gate/notYet refusal applies this turn (so conclude skips redundant ask swaps).
    has_not_yet: bool = False
    # True when `converse` has `stay: true` (the character ends the chat, not the cat).
    stay: bool = False
    # True when active briefs carry explicit Cat-option scene directions.
    has_scene_notes: bool = False
    # Stored per-NPC attitude before this turn (used to detect shifts on Call 1).
    previous_attitude: str | None = None
    # Two-brain isolation payloads (Call 1 NPC messages + Call 2 CatContext; None in compact mode).
    npc_messages: list[dict[str, Any]] | None = None
    cat_context: CatContext | None = None

    @property
    def opening(self) -> bool:
        """Whether this is a plain opening turn (the cat has neither spoken nor shown an item)."""
        return self.reply is None and self.showing is None


@dataclass(frozen=True)
class NpcAnswer:
    """Call 1 (NPC Brain) output in two-brain isolation."""

    line: str
    mood: str | None = None
    gesture: str | None = None
    attitude: str | None = None
    remember: str | None = None


@dataclass(frozen=True)
class CatOptionsAnswer:
    """Call 2 (Cat Brain) output in two-brain isolation."""

    options: tuple[str, str, str]
    option_specs: tuple[OptionSpec | None, OptionSpec | None, OptionSpec | None] | None = None


@dataclass(frozen=True)
class Answer:
    line: str
    options: tuple[str, str, str]
    # How the character shows what it feels as it says the line: one of MOODS and GESTURES, or None.
    mood: str | None = None
    gesture: str | None = None
    # Persistent relational attitude and optional 1-sentence memory emitted by Call 1.
    attitude: str | None = None
    remember: str | None = None
    # Structured metadata per option when parsed from structured option objects (None for legacy).
    option_specs: tuple[OptionSpec | None, OptionSpec | None, OptionSpec | None] | None = None


@dataclass(frozen=True)
class FiredAction:
    """One accepted trigger or deal tool call from the model's reply."""

    trigger: Trigger
    call: ToolCall
    choice: str | None = None


@dataclass(frozen=True)
class Outcome:
    line: str
    options: tuple[Option, ...]
    ended: bool
    # Up to MAX_FIRES triggers/deals the model set off this turn, in order (#536).
    fired: tuple[str, ...] = ()
    # For fired deals with a choice (`give:<deal>`), the chosen value keyed by fired id (#552).
    choices: dict[str, str] | None = None
    # How the character shows what it feels as it says its line (MOODS, GESTURES), if it said.
    mood: str | None = None
    gesture: str | None = None
    # Persistent attitude toward the cat and whether it shifted on this turn.
    attitude: str | None = None
    attitude_changed: bool = False


def canned(
    character: Character,
    done: bool = False,
    not_yet: str | None = None,
    band_name: str | None = None,
) -> Outcome:
    """The character's fallback line, which ends the conversation (dialogue spec).

    Its canned line asks for what the cat has to win from it, so once that is settled the
    character says a plain one instead. While a deal is stated and not ready yet, its holding
    `notYet` line is shown rather than only the canned line.
    """
    raw = settled_canned(character) if done else (not_yet or character.canned)
    return Outcome(line=with_band_name(raw, band_name), options=(), ended=True)


def settled_canned(character: Character) -> str:
    return f"{character.name} is busy just now. Come back for a chat later."


def show_fact(showing: str, reply: str | None = None) -> str:
    """Engine wording for the cat showing an item, shared by live turns and stored history."""
    fact = f"(The cat holds up {showing} (this really happened).)"
    return f"{fact} {reply}" if reply is not None else fact


def _cat_history_entry(prompt: Prompt) -> dict[str, Any] | None:
    """History entry for the cat's side of a turn: an engine fact when showing, else cat speech."""
    if prompt.showing:
        return {"speaker": "engine", "text": show_fact(prompt.showing, prompt.reply)}
    if prompt.reply is not None:
        return {"speaker": "cat", "text": prompt.reply}
    return None


def scripted(
    character: Character, conv: Conversation, prompt: "Prompt"
) -> tuple[Conversation, Outcome]:
    """A turn without the model: canned/notYet line, or a just-fired trigger/deal's line.

    When the engine already fired a trigger or deal on this turn (from Show), its line stands in
    and the chat stays open while the character still has unspent triggers or deals left.
    Otherwise the canned (or stated deal `notYet`) line is returned with `ended=True`, and the
    game panel offers what the character can still do without the AI.
    """
    conv = with_past(conv, prompt.settled)
    cat_entry = _cat_history_entry(prompt)
    if prompt.just_fired is not None and prompt.just_fired.line:
        fired_line = with_band_name(prompt.just_fired.line, prompt.band_name)
        history = list(conv.history)
        if cat_entry is not None:
            history.append(cat_entry)
        history.append({"speaker": "character", "text": fired_line})
        after = replace(conv, history=tuple(history[-HISTORY_LIMIT:]), options=())
        return after, Outcome(
            line=fired_line,
            options=(),
            ended=not prompt.triggers_left,
        )
    return replace(conv, options=()), canned(
        character, prompt.done, prompt.not_yet_line, prompt.band_name
    )


def told_carrying(carrying: Iterable[str], facts: GameFacts | None) -> list[str]:
    """What the model is told the cat carries: the story's item names when the game sends them."""
    if facts is None:
        return sorted(carrying)
    return list(facts.story.carrying if facts.story is not None else facts.carrying)


def _item_key(text: str) -> str:
    return " ".join(re.split(r"[\s_-]+", text.strip().lower()))


def _matches_showing(trigger: Trigger, showing: str | None) -> bool:
    if not showing:
        return False
    target = _item_key(showing)
    if trigger.use_item is not None:
        return _item_key(trigger.use_item) == target
    return any(
        isinstance(cond, dict)
        and isinstance(cond.get("has"), str)
        and _item_key(cond["has"]) == target
        for cond in trigger.when
    )


def trigger_by_id(
    character: Character,
    trigger_id: str | None,
    facts: GameFacts | None = None,
    showing: str | None = None,
) -> Trigger | None:
    """The character's trigger, knowledge answer, or show-deal named `trigger_id`, accepted only if
    it is recorded in `facts` or matches the item being shown on this turn."""
    if not trigger_id:
        return None
    if trigger_id.startswith(DEAL_GIVE_PREFIX):
        deal_id = trigger_id[len(DEAL_GIVE_PREFIX) :]
        deal = next((d for d in character.deals if d.id == deal_id), None)
        if deal is None:
            return None
        as_trigger = Trigger(
            id=trigger_id,
            condition=f"the cat showed you what you asked for ({deal.asks}) and you agreed",
            line=deal.line,
        )
        if facts is not None:
            if f"{character.id}/{deal.id}" in facts.fired:
                return as_trigger
            fact = next((f for f in facts.deals.get(character.id, ()) if f.id == deal.id), None)
            if fact is not None and fact.state == "done":
                return as_trigger
        if showing and any(_item_key(item) == _item_key(showing) for item in deal.show):
            return as_trigger
        return None
    found: Trigger | None = None
    for t in character.triggers:
        if t.id == trigger_id:
            found = t
            break
    if found is None and trigger_id.startswith(ANSWER_PREFIX):
        kid = trigger_id[len(ANSWER_PREFIX) :]
        for k in character.knowledge:
            if k.id == kid and (facts is None or knowledge_active(k, facts)):
                found = Trigger(id=trigger_id, condition=k.fact, line=k.line)
                break
    if found is None and trigger_id.startswith(REFER_PREFIX):
        kid = trigger_id[len(REFER_PREFIX) :]
        for k in character.knowledge:
            if k.id == kid and k.spread:
                found = Trigger(id=trigger_id, condition=k.fact)
                break
    if found is None:
        return None
    if facts is not None and f"{character.id}/{found.id}" in facts.fired:
        return found
    if _matches_showing(found, showing):
        return found
    return None


def has_unspent_triggers(
    character: Character, facts: GameFacts | None, just_fired: Trigger | None = None
) -> bool:
    """Whether the character still has an unspent trigger, answer, or deal left for the cat."""
    spent = spent_keys(facts) if facts is not None else frozenset()
    if just_fired is not None:
        spent = spent | {f"{character.id}/{just_fired.id}"}
    if facts is not None and answers(character, facts):
        return True
    if character.deals and facts is not None:
        for deal, fact in deal_states(character, facts):
            if just_fired is not None and just_fired.id == f"{DEAL_GIVE_PREFIX}{deal.id}":
                continue
            if fact.state in ("unrevealed", "stated", "ready"):
                return True
    pending = frozenset(facts.pending or ()) if facts is not None else frozenset()
    for t in character.triggers:
        key = f"{character.id}/{t.id}"
        if key in spent:
            continue
        if facts is None:
            return True
        if (
            facts.spent is None
            or key in pending
            or all_hold(facts, t.when)
            or not_yet_for(t, facts) is not None
        ):
            return True
    return False


def prepare(
    character: Character,
    conv: Conversation,
    reply: str | None,
    carrying: frozenset[str] = frozenset(),
    facts: GameFacts | None = None,
    showing: str | None = None,
    says: tuple[Says, ...] = (),
    fired: str | None = None,
    hints: tuple[HintLadder, ...] = (),
    said: str | None = None,
    compact: bool = False,
    stay: bool = False,
) -> Prompt:
    reply = reply.strip() if reply is not None else None
    # A line said leading in counts only on a plain opening, as the conversation's first line.
    said = said.strip() if said and reply is None and not showing else None
    showing = showing.strip() if showing else None
    just_fired = trigger_by_id(character, fired, facts=facts, showing=showing)
    may_fire = offered_triggers(character, facts)
    # An option picked word for word whose trigger was worked out as it was made: it fires now,
    # if it still may, and the model only voices it (Alex 2026-12-13).
    tags = conv.picked(reply) if showing is None and just_fired is None else None
    picked = next((t for t in may_fire if tags and t.id == tags.get("fires")), None)
    picked_instrument = (
        str(tags["instrument"]) if picked and tags and tags.get("instrument") else None
    )
    if picked is not None:
        just_fired = picked
    stranger = facts is not None and character.id in facts.strangers
    asked_name = (
        character.name
        if stranger and tags is not None and tags.get("names") and character.name
        else None
    )
    # The opening turn has no line of the character's, and a Show turn is resolved deterministically
    # by the engine, so the model is only offered triggers on ordinary reply turns; on a picked
    # option's turn, the others.
    offered = (
        tuple(t for t in may_fire if picked is None or t.id != picked.id)
        if reply is not None and showing is None and (just_fired is None or picked is not None)
        else ()
    )
    # What an option may be marked to set off: the triggers that may fire after this turn, but
    # never one that takes an item (showing it is the game's) or that fires now.
    taggable = tuple(
        t for t in may_fire if t.use_item is None and (just_fired is None or t.id != just_fired.id)
    )
    settled = settled_now(character, facts)
    done = False if just_fired is not None else objective_done(character, facts)
    triggers_left = has_unspent_triggers(character, facts, just_fired=just_fired)
    not_yet_line = stated_deal_not_yet(character, facts)
    # Keep the current chat visible on the turn a trigger/deal just fired from Show; `conclude`
    # marks it past afterward when recording the new settled set.
    prompt_conv = conv if just_fired is not None else with_past(conv, settled)
    suggest_text = suggested_ask(
        character,
        prompt_conv,
        facts,
        hinted=frozenset(ladder.id for ladder, _, _ in unlocked_hints(character, facts, hints)),
        reply=reply,
    )
    shows_list = () if just_fired is not None else to_show(character, facts)
    carried_tuple = tuple(told_carrying(carrying, facts))
    hide_name = stranger or (facts is not None and _has_secret_name(character, facts))
    act_id = facts.act if facts is not None else None
    is_act4 = bool(act_id and (act_id == "4" or act_id.startswith("4-")))
    met = (facts is not None and met_before(facts, character.id)) or (
        is_act4 and character.id == "bartender"
    )
    has_not_yet = facts is not None and bool(
        not_yet_triggers(character, facts, just_fired=just_fired)
    )
    scene_notes = _cat_scene_notes(character, facts)
    npc_msgs: list[dict[str, Any]] | None = None
    cat_ctx: CatContext | None = None
    if not compact:
        npc_msgs = build_npc_messages(
            character,
            prompt_conv,
            reply,
            carrying,
            facts,
            offered,
            done,
            showing,
            says,
            just_fired=just_fired,
            hints=hints,
            said=said,
            asked_name=asked_name,
        )
        cat_ctx = _build_cat_context(
            character,
            prompt_conv,
            reply,
            carrying,
            facts,
            done=done,
            showing=showing,
            just_fired=just_fired,
            said=said,
            taggable=taggable,
            stranger=stranger,
            asked_name=asked_name,
            hide_name=hide_name,
            met=met,
            stay=stay,
            carried=carried_tuple,
            shows=shows_list,
            suggest=suggest_text,
            has_not_yet=has_not_yet,
            scene_notes=scene_notes,
            says=says,
        )
    return Prompt(
        reply=reply,
        messages=build_messages(
            character,
            prompt_conv,
            reply,
            carrying,
            facts,
            offered,
            done,
            showing,
            says,
            just_fired=just_fired,
            hints=hints,
            said=said,
            taggable=taggable,
            asked_name=asked_name,
            compact=compact,
            stay=stay,
        ),
        said=said,
        offered=offered,
        settled=settled,
        done=done,
        showing=showing,
        just_fired=just_fired,
        triggers_left=triggers_left,
        not_yet_line=not_yet_line,
        carried=carried_tuple,
        band_name=facts.band_name if facts is not None else None,
        asks=tuple(objective_ask(o, character) for o in objectives_of(character, facts))
        if facts
        else (),
        shows=shows_list,
        suggest=suggest_text,
        picked=picked,
        picked_instrument=picked_instrument,
        taggable=tuple(t.id for t in taggable),
        stranger=stranger,
        asked_name=asked_name,
        character_name=character.name,
        compact=compact,
        hide_name=hide_name,
        met=met,
        has_not_yet=has_not_yet,
        stay=stay,
        has_scene_notes=bool(scene_notes),
        previous_attitude=conv.attitude,
        npc_messages=npc_msgs,
        cat_context=cat_ctx,
    )


def to_show(character: Character, facts: GameFacts | None) -> tuple[str, ...]:
    """The names of carried items that the character's triggers which may fire now take."""
    if facts is None or facts.story is None or len(facts.story.carrying) != len(facts.carrying):
        return ()
    names = dict(zip(facts.carrying, facts.story.carrying, strict=True))
    wanted = [t.use_item for t in offered_triggers(character, facts) if t.use_item in names]
    return tuple(dict.fromkeys(names[w] for w in wanted if w is not None))


# The reply that shows an item a trigger takes, when the model offered none that does.
SHOW_LINE = "I've brought you something."


def met_before(facts: GameFacts, character: str) -> bool:
    """Whether the cat has met the character: a talk with it is over (facts `met`), or, from a
    browser that doesn't send `met`, he has talked with it."""
    return character in (facts.met if facts.met is not None else facts.talked)


def with_shows(options: tuple[Option, ...], shows: tuple[str, ...]) -> tuple[Option, ...]:
    """The options, the last that isn't a goodbye swapped for showing each item in `shows` that no
    option shows yet (preferring plain options over ones that name a stranger or fire a trigger)."""
    out = list(options)
    for item in shows:
        if any(o.show == item for o in out):
            continue
        plain_spare = [
            i
            for i, o in enumerate(out)
            if not o.leave and o.show is None and o.fires is None and not o.names
        ]
        spare = plain_spare or [i for i, o in enumerate(out) if not o.leave and o.show is None]
        if not spare:
            break
        out[spare[-1]] = Option(text=SHOW_LINE, show=item)
    return tuple(out)


def deal_states(character: Character, facts: GameFacts | None) -> list[tuple[Deal, DealFact]]:
    """Pair each deal on the character's sheet with its engine-derived state from `facts.deals`."""
    if facts is None or not character.deals:
        return []
    by_id = {d.id: d for d in facts.deals.get(character.id, ())}
    return [(deal, by_id[deal.id]) for deal in character.deals if deal.id in by_id]


def offered_triggers(character: Character, facts: GameFacts | None) -> tuple[Trigger, ...]:
    """The character's triggers and deal actions that may fire now: not spent triggers whose
    conditions hold, answers to open questions/objectives, unrevealed deals (`reveal:<id>`), and
    ready model-judged deals (`give:<id>`)."""
    if facts is None:
        return ()
    spent = spent_keys(facts)
    own = tuple(
        t
        for t in character.triggers
        if f"{character.id}/{t.id}" not in spent and all_hold(facts, t.when)
    )
    deal_tools: list[Trigger] = []
    for deal, fact in deal_states(character, facts):
        if fact.state == "unrevealed":
            deal_tools.append(
                Trigger(
                    id=f"{DEAL_REVEAL_PREFIX}{deal.id}",
                    condition=(
                        "the cat has asked for it, or what it would take, and you have told "
                        f"him what you want: {deal.asks}. Never just say not yet: say what you "
                        "want, and set this off"
                    ),
                    line=deal.reveal_line or deal.asks,
                )
            )
        elif fact.state == "ready" and fact.can_give:
            if deal.choices:
                choice_list = ", ".join(deal.choices)
                deal_tools.append(
                    Trigger(
                        id=f"{DEAL_GIVE_PREFIX}{deal.id}",
                        condition=(
                            f"you agree to the cat's request ({deal.asks}) on one of your "
                            f"instruments ({choice_list}); pass the chosen instrument"
                        ),
                        line=deal.line,
                        choices=deal.choices,
                    )
                )
            else:
                deal_tools.append(
                    Trigger(
                        id=f"{DEAL_GIVE_PREFIX}{deal.id}",
                        condition=f"the cat has convinced you ({deal.asks}) and you agree",
                        line=deal.line,
                    )
                )
    return (
        own
        + tuple(trigger for _, trigger in answers(character, facts))
        + tuple(trigger for _, _, trigger in referrals(character, facts))
        + tuple(deal_tools)
    )


# A character's trigger that gives a knowledge item (the engine's ANSWER_PREFIX).
ANSWER_PREFIX = "answer-"
# A pointer's trigger that names who knows a spread knowledge item (the engine's REFER_PREFIX).
REFER_PREFIX = "refer-"


def referrals(
    character: Character, facts: GameFacts | None
) -> list[tuple[Knowledge, str, Trigger]]:
    """The spread knowledge items the character can point the cat to a holder of now (schema 1.58),
    each with the holder's name and its trigger: in its sheet as spread, not held by it, not known
    yet, answering one of the cat's open questions or objectives, and not pointed to already."""
    if facts is None or not facts.refers or not (facts.questions or facts.objectives):
        return []
    out = []
    for referral in facts.refers:
        k = next((k for k in character.knowledge if k.id == referral.knowledge and k.spread), None)
        name = facts._names.get(referral.to)
        if k is None or name is None or k.id in facts.known or k.id in facts.holds:
            continue
        trigger_id = f"{REFER_PREFIX}{k.id}"
        if f"{character.id}/{trigger_id}" in facts.fired:
            continue
        asked = asked_of(character, facts, k)
        if not asked:
            continue
        said = " or ".join(asked)
        out.append(
            (
                k,
                name,
                Trigger(
                    id=trigger_id,
                    condition=(
                        f"the cat has asked you {said}, or as good as; you don't know that "
                        f"yourself, but you have told him {name} does and he should ask {name}"
                    ),
                    line=f"Couldn't tell you myself. But {name} might know.",
                ),
            )
        )
    return out


def knowledge_active(k: Knowledge, facts: GameFacts) -> bool:
    """Whether a knowledge item on the character's sheet applies in the current act (#532).

    A character's own knowledge always applies; common knowledge with `acts` applies only while
    `facts.act` is one of those acts.
    """
    if k.own or not k.acts:
        return True
    return facts.act is not None and facts.act in k.acts


def answers(character: Character, facts: GameFacts | None) -> list[tuple[Knowledge, Trigger]]:
    """The knowledge items the character can give now, each with its trigger: not known yet, and
    answering one of the cat's open questions or objectives (as the engine's `answers`)."""
    if facts is None or not (facts.questions or facts.objectives):
        return []
    out = []
    for k in character.knowledge:
        if (
            k.id in facts.known
            or not knowledge_active(k, facts)
            or (k.spread and k.id not in facts.holds)
        ):
            continue
        asked = asked_of(character, facts, k)
        if not asked:
            continue
        said = " or ".join(asked)
        yourself = about_yourself(character, k)
        out.append(
            (
                k,
                Trigger(
                    id=f"{ANSWER_PREFIX}{k.id}",
                    condition=(
                        f"the cat has asked you {said}, or as good as, and you have told him: "
                        f"{k.fact}{yourself}"
                    ),
                    # The stored line is the townsfolk's words about the character: said by it,
                    # it talks about itself as someone else (play-test 2026-12-12, Lionel).
                    line="" if yourself else k.line,
                ),
            )
        )
    return out


def about_yourself(character: Character, k: Knowledge) -> str:
    """A note for townsfolk's words about the character itself (play-tests 2026-12-10 and 12:
    Lionel said "Lionel Rent-chie lets rooms on Gutter Lane. You'll find him in the Co-op" of
    himself, standing in the Co-op), else ""."""
    if not character.name or (character.name not in k.fact and character.name not in k.line):
        return ""
    return (
        ' (that\'s you: say it as yourself, in the first person, as "I" and "my", and the '
        "cat has found you already, so never tell him where to find you)"
    )


def asked_of(character: Character, facts: GameFacts, k: Knowledge) -> list[str]:
    """The cat's open questions the knowledge item answers, quoted, then his open objectives it
    answers, as `about "<name>"`."""
    questions = character.questions or {}
    asked = [f'"{questions[q]}"' for q in facts.questions if q in k.answers and q in questions]
    return asked + [
        f'about "{o.name}"' for o in objectives_of(character, facts) if o.id in k.answers
    ]


def objectives_of(character: Character, facts: GameFacts) -> list[Objective]:
    """The cat's open objectives, at most STATE_ITEMS: never one with a question's id, which
    `answers` would confuse."""
    questions = character.questions or {}
    return [o for o in facts.objectives if o.id not in questions][:STATE_ITEMS]


# What the cat says in place of a made-up "Ask about: ..." reply, once his real ones are used.
SIGN_OFF = "Thanks. See you around. (leave)"


def real_asks(options: tuple[str, ...], asks: tuple[str, ...]) -> tuple[str, ...]:
    """The options, each "Ask about: ..." that isn't one of `asks` swapped for a real ask not
    among them yet, else a sign-off."""
    spare = [a for a in asks if a not in options]
    out = []
    for option in options:
        if option.lower().startswith("ask about") and option not in asks:
            option = spare.pop(0) if spare else SIGN_OFF
            if option in out:
                option = SIGN_OFF
        out.append(option)
    return tuple(out)


def natural_ask(name: str) -> str:
    """A goal's name as the cat would ask about it ("Convince Russell Caw" -> "How do I convince
    Russell Caw?"): play-test 2026-12-10, "Ask about: <goal>" didn't sound like anyone talking."""
    name = name.strip().rstrip(".!?")
    if len(name) > 1 and name[0].isupper() and name[1].islower():
        name = name[0].lower() + name[1:]
    return f"How do I {name}?"


def objective_ask(objective: Objective, character: Character | None = None) -> str:
    """How the cat asks about an objective: its own words, else its name as a question; put to
    the character it names, that name is "you" ("How do I convince you?")."""
    ask = objective.ask
    if not ask or ask.lower().startswith("ask about"):
        ask = natural_ask(objective.name)
    if character is not None and character.name and character.name in ask:
        ask = ask.replace(f"{character.name}'s", "your").replace(character.name, "you")
    return ask


def open_questions(character: Character, facts: GameFacts) -> list[str]:
    """The words of the cat's open questions, in priority order, as the sheet has them."""
    if not character.questions:
        return []
    return [character.questions[q] for q in facts.questions if q in character.questions]


def spent_keys(facts: GameFacts) -> frozenset[str]:
    """The spent triggers, as "<character>/<trigger>": fired, and those the game says are spent."""
    return frozenset(facts.fired) | frozenset(facts.spent or ())


def settled_now(character: Character, facts: GameFacts | None) -> tuple[str, ...] | None:
    """The ids of the character's spent triggers and done deals, or None without facts."""
    if facts is None:
        return None
    spent = spent_keys(facts)
    triggers = tuple(t.id for t in character.triggers if f"{character.id}/{t.id}" in spent)
    done_deals = tuple(
        deal.id for deal, fact in deal_states(character, facts) if fact.state == "done"
    )
    return triggers + done_deals


def objective_done(character: Character, facts: GameFacts | None) -> bool:
    """Whether nothing the character holds is left for the cat: none of its triggers, none of its
    deals, and none of its knowledge.

    A trigger is left while it is not spent and either may fire now, still reaches a goal
    (`pending`), or has a holding `notYet` entry (a gated trigger the character must still refuse
    in character keeps the objective open); a deal while its state is unrevealed, stated or ready;
    its own knowledge while the cat doesn't know it and one of its questions isn't closed
    (`closed`: answered, or closed by the story) or one of its goals is an open objective, and
    common knowledge while it answers one of his open questions or objectives. Only a game that
    says what is spent (`spent`) can tell; any other keeps the objective, as before.
    """
    if facts is None or facts.spent is None:
        return False
    if (
        not character.triggers
        and not character.deals
        and not any(k.own for k in character.knowledge)
    ):
        return False
    if any(
        k.own
        and k.id not in facts.known
        and any(still_open(character, facts, q) for q in k.answers)
        for k in character.knowledge
    ) or answers(character, facts):
        return False
    if character.deals:
        states = deal_states(character, facts)
        if len(states) < len(character.deals):
            return False
        if any(fact.state in ("unrevealed", "stated", "ready") for _, fact in states):
            return False
    spent = spent_keys(facts)
    pending = frozenset(facts.pending or ())
    for t in character.triggers:
        key = f"{character.id}/{t.id}"
        if key not in spent and (
            key in pending or all_hold(facts, t.when) or not_yet_for(t, facts) is not None
        ):
            return False
    return True


def still_open(character: Character, facts: GameFacts, answer: str) -> bool:
    """Whether a question or goal a knowledge item answers may still be asked: a question until it
    is closed, and a goal (an id the sheet's questions don't have) while it is an open objective.
    A sheet without questions can't tell them apart, and counts each as a question."""
    if character.questions is not None and answer not in character.questions:
        return any(o.id == answer for o in facts.objectives)
    return answer not in frozenset(facts.closed)


def with_past(conv: Conversation, settled: tuple[str, ...] | None) -> Conversation:
    """The conversation with its talk marked past if what is settled changed since its last turn.

    Talk from before a trigger was spent asked for what is done now; sent as turns, it pulls the
    model back to asking again.
    """
    if settled is None or tuple(conv.settled or ()) == settled:
        return (
            conv if settled is None or conv.settled is not None else replace(conv, settled=settled)
        )
    history = tuple({**entry, "past": True} for entry in conv.history)
    return replace(conv, history=history, settled=settled)


def conclude(
    conv: Conversation,
    prompt: Prompt,
    answer: Answer,
    fired: tuple[str, ...] = (),
    choices: dict[str, str] | None = None,
    *,
    metrics: dict[str, Any] | None = None,
) -> tuple[Conversation, Outcome]:
    conv = with_past(conv, prompt.settled)
    cat_entry = _cat_history_entry(prompt)
    history = list(conv.history)
    # Opening: the character says nothing until the cat has spoken or shown an item, unless it
    # has just said a line leading in, which opens the history.
    line = answer.line if cat_entry is not None else ""
    if cat_entry is None and prompt.said:
        history.append({"speaker": "character", "text": prompt.said})
    if cat_entry is not None:
        history.append(cat_entry)
        history.append({"speaker": "character", "text": line})

    name_prepended = False
    if prompt.asked_name and line and not says_name(prompt.asked_name, line):
        # Asked his name, the character says it: the cat knows it from this answer.
        line = f"I'm {prompt.asked_name}. {line}"
        history[-1] = {"speaker": "character", "text": line}
        name_prepended = True

    raw_texts = tuple(answer.options)
    raw_specs = getattr(answer, "option_specs", None)
    cleaned_texts = real_asks(raw_texts, prompt.asks)
    asks_repaired = cleaned_texts != raw_texts
    stranger = prompt.stranger and not prompt.asked_name
    hide_name = (prompt.hide_name or stranger or not prompt.met) and not prompt.asked_name
    # Strip leaked stranger/secret-name/unheard vocatives (e.g. ", Billy", ", Nina", ", Jimi").
    if hide_name and prompt.character_name:
        spoken_parts = [line, *(e["text"] for e in conv.history if e.get("text"))]
        if prompt.reply:
            spoken_parts.append(prompt.reply)
        spoken_so_far = " ".join(spoken_parts)
        cleaned_texts = tuple(
            _strip_unknown_name(t, prompt.character_name, spoken_so_far) for t in cleaned_texts
        )
    # Never allow an option to tag a trigger that ALREADY fired on this turn.
    remaining_taggable = tuple(t for t in prompt.taggable if t not in fired)
    # Never let a client-side `leave: true` option swallow a farewell trigger like `said-goodnight`
    # or close a `stay: true` conversation without hitting the backend.
    has_farewell_trigger = any(
        t.id not in fired and (t.id == "said-goodnight" or "goodnight" in t.condition.lower())
        for t in prompt.offered
    )
    forbid_leave = prompt.stay or has_farewell_trigger
    has_explicit_leave = raw_specs is not None and any(
        s is not None and s.kind == "leave" for s in raw_specs
    )
    parsed_options = tuple(
        option_from_spec(
            text,
            None
            if (raw_specs is None or i >= len(raw_specs) or text != raw_texts[i])
            else raw_specs[i],
            prompt.carried,
            remaining_taggable,
            stranger,
            allow_implicit_farewell=(not has_explicit_leave and not forbid_leave),
        )
        for i, text in enumerate(cleaned_texts)
    )
    if forbid_leave:
        parsed_options = tuple(replace(o, leave=False) if o.leave else o for o in parsed_options)
    # Don't force a suggested ask if a trigger/answer fired, a gate refusal just listed its
    # conditions, a bespoke scene direction controls options, or the line already covered the ask.
    suggest = (
        None
        if (
            any(f.startswith((ANSWER_PREFIX, REFER_PREFIX, DEAL_GIVE_PREFIX)) for f in fired)
            or prompt.has_not_yet
            or prompt.has_scene_notes
            or (prompt.suggest and line and covers(line, prompt.suggest))
        )
        else prompt.suggest
    )
    after_suggested = with_suggested_options(parsed_options, suggest)
    suggested_modified = after_suggested != parsed_options
    # Don't overwrite bespoke scene options (Act 4 Encore, Pidge interview) with generic item shows.
    offered = (
        after_suggested
        if (prompt.stay or prompt.has_scene_notes)
        else with_shows(after_suggested, prompt.shows)
    )
    shows_modified = offered != after_suggested
    if metrics is not None:
        metrics["asks_repaired"] = asks_repaired
        metrics["name_prepended"] = name_prepended
        metrics["suggested_modified"] = suggested_modified
        metrics["shows_modified"] = shows_modified
    if cat_entry is not None:
        raw_attitude = getattr(answer, "attitude", None)
        next_attitude = raw_attitude or conv.attitude
        attitude_changed = bool(
            next_attitude
            and next_attitude != conv.attitude
            and not (conv.attitude is None and next_attitude == "neutral")
        )
        secret_name = prompt.character_name if hide_name else None
        cleaned_memory = sanitize_memory(getattr(answer, "remember", None), secret_name=secret_name)
        next_memories = merge_memories(conv.memories, cleaned_memory)
    else:
        next_attitude = conv.attitude
        attitude_changed = False
        next_memories = conv.memories

    after = replace(
        conv,
        history=tuple(history[-HISTORY_LIMIT:]),
        options=option_tags(offered),
        attitude=next_attitude,
        memories=next_memories,
    )
    return after, Outcome(
        line=line,
        options=offered,
        ended=False,
        fired=fired,
        choices=choices or None,
        mood=answer.mood if line else None,
        gesture=answer.gesture if line else None,
        attitude=next_attitude,
        attitude_changed=attitude_changed,
    )


def _strip_unknown_name(text: str, character_name: str, spoken_so_far: str) -> str:
    """Strip vocative uses of `character_name` (or its first name) from a cat option when the
    character is a stranger and has not spoken that name out loud yet."""
    spoken_lower = spoken_so_far.lower()
    candidates: list[str] = []
    full = character_name.strip()
    if full and full.lower() not in spoken_lower:
        candidates.append(full)
    first = full.split()[0] if full else ""
    if (
        first
        and first.lower() not in {"the", "mr", "mrs", "ms", "dr", "colonel", "mayor", "beet"}
        and len(first) >= 3
        and first.lower() not in spoken_lower
        and first != full
    ):
        candidates.append(first)
    out = text
    for name in candidates:
        esc = re.escape(name)
        # Vocative anywhere (trailing or mid-sentence): ", Billy." / ", Billy?" / ", Billy"
        out = re.sub(rf",\s+{esc}(?=[.!?,;:]|\s|$)", "", out, flags=re.I)
        # Leading vocative: "Billy, "
        out = re.sub(rf"^{esc},\s+", "", out, flags=re.I)
        # Non-comma polite/farewell vocative: "Thanks Billy." / "Goodbye Nina!" / "Hey Jimi?"
        out = re.sub(
            rf"\b(thanks|thank you|bye|goodbye|see you|see ya|hey|hi|hello|sorry|"
            rf"okay|ok|wait|please)\s+{esc}(?=[.!?,;:]|\s|$)",
            r"\1",
            out,
            flags=re.I,
        )
    return out.strip() or text


def option_tags(options: Iterable[Option]) -> tuple[dict[str, Any], ...]:
    """What the options set off when picked, kept with the conversation for the next turn."""
    return tuple(
        {
            "text": o.text,
            **({"fires": o.fires} if o.fires else {}),
            **({"instrument": o.instrument} if o.fires and o.instrument else {}),
            **({"names": True} if o.names else {}),
        }
        for o in options
        if o.fires or o.names
    )


def infer_choice(choices: tuple[str, ...], *texts: str | None) -> str | None:
    """Return the choice in `choices` explicitly named in `texts`, if any.

    Checks whole-word case-insensitive matches first (earliest mention wins), then
    case-insensitive substring matches before callers fall back to `choices[0]`.
    """
    if not choices:
        return None
    haystacks = [t.lower() for t in texts if t and t.strip()]
    for text in haystacks:
        word_hits = [
            (m.start(), choice)
            for choice in choices
            if (m := re.search(rf"\b{re.escape(choice.lower())}\b", text)) is not None
        ]
        if word_hits:
            return min(word_hits, key=lambda pair: pair[0])[1]
    for text in haystacks:
        sub_hits = [(pos, choice) for choice in choices if (pos := text.find(choice.lower())) != -1]
        if sub_hits:
            return min(sub_hits, key=lambda pair: pair[0])[1]
    return None


def with_picked(
    prompt: Prompt, fired: tuple[str, ...], choices: dict[str, str] | None
) -> tuple[tuple[str, ...], dict[str, str] | None]:
    """The triggers set off this turn: the picked option's first, then the model's."""
    if prompt.picked is None:
        return fired, choices
    t = prompt.picked
    if t.choices and t.id not in (choices or {}):
        picked_choice = (
            prompt.picked_instrument
            if prompt.picked_instrument in t.choices
            else infer_choice(t.choices, prompt.reply) or t.choices[0]
        )
        choices = {**(choices or {}), t.id: picked_choice}
    return (t.id, *(f for f in fired if f != t.id)), choices


def sheet_text(character: Character, facts: GameFacts) -> str:
    """The character's sheet for this game state: its base `sheet` plus any `situation`,
    `knowsText` and `mustNotReveal` parts whose `when` conditions hold (#532)."""
    parts = [character.sheet]
    situations = [p.text for p in character.situation if all_hold(facts, p.when)]
    if situations:
        parts.append("\n".join(situations))
    knows = [p.text for p in character.knows_text if all_hold(facts, p.when)]
    if knows:
        parts.append(f"What you know: {' '.join(knows)}")
    must_not = [p.text for p in character.must_not_reveal if all_hold(facts, p.when)]
    if must_not:
        parts.append(f"What you must not reveal: {' '.join(must_not)}")
    return "\n\n".join(parts)


# Slim on-device mode caps (4k-token context windows: Gemini Nano, WebGPU Gemma).
COMPACT_HISTORY_SENT = 3
COMPACT_WHEREABOUTS_MAX = 4
COMPACT_WHEREABOUTS_CHARS = 300
COMPACT_STATE_ITEMS = 12
COMPACT_STATE_MAX_CHARS = 1600
COMPACT_STATE_TOTAL_CHARS = 4000


def _past_summary(past: list[dict[str, Any]], *, compact: bool = False) -> str:
    """Compact 1-line summary of the last settled exchange so NPCs retain continuity."""
    if not past:
        return ""
    limit = 50 if compact else 80
    last_cat = next(
        (e for e in reversed(past) if e.get("speaker") in ("cat", "engine") and e.get("text")),
        None,
    )
    last_char = next(
        (e for e in reversed(past) if e.get("speaker") == "character" and e.get("text")),
        None,
    )
    parts: list[str] = []
    if last_cat is not None:
        text = _capped(" ".join(str(last_cat["text"]).split()), limit)
        if last_cat.get("speaker") == "engine":
            parts.append(text)
        else:
            parts.append(f'cat said "{text}"')
    if last_char is not None:
        text = _capped(" ".join(str(last_char["text"]).split()), limit)
        parts.append(f'you said "{text}"')
    if not parts:
        return ""
    return f"Last exchange before that: {'; '.join(parts)}."


def _npc_can_know_song(
    character: Character, facts: GameFacts, conv: Conversation, reply: str | None
) -> bool:
    """Whether the NPC has heard or been told about the cat's newest song."""
    if facts.latest_song is None or not facts.latest_song.lines:
        return False
    if character.id == "song-master":
        return True
    if any(m.character == character.id for m in facts.band):
        return True
    if facts.story and facts.story.band and character.name:
        if any(character.name.lower() in entry.lower() for entry in facts.story.band):
            return True
    song_words = ("song", "lyric", "verse", "chorus", "wrote", "dream", "sing", "melody", "tune")
    cat_lines = [str(e.get("text", "")).lower() for e in conv.history if e.get("speaker") == "cat"]
    if reply:
        cat_lines.append(reply.lower())
    return any(w in text for text in cat_lines for w in song_words)


def _cat_private_state(facts: GameFacts, *, compact: bool = False) -> list[str]:
    """Cat-private goals, deeds, and inventory placed in Section 2 (never Section 1)."""
    story = facts.story
    item_limit = COMPACT_STATE_ITEMS if compact else STATE_ITEMS
    budget = COMPACT_STATE_MAX_CHARS // 2 if compact else 1800
    carrying = told_carrying(facts.carrying, facts)
    lines: list[str] = []
    if story is not None:
        lines.append(f"- The cat is working on: {_listed(story.active, item_limit)}.")
        lines.append(f"- The cat has already done: {_listed(story.reached, item_limit)}.")
        lines.append(f"  {OWN_PLANS}")
    lines.append(
        f"- The cat carries: {_listed(carrying, item_limit)}. You know about an item only once "
        "the cat mentions it or shows it to you in this conversation."
    )
    return [_capped("\n".join(lines), budget)]


def _cat_known_ledger(character: Character, facts: GameFacts, hide_name: bool) -> list[str]:
    """Explicit ledger of people the cat has met and facts he already knows."""
    out: list[str] = []
    met_ids = facts.met if facts.met is not None else facts.talked
    strangers = set(facts.strangers)
    known_people: list[str] = []
    for cid in met_ids:
        if cid in strangers or (cid == character.id and hide_name):
            continue
        name = facts._names.get(cid)
        if name and name not in known_people:
            known_people.append(name)
    if known_people:
        out.append(f"- People the cat has met and knows by name: {_listed(known_people, 20)}.")
    known_facts = [
        k.fact for k in character.knowledge if k.id in facts.known and knowledge_active(k, facts)
    ]
    if known_facts:
        out.append(f"- Facts the cat already knows: {_capped(' '.join(known_facts), 360)}")
    return out


def build_messages(
    character: Character,
    conv: Conversation,
    reply: str | None,
    carrying: frozenset[str] = frozenset(),
    facts: GameFacts | None = None,
    offered: tuple[Trigger, ...] = (),
    done: bool = False,
    showing: str | None = None,
    says: tuple[Says, ...] = (),
    just_fired: Trigger | None = None,
    hints: tuple[HintLadder, ...] = (),
    said: str | None = None,
    taggable: tuple[Trigger, ...] = (),
    asked_name: str | None = None,
    compact: bool = False,
    stay: bool = False,
) -> list[dict[str, Any]]:
    # The game's facts, or, from a game that sends only what the cat carries, just that.
    facts = facts or GameFacts(carrying=sorted(carrying))
    band = facts.band_name
    sub = lambda text: with_band_name(text, band, quoted=True)  # noqa: E731

    # Section 1: Private character sheet, public world context, and NPC-only notes.
    # Cat-private goals, deeds, and inventory live in Section 2 so the NPC never leaks them.
    system = [
        "### YOUR CHARACTER & PRIVATE NOTES (the cat CANNOT see any of this)",
        sub(sheet_text(character, facts)),
        the_cat(facts),
        game_state(
            character,
            facts,
            says,
            just_fired=just_fired,
            compact=compact,
            include_cat_private=False,
            include_song=_npc_can_know_song(character, facts, conv, reply),
        ),
    ]
    if done:
        system.append(OBJECTIVE_DONE)
    elif character.player_objective:
        system.append(f"What the cat is trying to do: {sub(character.player_objective)}.")
    active_hints = unlocked_hints(character, facts, hints)
    hinted_ids = frozenset(ladder.id for ladder, _, _ in active_hints)
    laddered = (
        frozenset(ladder.id for ladder in collect_hints(hints, {character.id: character}))
        if character.gives_hints
        else frozenset()
    )
    npc_lines = npc_model(character, conv, facts, hinted=hinted_ids, laddered=laddered, reply=reply)
    system.extend(npc_lines)

    # Section 2: Explicit boundary of what the cat knows and wants (safe for options; private to
    # the cat — YOUR character CANNOT know these unless spoken or shown).
    cat_knows_lines: list[str] = _cat_private_state(facts, compact=compact)
    if facts.story is not None and facts.story.active:
        active_capped = _capped(_listed(facts.story.active[:6]), 240)
        if done:
            cat_knows_lines.append(
                "- Your business with this character is settled: react naturally to their 'line' "
                "and include a goodbye (never force unrelated goals onto them)."
            )
        else:
            cat_knows_lines.append(
                "- The cat's own active goals (Option 1 MUST directly advance one — never small "
                f"talk, never ask what YOU want): {active_capped}."
            )
    hide_name = (
        character.id in facts.strangers or _has_secret_name(character, facts)
    ) and not asked_name
    cat_knows_lines.extend(_cat_known_ledger(character, facts, hide_name))
    if hide_name:
        cat_knows_lines.append(
            "- The cat does NOT know your name yet: NEVER use your name or invent a made-up "
            "name/nickname for you in his options."
        )
    elif met_before(facts, character.id) and character.name:
        cat_knows_lines.append(
            f"- The cat has met you before (your name is {character.name}; spell it right if used)."
        )
    if "incognito-glasses" in facts.wearing:
        cat_knows_lines.append(
            "- The cat is disguised in thick glasses as Felix Purrlitzer, a music reporter for "
            "the Punland Echo (stay in character as Felix unless an option deliberately drops "
            "the disguise to ask for help)."
        )
    cat_knows_lines.append(
        "- STRICT BOUNDARY: The cat has NOT heard anything from Section 1 (your sheet, backstory, "
        "'What you know', or unspoken 'Right now' notes) unless it was spoken aloud in this chat. "
        "NEVER use unmentioned NPC names, item colours, shops, or gossip in his options."
    )
    system.append(
        "### WHAT THE CAT KNOWS & WANTS (private to the cat — safe for his options; "
        "YOUR character CANNOT know these unless spoken or shown)"
    )
    system.extend(cat_knows_lines)

    # Section 3: Output contract and option rules (placed before turn-critical priority rules so
    # mandatory turn rules sit right at the end of the system prompt for maximum recency).
    system.append("### OUTPUT CONTRACT")
    system.append(LENGTH)
    system.append(PUNS)
    if not compact:
        system.append(NPC_ATTITUDE_RULE)
    system.append(COMPACT_ANSWER_FORMAT if compact else ANSWER_FORMAT)
    if not compact:
        mem_lines = _npc_memory_lines(conv)
        if mem_lines:
            system.append("### YOUR MEMORY & ATTITUDE TOWARD THE CAT")
            system.extend(mem_lines)
    if stay:
        system.append(STAY)
    if taggable:
        system.append(option_triggers_brief(taggable, listed=bool(offered), band_name=band))
    if reply is None and not showing:
        system.append(OPENING_AFTER_LINE.format(said=sub(said)) if said else OPENING_FORMAT)
        # Not in a disguise (Act 3's glasses): then he's a stranger on purpose.
        if not met_before(facts, character.id):
            system.append(FIRST_MEETING)
            intro = introduce(character.protagonist)
            # Not as Felix: in disguise he is a stranger on purpose.
            if intro and "incognito-glasses" not in facts.wearing:
                system.append(intro)
        elif not facts.wearing:
            system.append(MET_BEFORE)

    # Section 4: High-priority turn-specific instructions (at the very end for recency).
    priority: list[str] = []
    priority.extend(
        f"MANDATORY THIS TURN — You must say this, in your own words: {sub(must.line)}"
        for must in character.must_say
        if must.unless_carrying not in facts.carrying and all_hold(facts, must.when)
    )
    priority.extend(
        f"Right now: {sub(brief.line)}" for brief in character.brief if all_hold(facts, brief.when)
    )
    priority.extend(deals_brief(character, facts, just_fired=just_fired))
    priority.extend(hints_brief(character, facts, hints))
    if just_fired is not None:
        said_line = (
            f' Say this, in your own words: "{sub(just_fired.line)}"' if just_fired.line else ""
        )
        priority.append(
            f"Just now, this happened: {sub(just_fired.condition)}.{said_line} "
            "Voice your reaction in character now."
        )
    if offered:
        priority.append(triggers_brief(offered, band))
    not_yet = not_yet_brief(character, facts, just_fired=just_fired)
    if not_yet:
        priority.append(not_yet)
    if asked_name:
        priority.append(NAME_ASKED.format(name=asked_name))
    elif character.id in facts.strangers:
        priority.append(NAME_UNKNOWN + " " + NAME_OPTION)
    if priority:
        if reply is not None or showing:
            priority.append(
                "Keep 'line' strictly ONE punchy sentence of 60-115 characters (HARD MAX 135 "
                "chars unless quoting a fired trigger's required message)."
            )
        system.append("### PRIORITY RULES FOR THIS TURN")
        system.extend(priority)

    current = [entry for entry in conv.history if not entry.get("past")]
    past = [entry for entry in conv.history if entry.get("past")]
    if past:
        summary = _past_summary(past, compact=compact)
        system.append(f"{PAST_TALK} {summary}" if summary else PAST_TALK)
    told_pronouns = pronouns_brief(
        character,
        "\n".join([*system, *(str(e.get("text", "")) for e in current), reply or ""]),
        strangers=facts.strangers,
    )
    if told_pronouns:
        system.append(told_pronouns)
    messages = [{"role": "system", "content": "\n".join(system)}]
    history_sent = min(HISTORY_SENT, COMPACT_HISTORY_SENT) if compact else HISTORY_SENT
    for entry in current[-2 * history_sent :] if history_sent > 0 else ():
        role = "user" if entry["speaker"] in ("cat", "engine") else "assistant"
        messages.append({"role": role, "content": entry["text"]})
    if showing:
        # Showing is an engine fact (dialogue spec, "Showing a character an item"): on any turn
        # mid-chat or when a trigger fired, the cat holds the item up; on a room use-item opening
        # with no prior history and no trigger, the cat walks up showing it.
        if reply is not None or conv.history or just_fired is not None:
            content = show_fact(showing, reply)
        else:
            content = f"(The cat walks up to you and shows you: {showing}.)"
        messages.append({"role": "user", "content": content})
    elif reply is not None:
        messages.append({"role": "user", "content": reply})
    elif said:
        messages.append({"role": "user", "content": "(The cat is with you.)"})
        messages.append({"role": "assistant", "content": sub(said)})
        messages.append({"role": "user", "content": "(The cat is about to answer you.)"})
    elif conv.history:
        messages.append({"role": "user", "content": "(The cat comes back to talk to you again.)"})
    else:
        messages.append({"role": "user", "content": "(The cat walks up to you.)"})
    return messages


NPC_ONLY_PUNS = (
    "Occasionally (not in every line) slip in a pun on who or what you are, naturally inside "
    "what you say. Vary your phrasing across turns: never repeat the same opening word, pet name, "
    "or pun you already used in your previous line."
)
NPC_ONLY_ANSWER_FORMAT = (
    "Answer only with JSON: "
    '{"triggers"?: [{"id": "<id>", "instrument"?: "<choice>"}], "line": "<speech>", '
    f'"mood": "{"|".join(MOODS)}", "gesture"?: "{"|".join(GESTURES)}", '
    f'"attitude"?: "{"|".join(ATTITUDES)}", "remember"?: "<short 1-sentence memory or null>"}}. '
    "Plain spoken words only: no markdown, asterisks, stage directions, or lists."
)
NPC_ATTITUDE_RULE = (
    "EVOLVING ATTITUDE, MEMORY & REACTIONS: "
    "(1) Show real reactions to what the cat says: pick an expressive 'mood' "
    f"({'|'.join(MOODS)}) and 'gesture' ({'|'.join(GESTURES)}) whenever your reply has feeling "
    "(don't default everything to neutral with no gesture). "
    "(2) Set 'attitude' to how you feel about the cat AFTER this exchange "
    f"({'|'.join(ATTITUDES)}); shift gradually when earned (rudeness/pushiness -> annoyed/cold; "
    "apology, charm, kindness, or wit -> thaw toward guarded/neutral/warm/impressed/fond). "
    "(3) Set 'remember' ONLY when something genuinely memorable happens this turn (a promise, "
    "insult, compliment, apology, inside joke, or personal detail — 1 short sentence, <=120 "
    "chars, never including any secret name you haven't told him); leave 'remember' null on "
    "routine turns. "
    "(4) HARD RULE: Your attitude colors your tone and banter, NEVER blocks required game "
    "triggers, deals, or puzzle answers — still fire them when their conditions are met."
)


def _npc_memory_lines(conv: Conversation) -> list[str]:
    """Current relational attitude and remembered moments from earlier chats with the cat."""
    lines: list[str] = []
    if conv.attitude and conv.attitude != "neutral":
        lines.append(
            f"- Your current attitude toward the cat from earlier chats: {conv.attitude} "
            "(let this color your tone and greeting; shift naturally if he wins you over or "
            "pushes you)."
        )
    if conv.memories:
        lines.append(
            "- Specific things you remember about your chats with the cat: "
            + "; ".join(conv.memories[-MAX_MEMORIES:])
            + "."
        )
    return lines


NPC_UNKNOWN_RULE = (
    "CRITICAL: If the cat asks where someone is, how to reach someone, or how to solve a goal "
    "that your notes, knowledge, or triggers above do NOT explicitly answer, NEVER invent any "
    "location, room, floor, door, or person (never say 'upstairs', 'back room', 'the barman', "
    "etc. unless explicitly named in your notes above). Stay in character and admit you don't "
    "know or shrug it off."
)
NPC_TRIGGERS_HEAD = (
    'Decide "triggers" FIRST (emit [] if none). Every trigger listed below already has its game '
    "prerequisites met; set one off ONLY when its exact condition ALREADY clearly happened in the "
    "cat's message right now (e.g. he asks the question, agrees, or offers/holds up the item to "
    "inspect — never fire early from a mere promise). CRITICAL: Never say a trigger's line/gist "
    'without firing it, AND whenever you fire a trigger with a "When you set it off, say:" '
    'message, your "line" MUST include EVERY proper name and key fact from that message in your '
    'own voice. Emit fired triggers inline as "triggers": [{"id": "<id>"}] (with "instrument" if '
    "choosing one), or call fire_trigger. Triggers:"
)


def _npc_only_model(
    character: Character,
    facts: GameFacts,
    hinted: frozenset[str] = frozenset(),
    laddered: frozenset[str] = frozenset(),
) -> list[str]:
    """NPC-side goals, answerable knowledge, referrals, and anti-hallucination rule.

    Contains ZERO unasked Cat quest/objective lists so the NPC cannot leak Cat-private goals.
    """
    lines = [
        f"What you want for yourself: {g.line}" for g in character.goals if all_hold(facts, g.when)
    ]
    can = answers(character, facts)
    if can:
        lines.append(
            "The cat has questions you can answer. Answer one only once he asks it (or as good "
            "as), in your own words, and set off its answer trigger as you do:"
        )
        lines.extend(
            f"- {' or '.join(asked_of(character, facts, k))}: "
            f"{k.fact}{about_yourself(character, k)}"
            for k, _ in can
        )
    refer = referrals(character, facts)
    if refer:
        lines.append(
            "The cat has questions you can't answer yourself, but you know who can. Once he asks "
            "one (or as good as), say so, name who to ask, and set off its refer trigger as you do:"
        )
        lines.extend(
            f"- {' or '.join(asked_of(character, facts, k))}: ask {name}" for k, name, _ in refer
        )
    answered = {q for k, _ in can for q in k.answers}
    helps = frozenset(facts.helps)
    by_trigger = [
        f'"{o.name}"'
        for o in objectives_of(character, facts)
        if o.id not in answered and o.id in helps
    ]
    nudge = [
        f'"{o.name}"'
        for o in objectives_of(character, facts)
        if o.id not in answered and o.id not in helps and o.id in laddered and o.id not in hinted
    ]
    if nudge:
        lines.append(
            "If the cat brings up "
            + "; ".join(nudge)
            + ": you're with him on that — encourage him to keep looking without solving it."
        )
    if by_trigger:
        lines.append(
            "If the cat brings up "
            + "; ".join(by_trigger)
            + ": you can help only in the ways your triggers say."
        )
    told = [k for k in character.knowledge if k.id in facts.known and knowledge_active(k, facts)]
    if told:
        lines.append(
            "You, or someone, already told the cat: "
            + " ".join(k.fact for k in told)
            + " Don't tell him again unless he asks."
        )
    lines.append(NPC_UNKNOWN_RULE)
    return lines


def build_npc_messages(
    character: Character,
    conv: Conversation,
    reply: str | None,
    carrying: frozenset[str] = frozenset(),
    facts: GameFacts | None = None,
    offered: tuple[Trigger, ...] = (),
    done: bool = False,
    showing: str | None = None,
    says: tuple[Says, ...] = (),
    just_fired: Trigger | None = None,
    hints: tuple[HintLadder, ...] = (),
    said: str | None = None,
    asked_name: str | None = None,
) -> list[dict[str, Any]]:
    """Call 1 (NPC Brain) prompt: ONLY NPC sheet, public world, and spoken transcript.

    ZERO Cat-private goal/inventory lists and ZERO Cat option generation instructions.
    """
    facts = facts or GameFacts(carrying=sorted(carrying))
    band = facts.band_name
    sub = lambda text: with_band_name(text, band, quoted=True)  # noqa: E731

    system = [
        sub(sheet_text(character, facts)),
        the_cat(facts),
        game_state(
            character,
            facts,
            says,
            just_fired=just_fired,
            compact=False,
            include_cat_private=False,
            include_song=_npc_can_know_song(character, facts, conv, reply),
        ),
    ]
    if done:
        system.append(OBJECTIVE_DONE)
    elif character.player_objective:
        system.append(f"What the cat is trying to do: {sub(character.player_objective)}.")
    active_hints = unlocked_hints(character, facts, hints)
    hinted_ids = frozenset(ladder.id for ladder, _, _ in active_hints)
    laddered = (
        frozenset(ladder.id for ladder in collect_hints(hints, {character.id: character}))
        if character.gives_hints
        else frozenset()
    )
    system.extend(_npc_only_model(character, facts, hinted=hinted_ids, laddered=laddered))
    system.append("### OUTPUT CONTRACT")
    system.append(LENGTH)
    system.append(NPC_ONLY_PUNS)
    system.append(NPC_ATTITUDE_RULE)
    system.append(NPC_ONLY_ANSWER_FORMAT)
    mem_lines = _npc_memory_lines(conv)
    if mem_lines:
        system.append("### YOUR MEMORY & ATTITUDE TOWARD THE CAT")
        system.extend(mem_lines)

    priority: list[str] = []
    priority.extend(
        f"MANDATORY THIS TURN — You must say this, in your own words: {sub(must.line)}"
        for must in character.must_say
        if must.unless_carrying not in facts.carrying and all_hold(facts, must.when)
    )
    priority.extend(
        f"Right now: {sub(brief.line)}" for brief in character.brief if all_hold(facts, brief.when)
    )
    priority.extend(deals_brief(character, facts, just_fired=just_fired, include_options=False))
    priority.extend(hints_brief(character, facts, hints))
    if just_fired is not None:
        said_line = (
            f' Say this, in your own words: "{sub(just_fired.line)}"' if just_fired.line else ""
        )
        priority.append(
            f"Just now, this happened: {sub(just_fired.condition)}.{said_line} "
            "Voice your reaction in character now."
        )
    if offered:
        t_lines = [NPC_TRIGGERS_HEAD]
        carried_names = (
            dict(zip(facts.carrying, facts.story.carrying, strict=True))
            if facts.story is not None and len(facts.story.carrying) == len(facts.carrying)
            else {cid: cid.replace("-", " ") for cid in facts.carrying}
        )
        for t in offered:
            t_line = with_band_name(t.line, band, quoted=True) if t.line else ""
            t_said = f' When you set it off, say: "{t_line}"' if t_line else ""
            req_items: list[str] = []
            if t.use_item and t.use_item in carried_names:
                req_items.append(carried_names[t.use_item])
            for cond in t.when:
                if (
                    isinstance(cond, dict)
                    and isinstance(cond.get("has"), str)
                    and cond["has"] in carried_names
                    and carried_names[cond["has"]] not in req_items
                ):
                    req_items.append(carried_names[cond["has"]])
            item_note = ""
            if req_items:
                item_note = (
                    f" [Note: the cat really does have {', '.join(req_items)} right now — "
                    "fire this as soon as he holds it up, hands it over, or offers/strums it "
                    "for you to inspect, never from a mere promise]"
                )
            t_lines.append(
                f"- {t.id}: {with_band_name(t.condition, band, quoted=True)}.{item_note}{t_said}"
            )
        priority.append("\n".join(t_lines))
    not_yet = not_yet_brief(character, facts, just_fired=just_fired)
    if not_yet:
        priority.append(not_yet)
    if asked_name:
        priority.append(NAME_ASKED.format(name=asked_name))
    elif character.id in facts.strangers:
        priority.append(
            "The cat doesn't know your name yet: introduce yourself naturally once "
            "(unless your notes say not to)."
        )
    priority.append(
        "STRICT LENGTH LIMIT: Write ONE punchy sentence of 55-110 characters (NEVER over 135 "
        "chars unless quoting a fired trigger's required message — drop extra clauses!)."
    )
    system.append("### PRIORITY RULES FOR THIS TURN")
    system.extend(priority)

    current = [entry for entry in conv.history if not entry.get("past")]
    past = [entry for entry in conv.history if entry.get("past")]
    if past:
        summary = _past_summary(past, compact=False)
        system.append(f"{PAST_TALK} {summary}" if summary else PAST_TALK)
    told_pronouns = pronouns_brief(
        character,
        "\n".join([*system, *(str(e.get("text", "")) for e in current), reply or ""]),
        strangers=facts.strangers,
    )
    if told_pronouns:
        system.append(told_pronouns)
    messages = [{"role": "system", "content": "\n".join(system)}]
    for entry in current[-2 * HISTORY_SENT :] if HISTORY_SENT > 0 else ():
        role = "user" if entry["speaker"] in ("cat", "engine") else "assistant"
        messages.append({"role": role, "content": entry["text"]})
    if showing:
        if reply is not None or conv.history or just_fired is not None:
            content = show_fact(showing, reply)
        else:
            content = f"(The cat walks up to you and shows you: {showing}.)"
        messages.append({"role": "user", "content": content})
    elif reply is not None:
        messages.append({"role": "user", "content": reply})
    elif said:
        messages.append({"role": "user", "content": "(The cat is with you.)"})
        messages.append({"role": "assistant", "content": sub(said)})
        messages.append({"role": "user", "content": "(The cat is about to answer you.)"})
    elif conv.history:
        messages.append({"role": "user", "content": "(The cat comes back to talk to you again.)"})
    else:
        messages.append({"role": "user", "content": "(The cat walks up to you.)"})
    return messages


def _remaining_trigger_ids(
    character: Character, facts: GameFacts | None, just_fired: Trigger | None
) -> frozenset[str]:
    """Unspent story triggers & deals on this character (used to detect post-fire settlement)."""
    if facts is None:
        return frozenset()
    spent = spent_keys(facts)
    if just_fired is not None:
        spent = spent | {f"{character.id}/{just_fired.id}"}
    pending = frozenset(facts.pending or ())
    ids: set[str] = set()
    for t in character.triggers:
        key = f"{character.id}/{t.id}"
        if key in spent:
            continue
        if (
            facts.spent is None
            or key in pending
            or all_hold(facts, t.when)
            or not_yet_for(t, facts) is not None
        ):
            ids.add(t.id)
    for deal, fact in deal_states(character, facts):
        if just_fired is not None and just_fired.id == f"{DEAL_GIVE_PREFIX}{deal.id}":
            continue
        if fact.state in ("unrevealed", "stated", "ready"):
            ids.add(f"{DEAL_GIVE_PREFIX}{deal.id}")
    return frozenset(ids)


_CAT_OPTION_BRIEF_HINTS = ("in his options", "so his options", "include an option")


def _cat_scene_notes(character: Character, facts: GameFacts | None) -> tuple[str, ...]:
    """Active character briefs that explicitly direct what the cat's options should do.

    These carry scene-specific player intent (e.g. Act 4 closing-time Encore romance/farewell,
    Pidge Hilton's Punland Tonight interview, Act 1 omelette milk ask) without leaking NPC secrets.
    """
    if facts is None or not character.brief:
        return ()
    notes: list[str] = []
    for entry in character.brief:
        if not all_hold(facts, entry.when):
            continue
        lower = entry.line.lower()
        if any(hint in lower for hint in _CAT_OPTION_BRIEF_HINTS):
            notes.append(entry.line)
    return tuple(notes)


_NPC_ONLY_SAYS_HINTS = (
    "if he asks",
    "unless your own notes",
    "the musicians don't guess",
    "never state it as fact",
)


def _cat_world_facts(says: tuple[Says, ...], facts: GameFacts) -> tuple[str, ...]:
    """Public world facts and discoveries Paws has made so far (safe for Cat Brain).

    Includes every `"The cat has found out: ..."` discovery Paws earned anywhere in town plus
    public story-state lines (fame, charts, Colonel deal), excluding NPC-behavior directives.
    """
    if not says:
        return ()
    out: list[str] = []
    for entry in says:
        if not all_hold(facts, entry.when):
            continue
        text = entry.text.strip()
        if not text:
            continue
        lower = text.lower()
        if lower.startswith("money in punland is the pund"):
            continue
        if any(hint in lower for hint in _NPC_ONLY_SAYS_HINTS):
            continue
        if text.startswith("The cat has found out: "):
            text = text.removeprefix("The cat has found out: ").strip()
        if text and text not in out:
            out.append(text)
    return tuple(out)


def _cat_relationship_note(character_id: str, facts: GameFacts) -> str | None:
    """Shared relationship closeness with key recurring characters (never leaks secret names)."""
    if character_id != "bartender" or not facts.act or facts.act == "1":
        return None
    if facts.flags.get("encore-together"):
        return (
            "You and Nina (the bartender) are together now after everything you've been through "
            "from your first milk on the house to clearing your name."
        )
    bond = int(facts.stats.get("bond", 0))
    if facts.act == "4" or facts.act.startswith("4-"):
        if bond >= 4:
            return (
                "You and the bartender are deeply close after everything you've been through "
                "together (your first milk on the house, climbing the charts, and her sticking by "
                "you when you were framed). You have fallen for her and she feels the same."
            )
        if bond >= 2:
            return (
                "You and the bartender have grown genuinely close through everything in Punland "
                "— she poured your first milk, cheered on your band, and stuck by you when you "
                "were framed."
            )
        return (
            "The bartender has been a good friend behind the bar since your first night in "
            "Punland — she hired you, poured your milk on the house, and believed in you when "
            "you were framed."
        )
    if bond >= 2:
        return (
            "You and the bartender have grown warm and close through working and chatting together."
        )
    return None


def _cat_story_so_far(facts: GameFacts) -> str | None:
    """Concise, spoiler-free recap of Paws's own journey up to the current act."""
    act = facts.act
    if not act:
        return None
    if act == "1":
        return (
            "You just arrived alone in Punland from Literal Village with a broken guitar "
            "(missing its top string), hoping to win a slot at The Three Crows and become a star."
        )
    if act == "2":
        return (
            "You came alone to Punland from Literal Village, won over the Three Crows, played "
            "your first show, took a bar job at The Three Crows, and are now building your band "
            "and climbing the Punland Charts for the prime slot."
        )
    if act == "3":
        if facts.flags.get("act3-cleared") or "clear-name" in facts.goals:
            return (
                "You cleared your name — Bark Anthony had locked the Song Master in the Holding "
                "Pen bathroom stall and faked the scene with beetroot juice — and tonight's prime "
                "slot downstairs is yours."
            )
        return (
            "After you topped the Punland Charts, the Song Master went missing with red on his "
            "flat floor and the beet cop blames you; you slipped back into Punland to find the "
            "truth and clear your name."
        )
    if act == "4":
        return (
            "You came alone from Literal Village with a broken guitar, won over the Three Crows, "
            "formed your band in Punland, topped the charts, cleared your name from Bark "
            "Anthony's frame-up, and just played the prime slot downstairs. Now it's closing time."
        )
    if act == "4-star":
        return (
            "You arrived alone in Punland from Literal Village with only a broken guitar, won "
            "over the Three Crows, formed your band in Punland, topped the Punland Charts, "
            "cleared your name, and went on to become a huge star living in a penthouse — now "
            "being interviewed on Punland Tonight."
        )
    if act.startswith("4-"):
        return (
            "You arrived alone in Punland from Literal Village with a broken guitar, won over "
            "the Three Crows, formed your band in Punland, topped the charts, and cleared your "
            "name — and now you're living the next chapter of your music life in Punland."
        )
    return None


def _build_cat_context(
    character: Character,
    conv: Conversation,
    reply: str | None,
    carrying: frozenset[str],
    facts: GameFacts | None,
    *,
    done: bool,
    showing: str | None,
    just_fired: Trigger | None,
    said: str | None,
    taggable: tuple[Trigger, ...],
    stranger: bool,
    asked_name: str | None,
    hide_name: bool,
    met: bool,
    stay: bool,
    carried: tuple[str, ...],
    shows: tuple[str, ...],
    suggest: str | None,
    has_not_yet: bool,
    scene_notes: tuple[str, ...] = (),
    says: tuple[Says, ...] = (),
) -> CatContext:
    facts = facts or GameFacts(carrying=sorted(carrying))
    story = facts.story
    met_ids = facts.met if facts.met is not None else facts.talked
    strangers_set = set(facts.strangers)
    known_people: list[str] = []
    for cid in met_ids:
        if cid in strangers_set or (cid == character.id and hide_name):
            continue
        name = facts._names.get(cid)
        if name and name not in known_people:
            known_people.append(name)
    known_facts = tuple(
        k.fact for k in character.knowledge if k.id in facts.known and knowledge_active(k, facts)
    )
    band = facts.band_name
    # Exclude answer-*/refer-* triggers (whose condition embeds unspoken k.fact) and any trigger
    # whose condition names another character the cat hasn't met yet (e.g. explained-rules).
    known_names_lower = {n.lower() for n in known_people}
    if character.name and not hide_name:
        known_names_lower.add(character.name.lower())

    def _safe_for_cat(trigger: Trigger) -> bool:
        if trigger.id.startswith((ANSWER_PREFIX, REFER_PREFIX)) or trigger.id == "explained-rules":
            return False
        cond_lower = trigger.condition.lower()
        for person in character.people:
            if person.id == character.id:
                continue
            if person.name.lower() in known_names_lower:
                continue
            if person.name.lower() in cond_lower:
                return False
        return True

    safe_taggable = tuple(
        (t.id, with_band_name(t.condition, band, quoted=True)) for t in taggable if _safe_for_cat(t)
    )
    wearing = tuple(story.wearing if story is not None else facts.wearing)
    current = tuple(entry for entry in conv.history if not entry.get("past"))
    past = [entry for entry in conv.history if entry.get("past")]
    past_summary = _past_summary(past, compact=False) if past else None
    world_facts = _cat_world_facts(says, facts)
    reached_goals = tuple(story.reached[-6:]) if story is not None and story.reached else ()
    charts = tuple(story.charts) if story is not None and story.charts else ()
    relationship_note = _cat_relationship_note(character.id, facts)
    story_so_far = _cat_story_so_far(facts)
    # Deepest open objectives this character specifically helps with (never polluted by other NPCs
    # or town-wide `common: true` knowledge like `shop-strings`).
    can = answers(character, facts)
    own_answered_ids = {q for k, _ in can if k.own for q in k.answers} | {
        q for k, _, _ in referrals(character, facts) for q in k.answers
    }
    direct_ids = own_answered_ids | frozenset(facts.helps)
    helps_goals = tuple(
        (o.name, objective_ask(o, character))
        for o in reversed(objectives_of(character, facts))
        if o.id in direct_ids
    )[:2]
    return CatContext(
        character_id=character.id,
        character_name=character.name,
        hide_name=hide_name,
        met=met,
        stranger=stranger,
        asked_name=asked_name,
        stay=stay,
        opening=reply is None and showing is None,
        said=with_band_name(said, band, quoted=True) if said else None,
        reply=reply,
        showing=showing,
        at=story.at if story is not None else None,
        wearing=wearing,
        disguised_felix="incognito-glasses" in facts.wearing,
        protagonist=character.protagonist,
        carried=carried,
        shows=shows,
        band=tuple(story.band) if story is not None and story.band is not None else None,
        band_name=band,
        active_goals=tuple(story.active[:6]) if story is not None else (),
        known_people=tuple(known_people[:20]),
        known_facts=known_facts,
        suggest=suggest,
        has_not_yet=has_not_yet,
        done=done,
        remaining_trigger_ids=_remaining_trigger_ids(character, facts, just_fired),
        safe_taggable=safe_taggable,
        history=current[-2 * HISTORY_SENT :] if HISTORY_SENT > 0 else (),
        appearance=character.appearance,
        helps_goals=helps_goals,
        act=facts.act,
        scene_notes=scene_notes,
        world_facts=world_facts,
        reached_goals=reached_goals,
        charts=charts,
        past_summary=past_summary,
        relationship_note=relationship_note,
        story_so_far=story_so_far,
        attitude=conv.attitude,
        memories=conv.memories,
    )


_ROLE_LABELS: dict[str, str] = {
    "bartender": "the bartender",
    "cop": "the cop",
    "mayor": "the Mayor",
    "shop-owner": "the music shop owner",
    "landlord": "the landlord",
    "colonel": "the Colonel",
}


def _npc_label(
    character_id: str,
    character_name: str,
    *,
    knows_name: bool,
    appearance: str | None = None,
) -> str:
    """Human-readable label for the person the cat is talking to, without leaking unknown names."""
    role = _ROLE_LABELS.get(character_id)
    vis = appearance.strip() if appearance else ""
    vis_lower = (
        vis[0].lower() + vis[1:] if len(vis) > 1 and vis[0].isupper() and vis[1].islower() else vis
    )
    if knows_name and character_name:
        if vis_lower and vis_lower.lower() not in character_name.lower():
            return f"{character_name} ({vis_lower})"
        if role and role.lower().removeprefix("the ") not in character_name.lower():
            return f"{character_name} ({role})"
        return character_name
    if role:
        return f"{role} (you do NOT know their name yet)"
    if vis_lower:
        return f"a {vis_lower} (you do NOT know their name yet)"
    return "this person (you do NOT know their name yet)"


CAT_BRAIN_SYSTEM = (
    "You are writing 3 short, distinct dialogue button options for THE CAT (the player) to say "
    "next to the other person in front of him.\n"
    "PERSPECTIVE LOCK (CRITICAL): YOU ARE THE CAT. Every option is spoken BY THE CAT to the "
    "other person ('I'/'me'/'my' = the cat; 'you'/'your' = the other person). NEVER speak as "
    "the other person, NEVER ask the other person about your own band/guitar/songs as if they "
    "were theirs, and NEVER refer to the other person in the third person (say 'you', never "
    "'the Colonel' or 'the bartender' when talking to them!).\n"
    "CHARACTER: Teenage cat from Literal Village trying to make it as a musician in Punland. "
    "100% literal: ZERO puns, idioms, or jokes (never cat puns, never echo the other person's "
    "puns). Plain spoken English only (no markdown, asterisks, brackets, or stage directions). "
    "Every option MUST be UNDER 75 CHARACTERS.\n"
    "GROUNDING & QUALITY RULES:\n"
    "- ONLY use facts listed under 'WHAT YOU (THE CAT) KNOW' or spoken aloud in the transcript "
    "below. NEVER invent room features (aisles, walls, signs), item colours, jobs, rooms, or "
    "other people's names not spoken aloud.\n"
    "- NEVER contradict what you carry or just said (e.g. if carrying 'Broken guitar', never "
    "claim it works/plays; if you just asked to play the stage, never say 'just passing "
    "through').\n"
    "- NEVER paste goal labels verbatim (e.g. never start with 'Tell the Colonel:'), and never "
    "say awkward phrases like 'My name is the cat' (say 'I'm a cat from Literal Village') or "
    "ask unprompted non-sequiturs like 'Do you know my name?'.\n"
    "- ANTI-RE-ASK RULE: In 'option_check', note what the other person JUST answered, explained, "
    "refused, or settled. NEVER ask a question they just answered, explained, or refused, NEVER "
    "re-ask an earlier answered question, NEVER ignore an obstacle they just stated (e.g. if an "
    "item is in a pawn shop, ask how to get it back — don't ask them to bring it), and NEVER "
    "keep negotiating a deal they just accepted!\n"
    "- 3 TRULY DIFFERENT DIRECTIONS (never two rewordings of the same question!).\n"
    '- AT MOST ONE goodbye with kind:"leave" (never two goodbyes, never put closing wrap-up '
    "phrases like 'Thanks for talking with me today' or 'see you tomorrow' in Options 1-2 when "
    "Option 3 is the goodbye, never mark a question as leave; ALWAYS include one goodbye when "
    "settled, refused, or the other person can't help).\n"
    'Answer only with JSON: {"option_check": "<max 15 words>", "options": ['
    '{"text": "<reply>", "kind": "talk|leave|name|show|trigger", '
    '"item"?: "<item>", "trigger"?: "<id>", "instrument"?: "<choice>"}]}.'
)


_ATTITUDE_CAT_HINTS: dict[str, str] = {
    "cold": "they're frosty toward you — break the ice, apologize, or stay businesslike",
    "annoyed": "they're visibly irritated with you — smooth things over, apologize, or tease back",
    "guarded": "they're cautious around you — earn their trust or keep it respectful",
    "warm": "they've warmed up to you — friendly banter lands well",
    "impressed": "they're genuinely impressed by you — lean into the confidence or thank them",
    "fond": "they're really fond of you — warm, genuine options fit best",
}


def build_cat_options_messages(
    prompt: Prompt,
    npc_line: str = "",
    fired_ids: tuple[str, ...] = (),
    *,
    npc_attitude: str | None = None,
    new_memory: str | None = None,
) -> list[dict[str, Any]]:
    """Call 2 (Cat Brain) prompt: ONLY Cat state + labeled spoken transcript (ZERO NPC sheet).

    The spoken transcript is placed inside a single `user` message with explicit speaker labels
    (`You (the cat):` vs `Other person:`) rather than assistant/user turns, preventing the LLM
    from role-flipping into the NPC's persona.
    """
    ctx = prompt.cat_context
    if ctx is None:
        raise ValueError("build_cat_options_messages requires prompt.cat_context")

    fired_set = set(fired_ids)
    settled_after = (
        ctx.done
        or any(f.startswith(DEAL_GIVE_PREFIX) for f in fired_ids)
        or (bool(ctx.remaining_trigger_ids) and ctx.remaining_trigger_ids <= fired_set)
    )

    spoken_parts = [str(e.get("text", "")) for e in ctx.history]
    if ctx.said:
        spoken_parts.append(ctx.said)
    if ctx.reply:
        spoken_parts.append(ctx.reply)
    if npc_line:
        spoken_parts.append(npc_line)
    spoken_so_far = " ".join(spoken_parts)

    cat_knows_npc_name = (not ctx.hide_name and (ctx.met or bool(ctx.asked_name))) or (
        bool(ctx.character_name) and says_name(ctx.character_name, spoken_so_far)
    )
    other_label = _npc_label(
        ctx.character_id,
        ctx.character_name,
        knows_name=cat_knows_npc_name,
        appearance=ctx.appearance,
    )

    state_lines = ["### WHAT YOU (THE CAT) KNOW"]
    if cat_knows_npc_name and ctx.character_name:
        state_lines.append(
            f"- Who you are talking to right now: {other_label} (address them as 'you', or by "
            f"name '{ctx.character_name}' — never ask who they are or refer to them in 3rd person)."
        )
    else:
        extra_name = f" {NAME_OPTION}" if (ctx.stranger and not ctx.asked_name) else ""
        state_lines.append(
            f"- Who you are talking to right now: {other_label} — NEVER use or invent a name "
            f"or nickname for them.{extra_name}"
        )
    if ctx.opening:
        if not ctx.met:
            state_lines.append(
                "- First meeting: you have never talked to them before — greet them as someone "
                'new, never say "again".'
            )
        elif not ctx.wearing:
            state_lines.append(
                "- You have talked to them before: greet them as someone you know, never "
                "introduce yourself."
            )
    if ctx.at:
        state_lines.append(f"- Where you are: {ctx.at}.")
    if ctx.story_so_far:
        state_lines.append(f"- Your story so far: {ctx.story_so_far}")
    if ctx.wearing:
        state_lines.append(f"- What you are wearing: {_listed(list(ctx.wearing), 10)}.")
    if ctx.disguised_felix:
        state_lines.append(
            "- Your disguise: you are wearing thick glasses pretending to be Felix Purrlitzer, "
            "a music reporter for the Punland Echo (stay in character as Felix unless one option "
            "deliberately drops the disguise to ask for help)."
        )
    if ctx.carried and not ctx.stay:
        state_lines.append(f"- What you carry: {_listed(list(ctx.carried), 16)}.")
    if ctx.shows and not settled_after and not ctx.opening and not ctx.stay and not ctx.scene_notes:
        state_lines.append(
            "- Relevant item(s) you can hold up right now: "
            f'{_listed(list(ctx.shows), 6)} — use kind:"show" + item:"<exact name>" '
            "when offering to show one."
        )
    else:
        state_lines.append('- Do NOT use kind:"show" on this turn.')
    if ctx.band is not None:
        members = _listed(list(ctx.band), 12) if ctx.band else "nobody yet"
        state_lines.append(f"- Your own band right now: {members}.")
    if ctx.band_name:
        state_lines.append(f'- Your own band is called: "{ctx.band_name}".')
    if ctx.known_people:
        state_lines.append(
            f"- People you have met and know by name: {_listed(list(ctx.known_people), 20)}."
        )
    if ctx.known_facts:
        state_lines.append(f"- Facts you already know: {_capped(' '.join(ctx.known_facts), 360)}")
    if ctx.world_facts:
        state_lines.append(
            f"- What you know & have discovered in Punland so far: "
            f"{_capped(' '.join(ctx.world_facts), 700)}"
        )
    if ctx.reached_goals:
        state_lines.append(
            f"- Things you have already accomplished: {_listed(list(ctx.reached_goals), 6)}."
        )
    if ctx.charts:
        state_lines.append(f"- Punland Charts right now: {_listed(list(ctx.charts), 4)}.")
    if ctx.relationship_note:
        state_lines.append(f"- Your relationship with this person: {ctx.relationship_note}")
    current_attitude = npc_attitude or ctx.attitude
    if current_attitude and current_attitude in _ATTITUDE_CAT_HINTS:
        state_lines.append(
            f"- How they seem to feel about you right now: {current_attitude} "
            f"({_ATTITUDE_CAT_HINTS[current_attitude]})."
        )
    safe_new_mem = sanitize_memory(
        new_memory,
        secret_name=ctx.character_name if (ctx.hide_name and not cat_knows_npc_name) else None,
    )
    all_memories = merge_memories(ctx.memories, safe_new_mem)
    if all_memories:
        state_lines.append(
            f"- Memorable moments from your chats with them: {_listed(list(all_memories[-4:]), 4)}."
        )
    if ctx.past_summary:
        state_lines.append(f"- What you and this person talked about before: {ctx.past_summary}")

    active_scene_notes = ctx.scene_notes
    if "told-her-name" in fired_set:
        active_scene_notes = (
            "She JUST told you her name is Nina and agreed to be together! Do NOT ask her name "
            "again and do NOT still ask 'will you be mine?' as if she hasn't answered. Offer 3 "
            "warm, natural options: savoring the moment / saying her name / planning tomorrow "
            'together, plus an option to say a sweet goodnight (kind:"talk", NEVER kind:"leave").',
        )

    if active_scene_notes:
        state_lines.append(
            "### SCENE DIRECTION FOR YOUR OPTIONS (CRITICAL — FOLLOW THIS OVER GENERIC GOALS!)\n"
            "(Note: in the direction below, 'the cat'/'the star'/'he' = YOU, and 'you'/'your' = "
            "the OTHER PERSON in front of you.)\n"
            + "\n".join(f"- {note}" for note in active_scene_notes)
        )
    elif settled_after:
        state_lines.append(
            "- STATUS: Your business with this person is SETTLED now! Do NOT keep negotiating, "
            "do NOT ask for what was just given/agreed, and do NOT force unrelated goals onto "
            "them. Make Options 1-2 two DIFFERENT natural reactions/follow-ups to their last "
            'line, and make Option 3 ONE natural goodbye with kind:"leave".'
        )
    else:
        if ctx.helps_goals:
            primary_name, primary_ask = ctx.helps_goals[0]
            state_lines.append(
                f"- YOUR MAIN GOAL WITH THIS PERSON RIGHT NOW: {primary_name} "
                f'(e.g. "{primary_ask}"). Make Option 1 directly pursue THIS with them!'
            )
            if ctx.active_goals:
                goals_str = _capped(_listed(list(ctx.active_goals)), 240)
                state_lines.append(
                    "- Other broader active goals (background context only — prioritize YOUR MAIN "
                    f"GOAL WITH THIS PERSON above): {goals_str}."
                )
        elif ctx.active_goals:
            state_lines.append(
                "- Your active goals (paraphrase naturally in 1st person — NEVER paste labels "
                f"verbatim): {_capped(_listed(list(ctx.active_goals)), 240)}."
            )
        show_suggest = (
            ctx.suggest
            and not ctx.has_not_yet
            and not any(
                f.startswith((ANSWER_PREFIX, REFER_PREFIX, DEAL_GIVE_PREFIX)) for f in fired_ids
            )
            and not (npc_line and covers(npc_line, ctx.suggest))
        )
        if show_suggest:
            state_lines.append(
                f"- Priority question for Option 1 (unless their last line just answered it): "
                f'"{ctx.suggest}".'
            )

    is_act4 = bool(ctx.act and (ctx.act == "4" or ctx.act.startswith("4-")))
    if active_scene_notes:
        state_lines.append(
            "### OPTIONS TO WRITE\n"
            "Write 3 short, distinct natural things YOU (the cat) could say right now that "
            "directly follow the SCENE DIRECTION above (never contradict it, never invent chores "
            "or unrelated small talk)."
        )
    elif ctx.opening:
        if ctx.said:
            state_lines.append(
                "### OPTIONS TO WRITE\n"
                "They just spoke to you first. Write 3 short, distinct natural ways YOU (the cat) "
                "could answer what they just said."
            )
        else:
            state_lines.append(
                "### OPTIONS TO WRITE\n"
                "You just walked up and have not spoken yet. Write 3 short, distinct openers:\n"
                "1. Directly pursue YOUR MAIN GOAL WITH THIS PERSON (or your priority question / "
                "active goal) in plain 1st-person words (ask straight out — never small talk, and "
                "never ask them about someone else's unrelated chore!).\n"
                "2. Simple curiosity about this person (ONLY using what is visibly listed above) "
                "or this place in general (NEVER invent fires, drinks, furniture, aisles, walls, "
                "or props not listed above!).\n"
                "3. A plain friendly hello that asks for nothing."
                + (
                    "\n   On this first meeting, the hello introduces you: a fresh take on "
                    f'"Hi, I\'m {ctx.protagonist}, and I want to be a star!" (your name and '
                    "your dream of being a star, in new words, never word for word)."
                    if ctx.protagonist and not ctx.met and not ctx.disguised_felix and not is_act4
                    else ""
                )
            )
    elif settled_after:
        state_lines.append(
            "### OPTIONS TO WRITE\n"
            "1. Warm reaction or gratitude directly responding to their last line "
            "(NOT a goodbye).\n"
            "2. A DIFFERENT concrete follow-up on something they JUST said (never a repeat of "
            "Option 1, never re-asking what they answered, NOT a goodbye).\n"
            '3. A single natural goodbye with kind:"leave".'
        )
    else:
        state_lines.append(
            "### OPTIONS TO WRITE\n"
            "1. Directly advance your active goal (if they just asked you a direct question, "
            'answer it; if they asked to see an item you carry, hold it up with kind:"show"; '
            "otherwise ask/act on what you need next).\n"
            "2. A DIFFERENT direction reacting to a concrete detail in their last line "
            "(NEVER reword Option 1; NEVER re-ask what they just answered or refused; if they "
            "said they can't help, pick a genuinely different move like asking their name or "
            "chatting about them instead of asking 'who else knows?' twice!).\n"
            '3. A third distinct tone/move OR a single goodbye with kind:"leave" (ALWAYS '
            'use kind:"leave" here if they couldn\'t help or refused).'
        )

    if ctx.stay:
        state_lines.append(
            '- STAY RULE: You cannot walk away from this chat early — NEVER use kind:"leave" '
            "on any option (if saying goodnight or wrapping up is right for this moment, use "
            'kind:"talk" so they can answer you!).'
        )
    remaining_taggable = [(tid, cond) for tid, cond in ctx.safe_taggable if tid not in fired_set]
    if remaining_taggable and not settled_after:
        tag_lines = [
            "If saying an option would IMMEDIATELY satisfy one of these game actions (note: in "
            "the condition text below, 'the cat' = YOU and 'you' = the OTHER PERSON), mark it "
            'with kind:"trigger" + trigger:"<id>":'
        ]
        for tid, cond in remaining_taggable:
            tag_lines.append(f"- {tid}: {cond}.")
        state_lines.append("\n".join(tag_lines))

    # Build a single clean labeled transcript in the user message (never assistant=NPC turns).
    speaker_them = (
        ctx.character_name
        if (cat_knows_npc_name and ctx.character_name)
        else (_ROLE_LABELS.get(ctx.character_id) or "Other person").capitalize()
    )
    transcript: list[str] = []
    for entry in ctx.history:
        who = "You (the cat)" if entry["speaker"] in ("cat", "engine") else speaker_them
        transcript.append(f"{who}: {entry['text']}")

    if ctx.opening:
        if ctx.said:
            transcript_block = f"### CONVERSATION SO FAR\n{speaker_them}: {ctx.said}"
        elif transcript:
            transcript_block = (
                "### EARLIER VISIT (you just walked up again to start a new chat — still pursue "
                "YOUR MAIN GOAL WITH THIS PERSON if it is open!)\n" + "\n".join(transcript)
            )
        else:
            transcript_block = (
                "### CONVERSATION SO FAR\n(You just walked up to them; nobody has spoken yet.)"
            )
        task = "Now write 3 short, distinct opening options YOU (the cat) could say as JSON."
    else:
        if ctx.showing:
            shown_text = (
                show_fact(ctx.showing, ctx.reply)
                if (ctx.reply is not None or ctx.history)
                else f"(You walk up and hold up: {ctx.showing}.)"
            )
            transcript.append(f"You (the cat): {shown_text}")
        elif ctx.reply is not None:
            transcript.append(f"You (the cat): {ctx.reply}")
        transcript.append(f"{speaker_them}: {npc_line}")
        transcript_block = "### CONVERSATION SO FAR\n" + "\n".join(transcript)
        task = (
            f"Now write 3 short, distinct next replies YOU (the cat) could say to {speaker_them} "
            "as JSON."
        )

    user_content = "\n".join(state_lines) + "\n\n" + transcript_block + "\n\n" + task
    return [
        {"role": "system", "content": CAT_BRAIN_SYSTEM},
        {"role": "user", "content": user_content},
    ]


def mentioned(person: Person, text: str) -> bool:
    """Whether `text` names `person`: by name, first name or id in words, as a whole word."""
    return any(
        re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", text, re.IGNORECASE)
        for word in person.words
    )


def pronouns_brief(
    character: Character,
    text: str,
    strangers: Iterable[str] = (),
) -> str | None:
    """How to refer to everyone the prompt mentions (schema 1.87), so a character never guesses
    someone's gender (play-test 2026-12-13: a chat called Nina the bartender "he").

    Characters still in `strangers` (such as the bartender before her Act 4 reveal) are listed only
    by role (e.g. "the bartender: she/her") so other NPCs never leak a secret or unintroduced name.
    """
    people = [p for p in character.people if p.id != character.id and mentioned(p, text)]
    if not people:
        return None
    hidden = set(strangers)

    def label(person: Person) -> str:
        role = person.id.replace("-", " ")
        if person.id in hidden:
            return f"the {role}"
        named = role.lower() in person.name.lower()
        return person.name if named else f"{person.name} (the {role})"

    told = "; ".join(f"{label(p)}: {PRONOUNS[p.pronouns]}" for p in people)
    return (
        "How to refer to people (use these pronouns whenever you talk about them; never guess "
        f"anyone's gender): the cat: he/him; {told}."
    )


# What the browser says about the game goes into every model call, so it is kept short whatever
# a request sends: at most STATE_ITEMS names from each list, and TOLD_MAX_CHARS in all.
STATE_ITEMS = 40
TOLD_MAX_CHARS = 3500
# The whereabouts line (#733) is capped on its own.
WHEREABOUTS_MAX_CHARS = 900
# What it says, the whereabouts and the game's own `says` lines together. A `says` line is never
# cut (dialogue spec, "Room for the game-wide lines"): the told state yields, to half its limit.
STATE_MAX_CHARS = 8000


def _has_secret_name(character: Character, facts: GameFacts) -> bool:
    """Whether an active `mustNotReveal` entry forbids revealing this character's name, or
    a name-reveal trigger (`told-her-name`) has not fired yet."""
    if any(
        "your name" in p.text.lower() and all_hold(facts, p.when) for p in character.must_not_reveal
    ):
        return True
    return any(t.id == "told-her-name" and all_hold(facts, t.when) for t in character.triggers)


def npc_model(
    character: Character,
    conv: Conversation,
    facts: GameFacts,
    hinted: frozenset[str] = frozenset(),
    laddered: frozenset[str] = frozenset(),
    reply: str | None = None,
) -> list[str]:
    """The character's own goals, and the cat's open questions: those it can answer, with what it
    may say, those it can't, and what it already told him (docs/CONVERSATIONS.md, "How the prompt
    is built")."""
    lines = [
        f"What you want for yourself: {g.line}" for g in character.goals if all_hold(facts, g.when)
    ]
    can = answers(character, facts)
    if can:
        lines.append(
            "The cat has questions you can answer. Answer one only once he asks it (or as good "
            "as), in your own words, and set off its answer trigger as you do:"
        )
        lines.extend(
            f"- {' or '.join(asked_of(character, facts, k))}: "
            f"{k.fact}{about_yourself(character, k)}"
            for k, _ in can
        )
    answered = {q for k, _ in can for q in k.answers}
    refer = referrals(character, facts)
    if refer:
        lines.append(
            "The cat has questions you can't answer yourself, but you know who can. Once he asks "
            "one (or as good as), say so, name who to ask, and set off its refer trigger as you do:"
        )
        lines.extend(
            f"- {' or '.join(asked_of(character, facts, k))}: ask {name}" for k, name, _ in refer
        )
        answered |= {q for k, _, _ in refer for q in k.answers}
    cannot = [
        character.questions[q]
        for q in facts.questions
        if character.questions and q in character.questions and q not in answered
    ]
    if cannot:
        lines.append(
            "The cat also wants to know: "
            + "; ".join(f'"{text}"' for text in cannot)
            + ". You don't know the answer: never invent one. Say so; name someone who might know "
            "only if this prompt says they do."
        )
    lines.extend(objectives_prompt(character, facts, can, hinted=hinted, laddered=laddered))
    told = [k for k in character.knowledge if k.id in facts.known and knowledge_active(k, facts)]
    if told:
        lines.append(
            "You, or someone, already told the cat: "
            + " ".join(k.fact for k in told)
            + " Don't tell him again unless he asks."
        )
    suggest = suggested_ask(character, conv, facts, hinted=hinted, reply=reply)
    if suggest:
        lines.append(
            f'Make the first of your 3 suggested replies the cat asking you: "{suggest}" '
            "(that fills his goal move — skip it ONLY if your 'line' above already answered it; "
            "make the other two curiosity and another tone or goodbye)."
        )
    return lines


def suggested_ask(
    character: Character,
    conv: Conversation,
    facts: GameFacts | None,
    hinted: frozenset[str] = frozenset(),
    reply: str | None = None,
) -> str | None:
    """What the cat most needs to ask this character now, in his words, which one of his replies
    always asks (Alex 2026-12-12: "the open questions need to be front and center. I'm in the
    Co-op, and I need the egg, but Paws does not ask about the egg"). In order: an open question
    or objective it can answer or send him on with; an objective it helps with; one something
    here helps with (the egg in the Co-op, whoever he talks to there); then his open questions.
    Objectives go deepest first: the goals come parents first, and a parent ("Fix the guitar")
    counts as helped whenever a goal under it is. Never one he has asked in this chat already."""
    if facts is None:
        return None
    can = answers(character, facts)
    own_answered = {q for k, _ in can if k.own for q in k.answers} | {
        q for k, _, _ in referrals(character, facts) for q in k.answers
    }
    common_answered = {q for k, _ in can if not k.own for q in k.answers} - own_answered
    answered = own_answered | common_answered
    objectives = objectives_of(character, facts)
    helped = (frozenset(facts.helps) | hinted) - own_answered
    # Only fall back to other NPCs' room objectives (`here`, e.g. egg in the Co-op) when this
    # character has no open answers or helped objectives of its own (never hijack Edgar Allan Caw
    # with Billy the Goat's "wash a plate" chore across the pub!).
    here = frozenset() if (own_answered or helped) else (frozenset(facts.here) - answered - helped)
    questions = character.questions or {}
    # Priority: character's OWN knowledge/referrals -> character's OWN helped objectives (triggers,
    # deals, hints) -> town-wide common knowledge (e.g. `shop-strings`) -> room `here` -> other
    # open questions. Common knowledge must never outrank a character's own story objectives!
    topics = (
        [questions[q] for q in facts.questions if q in questions and q in own_answered]
        + [objective_ask(o, character) for o in objectives if o.id in own_answered]
        + [objective_ask(o, character) for o in reversed(objectives) if o.id in helped]
        + [questions[q] for q in facts.questions if q in questions and q in common_answered]
        + [objective_ask(o, character) for o in objectives if o.id in common_answered]
        + [objective_ask(o, character) for o in reversed(objectives) if o.id in here]
        + [questions[q] for q in facts.questions if q in questions and q not in answered]
    )
    # On a fresh conversation opening (`reply is None`), nothing has been asked in THIS chat yet,
    # so always allow asking about any still-open objective (even if the cat walked away from an
    # earlier visit). Mid-conversation, skip topics already asked in current (non-past) turns.
    if reply is None:
        asked_before: list[str] = []
    else:
        asked_before = [
            e["text"] for e in conv.history if e.get("speaker") == "cat" and not e.get("past")
        ]
        asked_before.append(reply)
    return next(
        (q for q in topics if not any(covers(said, q) for said in asked_before)),
        None,
    )


# Words that say nothing about what an ask is about.
_ASK_FILLER = frozenset(
    "a an the i me my you your yours how what where who who's whos when why which do does did can "
    "could would will get got have has is are am be any some someone into from around about "
    "actually need want really tell there here this that it to of in on "
    "for at with and or so please hey hi oh well just one".split()
)


def _ask_words(text: str) -> list[str]:
    words = re.findall(r"[a-z']+", text.lower())
    return [w.strip("'") for w in words if w.strip("'") not in _ASK_FILLER and len(w) > 1]


def covers(option: str, ask: str) -> bool:
    """Whether `option` asks about what `ask` does, in other words or not: it has at least half
    of the ask's telling words (a word counts if one of the option's starts with its first four
    letters, so "eggs" covers "egg" and "renting" "rent")."""
    wanted = _ask_words(ask)
    if not wanted:
        return False
    have = _ask_words(option)
    hits = sum(
        1
        for w in wanted
        if any(h.startswith(w[:4]) or w.startswith(h[:4]) for h in have if len(h) >= min(3, len(w)))
    )
    return hits * 2 >= len(wanted)


def with_suggested(options: tuple[str, ...], suggest: str | None) -> tuple[str, ...]:
    """The options, the first that is neither a goodbye, show, trigger, nor name-ask swapped for
    `suggest` when none of them asks it yet: the model was told to, and Haiku doesn't always."""
    if not suggest or any(covers(o, suggest) for o in options):
        return options
    out = list(options)
    for i, o in enumerate(out):
        mark = o.rstrip().lower()
        if (
            not mark.endswith("(leave)")
            and "(show:" not in mark
            and "(trigger:" not in mark
            and "(name)" not in mark
            and not asks_name(o)
        ):
            out[i] = suggest
            return tuple(out)
    return options


def with_suggested_options(options: tuple[Option, ...], suggest: str | None) -> tuple[Option, ...]:
    """Structured-Option counterpart of `with_suggested`: skips leave, show, fires, and names."""
    if not suggest or any(covers(o.text, suggest) for o in options):
        return options
    out = list(options)
    for i, o in enumerate(out):
        if not o.leave and o.show is None and o.fires is None and not o.names:
            out[i] = Option(text=suggest)
            return tuple(out)
    return options


def objectives_prompt(
    character: Character,
    facts: GameFacts,
    can: list[tuple[Knowledge, Trigger]],
    hinted: frozenset[str] = frozenset(),
    laddered: frozenset[str] = frozenset(),
) -> list[str]:
    """The cat's open objectives the character can help with beyond what it knows (its triggers
    reach them: the game says which), and those it can't help with, so it never invents a way.
    Those its knowledge answers are listed with its answers already."""
    answered = {q for k, _ in can for q in k.answers}
    helps = frozenset(facts.helps)
    by_trigger, nudge, cannot = [], [], []
    for o in objectives_of(character, facts):
        if o.id in answered:
            continue
        if o.id in helps:
            by_trigger.append(f'"{o.name}"')
        elif o.id in laddered and o.id not in hinted:
            nudge.append(f'"{o.name}"')
        elif o.id not in hinted:
            cannot.append(f'"{o.name}"')
    lines = []
    if nudge:
        # A hint-giver whose hint hasn't unlocked yet (play-test 2026-12-10: the detectives
        # shrugged off their own case).
        lines.append(
            "The cat is also trying to: "
            + "; ".join(nudge)
            + ". You're with him on that: encourage him and tell him to keep looking, but don't "
            "solve it for him, and never invent a way, a place or a person for it."
        )
    if by_trigger:
        lines.append(
            "The cat is also trying to: "
            + "; ".join(by_trigger)
            + ". You can help with that, but only in the ways your triggers say."
        )
    if cannot:
        lines.append(
            "The cat is also trying to: "
            + "; ".join(cannot)
            + ". You can't help with that: never invent a way, a place or a person for it. If he "
            "asks, shrug it off, or say who might know, only if this prompt names them."
        )
    return lines


def hint_step_unlocked(step: HintStep, elapsed_steps: int, asks: int) -> bool:
    """Whether one hint step has unlocked from story steps since shown or asks to hint-givers."""
    return (step.after_steps is not None and elapsed_steps >= step.after_steps) or (
        step.after_asks is not None and asks >= step.after_asks
    )


def highest_unlocked_hint(
    steps: tuple[HintStep, ...], elapsed_steps: int, asks: int
) -> HintStep | None:
    """The highest-indexed unlocked step in `steps`, or None if none is unlocked yet."""
    best: HintStep | None = None
    for step in steps:
        if hint_step_unlocked(step, elapsed_steps, asks):
            best = step
    return best


def unlocked_hints(
    character: Character,
    facts: GameFacts | None,
    hints: tuple[HintLadder, ...] = (),
) -> list[tuple[HintLadder, str, HintStep]]:
    """The highest unlocked hint step for each open goal or deal visible to `character` (#553).

    Non-hint-givers (`character.gives_hints is False`) never receive any hints.
    """
    if not character.gives_hints or facts is None:
        return []
    all_ladders = collect_hints(hints, {character.id: character})
    if not all_ladders:
        return []
    objective_names = {o.id: o.name for o in facts.objectives}
    seen: set[str] = set()
    out: list[tuple[HintLadder, str, HintStep]] = []
    for ladder in all_ladders:
        if ladder.id in seen:
            continue
        if ladder.deal_owner is None:
            if ladder.act is not None and facts.act is not None and ladder.act != facts.act:
                continue
            if ladder.id in facts.goals:
                continue
            if ladder.id not in facts.shown and ladder.id not in objective_names:
                continue
            stamp = facts.stamps.shown.get(ladder.id)
            elapsed = max(0, facts.steps - (stamp.step if stamp is not None else 0))
            asks = facts.hint_asks.get(ladder.id, 0)
            label = objective_names.get(ladder.id, ladder.name)
        else:
            deal_fact = next(
                (d for d in facts.deals.get(ladder.deal_owner, ()) if d.id == ladder.deal_id),
                None,
            )
            if deal_fact is None or deal_fact.state not in ("stated", "ready"):
                continue
            if ladder.reaches and ladder.reaches in facts.goals:
                continue
            deal_key = f"{ladder.deal_owner}/{ladder.deal_id}"
            stamp = (
                facts.stamps.shown.get(ladder.reaches) if ladder.reaches else None
            ) or facts.stamps.stated.get(deal_key)
            elapsed = max(0, facts.steps - (stamp.step if stamp is not None else 0))
            asks = facts.hint_asks.get(ladder.id, 0)
            label = (
                objective_names.get(ladder.reaches)
                if ladder.reaches and ladder.reaches in objective_names
                else ladder.name
            )
        step = highest_unlocked_hint(ladder.steps, elapsed, asks)
        if step is not None:
            seen.add(ladder.id)
            out.append((ladder, label, step))
    return out


def hints_brief(
    character: Character,
    facts: GameFacts,
    hints: tuple[HintLadder, ...] = (),
) -> list[str]:
    """Prompt lines for a hint-giver: 'If he seems stuck on <goal>, you may say: <text>' (#553)."""
    sub = lambda text: with_band_name(text, facts.band_name, quoted=True)  # noqa: E731
    return [
        f"If he seems stuck on {sub(label)}, you may say: {sub(step.text)}"
        for _, label, step in unlocked_hints(character, facts, hints)
    ]


def deals_brief(
    character: Character,
    facts: GameFacts,
    just_fired: Trigger | None = None,
    *,
    include_options: bool = True,
) -> list[str]:
    """Per-deal prompt lines derived from engine deal states and the sheet's deal texts."""
    skip = just_fired.id if just_fired is not None else None
    lines: list[str] = []
    for deal, fact in deal_states(character, facts):
        if skip == f"{DEAL_GIVE_PREFIX}{deal.id}":
            continue
        asks = with_band_name(deal.asks, facts.band_name, quoted=True)
        if fact.state == "unrevealed":
            lines.append(
                f"Deal (not stated yet): Don't volunteer what you want; if asked, tell the cat "
                f"you want: {asks}, and call {FIRE_TRIGGER} with "
                f"{DEAL_REVEAL_PREFIX}{deal.id}."
            )
        elif fact.state == "stated":
            entry = not_yet_for(deal, facts)
            if entry is not None:
                text = with_band_name(entry.text.strip(), facts.band_name, quoted=True)
                sentence = text if text[-1] in ".!?" else f"{text}."
                lines.append(
                    f"Deal (not ready yet): You asked for {asks}. Not yet: "
                    f"{sentence} Refuse kindly, in your own words; never promise it."
                )
            else:
                lines.append(
                    f"Deal (not ready yet): You asked for {asks}. The cat hasn't met that "
                    "yet; talk alone doesn't count."
                )
        elif fact.state == "ready":
            if fact.can_give:
                if deal.choices:
                    choice_list = ", ".join(deal.choices)
                    lines.append(
                        f"Deal (ready, {deal.id}): You asked for {asks}, and the game says the "
                        "cat now has it: don't ask for it again. Only when he asks for THIS "
                        f"deal ({deal.id}), say yes and call {FIRE_TRIGGER} with "
                        f"{DEAL_GIVE_PREFIX}{deal.id} and the chosen instrument ({choice_list}) "
                        "as you say it."
                    )
                else:
                    lines.append(
                        f"Deal (ready, {deal.id}): You asked for {asks}, and the game says the "
                        "cat now has it: don't ask for it again. Only when he asks for THIS "
                        f"deal ({deal.id}) — never if he asks for a different not-ready deal — "
                        f"say yes and call {FIRE_TRIGGER} with {DEAL_GIVE_PREFIX}{deal.id} as "
                        "you say it."
                    )
            else:
                lines.append(
                    f"Deal (ready on show): You asked for {asks}. Wait until the cat "
                    "actually shows it to you; never agree from words alone."
                )
    if include_options and any(
        fact.state in ("stated", "ready") for _, fact in deal_states(character, facts)
    ):
        lines.append(
            "While a deal above is still open, include concrete options letting the cat accept, "
            "postpone, or refuse it (or ask what you need for it). Once you fire give:<deal>, "
            "that deal is SETTLED: never repeat accepting or offer deal negotiation, and make "
            'Option 3 a natural goodbye with kind:"leave".'
        )
    if include_options and any(
        fact.state == "unrevealed" and (deal.choices or deal.id.startswith("join"))
        for deal, fact in deal_states(character, facts)
    ):
        lines.append(
            "A band-joining deal above is not stated yet: do not volunteer your terms in your "
            "own speech, but you may include an option letting the cat ask whether you'll "
            "join his band."
        )
    return lines


# How the dream rated the newest song (its 1-5 score), in words, with actionable memory guidance.
SONG_VERDICTS = {
    1: "scattered: the three memories don't share one story or feeling. Next time in the dream, "
    "start fresh with three memories that carry the same feeling",
    2: "weak: the memories pull in different directions, so the song never lands. Next time in "
    "the dream, drop the memory that doesn't belong and pick three from the same thread",
    3: "getting somewhere, but uneven: two of the memories belong together and the third feels "
    "tacked on. Swap that outlier in the dream for a memory that fits the other two",
    4: "getting there: the three memories connect and one feeling comes through. Try pairing "
    "more memories with that same honesty next time",
    5: "tight and well-built: all three memories belong under one roof and folk will sing it. "
    "It's getting there—catchy and clever—though in Act 2 never call it excellent or finished",
}


def _told_song(
    song: LatestSong, character: Character | None = None, facts: GameFacts | None = None
) -> str:
    """The newest song for the game state: its lines, what it is about and how good it is."""
    about = f" It is about: {_listed(song.about)}." if song.about else ""
    lyrics = " / ".join(f'"{line}"' for line in song.lines)
    verdict = (
        f" How good it really is (the truth; judge it by this, in your own words, never as a "
        f"number): {SONG_VERDICTS[song.score]}."
        if song.score is not None
        else ""
    )
    why_parts = [p for p in (song.reason, song.critique) if p]
    why = f" What clicked or clashed in the memories: {' '.join(why_parts)}" if why_parts else ""
    if character is not None and character.id == "song-master":
        act2_cap = (
            " Because this is Act 2, NEVER call the song excellent, great, or a masterpiece—"
            "even at its strongest, tell him he's getting there and folk will sing it, while "
            "still holding back full praise."
            if facts is not None and facts.act == "2"
            else ""
        )
        return (
            f"- The cat's newest song goes: {lyrics}.{about}{verdict}{why} You have heard it "
            "floating down the High Street and through the Co-op wall. Give concrete songwriting "
            "advice grounded in the three memories he picked: name which memories clicked, which "
            "one clashed (if any), and what kind of memory to pair next time in his dream (never "
            "tell him to edit individual lyrics, since he writes by picking three memories in the "
            f"dream).{act2_cap}"
        )
    return (
        f"- The cat's newest song goes: {lyrics}.{about}{verdict}{why} Only his band has heard "
        "it: if you're not in it, you know it only once he sings it, shows you the lyrics or tells "
        "you about it in this chat. When you talk about it, talk about these lines and the "
        "memories behind them—what clicked and what kind of memory to pair next time."
    )


def game_state(
    character: Character,
    facts: GameFacts,
    says: tuple[Says, ...] = (),
    just_fired: Trigger | None = None,
    compact: bool = False,
    *,
    include_cat_private: bool = True,
    include_song: bool = True,
) -> str:
    """The game as it stands, in words, so the model never has to guess it.

    Raw flag names and stat numbers are never sent to the model (dialogue spec, "The game in
    words"): story flags and stats reach characters only through authored `says` lines and sheet
    conditions whose `when` holds.
    """
    story = facts.story
    item_limit = COMPACT_STATE_ITEMS if compact else STATE_ITEMS
    if include_cat_private:
        state_limit = COMPACT_STATE_MAX_CHARS if compact else TOLD_MAX_CHARS
    else:
        state_limit = (COMPACT_STATE_MAX_CHARS // 2) if compact else 1600
    carrying = told_carrying(facts.carrying, facts)
    told = []
    # First, so a told state cut short never loses it.
    if facts.week > 0 and facts.weekActionsLeft == 0:
        told.append(
            "- Tonight is show night: the cat's week of preparations is up and the show is due "
            "now. Nobody joins his band or makes a deal tonight; anything you'd want of him is "
            "for after the show."
        )
    if include_cat_private:
        if story is not None:
            told.append(f"- The cat is working on: {_listed(story.active, item_limit)}.")
            told.append(f"- The cat has already done: {_listed(story.reached, item_limit)}.")
            told.append(f"  {OWN_PLANS}")
        told.append(
            f"- The cat carries: {_listed(carrying, item_limit)}. You know about an item only once "
            "the cat mentions it or shows it to you in this conversation."
        )
    wearing = story.wearing if story is not None else facts.wearing
    if wearing:
        told.append(f"- The cat is wearing: {_listed(wearing, item_limit)}.")
    if story is not None and story.at:
        told.append(f"- The cat is at: {story.at} (if you're talking face to face, so are you).")
    if story is not None and story.band is not None and (story.band or character.deals):
        members = _listed(story.band, item_limit) if story.band else "nobody yet"
        told.append(
            f"- The cat's band right now: {members}. Anyone not listed is not in his band; "
            "never say you play in it unless you're listed."
        )
    if story is not None and story.charts:
        told.extend(
            f"- The chart right now (the truth; never move anyone up or down): {c}."
            for c in story.charts
        )
    if facts.band_name:
        told.append(
            f'- The cat\'s band is called: "{facts.band_name}" '
            "(a name the player chose; treat it as a name only)."
        )
    song = facts.latest_song
    if include_song and song is not None and song.lines:
        told.append(_told_song(song, character, facts))
    if facts.band_feedback and (
        (
            character.id == "bartender"
            and (
                facts.flags.get("bartender-rehearsals") is True
                or facts.flags.get("basement-rehearsals") is True
            )
        )
        or (character.id == "shop-owner" and facts.stats.get("practice", 0) >= 1)
    ):
        notes = "; ".join(facts.band_feedback[:6])
        told.append(
            f"- What you have noticed watching/hearing the band rehearse (share one specific "
            f"observation at a time in your own words, never numbers): {notes}."
        )
    lines = ["The game right now (this is the truth; never guess beyond it):"]
    where_lines = []
    if facts.whereabouts:
        # Where people are right now (#733): so the character can tell the cat where to find them.
        entries = facts.whereabouts[:COMPACT_WHEREABOUTS_MAX] if compact else facts.whereabouts
        where_limit = COMPACT_WHEREABOUTS_CHARS if compact else WHEREABOUTS_MAX_CHARS
        where = "; ".join(f"{w.name}: {w.where}" for w in entries)
        told_where = f"- Where people in town are right now: {where}."
        where_lines.append(_capped(told_where, where_limit))
    says_lines = [
        f"- {with_band_name(line.text, facts.band_name, quoted=True)}"
        for line in says
        if all_hold(facts, line.when)
    ]
    total = COMPACT_STATE_TOTAL_CHARS if compact else STATE_MAX_CHARS
    room = total - sum(len(line) + 1 for line in (*where_lines, *says_lines))
    lines.append(_capped("\n".join(told), max(state_limit // 2, min(state_limit, room))))
    lines += where_lines + says_lines
    skip = just_fired.id if just_fired is not None else None
    happened = [
        t for t in character.triggers if t.id != skip and f"{character.id}/{t.id}" in facts.fired
    ]
    if happened:
        lines.append("- Already happened between you and the cat:")
        lines.extend(f"  - {t.condition}" for t in happened)
    spent = spent_keys(facts)
    told = {t.condition for t in happened}
    # Spent without firing: its goal was reached another way, or its act is over. It may never
    # have happened between the two (play-test 2026-12-09: in Act 3, a musician the cat never
    # recruited said he had joined his band), so it is told apart from what did happen.
    passed = []
    for t in character.triggers:
        if t.id != skip and f"{character.id}/{t.id}" in spent and t.condition not in told:
            told.add(t.condition)
            passed.append(t.condition)
    settled = []
    for deal, fact in deal_states(character, facts):
        if skip == f"{DEAL_GIVE_PREFIX}{deal.id}":
            continue
        if fact.state == "done":
            if fact.lapsed:
                # Done only because its act is over (deals.ts `lapsed`): it never
                # happened (play-test 2026-12-10: in Act 3 Elvis said he played in the cat's band).
                passed_text = f"What you once asked of the cat: {deal.asks}"
                if passed_text not in told:
                    told.add(passed_text)
                    passed.append(passed_text)
                continue
            done_text = deal.done or f"You already agreed to {deal.asks}"
            if done_text not in told:
                told.add(done_text)
                settled.append(done_text)
    if settled:
        lines.append("- Already settled, one way or another:")
        lines.extend(f"  - {text}" for text in settled)
    if passed:
        lines.append(
            "- No longer to do (it may have happened some other way, or its moment passed: never "
            "say it happened between you unless the game above says so):"
        )
        lines.extend(f"  - {text}" for text in passed)
    settled += passed
    if happened or settled:
        lines.append(
            "  All of that is done: never ask the cat for it again, and never talk as if it were "
            "still to do."
        )
    return "\n".join(lines)


def _listed(names: list[str], limit: int = STATE_ITEMS) -> str:
    if not names:
        return "nothing"
    more = len(names) - limit
    return "; ".join(names[:limit]) + (f"; and {more} more" if more > 0 else "")


def _capped(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


# In place of a character's objective once none of its triggers is left (objective_done).
OBJECTIVE_DONE = (
    "The cat already has from you everything he came to you for: that is settled (see below). "
    "Don't ask him for anything you asked for before, and don't set him a task. Chat with him "
    "as a friend, about what he is up to now and whatever he brings up."
)
# When the conversation has talk from before what is settled last changed, which isn't sent.
PAST_TALK = (
    "You and the cat have talked before, but that was before what is settled now: what you "
    "asked of him then is done. Don't pick it up again."
)

FIRE_TRIGGER = "fire_trigger"


def not_yet_for(item: Trigger | Deal, facts: GameFacts) -> NotYet | None:
    """The first `notYet` entry of `item` (trigger or deal) whose conditions hold, if any."""
    return next((entry for entry in item.not_yet if all_hold(facts, entry.when)), None)


def stated_deal_not_yet(character: Character, facts: GameFacts | None) -> str | None:
    """First holding `notYet` text of a deal in state `stated`, for the no-AI path."""
    if facts is None:
        return None
    for deal, fact in deal_states(character, facts):
        if fact.state == "stated":
            entry = not_yet_for(deal, facts)
            if entry is not None:
                return entry.text
    return None


def not_yet_triggers(
    character: Character, facts: GameFacts, just_fired: Trigger | None = None
) -> tuple[tuple[Trigger, NotYet], ...]:
    """Unspent triggers whose own `when` fails, paired with their first holding `notYet` entry."""
    spent = spent_keys(facts)
    skip = just_fired.id if just_fired is not None else None
    out: list[tuple[Trigger, NotYet]] = []
    for t in character.triggers:
        if t.id == skip or f"{character.id}/{t.id}" in spent or all_hold(facts, t.when):
            continue
        # A trigger of another act is not "not yet": it isn't in this act's story at all.
        if not all_hold(facts, tuple(c for c in t.when if _is_act_condition(c))):
            continue
        entry = not_yet_for(t, facts)
        if entry is not None:
            out.append((t, entry))
    return tuple(out)


def _is_act_condition(condition: dict) -> bool:
    """`{"act": ...}` or `{"not": {"act": ...}}`: a condition on which act is being played."""
    if set(condition) == {"act"}:
        return True
    inner = condition.get("not") if set(condition) == {"not"} else None
    return isinstance(inner, dict) and set(inner) == {"act"}


def not_yet_brief(character: Character, facts: GameFacts, just_fired: Trigger | None = None) -> str:
    """Gate-awareness lines for triggers whose conditions don't hold yet."""
    lines = []
    for trigger, entry in not_yet_triggers(character, facts, just_fired=just_fired):
        text = with_band_name(entry.text.strip(), facts.band_name, quoted=True)
        sentence = text if text[-1] in ".!?" else f"{text}."
        lines.append(
            "If the cat asks for this, it can't happen yet: "
            f'"{with_band_name(trigger.condition, facts.band_name, quoted=True).rstrip(".")}". '
            f"Your reason: {sentence} Refuse kindly, in your own words; never promise it, and "
            "don't bring it up yourself."
        )
    return "\n".join(lines)


def triggers_brief(offered: tuple[Trigger, ...], band_name: str | None = None) -> str:
    lines = [
        'Decide "triggers" FIRST (emit [] if none). Set off a trigger ONLY when its exact '
        "condition ALREADY clearly happened in the cat's message right now (never fire early from "
        "a promise or claim; for item-handover triggers, you are explicitly told when the cat "
        "holds an item up). CRITICAL: Never say a trigger's line/gist without firing it, AND "
        'whenever you fire a trigger with a "When you set it off, say:" message, your "line" MUST '
        "include EVERY proper name and key fact from that message in your own voice, and your "
        '"options" MUST reflect that the trigger just happened (whenever a fired trigger settles '
        "the deal or main request here — e.g. took-case, gave-mane, saw-working-guitar, or "
        'give:<deal> — make Option 3 a natural goodbye with kind:"leave" so the cat can go act '
        'on it). Emit fired triggers inline as "triggers": '
        '[{"id": "<id>"}] (or legacy "trigger": "<id>"), with "instrument" if choosing one, '
        f"or call {FIRE_TRIGGER}. Triggers:"
    ]
    for t in offered:
        line = with_band_name(t.line, band_name, quoted=True) if t.line else ""
        said = f' When you set it off, say: "{line}"' if line else ""
        lines.append(f"- {t.id}: {with_band_name(t.condition, band_name, quoted=True)}.{said}")
    return "\n".join(lines)


def option_triggers_brief(
    taggable: tuple[Trigger, ...], listed: bool, band_name: str | None = None
) -> str:
    """How the model marks an option with what saying it sets off, worked out as it is made, so
    picking it fires that without judging the reply again (Alex 2026-12-13)."""
    head = (
        "If saying an option would immediately satisfy a trigger below, mark it with "
        'kind:"trigger" + trigger:"<id>" (or end with "(trigger: <id>)")—only when those exact '
        "words trigger it at once, never a maybe, max one per option."
    )
    if listed:
        return f"{head} The triggers are those above."
    lines = [f"{head} The triggers:"]
    for t in taggable:
        lines.append(f"- {t.id}: {with_band_name(t.condition, band_name, quoted=True)}.")
    return "\n".join(lines)


def fire_tool(offered: tuple[Trigger, ...]) -> dict[str, Any]:
    """The fire_trigger tool, its argument one of the offered triggers'/deals' ids (plus
    `instrument` when an offered deal has `choose: { from: 'plays' }`)."""
    properties: dict[str, Any] = {
        "trigger": {"type": "string", "enum": [t.id for t in offered]},
    }
    choices: list[str] = []
    for t in offered:
        for choice in t.choices:
            if choice not in choices:
                choices.append(choice)
    if choices:
        properties["instrument"] = {"type": "string", "enum": choices}
    required = (
        ["trigger", "instrument"] if len(offered) == 1 and offered[0].choices else ["trigger"]
    )
    return {
        "type": "function",
        "function": {
            "name": FIRE_TRIGGER,
            "description": "Set off a story trigger whose condition just happened.",
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
        },
    }


def fired_triggers(
    reply: Reply,
    offered: tuple[Trigger, ...],
    *,
    context_text: str | None = None,
) -> list[FiredAction]:
    """Up to MAX_FIRES distinct offered triggers/deals set off by the reply, in call order."""
    accepted: list[FiredAction] = []
    seen: set[str] = set()
    for call in reply.tool_calls:
        if call.name != FIRE_TRIGGER:
            continue
        try:
            args = json.loads(call.arguments)
        except ValueError:
            continue
        if not isinstance(args, dict):
            continue
        trigger_id = args.get("trigger")
        # The model sometimes calls the tool with no argument: with one trigger offered, that one.
        if trigger_id is None and len(offered) == 1:
            trigger_id = offered[0].id
        if not isinstance(trigger_id, str) or trigger_id in seen:
            continue
        trigger = next((t for t in offered if t.id == trigger_id), None)
        if trigger is None:
            continue
        choice: str | None = None
        if trigger.choices:
            raw_choice = args.get("instrument")
            # None named: infer from the player's reply if it names a choice, else its best
            # (play-test 2026-12-10: Frank kept asking which instrument instead of joining).
            # One it doesn't play is a refusal.
            if raw_choice is None:
                raw_choice = infer_choice(trigger.choices, context_text) or trigger.choices[0]
            if not isinstance(raw_choice, str) or raw_choice not in trigger.choices:
                continue
            choice = raw_choice
        seen.add(trigger_id)
        accepted.append(FiredAction(trigger=trigger, call=call, choice=choice))
        if len(accepted) >= MAX_FIRES:
            break
    return accepted


def fired_trigger(reply: Reply, offered: tuple[Trigger, ...]) -> tuple[Trigger, ToolCall] | None:
    """The first offered trigger the model's reply set off, if any."""
    found = fired_triggers(reply, offered)
    return (found[0].trigger, found[0].call) if found else None


def after_firing(
    messages: list[dict[str, Any]], reply: Reply, fired: list[FiredAction]
) -> list[dict[str, Any]]:
    """The messages for the second call, once the model set off `fired`: one line for all."""
    tool_calls = [
        {
            "id": action.call.id,
            "type": "function",
            "function": {"name": FIRE_TRIGGER, "arguments": action.call.arguments},
        }
        for action in fired
    ]
    tool_messages = []
    for i, action in enumerate(fired):
        said = (
            f" Say this, in your own words (keep EVERY name and key detail): {action.trigger.line}"
            if action.trigger.line
            else ""
        )
        if len(fired) == 1:
            content = (
                f"Done: {action.trigger.id} is set off. Now answer the cat with your JSON.{said}"
            )
        else:
            tail = (
                " Now answer the cat with one JSON line covering all of this."
                if i == len(fired) - 1
                else ""
            )
            content = f"Done: {action.trigger.id} is set off.{said}{tail}"
        tool_messages.append({"role": "tool", "tool_call_id": action.call.id, "content": content})
    return [
        *messages,
        {
            "role": "assistant",
            "content": reply.text or "",
            "tool_calls": tool_calls,
        },
        *tool_messages,
    ]


def json_fire(text: str | None) -> Reply | None:
    """Inline triggers the model put in its JSON answer (`"triggers": [{"id", "instrument"?}]` or
    legacy `"trigger": "<id>"`), converted to tool calls for 1-call validation & execution."""
    if not text:
        return None
    try:
        data = json.loads(text[text.index("{") : text.rindex("}") + 1])
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    calls: list[ToolCall] = []
    raw_list = data.get("triggers")
    if isinstance(raw_list, list):
        for i, entry in enumerate(raw_list):
            if isinstance(entry, str) and entry.strip():
                args: dict[str, Any] = {"trigger": entry.strip()}
                calls.append(ToolCall(f"json-trigger-{i}", FIRE_TRIGGER, json.dumps(args)))
            elif isinstance(entry, dict):
                tid = entry.get("id") or entry.get("trigger")
                if isinstance(tid, str) and tid.strip():
                    args = {"trigger": tid.strip()}
                    inst = entry.get("instrument")
                    if isinstance(inst, str) and inst.strip():
                        args["instrument"] = inst.strip()
                    calls.append(ToolCall(f"json-trigger-{i}", FIRE_TRIGGER, json.dumps(args)))
    if not calls and isinstance(data.get("trigger"), str) and data["trigger"].strip():
        args = {"trigger": data["trigger"].strip()}
        if isinstance(data.get("instrument"), str) and data["instrument"].strip():
            args["instrument"] = data["instrument"].strip()
        calls.append(ToolCall("json-trigger", FIRE_TRIGGER, json.dumps(args)))
    if not calls:
        return None
    return Reply(text=None, tool_calls=tuple(calls))


# Words too common to say whether a line gives a deal's terms.
COMMON_WORDS = frozenset(
    "a an and are as at be but by for from get got have he her him his i if in is it its me my "
    "no not of on or so that the then this to up us we what when who will with you your".split()
)
WORD = re.compile(r"[a-z']+")


def _gist(text: str) -> set[str]:
    return {w.strip("'") for w in WORD.findall(text.lower())} - COMMON_WORDS - {""}


def said_reveal(line: str, offered: tuple[Trigger, ...]) -> Reply | None:
    """A deal's terms the line gives without the tool call, as that call (play-test 2026-12-10:
    musicians told the cat what it would take, and the game never knew). Stating terms gives
    nothing away, so the line need only carry most of the reveal line's words."""
    said = _gist(line)
    for trigger in offered:
        if not trigger.id.startswith(DEAL_REVEAL_PREFIX) or not trigger.line:
            continue
        terms = _gist(trigger.line)
        if len(terms) >= 3 and len(terms & said) >= max(3, len(terms) // 2):
            args = json.dumps({"trigger": trigger.id})
            return Reply(text=None, tool_calls=(ToolCall("said-terms", FIRE_TRIGGER, args),))
    return None


def _parse_option_item(raw: Any) -> tuple[str, OptionSpec | None] | None:
    """Parse one option entry: either a legacy plain string or a structured option dict."""
    if isinstance(raw, str):
        if not raw.strip():
            return None
        cleaned = plain(raw)
        return (cleaned, None) if cleaned else None
    if isinstance(raw, dict):
        text_val = raw.get("text")
        if not isinstance(text_val, str) or not text_val.strip():
            return None
        cleaned = plain(text_val)
        if not cleaned:
            return None
        raw_kind = raw.get("kind")
        item_val = raw.get("item")
        trigger_val = raw.get("trigger")
        instrument_val = raw.get("instrument")
        item = item_val.strip() if isinstance(item_val, str) and item_val.strip() else None
        trigger = (
            trigger_val.strip() if isinstance(trigger_val, str) and trigger_val.strip() else None
        )
        instrument = (
            instrument_val.strip()
            if isinstance(instrument_val, str) and instrument_val.strip()
            else None
        )
        if isinstance(raw_kind, str) and raw_kind.strip().lower() in OPTION_KINDS:
            kind = raw_kind.strip().lower()
        elif item is not None:
            kind = "show"
        elif trigger is not None:
            kind = "trigger"
        else:
            kind = "talk"
        return cleaned, OptionSpec(kind=kind, item=item, trigger=trigger, instrument=instrument)
    return None


_PROPER_SKIP = frozenset(
    "i i'm i'll i've i'd the a an and but or oh no yes well right so now here there".split()
)
_MID_PROPER = re.compile(r"(?<=[a-z,;:\-]\s)([A-Z][a-z]{2,})")


def trigger_line_faithful(line: str, fired: Iterable[FiredAction]) -> bool:
    """Whether an inline-fired trigger's voiced `line` preserves the authored trigger line's
    required mid-sentence proper names and core content words."""
    line_lower = line.lower()
    said_gist = _gist(line)
    for action in fired:
        authored = action.trigger.line.strip()
        if not authored:
            continue
        names = {
            m.group(1)
            for m in _MID_PROPER.finditer(authored)
            if m.group(1).lower() not in _PROPER_SKIP
        }
        if any(name.lower() not in line_lower for name in names):
            return False
        want_gist = _gist(authored)
        if len(want_gist) >= 6 and len(want_gist & said_gist) * 3 < len(want_gist):
            return False
    return True


def parse_npc_answer(text: str, *, allow_long: bool = False) -> NpcAnswer | None:
    """Parse Call 1 (NPC Brain) JSON into an NpcAnswer, or None if invalid."""
    try:
        data = json.loads(text[text.index("{") : text.rindex("}") + 1])
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    line = data.get("line")
    if not isinstance(line, str) or not line.strip():
        return None
    mood, gesture = data.get("mood"), data.get("gesture")
    attitude = data.get("attitude")
    remember = sanitize_memory(data.get("remember"))
    return NpcAnswer(
        line=trim_line(plain(line), soft=not allow_long),
        mood=mood if mood in MOODS else None,
        gesture=gesture if gesture in GESTURES else None,
        attitude=attitude if attitude in ATTITUDES else None,
        remember=remember,
    )


def parse_cat_options(text: str) -> CatOptionsAnswer | None:
    """Parse Call 2 (Cat Brain) JSON into a CatOptionsAnswer, or None if invalid."""
    try:
        data = json.loads(text[text.index("{") : text.rindex("}") + 1])
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    options = data.get("options")
    if not isinstance(options, list) or len(options) < 3:
        return None
    parsed_items = [_parse_option_item(o) for o in options[:3]]
    if any(item is None for item in parsed_items):
        return None
    texts = tuple(item[0] for item in parsed_items if item is not None)
    specs = tuple(item[1] for item in parsed_items if item is not None)
    option_specs = (specs[0], specs[1], specs[2]) if any(s is not None for s in specs) else None
    return CatOptionsAnswer(
        options=(texts[0], texts[1], texts[2]),
        option_specs=option_specs,
    )


def parse_answer(text: str, opening: bool = False, *, allow_long: bool = False) -> Answer | None:
    """The model's answer, or None if it is not one. An opening turn's line may be empty.

    Accepts both structured option dicts (`{text, kind?, item?, trigger?, instrument?}`) and legacy
    plain-string options. Pass `allow_long=True` on trigger confirmation turns so sentence 2 is not
    prematurely cut at `SOFT_MAX` while the total fits within `LINE_MAX`.
    """
    try:
        data = json.loads(text[text.index("{") : text.rindex("}") + 1])
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    line, options = data.get("line"), data.get("options")
    if opening and line is None:
        line = ""
    if not isinstance(line, str) or (not opening and not line.strip()):
        return None
    if not isinstance(options, list) or len(options) < 3:
        return None
    parsed_items = [_parse_option_item(o) for o in options[:3]]
    if any(item is None for item in parsed_items):
        return None
    texts = tuple(item[0] for item in parsed_items if item is not None)
    specs = tuple(item[1] for item in parsed_items if item is not None)
    option_specs = (specs[0], specs[1], specs[2]) if any(s is not None for s in specs) else None
    mood, gesture = data.get("mood"), data.get("gesture")
    attitude = data.get("attitude")
    remember = sanitize_memory(data.get("remember"))
    return Answer(
        line=trim_line(plain(line), soft=not allow_long),
        options=(texts[0], texts[1], texts[2]),
        mood=mood if mood in MOODS else None,
        gesture=gesture if gesture in GESTURES else None,
        attitude=attitude if attitude in ATTITUDES else None,
        remember=remember,
        option_specs=option_specs,
    )


# What the speech line can't show (dialogue spec, "Lines are plain speech"): a list the model
# starts in its line (the cat's replies, again), an action in asterisks, markdown's marks.
LIST_START = re.compile(r"(?:^|\n)\s*(?:\d+[.)]|[-*\u2022])\s")
ACTION = re.compile(
    r"(?<![\w*])\*(?!\*)([^*\n]*?(?:\s[^*\n]*?|[.!?…,]))\*(?![\w*])"
    r"|(?<!\w)_([^_\n]*?(?:\s[^_\n]*?|[.!?…,]))_(?!\w)"
)
MARKS = re.compile(r"\*{1,3}|`+|^#+\s*", re.MULTILINE)


def plain(text: str) -> str:
    """`text` as plain speech: up to a list it starts, without actions in asterisks or markdown.

    A phrase, or anything ending in punctuation, in single asterisks or underscores is an action
    ("*Leans in.*", "*Shrugs.*") and goes; a bare word in them, or anything in double ones, is
    emphasis and stays, unmarked.
    """
    head = LIST_START.split(text, maxsplit=1)[0]
    head = ACTION.sub("", head)
    head = MARKS.sub("", head)
    return " ".join(head.split())


SENTENCE_END = re.compile(r"[.!?…][\"'”’)\]]*(?=\s|$)")


def trim_line(line: str, limit: int | None = None, *, soft: bool = True) -> str:
    """The line, cut to at most `limit` characters (LINE_MAX) at its last full sentence.

    A line with no sentence end within the limit is cut at its last word, with an ellipsis.
    When `soft=False` (e.g. a trigger confirmation needing two short sentences), the `SOFT_MAX`
    cut is skipped as long as the whole line fits within `limit`.
    """
    limit = LINE_MAX if limit is None else limit
    if soft:
        soft_max = min(SOFT_MAX, limit)
        if len(line) <= soft_max:
            return line
        # Past SOFT_MAX, keep the sentences that fit in it, if a sentence ends there: the answer
        # comes first, and what follows is a restatement or a pun tacked on.
        soft_ends = [m.end() for m in SENTENCE_END.finditer(line[:soft_max])]
        if soft_ends and soft_ends[-1] >= soft_max // 3:
            return line[: soft_ends[-1]].rstrip()
    if len(line) <= limit:
        return line
    head = line[:limit]
    ends = [m.end() for m in SENTENCE_END.finditer(head)]
    if ends:
        return head[: ends[-1]].rstrip()
    cut = head[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return f"{cut}…"
