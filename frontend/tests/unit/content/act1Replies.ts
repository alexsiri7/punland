/**
 * The replies that carry Act 1's written chats to what they are for, by target node id, for the
 * tests that play them (tests/unit/support/chat.ts, `chooseNext`). Each starts at the chat's first
 * replies, but MAP_MARKED, which starts as the map is handed to the cop.
 */
export const ACT1_REPLIES = {
  /** The cop draws The Three Crows on the map: marked, and the chat over. */
  mapMarked: [] as readonly (string | null)[],
  /** Any crow: how playing downstairs works, back at the first replies. */
  crowsRules: ['fm-1', 'fm-10'],
  /** What each crow wants for its yes, back at the first replies. */
  askSheryl: ['ask-sheryl-branch', 'start'],
  askEdgar: ['ask-edgar-branch'],
  askRussell: ['ask-russell-branch'],
  /** Bob Marrow marks City Hall on the map, the cat without a guitar that plays; back at the first replies. */
  buskPermit: ['busk-ask', 'busk-permit-5', 'start'],
  /** The Mayor only vouches for residents, back at the first replies. */
  mayorNeedsKey: ['m-stand-1', 'm-stand-3', 'a-add-address'],
  /** The Mayor's seal for the key to his room, and the chat over. */
  mayorSeal: ['m-key-1'],
  /** Mr P. Ano takes the broken guitar in, and the chat is over. */
  leaveGuitar: ['p-take-1'],
  /** Mr P. Ano strings the guitar with the Mayor's hair, back at the first replies. */
  stringGuitar: ['p-string-1'],
  /** Paid his twenty, the cat's own or the chef's, he hands the guitar back, and the chat is over. */
  payOwn: ['p-pay-branch'],
  payChef: ['p-pay-branch'],
} as const;
