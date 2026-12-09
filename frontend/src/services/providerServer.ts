/**
 * Server dialogue provider (today's path: POST /dialogue/turn via Requesty on the backend).
 *
 * Implements `DialogueModelProvider` so the AI lab treats the server uniformly alongside
 * on-device providers, while calling the exact `/dialogue/turn` endpoint the live game uses.
 */

import type {
  DialogueModelProvider,
  ProviderAvailability,
  ProviderGenerateInput,
  ProviderGenerateResult,
} from './aiProvider';

export function createServerProvider(): DialogueModelProvider {
  return {
    id: 'server',
    name: 'Server (Requesty)',
    kind: 'server',
    async checkAvailability(): Promise<ProviderAvailability> {
      return { state: 'available', label: 'ready' };
    },
    async generate(_input: ProviderGenerateInput): Promise<ProviderGenerateResult> {
      throw new Error('Server provider turns run through AiLabApi.serverTurn (/dialogue/turn)');
    },
  };
}
