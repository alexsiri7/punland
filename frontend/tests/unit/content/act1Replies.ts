/**
 * The replies that carry Act 1's written chats to what they are for, by target node id, for the
 * tests that play them (tests/unit/support/chat.ts, `chooseNext`). Each starts at the chat's first
 * replies, but MAP_MARKED, which starts as the map is handed to the cop.
 */
export const ACT1_REPLIES = {
  /** The cop draws The Three Crows on the map: marked, and the chat over, with nothing for the player to pick. */
  mapMarked: [] as readonly string[],
  /** Any crow: how playing downstairs works, and why it is up to them, back at the first replies. */
  crowsRules: ['rules-you-ask-us', 'why-foment-the-arts'],
  /** Any crow: what each of the three wants for its yes, back at the first replies. */
  crowsNeeds: ['needs-working-guitar', 'vouch-sheryl-left'],
  /** Bob Marrow marks City Hall on the map, the cat without a guitar that plays; back at the first replies. */
  buskPermit: ['if-city-hall-unmarked', 'permit-from-city-hall', 'start'],
  /** The Mayor only vouches for residents, back at the first replies. */
  mayorNeedsKey: ['standing-a-while', 'do-you-live-here', 'add-goal-get-address'],
  /** The Mayor's seal for the key to his room, and the chat over. */
  mayorSeal: ['key-gutter-lane'],
  /** Mr P. Ano takes the broken guitar in, and the chat is over. */
  leaveGuitar: ['repair-lay-her-down'],
  /** Mr P. Ano strings the guitar with the Mayor's hair, back at the first replies. */
  stringGuitar: ['hair-who-is-the-maker'],
  /** Paid his twenty, the cat's own or the chef's, he hands the guitar back, and the chat is over. */
  payOwn: ['if-has-twenty'],
  payChef: ['if-has-twenty'],
} as const;
