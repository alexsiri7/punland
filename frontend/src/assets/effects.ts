import { type Content, type Effect, goalTree, type Reaction } from '../domain';

/**
 * Every effect in the content, with the file and field it is in, for the checks of what effects
 * name in the model files (validate.ts).
 */

/** Calls `fn` with each effect of the list at `at`, and each effect nested in one, with its field. */
export function eachEffect(list: readonly Effect[] | undefined, at: string, fn: (effect: Effect, field: string) => void): void {
  list?.forEach((effect, i) => {
    const field = `${at}[${i}]`;
    fn(effect, field);
    if ('compose' in effect) eachEffect(effect.onWritten, `${field}.onWritten`, fn);
    if ('connect' in effect) eachEffect(effect.onSolved, `${field}.onSolved`, fn);
    if ('prompt' in effect) {
      effect.options.forEach((option, j) => eachEffect(option.effects, `${field}.options[${j}].effects`, fn));
    }
  });
}

/** Calls `fn` with each effect outside the room files, where the room it plays in isn't known. */
export function eachNonRoomEffect(content: Content, fn: (effect: Effect, file: string, field: string) => void): void {
  const effects = (list: readonly Effect[] | undefined, file: string, at: string) =>
    eachEffect(list, at, (effect, field) => fn(effect, file, field));
  const reactions = (list: readonly Reaction[] | undefined, file: string, at: string) =>
    list?.forEach((reaction, i) => effects(reaction.effects, file, `${at}[${i}].effects`));

  for (const [id, conversation] of Object.entries(content.conversations)) {
    const file = `content/conversations/${id}.json`;
    for (const node of Object.values(conversation.nodes)) {
      const at = `nodes[id=${node.id}]`;
      if (node.type === 'action') effects(node.effects, file, `${at}.effects`);
      else if (node.type === 'improv') {
        node.outcomes?.forEach((outcome, i) => effects(outcome.effects, file, `${at}.outcomes[${i}].effects`));
        effects(node.fallback?.effects, file, `${at}.fallback.effects`);
      }
    }
  }

  const items = 'content/items.json';
  for (const [id, item] of Object.entries(content.items)) {
    item.uses?.forEach((use, i) => effects(use.effects, items, `items.${id}.uses[${i}].effects`));
    reactions(item.onUse, items, `items.${id}.onUse`);
  }

  const characters = 'content/characters.json';
  for (const character of Object.values(content.characters)) {
    const at = `characters[id=${character.id}]`;
    character.triggers?.forEach((trigger) => reactions(trigger.onFire, characters, `${at}.triggers[id=${trigger.id}].onFire`));
    character.deals?.forEach((deal) => {
      effects(deal.reveal?.effects, characters, `${at}.deals[id=${deal.id}].reveal.effects`);
      effects(deal.gives.effects, characters, `${at}.deals[id=${deal.id}].gives.effects`);
    });
    effects(character.onQuit, characters, `${at}.onQuit`);
  }

  for (const item of Object.values(content.knowledge)) {
    effects(item.effects, 'content/knowledge.json', `knowledge[id=${item.id}].effects`);
  }
  for (const world of content.worlds) reactions(world.press, 'content/worlds.json', `worlds[id=${world.id}].press`);
  for (const watch of content.watches) effects(watch.effects, 'content/watches.json', `watches[id=${watch.id}].effects`);

  const acts = 'content/acts.json';
  for (const act of content.acts) {
    effects(act.onStart, acts, `acts[id=${act.id}].onStart`);
    for (const { goal } of goalTree(act)) reactions(goal.onReach, acts, `acts[id=${act.id}].goals[id=${goal.id}].onReach`);
  }

  const weeks = 'content/weeks.json';
  const day = content.weeks?.day;
  reactions(content.weeks?.onClose, weeks, 'onClose');
  reactions(day?.onEnd, weeks, 'day.onEnd');
  reactions(day?.onMorning, weeks, 'day.onMorning');
  reactions(day?.startWith, weeks, 'day.startWith');
  reactions(day?.eve?.onArrive, weeks, 'day.eve.onArrive');
}
