import type { StageSlot } from './band';
import type { ChatGift } from './chats';
import type {
  CharacterId,
  Expression,
  Fade,
  FadeColour,
  Gesture,
  InteractClip,
  Mood,
  Performance,
  PlaceId,
  PropState,
  Verb,
} from './content';
import type { FloorPoint } from './geometry';
import type { OtherWalker } from './giveway';
import type { MemorySongPick, SongPick, SongSource } from './song';
import type { PostSubject } from './post';
import type { Speaker } from './state';
import type { WeekDirectorInput, WeekDirectorProposal, WeekResult } from './weeks';

/**
 * One reaction matched and fired when the player showed a carried item to a character in a
 * conversation (dialogue spec, "Showing a character an item"). `kind` separates character triggers
 * (and improv outcomes), knowledge answers (`id` is the knowledge id, without `answer-`), and
 * deals (PR #594) so every subsystem has a typed handle.
 */
export type ShowMatchKind = 'trigger' | 'answer' | 'deal';

export interface ShowMatch {
  kind: ShowMatchKind;
  id: string;
}

/** Everything the player does (docs/ARCHITECTURE.md, section 4). */
export type Command =
  /** A floor click; the rules clamp it to the floor. `run` on a double click. */
  | { type: 'walk'; to: FloorPoint; run?: boolean }
  /**
   * The arrow keys: walks the way `toward` points on screen (x right, y down; each -1, 0 or 1), as
   * far as the floor goes straight that way, round nothing; `{x: 0, y: 0}` stops a walk of the
   * player's own (one that goes to no hotspot). `run` with Shift.
   */
  | { type: 'walkToward'; toward: FloorPoint; run?: boolean }
  /**
   * Walks to the hotspot, then runs its interaction, or uses the selected item on it. `near`: where
   * a moving hotspot (a patrolling/visiting/serving character, or a scrolling scene prop on a belt)
   * is now, or will meet the player (room units). `bystanders`: live positions (room units) of
   * other moving characters in the room so the player picks a clear sightline without anyone
   * standing in the way.
   */
  | { type: 'activate'; hotspot: string; run?: boolean; near?: FloorPoint; bystanders?: readonly FloorPoint[] }
  | { type: 'select'; item: string | null }
  /** The selected `item` used on another carried item, `on`; with no use for the two, `on` is selected instead. */
  | { type: 'combine'; item: string; on: string }
  /** A carried item used on its own: its `onUse`, or with none that holds, it is selected. */
  | { type: 'useItem'; item: string }
  | { type: 'enterWorld'; world: string }
  /** Opens (or closes when already on it) the current world's map/home screen (e.g. the Phone screen when Online). */
  | { type: 'openWorldMap' }
  /** Once the room is first shown in a play: the room's `onStart` cutscene, if one holds. */
  /**
   * Runs the room's cutscene: the first onStart reaction whose conditions hold, or the one
   * `reaction` names; or, with `talk`, opens a conversation with that character instead (a Play
   * from Annie). With `opening` (a new game), the act's `onStart` plays first (schema 1.35), and
   * the room's cutscene, chosen as the game begins, after it.
   */
  | { type: 'begin'; reaction?: number; talk?: CharacterId; opening?: true }
  /**
   * A character that comes and goes (its hotspot's `visit`) leaves the room (`here: false`) or
   * comes into it, from app/patrol.ts's schedule. Only for a hotspot of the room with a visit.
   */
  | { type: 'visit'; hotspot: string; here: boolean }
  /**
   * Dev mode (the dev site's, and local builds'): the player carries `item` or not, as the dev
   * panel's checkbox says, whatever the story says. Not a player's command: the game never sends it.
   */
  | { type: 'devItem'; item: string; carried: boolean }
  /** Dev mode: a place on the map shown or not, its `presentWhen` met or one of them unmet. */
  | { type: 'devPlace'; room: string; hotspot: string; shown: boolean }
  /** Dev mode: a goal of the act being played reached (as a reachGoal would) or not yet. */
  | { type: 'devGoal'; goal: string; reached: boolean }
  /**
   * Dev mode: the character is in the band on `instrument` (one they play), or out of it
   * (`instrument` null), as joining or leaving would: what they raise is added or taken back.
   */
  | { type: 'devBand'; character: string; instrument: string | null }
  /** Dev mode: a stat of its own (not a sum, not the band size) set to `value`. */
  | { type: 'devStat'; stat: string; value: number }
  /**
   * Advances walking and a `wait`: runs what the walk was for on arrival, and what the wait held
   * back once it is over. `others`: moving characters in the room (positions in room units,
   * optional ground velocities in m/s) that the player smoothly steers clear of (#521).
   */
  | { type: 'tick'; dtMs: number; others?: readonly OtherWalker[] }
  /**
   * From the dialogue panel: the character the player is talking to set off one of its triggers or
   * deals (`reveal:<deal>` / `give:<deal>`). The rules run it only if it is the character's, its
   * conditions/state hold, and it has not fired before (unless a repeatable deal). `choice` is the
   * chosen instrument for a `choose` deal (#552).
   */
  | { type: 'trigger'; character: string; trigger: string; choice?: string }
  /**
   * From the dialogue panel: a written reply (Character AI "Offline", schema 1.103) the character
   * the player is talking to just said gives these; an item only the first time.
   */
  | { type: 'gifts'; character: string; gives: readonly ChatGift[] }
  /**
   * From the dialogue panel (dialogue spec, "Showing a character an item"): the player shows the
   * character they are talking to a carried `item` on any turn. Every matching `useItem` trigger,
   * knowledge answer, or ready engine-judged deal with `show` fires deterministically in order
   * without the AI's judgement.
   */
  | { type: 'show'; character: string; item: string }
  /**
   * From the dialogue panel, when the AI can't answer (dialogue spec, "Never silent while a
   * character holds what you need" / "Deals in play"): the player shows the character a carried
   * `item`, asks for what a trigger gives, or takes a deal's offline face (Ask / Say / Ask to join).
   * The rules end the conversation and run it only if it is one of `offers` for the character now.
   */
  | { type: 'offer'; character: string; item: string; trigger?: undefined; deal?: undefined; hint?: undefined }
  | { type: 'offer'; character: string; trigger: string; item?: undefined; deal?: undefined; hint?: undefined }
  | {
      type: 'offer';
      character: string;
      deal: string;
      action: 'reveal' | 'give' | 'ask';
      choice?: string;
      item?: undefined;
      trigger?: undefined;
      hint?: undefined;
    }
  | {
      type: 'offer';
      character: string;
      hint: string;
      item?: undefined;
      trigger?: undefined;
      deal?: undefined;
    }
  /** From the dialogue panel: the player asked a hint-giver about an open goal or deal (schema 1.55, #553). */
  | { type: 'askHint'; character: string; target: string }
  /** From the conversation panel: the AI couldn't answer a turn of an improv node, whose fallback, if it has one, plays once. */
  | { type: 'fallback'; character: string }
  /** The player closes a ranking's chart; what waited for it goes on. */
  | { type: 'closeBoard' }
  /** From the conversation panel: the player picks the option numbered `option` of the choice offered (`choiceOffered`). */
  | { type: 'choose'; option: number }
  /**
   * From the dialogue panel: the player leaves the conversation (Leave or Escape), or the character
   * ended it. `line`: what the cat says as it goes, a suggested reply that leaves (dialogue spec,
   * "Options that leave or show").
   */
  | { type: 'leave'; line?: string }
  /**
   * During a memories `compose` (schema 1.48): adds `memory` to the song, or removes it before
   * the third memory is added. Clicking the memory object in the dream reminisces instead.
   */
  | { type: 'songPick'; memory: string }
  /**
   * The song asked for (`songRequested`) is composed: its lines (and optional 1–5 coherence
   * `score` for a memories song), or null when the AI couldn't compose it, and the game composes
   * one from the picks itself.
   */
  | { type: 'songComposed'; lines: string[] | null; score?: number | null; reason?: string | null }
  /**
   * Skips the line up ("."): the line's own time in a cutscene is cut short, and every queue
   * showing lines moves on to the next (`skipped`). Any other wait of a cutscene (a walk, a door,
   * a fade, a title card, a pause) is cut short too, and what it waited for is over at once.
   */
  | { type: 'skip' }
  /**
   * The cat, left standing about (app/think.ts), thinks of the goal to work on now: the `n`th
   * thought since the player last did anything (progress spec, "Thinking of what to do next").
   * Only while nothing else goes on: no cutscene, chat, walk, prompt or line up.
   */
  | { type: 'think'; n: number }
  /**
   * The room's call numbered `call` (`Room.calls`, app/calls.ts) is called, its `n`th line in turn
   * (scenes spec, "Voices calling from a part of the room"). Only while its conditions hold and
   * nothing else goes on; the player may be walking.
   */
  | { type: 'call'; call: number; n: number }
  /**
   * The line numbered `line` of the room's chatter `chatter` (`Room.chatter`, app/chatter.ts) is
   * said (scenes spec, "Overheard chatter"). Only while its conditions hold, all who take part are
   * in the room and nothing else goes on; the player may be walking, but not to one of them.
   */
  | { type: 'overhear'; chatter: string; line: number }
  /**
   * The week director answered (`weekDirectorRequested`) with a proposal, or null when offline /
   * unavailable so the rules run the seeded fallback (#570, #571).
   */
  | { type: 'weekDirected'; week: number; proposal: WeekDirectorProposal | null }
  /** The player dismisses the week's news screen; any effects waiting after the show continue (#570). */
  | { type: 'dismissWeekResults' }
  /** Opens the band-name prompt (e.g. clicking the `[BAND NAME]` banner on the feed, schema 1.50). */
  | { type: 'openBandName' }
  /** Submits a candidate name in the band-name prompt; invalid names are ignored (schema 1.50). */
  | { type: 'setBandName'; name: string }
  /** Cancels the band-name prompt without changing `bandName`; any waiting effects continue (schema 1.50). */
  | { type: 'cancelBandName' }
  /** Opens the interactive Band Lineup / Stage Rearrangement overlay. */
  | { type: 'openBandLineup' }
  /** Closes the interactive Band Lineup / Stage Rearrangement overlay. */
  | { type: 'closeBandLineup' }
  /** Opens Billy Gruff's chewed magazine clipping checklist overlay. */
  | { type: 'openArticle' }
  /** Closes Billy Gruff's chewed magazine clipping checklist overlay; any waiting effects continue. */
  | { type: 'closeArticle' }
  /** Opens the Gutter Lane complaints corkboard lyric-arranger overlay. */
  | { type: 'openComplaintsBoard' }
  /** Closes the Gutter Lane complaints corkboard without solving; any waiting effects continue. */
  | { type: 'closeComplaintsBoard' }
  /**
   * Submits a 3-slip arrangement on the Gutter Lane complaints corkboard. When solved
   * (`['flat-2', 'flat-3', 'flat-5']`), closes the board, sets verse flags, awards +250 lyrics,
   * and plays Paws' singing celebration + rattling-boiler payoff.
   */
  | { type: 'solveComplaintsBoard'; slots: readonly (string | null)[] }
  /** Alerts Baa-nksy during the map-view lookout puzzle (Big Red Button / Spacebar). */
  | { type: 'lookoutAlert' }
  /** Cancels the map-view lookout puzzle without resolving it. */
  | { type: 'closeLookout' }
  /** Moves `'player'` or a recruited band member to a stage slot, swapping if occupied. */
  | { type: 'moveBandMember'; member: string; slot: StageSlot }
  /** Assigns an instrument to a recruited band member, updating stats and emitting feedback if invalid. */
  | { type: 'assignBandInstrument'; character: string; instrument: string }
  /** Swaps the instruments of two recruited band members if both can play each other's instrument. */
  | { type: 'swapBandInstruments'; a: string; b: string }
  /** The player picks the option numbered `option` of the open `prompt` (schema 1.73). */
  | { type: 'answer'; option: number }
  /** On the string board (schema 1.66): the player ties string between pins `a` and `b`. */
  | { type: 'tieString'; a: string; b: string }
  /** The player closes the string board, solved or not; what waits for it goes on. */
  | { type: 'closeStrings' }
  /** On a deduction board (schema 1.74), every photo strung: the player asks for the story its strings tell. */
  | { type: 'tellStory' }
  /**
   * The story asked for (`storyRequested`) is told: the AI's lines, or null when it told none and
   * the board's own `right` or `wrong` lines are told instead.
   */
  | { type: 'storyTold'; lines: string[] | null }
  /** After a deduction board's wrong story (schema 1.74), the player starts again: every string comes off. */
  | { type: 'retryStrings' }
  /**
   * From the Online Musicians' Hangout: recruits a free musician whose join deal is ready,
   * running the deal's `gives.effects` (`join`, `changeStat`, `endDay`, etc.) identically to the
   * story rules. `choice` is the chosen instrument for a `choose: { from: 'plays' }` deal.
   */
  | { type: 'recruit'; character: string; deal: string; choice?: string }
  /**
   * From the conversation panel: a line the player heard that the rules didn't make, such as a
   * character's improv line; a stranger whose name it says is a stranger no more (`named`, schema 1.65).
   */
  | { type: 'heard'; line: string };

/** What changed, for the renderer, the UI and autosave. */
export type GameEvent =
  | { type: 'moved'; at: FloorPoint }
  /** A `move` of a placed entity: it goes from `from` to `to` over `ms`. */
  | {
      type: 'entityMoved';
      hotspot: string;
      from: FloorPoint;
      to: FloorPoint;
      ms: number;
      /** A character's way between the two (#494): the corners and bends it walks through, in order, in room units. */
      via?: FloorPoint[];
      /** It runs there (a `move`'s `run`, schema 1.86), in the time it takes running. */
      run?: true;
    }
  | { type: 'arrived' }
  /**
   * The player, arrived at a hotspot to deal with it (pick up, look, use, talk, go), turns to face
   * it before what it does plays: walking up from the far side, he would face away.
   */
  | { type: 'turned'; hotspot: string }
  /**
   * An interaction with the hotspot runs (its verb, and its `clip`, schema 1.41): the player acts
   * it out, the clip it names or the one the engine picks for the verb. `talks`: the character the
   * interaction goes on to talk or chat with, so its lines lead into that chat (in the chat drawer).
   */
  /**
   * `post`: on a look, what a post of it shows, should the look come up as one (worlds spec, "A
   * post's photo", domain/post.ts).
   */
  /**
   * `post`, a look's subject; `message`, when the look carries a message (a `caption`, or a line
   * someone else posted), which an online post shows in its picture (worlds spec).
   */
  | { type: 'interacted'; hotspot: string; verb: Verb; clip?: InteractClip; talks?: CharacterId; post?: PostSubject; message?: true }
  /**
   * A line said; `thought` when the cat only thinks it (a `think`); `to`, the character the cat
   * says it to (a `say`'s `to`, schema 1.89): a talk with them right after starts with it;
   * `call` when it is a voice calling now and then (`Room.calls`), not something that happened;
   * `overheard` when characters say it to each other (`Room.chatter`), not to the player;
   * `stays` when it is a `spoken` prompt's, up until the player's click answers it.
   */
  | { type: 'said'; line: string; by: Speaker; gesture?: Gesture; mood?: Mood; thought?: true; to?: CharacterId; call?: true; overheard?: true; stays?: true }
  | { type: 'hushed' }
  /**
   * The line up was skipped: show the next one now. `hurried`: a cutscene's wait for something
   * playing out was cut short, so every walk, way through a door, fade and title card under way
   * is over at once.
   */
  | { type: 'skipped'; hurried?: true }
  | { type: 'pickedUp'; item: string; hotspot: string }
  /** The selected item was used on the hotspot: one of its `use` interactions took it. */
  | { type: 'used'; item: string; hotspot: string }
  /** Into the inventory without being picked up, e.g. a character gives it. */
  | { type: 'itemAdded'; item: string }
  | { type: 'itemRemoved'; item: string }
  /**
   * The player put on a carried item (`wear`), or took it off (`takeOff`, or it left the
   * inventory); `worn`: everything they wear after it, for their `worn_<item>` nodes.
   */
  | { type: 'wore'; item: string; worn: string[] }
  | { type: 'tookOff'; item: string; worn: string[] }
  | { type: 'selected'; item: string | null }
  | { type: 'roomChanged'; room: string; at: FloorPoint }
  /**
   * The player or a placed character goes through the door hotspot `door` (schema 1.40), as it
   * opens: `in` from behind it to `front` (its `walkTo`), `out` from `front` to behind it. It takes
   * DOOR_MS; a character gone out is out of sight.
   */
  | { type: 'wentThrough'; who: string; door: string; way: 'in' | 'out'; front: FloorPoint }
  | { type: 'worldChanged'; world: string }
  /** The world's unlock conditions came to hold: it can be entered now. */
  | { type: 'worldUnlocked'; world: string }
  /** An `announce`: a short call-out on the button `at` ("bag", "goals" or a world's id). */
  | { type: 'announced'; text: string; at: string }
  /** A sound plays once (a `sound` effect). */
  | { type: 'sounded'; sound: string }
  /** The room's music changes until the player leaves, or fades out (null), over `ms` (a `music` effect). */
  | { type: 'musicChanged'; music: string | null; ms: number }
  | { type: 'hotspotShown' | 'hotspotHidden'; hotspot: string }
  /** The player leaves the scene or comes back into it (a `hide` or `show` effect). */
  | { type: 'playerShown' | 'playerHidden' }
  /**
   * The camera moves in on the hotspot or "player" (`zoom`), or back to the room's view (null,
   * `zoomOut`); with `dolly`, a dolly zoom on its face over that many ms (`dollyZoom`).
   */
  | { type: 'zoomed'; hotspot: string | null; dolly?: number }
  /** The camera pulls back to the scene's camera `cam_<shot>` over `ms`, held until a `zoomOut` (a `pullBack`). */
  | { type: 'pulledBack'; shot: string; ms: number }
  /** The view fades to `colour` and stays so (`out`), or back from it (`in`), over `ms` (a `fade` effect, or the cutscene ending faded). */
  | { type: 'faded'; fade: Fade; colour: FadeColour; ms: number }
  /** A cloud of smoke hides the `hotspots` within `ms`, then clears by itself (a `smoke` effect, schema 1.107). */
  | { type: 'smoked'; hotspots: string[]; ms: number }
  /** A title card shows `text` for `ms` (a `caption` effect, schema 1.62). */
  | { type: 'captioned'; text: string; ms: number }
  /** A photo is taken of everyone in the room, its print showing for `ms` with `text` under it (a `snap` effect, schema 1.106). */
  | { type: 'snapped'; text: string; ms: number }
  /** The face of the player ("player") or of the character placed by the hotspot `who` shows an expression. */
  | { type: 'expressed'; who: string; expression: Expression }
  /** The player ("player") or the character placed by the hotspot `who` plays a gesture once with its upper body (schema 1.38). */
  | { type: 'gestured'; who: string; gesture: Gesture }
  /** The player ("player") or the character placed by the hotspot `who` performs a stage loop, or with null stops (schema 1.38). */
  | { type: 'performed'; who: string; perform: Performance | null }
  /**
   * The player sits on the seat of the room's scene `seat` (schema 1.39), or lies on it (`lying`,
   * schema 1.63); with `who`, the character placed by that hotspot sits there (schema 1.76).
   */
  | { type: 'sat'; seat: string; lying?: true; who?: string }
  /** The player stands up from where they sat; with `who`, that character does (schema 1.76). */
  | { type: 'stood'; who?: string }
  /** The prop standing on `place_<at>` changes to `state` (a `propState` effect, schema 1.45, #581). */
  | { type: 'propStateChanged'; at: PlaceId; state: PropState }
  /**
   * The character placed by the hotspot `who` turns to look at a floor point, the player or the
   * camera (a `face` effect).
   */
  | { type: 'faced'; who: string; toward: FloorPoint | 'player' | 'camera' }
  /**
   * The player ("player") or the character placed by the hotspot `who` holds the object's model
   * (`hold`), optionally in a `state_<name>` variant (schema 1.56, #598), or puts it away (null, `putAway`).
   */
  | { type: 'held'; who: string; model: string | null; object?: string; state?: PropState }
  | { type: 'gathered'; material: string }
  /** The player talks to a character: the dialogue panel takes over. */
  /** With `item`, the conversation opened on the item used on the character, which the cat shows it. */
  | { type: 'conversationStarted'; character: string; item?: string }
  /**
   * A cutscene's lines go to the conversation panel, with the character, until `chatEnded`. With
   * `participants`, several characters speak in it, and `title` is what the panel calls them all.
   */
  | { type: 'chatStarted'; character: string; participants?: readonly string[]; title?: string }
  | { type: 'chatEnded' }
  /** A `closeChat` (schema 1.91): the chat drawer closes, whatever the conversation was, and the rest plays in the room. */
  | { type: 'chatClosed' }
  /**
   * A conversation's choice: the options the player may pick, in order, until `chosen`. `leaves`:
   * the ones, by number, that end the conversation as the cat says them.
   */
  | { type: 'choiceOffered'; character: string; options: string[]; leaves?: number[] }
  /** The option picked, numbered as offered. */
  | { type: 'chosen'; option: number }
  /** An improv node's fallback played: the character's `line`, for the panel, when it has one. */
  | { type: 'fellBack'; character: string; line?: string }
  | { type: 'statChanged'; stat: string; value: number }
  /** The character joined the band playing the instrument, or changed to it (a `join`). */
  | { type: 'joinedBand'; character: string; instrument: string }
  /** The character left the band (a `leave`). */
  | { type: 'leftBand'; character: string }
  /** The player's entry in the ranking moved from place `was` to `place` (1 is the top). */
  | { type: 'rankChanged'; ranking: string; place: number; was: number }
  /**
   * Reached by a `reachGoal`, or `completedBy` reaching its last child in the same `reachGoal`: a
   * chain of parents is reached child first, upward.
   */
  | { type: 'goalReached'; goal: string; completedBy?: string }
  /** An `addGoal` showed the goal, with any hidden goals above it. */
  | { type: 'goalAdded'; goal: string }
  /** Dev mode took the goal, and those above it, back off the reached list. */
  | { type: 'goalUnreached'; goal: string }
  /** A candidate for the song was picked, or picked again to put it back (`picked` false). */
  | { type: 'songPicked'; hotspot: string; entity: string; picked: boolean }
  /** The picks are in: the song is to be composed from them, then sent back with `songComposed`. */
  | { type: 'songRequested'; picks: SongPick[]; memories?: MemorySongPick[] }
  /** The song is composed: these are its lines (plus coherence score and source for memories songs). */
  | { type: 'songComposed'; lines: string[]; score?: number; source?: SongSource }
  /** A character's trigger fired: its reactions ran. */
  | { type: 'triggerFired'; character: string; trigger: string }
  /**
   * The player showed a carried item to the character they are talking to (dialogue spec,
   * "Showing a character an item"). `fired` lists every matching reaction that fired in order
   * (triggers, knowledge answers, and deals), and `line` joins their fallback lines for when the
   * AI is unavailable.
   */
  | { type: 'itemShown'; character: string; item: string; fired: ShowMatch[]; line?: string }
  /** A character's deal was stated (revealed): its reveal effects ran (#546). */
  | { type: 'dealRevealed'; character: string; deal: string }
  /** A character's deal was given: its gives effects ran; `choice` for a `choose` deal (#546, #552). */
  | { type: 'dealGiven'; character: string; deal: string; choice?: string }
  /** A knowledge item became known (docs/CONVERSATIONS.md): the open questions it closed. */
  | { type: 'learned'; knowledge: string; questions: string[] }
  /** A ranking's chart opened (`state.board`), or closed. */
  | { type: 'boardShown'; ranking: string }
  | { type: 'boardClosed'; ranking: string }
  /** Billy Gruff's chewed magazine clipping checklist opened (`state.article`), or closed. */
  | { type: 'articleShown' }
  | { type: 'articleClosed' }
  /** The Gutter Lane complaints corkboard opened (`state.complaintsBoard`), closed, or was solved. */
  | { type: 'complaintsBoardShown' }
  | { type: 'complaintsBoardClosed'; solved: boolean }
  | { type: 'complaintsBoardSolved' }
  /** Baa-nksy's map-view lookout minigame opened, alerted, or closed. */
  | { type: 'lookoutStarted' }
  | { type: 'lookoutAlerted'; outcome: 'success' | 'too-early' }
  | { type: 'lookoutClosed'; outcome: 'success' | 'too-early' | 'too-late' | 'cancelled' }
  /** An `ask` opened a question. */
  | { type: 'questionAsked'; question: string }
  /** The current act ended and this one started, with none of its goals reached or added. */
  | { type: 'actStarted'; act: string }
  /** Day 1 began via `startDay` (#604). */
  | { type: 'dayStarted'; day: number }
  /** A day ended via `endDay`, advancing `state.day` to `day` (#604). */
  | { type: 'dayEnded'; day: number }
  /** Day `day` ended on the eve before show night (`weeks.day.eve`, 1.72), played until a `sleep` effect. */
  | { type: 'eveStarted'; day: number }
  /** The week's actions reached 0: the game nudges the player to play the show (#570). */
  | { type: 'weekShowDue'; week: number; nudge: string }
  /** A show closed the week and the week director is to be asked for bounded outcomes (#571). */
  | { type: 'weekDirectorRequested'; week: number; input: WeekDirectorInput }
  /** A week closed: its results were validated, applied, and saved before being shown (#570, #571). */
  | { type: 'weekClosed'; week: number; result: WeekResult }
  /** The player dismissed the week's results screen (#570). */
  | { type: 'weekResultsDismissed'; week: number }
  /** The band-name prompt opened (`nameBand` effect or clicking the feed banner, schema 1.50). */
  | { type: 'bandNamePrompted' }
  /** A `prompt` opened (schema 1.73): its question and the options offered, in order; `spoken` when its only option makes it a line of the cat's, which a click anywhere ends. */
  | { type: 'prompted'; text: string; options: string[]; spoken?: true }
  /** The player picked option `option` of the `prompt`, which closed. */
  | { type: 'answered'; option: number }
  /** The player named (or renamed) the band (schema 1.50). */
  | { type: 'bandNamed'; name: string }
  /** The player closed the band-name prompt without saving (schema 1.50). */
  | { type: 'bandNameCancelled' }
  /** The compact in-world musician recruitment card opened for `character` in Greenroom Park. */
  | { type: 'recruitCardOpened'; character: string }
  /** The interactive Band Lineup / Stage Rearrangement overlay opened. */
  | { type: 'bandLineupOpened' }
  /** The interactive Band Lineup / Stage Rearrangement overlay closed. */
  | { type: 'bandLineupClosed' }
  /** A performer moved to a new stage slot (optionally swapping with another performer). */
  | { type: 'bandPositionChanged'; member: string; slot: StageSlot; swapped?: string }
  /** A band member couldn't take an instrument on the lineup board (doesn't play it or story-gated). */
  | { type: 'bandInstrumentRejected'; character: string; instrument: string; reason: string }
  /** A `connect` string board opened (schema 1.66). */
  | { type: 'stringsShown' }
  /** String tied between two pins a link names: it stays. */
  | { type: 'stringTied'; a: string; b: string; /** On a deduction board, the card both photos prove (schema 1.81), once none of its photos is missing. */ proves?: string }
  /** String tied between two pins no link names: it snaps and falls. On a `check: "end"` board, every string snaps when the last one is tied and they are not all right. */
  | { type: 'stringSnapped'; a: string; b: string }
  /** On a `check: "end"` board (schema 1.69), a string taken off a pin to tie that pin elsewhere. */
  | { type: 'stringUntied'; a: string; b: string }
  /** The board's last link was tied. */
  | { type: 'stringsSolved' }
  /**
   * A deduction board's story is asked for (schema 1.74): who tells it, each photo's name with the
   * words of the card its string runs to, and whether every string is right.
   */
  | ({ type: 'storyRequested' } & StoryAsk)
  /** The deduction board's story, told: its teller's lines and whether the strings were right. */
  | { type: 'storyTold'; by: string; lines: string[]; right: boolean }
  /** The string board closed, solved or not. */
  | { type: 'stringsClosed'; solved: boolean }
  /** The player heard a stranger's name (schema 1.65, domain/names.ts): it is called by its name from now on. */
  | { type: 'named'; character: string }
  /** State worth persisting changed. */
  | { type: 'saved' };

/**
 * A deduction board's story, asked of the AI (schema 1.74, POST /board/story): its teller's name,
 * the groups of photos its strings make, by name, and whether all are right (only then each group's card).
 */
export interface StoryAsk {
  by: string;
  /** Each group of photos the strings tie together, by name, with its card's words only when every group is right. */
  groups: { photos: string[]; conclusion?: string }[];
  right: boolean;
}
