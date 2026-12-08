// Backend (FastAPI on Railway) base URL. VITE_API_BASE overrides it at build
// time; otherwise the Vite dev server talks to a local backend and every
// build (production, Pages previews, the native app, and the e2e build served
// from localhost) talks to the production API. A new API origin also needs a
// connect-src change in public/_headers.
export const PROD_API = 'https://punland-api.interstellarai.net';

export interface ApiBaseOptions {
  app?: boolean;
  dev?: boolean;
  envBase?: string | undefined;
  host?: string;
}

export function apiBase(options: ApiBaseOptions = {}): string {
  const fromEnv = 'envBase' in options ? options.envBase : (import.meta.env.VITE_API_BASE as string | undefined);
  if (fromEnv) return fromEnv.replace(/\/$/, '');
  if (options.app ?? __APP__) return PROD_API;
  const host = options.host ?? globalThis.location?.hostname ?? '';
  if ((options.dev ?? import.meta.env.DEV) && (host === 'localhost' || host === '127.0.0.1')) {
    return 'http://localhost:8000';
  }
  return PROD_API;
}

export interface Health {
  status: string;
  version?: string;
}

export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const res = await fetch(`${apiBase()}/health`, { signal: signal ?? null });
  if (!res.ok) throw new Error(`health check failed: ${res.status}`);
  return (await res.json()) as Health;
}
