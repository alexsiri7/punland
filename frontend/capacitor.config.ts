import type { CapacitorConfig } from '@capacitor/cli';

/** WebView hostname for the dev Android app so its origin (https://dev.punland.app) is a dev origin. */
export const DEV_APP_HOSTNAME = 'dev.punland.app';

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
