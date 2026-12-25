import type { CapacitorConfig } from '@capacitor/cli';

/**
 * WebView hostname for the dev Android app, so its origin (https://punland-dev-app.interstellarai.net) is a dev
 * origin of the API: it must match the backend's config.py. It needs no DNS record, and must never be a
 * host the app calls, because the WebView answers requests to it with the app's own files.
 */
export const DEV_APP_HOSTNAME = 'punland-dev-app.interstellarai.net';

export function capacitorConfig(env: NodeJS.ProcessEnv = process.env): CapacitorConfig {
  const dev = env.PUNLAND_APP_DEV === '1';
  return {
    appId: dev ? 'net.interstellarai.punland.dev' : 'net.interstellarai.punland',
    appName: dev ? 'Punland Dev' : 'Punland',
    webDir: 'dist',
    server: {
      androidScheme: 'https',
      ...(dev ? { hostname: DEV_APP_HOSTNAME } : {}),
    },
    plugins: {
      SocialLogin: {
        providers: {
          google: true,
          facebook: false,
          apple: false,
          twitter: false,
        },
      },
    },
  };
}

export default capacitorConfig();
