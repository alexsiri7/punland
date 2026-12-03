import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { type Plugin } from 'vite';
import { defineConfig } from 'vitest/config';

/** Annie, which the dev site reads a game from (src/app/annie.ts). */
const ANNIE_ORIGIN = 'https://annie.interstellarai.net';

/**
 * Lets the dev site, and only it, reach Annie: dist/_headers gains Annie in connect-src when this
 * build is the dev site (the Cloudflare Pages project punland-dev, built from main with
 * PUNLAND_DEV_SITE=1), or no Pages build at all (CI and local, so the e2e tests can play from
 * Annie). Production and every branch preview keep the CSP as written in public/_headers.
 */
export function devSiteCsp(env: NodeJS.ProcessEnv = process.env): Plugin {
  return {
    name: 'dev-site-csp',
    apply: 'build',
    writeBundle(options) {
      if (env.CF_PAGES === '1' && env.PUNLAND_DEV_SITE !== '1') return;
      const file = join(options.dir ?? 'dist', '_headers');
      const headers = readFileSync(file, 'utf8');
      const widened = headers.replace(
        /^(\s+Content-Security-Policy:.*?connect-src [^;\n]*)/m,
        (directive: string) => `${directive} ${ANNIE_ORIGIN}`,
      );
      if (widened === headers) throw new Error('dist/_headers has no connect-src to widen');
      writeFileSync(file, widened);
    },
  };
}

export default defineConfig({
  plugins: [devSiteCsp()],
  // The dev site (Pages project punland-dev) plays the game live from Annie once connected (app/annie.ts).
  // #draft= links play only off the production site and its branch previews: on the dev site, and in
  // CI and local builds (no Pages build), where the e2e tests use them.
  define: {
    __DEV_SITE__: JSON.stringify(process.env.PUNLAND_DEV_SITE === '1'),
    __DRAFTS__: JSON.stringify(process.env.CF_PAGES !== '1' || process.env.PUNLAND_DEV_SITE === '1'),
  },
  build: {
    outDir: 'dist',
    // The 3D renderer's chunk (Three.js) is one big chunk; that is expected for a game.
    chunkSizeWarningLimit: 2000,
  },
  test: {
    environment: 'jsdom',
    include: ['tests/unit/**/*.test.ts'],
  },
});
