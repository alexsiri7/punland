/**
 * The replies that carry Act 1's written chats to what they are for, by target node id, for the
 * tests that play them (tests/unit/support/chat.ts, `chooseNext`). Each starts at the chat's first
 * replies, but MAP_MARKED, which starts as the map is handed to the cop.
 */
export const ACT1_REPLIES = {
  /** The cop draws The Three Crows on the map: marked, and the chat over. */
  mapMarked: ['has-map-2', 'has-map-3'],
  /** Any crow: how playing downstairs works, back at the first replies. */
  crowsRules: ['fm-1', 'fm-2', 'fm-4', 'fm-10', 'fm-11'],
  /** What each crow wants for its yes, back at the first replies. */
  askSheryl: ['ask-sheryl-branch', 'ask-sheryl-2', 'ask-sheryl-3', 'start'],
  askEdgar: ['ask-edgar-branch', 'ask-edgar-2', 'ask-edgar-3', 'ask-edgar-4'],
  askRussell: ['ask-russell-branch', 'ask-russell-2', 'ask-russell-3', 'ask-russell-6'],
  /** Bob Marrow marks City Hall on the map, the cat without a guitar that plays; back at the first replies. */
  buskPermit: ['busk-ask', 'busk-permit-2', 'busk-permit-5', 'busk-permit-6', 'start'],
  /** The Mayor only vouches for residents, back at the first replies. */
  mayorNeedsKey: ['m-stand-1', 'm-stand-3', 'm-stand-4', 'a-add-address'],
  /** The Mayor's seal for the key to his room, and the chat over. */
  mayorSeal: ['m-key-1', 'm-key-2', 'm-key-3', 'm-key-4'],
  /** Mr P. Ano takes the broken guitar in, and the chat is over. */
  leaveGuitar: ['p-take-1', 'p-take-2', 'p-take-3', 'p-take-4'],
  /** Mr P. Ano strings the guitar with the Mayor's hair, back at the first replies. */
  stringGuitar: ['p-string-1', 'p-string-2', 'p-string-3', 'p-string-4'],
  /** Paid his twenty, the cat's own or the chef's, he hands the guitar back, and the chat is over. */
  payOwn: ['p-pay-branch', 'p-pay-own-2'],
  payChef: ['p-pay-branch', 'p-pay-chef-2'],
} as const;
