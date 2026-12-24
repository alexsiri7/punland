import { loadContent } from '../../../src/content';
import type { Content } from '../../../src/domain';
import { files } from './content';

// A small game for the tests of written chats and the dev tools: characters with triggers, a fact
// and a question answered with lines said by themselves, a map with places a flag shows, acts by
// number with nested goals, and a band. Its words are its own, so the story can change without it.

const copy = structuredClone(files);

copy['content/stats.json'].stats.push(
  { id: 'renown', name: 'Renown', sumOf: ['fame', 'skill'] },
  { id: 'musicians', name: 'Musicians', start: 0 },
);

Object.assign(copy['content/items.json'].items, {
  map: { name: 'Map', noUse: 'Not the map.' },
  milk: { name: 'Glass of milk', noUse: 'Not the milk.' },
  manual: { name: 'Amp manual', noUse: 'Not the manual.' },
  pumpkin: { name: 'Pumpkin', noUse: 'Not the pumpkin.' },
});

copy['content/acts.json'].acts = [
  {
    id: '1',
    name: 'Act 1: The open mic',
    goals: [
      { id: 'guitar', name: 'Fix the guitar' },
      { id: 'find-stage', name: 'Find a stage', ask: 'Where do people play around here?' },
      {
        id: 'open-mic',
        name: 'Play the open mic',
        goals: [
          {
            id: 'slot',
            name: 'Get a slot',
            hidden: true,
            goals: [
              { id: 'meet-regulars', name: 'Meet the regulars', opens: ['win-bartender', 'win-busker'] },
              { id: 'win-bartender', name: 'Win the bartender over', hidden: true },
              { id: 'win-busker', name: 'Win the busker over', hidden: true },
            ],
          },
        ],
      },
    ],
    next: [{ act: '2' }],
  },
  { id: '2', name: 'Act 2: The band', goals: [{ id: 'gig', name: 'Play a gig' }], next: [{ act: '3' }] },
  { id: '3', name: 'Act 3: The tour', goals: [{ id: 'tour', name: 'Go on tour' }] },
];

const [bartender, busker] = copy['content/characters.json'].characters;
Object.assign(bartender, {
  knows: ['milk-frothy'],
  triggers: [
    {
      id: 'serve-milk',
      condition: 'the cat has ordered a milk, and you pour him one',
      when: [{ not: { flag: 'milk-served' } }],
      onFire: [{ effects: [{ give: 'milk' }, { set: 'milk-served', to: true }] }],
      line: 'One milk, cold as the cellar.',
    },
    {
      id: 'milk-for-omelette',
      condition: 'the cat has ordered another milk, for the omelette',
      when: [{ flag: 'milk-served' }],
      onFire: [{ effects: [{ give: 'milk' }] }],
      line: 'Another one? Mind the eggs.',
    },
  ],
});
Object.assign(busker, { plays: [{ instrument: 'bass', skill: 3 }, { instrument: 'drums', skill: 1 }] });
copy['content/characters.json'].characters.push(
  { id: 'cop', name: 'Cop', model: 'character/cop', knows: ['pub-place'] },
  { id: 'drummer', name: 'Drummer', model: 'character/busker', plays: [{ instrument: 'drums', skill: 4 }] },
);
copy['content/instruments.json'] = { instruments: [{ id: 'bass', name: 'Bass' }, { id: 'drums', name: 'Drums' }] };

copy['content/knowledge.json'] = {
  questions: [
    {
      id: 'where-stage',
      text: 'Can you show me the stage on my map?',
      opensWhen: [{ has: 'map' }],
      closesWhen: [{ flag: 'pub-marked' }],
    },
    { id: 'why-frothy', text: 'Why is the milk frothy?', opensWhen: [{ flag: 'milk-served' }] },
  ],
  knowledge: [
    {
      id: 'pub-place',
      answers: ['where-stage'],
      fact: 'The stage is in the pub, and you mark it on his map.',
      line: 'Give it here. The pub, there.',
      common: false,
      effects: [
        { set: 'pub-marked', to: true },
        { say: 'Thanks! Now I know the way.' },
        { say: 'Off you go then, son.', by: 'cop' },
      ],
    },
    {
      id: 'milk-frothy',
      answers: ['why-frothy'],
      fact: 'The milk is frothy because you shake it.',
      line: 'It is all in the wrist.',
      common: false,
    },
  ],
};

const { walkable, start } = copy['content/rooms/street.json'];
const look = (say: string) => [{ verb: 'look', effects: [{ say }] }];
copy['content/rooms/street.json'].hotspots.push(
  {
    id: 'cop',
    name: 'Cop',
    verb: 'Talk to',
    target: { entity: 'cop', at: { x: 800, y: 520 } },
    walkTo: { x: 760, y: 550 },
    interactions: [
      { verb: 'talk', effects: [{ say: "Hi, I'm {protagonist}, and I play guitar!", to: 'cop' }, { talk: 'cop' }] },
    ],
  },
  {
    id: 'case',
    name: 'Guitar case',
    verb: 'Look in',
    target: { node: 'case' },
    walkTo: { x: 600, y: 550 },
    interactions: [
      { verb: 'look', when: [{ act: '1' }], effects: [{ give: 'manual' }] },
      { verb: 'look', when: [{ act: '3' }], effects: [{ give: 'pumpkin' }] },
      ...look('Empty.'),
    ],
  },
);
const pin = (id: string, name: string, x: number, flag?: string) => ({
  id,
  name,
  verb: 'Go to',
  target: { node: id },
  walkTo: { x, y: 550 },
  interactions: [{ verb: 'go', effects: [{ goTo: 'street' }] }],
  ...(flag !== undefined && { presentWhen: [{ flag }] }),
});
copy['content/rooms/map.json'] = {
  model: 'scene/map',
  world: 'street',
  label: 'MAP',
  place: { verb: 'Reading', name: 'the map' },
  hint: '',
  start,
  walkable,
  hotspots: [
    pin('station', 'Station', 100),
    pin('pub', 'The pub', 300, 'pub-marked'),
    pin('market', 'The market', 500, 'market-marked'),
  ],
};

copy['content/weeks.json'] = {
  actions: 6,
  unit: 'days',
  show: { room: 'street', hotspot: 'sign' },
  from: { act: '2' },
  onClose: [{ effects: [{ changeStat: 'skill', by: 1 }] }],
};

/** The game's files, by their path as loadContent takes them. */
export const chatFiles: Record<string, any> = copy;

/** The game, its own each time, for tests that fix its lines in place. */
export const chatGame = (): Content => loadContent(structuredClone(chatFiles));
