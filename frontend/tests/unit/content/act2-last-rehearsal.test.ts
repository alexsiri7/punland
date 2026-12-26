// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import chats from '../../../src/content/chats.json';
import { newGame, type Condition, type GameState } from '../../../src/domain';
import { allHold, apply, type Command, type GameEvent } from '../../../src/rules';

// A dev-site report, 2026-12-26: after the row with the Song Master, Paws goes home and rehearses in
// front of the CCTV, and only then on to the prime slot. That tape is his alibi in Act 3.
const content = loadContent();

function play(state: GameState, ...commands: Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  const run = (command: Command) => {
    const step = apply(content, state, command);
    state = step.state;
    events.push(...step.events);
  };
  for (const command of commands) {
    run(command);
    for (let i = 0; i < 2000 && (state.walk !== null || state.cue !== null || state.saying !== null); i++) run({ type: 'tick', dtMs: 200 });
  }
  return { state, events };
}
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
const shown = (state: GameState, goal: string) => allHold(content, state, [{ shown: goal } as unknown as Condition]);
const into = (state: GameState, room: string): GameState => ({ ...state, room, at: { ...content.rooms[room]!.start } });

const fresh = newGame(content);
const booked: GameState = {
  ...fresh,
  act: '2',
  cue: null,
  goals: ['help-close', 'recruit-one', 'make-page', 'name-band', 'write-song', 'record-rehearsal', 'top-charts', 'prime-slot'],
  addedGoals: ['star-act2', 'prime-slot', 'see-song-master'],
  flags: { 'room-rented': true, 'dog-sang-first': true, 'song-lesson': true, 'prime-slot-booked': true, 'band-name-asked': true },
};

/** Out on the High Street after the row, with the monitor at home or still to find. */
function afterTheRow(flags: GameState['flags']): GameState {
  const { state } = play(into({ ...booked, flags: { ...booked.flags, ...flags } }, 'high-street'), activate('flat-door'));
  expect(state.goals).toContain('see-song-master');
  expect(state.room).toBe('high-street');
  return state;
}

describe('The last rehearsal before the prime slot', () => {
  it('comes between the row with the Song Master and the stage', () => {
    const row = afterTheRow({ 'cctv-installed': true, 'rehearsal-video-recorded': true });
    expect(shown(row, 'rehearse-home')).toBe(true);
    expect(shown(row, 'go-on')).toBe(false);

    const steps = play(into(row, 'opening'), activate('stairs')).state;
    expect(steps.room).toBe('opening');
    expect(steps.goals).not.toContain('go-on');
    expect(play(into(row, 'pub'), activate('stairs')).state.room).toBe('pub');

    const home = play(into(row, 'paws-room'), activate('cctv-monitor-loop-act2')).state;
    expect(home.goals).toContain('rehearse-home');
    expect(shown(home, 'go-on')).toBe(true);
    // Which ending he gets was settled by the weeks before, so this run-through scores nothing.
    expect(home.stats).toEqual(row.stats);
    // Nor does playing the tape again, however often.
    const again = play(home, activate('cctv-monitor-loop-act2'), activate('cctv-monitor-loop-act2')).state;
    expect(again.stats).toEqual(row.stats);

    const night = play(into(home, 'opening'), activate('stairs')).state;
    expect([...night.goals, ...(night.pastGoals ?? [])]).toContain('go-on');
  });

  it('can still find and plug in the monitor when no tape was ever made', () => {
    const row = afterTheRow({});
    const lifted = play(into(row, 'security-room'), activate('paws-monitor')).state;
    const home = play(into(lifted, 'paws-room'), { type: 'select', item: 'cctv-monitor' }, activate('cctv-camera'), activate('cctv-monitor-live')).state;
    expect(home.goals).toContain('rehearse-home');
    expect(home.flags['rehearsal-video-recorded']).toBe(true);
  });

  it('catches up a game saved after the row, before there was a last rehearsal', () => {
    const row = afterTheRow({ 'cctv-installed': true, 'rehearsal-video-recorded': true });
    const old = { ...row, addedGoals: [...row.addedGoals.filter((g) => g !== 'rehearse-home'), 'go-on'] };
    expect(shown(play(into(old, 'opening'), activate('stairs')).state, 'rehearse-home')).toBe(true);
    expect(shown(play(into(old, 'pub'), activate('stairs')).state, 'rehearse-home')).toBe(true);
    // Saved down in the Holding Pen already: the stage waits too, with a band or without one.
    for (const band of [[], [{ character: 'elvis-parsley', instrument: 'vocals' }]]) {
      const stage = play(into({ ...old, band }, 'holding-pen'), activate('stage')).state;
      expect(stage.room).toBe('holding-pen');
      expect(stage.goals).not.toContain('go-on');
      expect(shown(stage, 'rehearse-home')).toBe(true);
    }
    expect(play(into(old, 'paws-room'), activate('cctv-monitor-loop-act2')).state.goals).toContain('rehearse-home');
  });

  it('has Nina send him to the stage only once he has rehearsed', () => {
    const row = afterTheRow({ 'cctv-installed': true });
    const told = (state: GameState) =>
      content.characters['bartender']!.briefs!.filter((b) => allHold(content, state, b.when ?? [])).map((b) => b.text).join(' ');
    expect(told(row)).toContain("Don't send him downstairs yet");
    expect(told(row)).not.toContain('get on that stage');
    const home = play(into(row, 'paws-room'), activate('cctv-monitor-live')).state;
    expect(told(home)).toContain('get on that stage');
    expect(told(home)).not.toContain("Don't send him downstairs yet");
  });

  it('has Nina say the same with Character AI set to Offline', () => {
    const row = afterTheRow({ 'cctv-installed': true });
    const holds = (state: GameState, when: unknown) => allHold(content, state, (when ?? []) as Condition[]);
    // Every reply her written chats hold for him now, as an offline player can pick them.
    const replies = (state: GameState) =>
      (chats.chats.bartender as { when?: unknown; topics: { reply: string; when?: unknown }[] }[])
        .filter((stage) => holds(state, stage.when))
        .flatMap((stage) => stage.topics.filter((topic) => holds(state, topic.when)).map((topic) => topic.reply))
        .join(' ');
    expect(replies(row)).toContain('save it for the song');
    expect(replies(row)).not.toContain('get on that stage');
    const home = play(into(row, 'paws-room'), activate('cctv-monitor-live')).state;
    expect(replies(home)).toContain('get on that stage');
  });
});
