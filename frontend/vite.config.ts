import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { constants, gzipSync } from 'node:zlib';
import { type Plugin } from 'vite';
import { defineConfig } from 'vitest/config';

/** Annie, which the dev site reads a game from (src/app/annie.ts). */
const ANNIE_ORIGIN = 'https://annie.interstellarai.net';

/**
 * Where WebLLM (the dev toggle's and the AI lab's WebGPU Gemma, services/providerWebGpu.ts) fetches
 * a model: its weights and tokenizer from Hugging Face, which redirects the large files to its CDN
 * and Xet storage (*.hf.co), and its compiled WebGPU library from GitHub's raw files.
 */
export const WEBLLM_ORIGINS = [
  'https://huggingface.co',
  'https://*.huggingface.co',
  'https://*.hf.co',
  'https://raw.githubusercontent.com',
] as const;

/** The policy's line in _headers: its name, then the policy. */
const CSP_LINE = /^(\s+Content-Security-Policy: )(.*)$/m;

/** `policy` with `sources` added to `directive`, which it must have. */
function widen(policy: string, directive: string, sources: readonly string[]): string {
  const directives = policy.split('; ');
  const at = directives.findIndex((d) => d.startsWith(`${directive} `));
  if (at < 0) throw new Error(`the Content-Security-Policy has no ${directive} to widen`);
  directives[at] += ` ${sources.join(' ')}`;
  return directives.join('; ');
}

/** `policy` with what the dev-only WebGPU model needs: its downloads, and compiling its WebAssembly runtime. */
function allowWebLlm(policy: string): string {
  return widen(widen(policy, 'connect-src', WEBLLM_ORIGINS), 'script-src', ["'wasm-unsafe-eval'"]);
}

/**
 * Lets the dev site, and only it, reach Annie and run the dev-only WebGPU model: dist/_headers gains
 * Annie and WebLLM's origins in connect-src, and 'wasm-unsafe-eval' in script-src (WebLLM compiles
 * its WebAssembly runtime), when this build is the dev site (the Cloudflare Pages project
 * punland-dev, built from main with PUNLAND_DEV_SITE=1), or no Pages build at all (CI and local, so
 * the e2e tests can play from Annie). Production and every branch preview keep the CSP as written in
 * public/_headers.
 */
export function devSiteCsp(env: NodeJS.ProcessEnv = process.env): Plugin {
  return {
    name: 'dev-site-csp',
    apply: 'build',
    writeBundle(options) {
      if (env.PUNLAND_APP === '1' || (env.CF_PAGES === '1' && env.PUNLAND_DEV_SITE !== '1')) return;
      const file = join(options.dir ?? 'dist', '_headers');
      const headers = readFileSync(file, 'utf8');
      if (!CSP_LINE.test(headers)) throw new Error('dist/_headers has no Content-Security-Policy to widen');
      writeFileSync(
        file,
        headers.replace(
          CSP_LINE,
          (_line, name: string, policy: string) => name + allowWebLlm(widen(policy, 'connect-src', [ANNIE_ORIGIN])),
        ),
      );
    },
  };
}

/**
 * Gives the Android app the web build's CSP: Capacitor serves dist/ from inside the app and ignores
 * _headers, so an app build (PUNLAND_APP=1) carries the policy of public/_headers as a <meta> in
 * index.html. The dev app's also allows the dev-only WebGPU model. The <meta> goes first in <head>,
 * to govern all of the page, but the literal `<head>` must stay ahead of it: on an older WebView
 * Capacitor puts its bridge there as an inline script, which the policy would block if it came first.
 */
export function appCsp(env: NodeJS.ProcessEnv = process.env): Plugin {
  return {
    name: 'app-csp',
    apply: 'build',
    transformIndexHtml() {
      if (env.PUNLAND_APP !== '1') return;
      const web = CSP_LINE.exec(readFileSync(join(import.meta.dirname, 'public/_headers'), 'utf8'))?.[2];
      if (!web) throw new Error('public/_headers has no Content-Security-Policy for the app');
      // Browsers ignore frame-ancestors in a <meta>, with a console error.
      const policy = web
        .split('; ')
        .filter((d) => !d.startsWith('frame-ancestors '))
        .join('; ');
      return [
        {
          tag: 'meta',
          attrs: {
            'http-equiv': 'Content-Security-Policy',
            content: env.PUNLAND_APP_DEV === '1' ? allowWebLlm(policy) : policy,
          },
          injectTo: 'head-prepend',
        },
      ];
    },
  };
}

/**
 * Gzips the model files in dist/models/ in place: Cloudflare doesn't compress model/gltf-binary,
 * and a glb (float vertex data, no textures) is about a quarter of its size gzipped. The game
 * unzips a gzipped file itself (presentation/three3d/models.ts), so the URLs stay the same, for the
 * tests' routes too. Not with `Content-Encoding: gzip` in _headers: Pages then gzips the gzipped
 * file again under one Content-Encoding, and the browser gets gzip, not a glb. The files in public/
 * stay as they are, for the asset contract and the tests that read them.
 */
export function gzipModels(): Plugin {
  return {
    name: 'gzip-models',
    apply: 'build',
    writeBundle(options) {
      const root = join(options.dir ?? 'dist', 'models');
      let files: string[];
      try {
        files = readdirSync(root, { recursive: true, encoding: 'utf8' });
      } catch {
        return;
      }
      for (const file of files.filter((f) => f.endsWith('.glb'))) {
        const path = join(root, file);
        writeFileSync(path, gzipSync(readFileSync(path), { level: constants.Z_BEST_COMPRESSION }));
      }
    },
  };
}

/**
 * Compile-time flags for the build:
 * - PUNLAND_APP=1: the native Android app, playing the built-in game only (no Annie, no drafts).
 * - PUNLAND_APP=1 PUNLAND_APP_DEV=1: the dev Android app, still the built-in game only (no Annie),
 *   with dev-only tools on (__DRAFTS__: dev mode, Character AI toggle, ?ai-lab).
 * - PUNLAND_DEV_SITE=1: the dev site (Pages project punland-dev), live from Annie once connected.
 * - #draft= links play only off the production site, its branch previews, and the app: on the dev
 *   site, and in CI and local builds (no Pages build), where the e2e tests use them.
 */
export function buildFlags(env: NodeJS.ProcessEnv = process.env): {
  __APP__: boolean;
  __DEV_SITE__: boolean;
  __DRAFTS__: boolean;
} {
  if (env.PUNLAND_APP === '1') {
    return { __APP__: true, __DEV_SITE__: false, __DRAFTS__: env.PUNLAND_APP_DEV === '1' };
  }
  const devSite = env.PUNLAND_DEV_SITE === '1';
  return {
    __APP__: false,
    __DEV_SITE__: devSite,
    __DRAFTS__: env.CF_PAGES !== '1' || devSite,
  };
}

const flags = buildFlags();

export default defineConfig({
  plugins: [devSiteCsp(), appCsp(), gzipModels()],
  define: {
    __APP__: JSON.stringify(flags.__APP__),
    __DEV_SITE__: JSON.stringify(flags.__DEV_SITE__),
    __DRAFTS__: JSON.stringify(flags.__DRAFTS__),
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
