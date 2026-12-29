import {
  ANSWER_PREFIX,
  type Command,
  type Content,
  type FloorPoint,
  type GameEvent,
  type GameState,
  type Goal,
  type Hotspot,
  type BandStatus,
  type MemberMood,
  type Offer,
  type Question,
  toSave,
  type World,
} from '../domain';
import {
  answers,
  apply,
  closedQuestions,
  helpsWith,
  helpsHere,
  isPresent,
  stealsFrom,
  isUnlocked,
  bandStatusOf,
  memberMoodOf,
  news,
  offers,
  openGoals,
  openQuestions,
  referredTo,
  rankingsOf,
  toldKnowledge,
} from '../rules';
import type { News } from '../presentation/session';
import type { SaveStore } from '../services/save';

export type Listener = (event: GameEvent) => void;
/** Told of each command once applied, with all the events it made and the state before it (app/telemetry.ts). */
export type CommandListener = (command: Command, events: readonly GameEvent[], before: GameState) => void;

/**
 * The one stateful object (docs/ARCHITECTURE.md, section 4): it holds the game state, which
 * only the rules change, one command at a time. Each event goes to every listener once the
 * command is applied, so `state` is already the new state; a `saved` event also saves it, or once
 * what plays by itself is over: effects that wait on time (`cue`) are in no save, so what is before
 * a wait is not saved without what comes after it. One that waits for the player (a question, a
 * chart, a board) is saved as it stands.
 */
export class GameSession {
  private readonly listeners = new Set<Listener>();
  private readonly commandListeners = new Set<CommandListener>();

  private readonly pauseListeners = new Set<(paused: boolean) => void>();
  private held = false;
  private replays = false;
  /** Whether a save waits for the effects that are playing to end. */
  private unsaved = false;

  constructor(
    readonly content: Content,
    private current: GameState,
    private readonly store: Pick<SaveStore, 'save'>,
    private readonly now: () => Date = () => new Date(),
  ) {}

  get state(): GameState {
    return this.current;
  }

  /**
   * Where the character of a hotspot is now on its rounds (app/patrol.ts), or where it will meet
   * the player (walking, or running with `run`), or null: an `activate` of it is sent `near` there.
   */
  locate: (hotspot: string, run?: boolean) => FloorPoint | null = () => null;

  /**
   * Live positions (room units) of other moving characters currently in the room (app/patrol.ts),
   * omitting `except`, so `activate` picks an unobstructed talking spot clear of passersby.
   */
  bystanders: (except: string) => FloorPoint[] = () => [];

  /** Whether the game is held still (dev mode's step back, app/rewind.ts): no frame's tick is sent meanwhile. */
  get paused(): boolean {
    return this.held;
  }

  /** Whether what the listeners hear now is a replay of what they heard before (`replay`). */
  get replaying(): boolean {
    return this.replays;
  }

  /** Holds the game still, or lets it go on. */
  pause(on: boolean): void {
    if (this.held === on) return;
    this.held = on;
    for (const listener of [...this.pauseListeners]) listener(on);
  }

  onPause(listener: (paused: boolean) => void): () => void {
    this.pauseListeners.add(listener);
    return () => {
      this.pauseListeners.delete(listener);
    };
  }

  /**
   * Goes back to states the game was in: `run` gets a `play` that makes a state the current one and
   * tells the listeners the events that led to it. Nothing is saved, and commands are refused until
   * it is done.
   */
  async replay(run: (play: (state: GameState, events: readonly GameEvent[]) => void) => Promise<void>): Promise<void> {
    this.replays = true;
    try {
      await run((state, events) => {
        this.current = state;
        for (const event of events) for (const listener of this.listeners) listener(event);
      });
    } finally {
      this.replays = false;
    }
  }

  dispatch(command: Command): readonly GameEvent[] {
    if (this.replays) return [];
    // Anything the player does but going on to the next line lets a held game go on.
    if (this.held && command.type !== 'tick' && command.type !== 'skip') this.pause(false);
    if (command.type === 'activate') {
      const near = command.near === undefined ? this.locate(command.hotspot, command.run) : null;
      const bystanders = command.bystanders === undefined ? this.bystanders(command.hotspot) : [];
      if (near || bystanders.length > 0) {
        command = {
          ...command,
          ...(near && { near }),
          ...(bystanders.length > 0 && { bystanders }),
        };
      }
    }
    const before = this.current;
    const { state, events } = apply(this.content, this.current, command);
    this.current = state;
    for (const event of events) {
      if (event.type === 'saved' && state.cue === null) this.save();
      else if (event.type === 'saved') this.unsaved = true;
      for (const listener of this.listeners) listener(event);
    }
    if (this.unsaved && this.current.cue === null) this.save();
    for (const listener of this.commandListeners) listener(command, events, before);
    return events;
  }

  /** Each command once applied, with its events; returns the unsubscribe. */
  watchCommands(listener: CommandListener): () => void {
    this.commandListeners.add(listener);
    return () => {
      this.commandListeners.delete(listener);
    };
  }

  /** Returns the unsubscribe. */
  subscribe(listener: Listener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  /** What the game's own buttons offer with a character, now or in another state (`at`). */
  offers(character: string, at: GameState = this.current): Offer[] {
    return offers(this.content, at, character);
  }

  openQuestions(): Question[] {
    return openQuestions(this.content, this.current);
  }

  referredTo(question: string): string[] {
    return referredTo(this.content, this.current, question);
  }

  closedQuestions(): Question[] {
    return closedQuestions(this.content, this.current);
  }

  openGoals(): Goal[] {
    return openGoals(this.content, this.current);
  }

  helpsWith(character: string): string[] {
    return helpsWith(this.content, this.current, character);
  }

  helpsHere(): string[] {
    return helpsHere(this.content, this.current);
  }

  answersFor(character: string): string[] {
    return answers(this.content, this.current, character).map((t) => t.id.slice(ANSWER_PREFIX.length));
  }

  toldTo(character: string): string[] {
    return toldKnowledge(this.content, this.current, character);
  }

  rankings(): Record<string, string[]> {
    return rankingsOf(this.content, this.current);
  }

  memberMood(character: string): MemberMood {
    return memberMoodOf(this.content, this.current, character).mood;
  }

  bandStatus(): BandStatus {
    return bandStatusOf(this.content, this.current);
  }

  isPresent(hotspot: Hotspot): boolean {
    return isPresent(this.content, this.current, hotspot);
  }

  /** Whether clicking the hotspot now would pick its character's pocket (rules `stealsFrom`). */
  stealsFrom(hotspot: string): boolean {
    return stealsFrom(this.content, this.current, hotspot);
  }

  isUnlocked(world: World): boolean {
    return isUnlocked(this.content, this.current, world);
  }

  news(): News {
    return news(this.content, this.current);
  }

  /** Saves the state now, stamped with the time: the rules read no clock. */
  save(): void {
    this.unsaved = false;
    void this.store.save({ ...toSave(this.current, this.content), savedAt: this.now().toISOString() });
  }
}
