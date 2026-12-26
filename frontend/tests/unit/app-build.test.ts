import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { build } from 'vite';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { capacitorConfig } from '../../capacitor.config';
import { apiBase, PROD_API } from '../../src/services/api';
import config, { buildFlags, devSiteCsp, WEBLLM_ORIGINS } from '../../vite.config';

describe('app build flags', () => {
  it('sets __APP__ true and turns off dev site and drafts for PUNLAND_APP=1', () => {
    expect(buildFlags({ PUNLAND_APP: '1' })).toEqual({
      __APP__: true,
      __DEV_SITE__: false,
      __DRAFTS__: false,
    });
    // Even if PUNLAND_DEV_SITE is accidentally set alongside PUNLAND_APP=1, the app stays production-only.
    expect(buildFlags({ PUNLAND_APP: '1', PUNLAND_DEV_SITE: '1' })).toEqual({
      __APP__: true,
      __DEV_SITE__: false,
      __DRAFTS__: false,
    });
  });

  it('enables dev tools (__DRAFTS__) for the dev Android app build (PUNLAND_APP=1 PUNLAND_APP_DEV=1) without Annie', () => {
    expect(buildFlags({ PUNLAND_APP: '1', PUNLAND_APP_DEV: '1' })).toEqual({
      __APP__: true,
      __DEV_SITE__: false,
      __DRAFTS__: true,
    });
    // Dev app build still does not widen CSP for Annie.
    const dir = mkdtempSync(join(tmpdir(), 'punland-csp-devapp-'));
    try {
      const headers = "/*\n  Content-Security-Policy: default-src 'none'; connect-src 'self' https://punland-api.interstellarai.net\n";
      const file = join(dir, '_headers');
      writeFileSync(file, headers);
      const plugin = devSiteCsp({ PUNLAND_APP: '1', PUNLAND_APP_DEV: '1' });
      const writeBundle = typeof plugin.writeBundle === 'function' ? plugin.writeBundle : plugin.writeBundle?.handler;
      writeBundle?.call({} as never, { dir } as never, {} as never);
      expect(readFileSync(file, 'utf8')).toBe(headers);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it('gives the dev Android app its own applicationId, appName, and dev WebView hostname', () => {
    const prod = capacitorConfig({});
    expect(prod.appId).toBe('net.interstellarai.punland');
    expect(prod.appName).toBe('Punland');
    expect(prod.server?.androidScheme).toBe('https');
    expect(prod.server?.hostname).toBeUndefined();

    const dev = capacitorConfig({ PUNLAND_APP_DEV: '1' });
    expect(dev.appId).toBe('net.interstellarai.punland.dev');
    expect(dev.appName).toBe('Punland Dev');
    expect(dev.server?.androidScheme).toBe('https');
    // A dev origin in the backend's config.py: change both, or the API refuses the dev app's sign-ins.
    expect(dev.server?.hostname).toBe('punland-dev-app.interstellarai.net');
  });

  it('keeps existing web build flags unchanged when PUNLAND_APP is not set', () => {
    expect(buildFlags({})).toEqual({
      __APP__: false,
      __DEV_SITE__: false,
      __DRAFTS__: true,
    });
    expect(buildFlags({ CF_PAGES: '1' })).toEqual({
      __APP__: false,
      __DEV_SITE__: false,
      __DRAFTS__: false,
    });
    expect(buildFlags({ CF_PAGES: '1', PUNLAND_DEV_SITE: '1' })).toEqual({
      __APP__: false,
      __DEV_SITE__: true,
      __DRAFTS__: true,
    });
  });

  it('does not widen _headers CSP for Annie in the app build', () => {
    const dir = mkdtempSync(join(tmpdir(), 'punland-csp-'));
    try {
      const headers = "/*\n  Content-Security-Policy: default-src 'none'; connect-src 'self' https://punland-api.interstellarai.net\n";
      const file = join(dir, '_headers');
      writeFileSync(file, headers);
      const plugin = devSiteCsp({ PUNLAND_APP: '1' });
      const writeBundle = typeof plugin.writeBundle === 'function' ? plugin.writeBundle : plugin.writeBundle?.handler;
      writeBundle?.call({} as never, { dir } as never, {} as never);
      expect(readFileSync(file, 'utf8')).toBe(headers);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});

describe('dev site CSP for the device AI (#702)', () => {
  const PUBLIC_HEADERS = readFileSync(join(__dirname, '../../public/_headers'), 'utf8');
  function built(env: NodeJS.ProcessEnv): string {
    const dir = mkdtempSync(join(tmpdir(), 'punland-csp-webllm-'));
    try {
      writeFileSync(join(dir, '_headers'), PUBLIC_HEADERS);
      const plugin = devSiteCsp(env);
      const writeBundle = typeof plugin.writeBundle === 'function' ? plugin.writeBundle : plugin.writeBundle?.handler;
      writeBundle?.call({} as never, { dir } as never, {} as never);
      return readFileSync(join(dir, '_headers'), 'utf8');
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  }
  const csp = (headers: string) => /Content-Security-Policy: (.*)/.exec(headers)![1]!;
  const directive = (headers: string, name: string) =>
    csp(headers).split(';').map((d) => d.trim()).find((d) => d.startsWith(`${name} `))!;

  it('lets the dev site fetch the WebGPU Gemma and run its WebAssembly', () => {
    for (const env of [{ CF_PAGES: '1', PUNLAND_DEV_SITE: '1' }, {}]) {
      const headers = built(env);
      for (const origin of WEBLLM_ORIGINS) expect(directive(headers, 'connect-src')).toContain(origin);
      expect(directive(headers, 'script-src')).toBe("script-src 'self' 'wasm-unsafe-eval'");
    }
  });

  it('keeps the production site and branch previews on the CSP as written', () => {
    expect(built({ CF_PAGES: '1' })).toBe(PUBLIC_HEADERS);
    expect(csp(PUBLIC_HEADERS)).not.toContain('huggingface');
    expect(csp(PUBLIC_HEADERS)).not.toContain('wasm-unsafe-eval');
  });
});

describe('app CSP (#1138)', () => {
  const headersFile = join(__dirname, '../../public/_headers');
  afterEach(() => vi.unstubAllEnvs());

  /** index.html as the project's own config builds it, on a stub of a page. */
  async function builtHtml(env: Record<string, string>): Promise<string> {
    for (const name of ['PUNLAND_APP', 'PUNLAND_APP_DEV', 'PUNLAND_DEV_SITE', 'CF_PAGES']) vi.stubEnv(name, env[name]);
    const root = mkdtempSync(join(tmpdir(), 'punland-csp-app-'));
    try {
      writeFileSync(join(root, 'main.js'), 'console.log(1);');
      writeFileSync(
        join(root, 'index.html'),
        '<!doctype html><html><head><title>t</title></head><body><script type="module" src="/main.js"></script></body></html>',
      );
      cpSync(headersFile, join(root, 'public/_headers'));
      await build({ ...config, root, configFile: false, logLevel: 'silent' });
      return readFileSync(join(root, 'dist/index.html'), 'utf8');
    } finally {
      rmSync(root, { recursive: true, force: true });
    }
  }
  const policyOf = (html: string) =>
    new DOMParser()
      .parseFromString(html, 'text/html')
      .querySelector('meta[http-equiv="Content-Security-Policy"]')
      ?.getAttribute('content')
      ?.split('; ');

  it("gives the production app the web build's policy, first thing in its head", async () => {
    const html = await builtHtml({ PUNLAND_APP: '1' });
    const web = /Content-Security-Policy: (.*)/.exec(readFileSync(headersFile, 'utf8'))![1]!;
    expect([...policyOf(html)!, "frame-ancestors 'none'"].sort()).toEqual(web.split('; ').sort());
    // Capacitor's fallback bridge is an inline script put right after the literal <head>.
    expect(html).toMatch(/<head>\s*<meta http-equiv="Content-Security-Policy"/);
  });

  it('lets the dev app, unlike the production one, run the WebGPU Gemma, and neither reach Annie', async () => {
    const policy = policyOf(await builtHtml({ PUNLAND_APP: '1', PUNLAND_APP_DEV: '1' }))!;
    expect(policy).toContain("script-src 'self' 'wasm-unsafe-eval'");
    expect(policy).toContain(`connect-src 'self' ${PROD_API} ${WEBLLM_ORIGINS.join(' ')}`);
    expect(policy).toContain("default-src 'none'");
  });

  it('leaves the web builds to _headers', async () => {
    for (const env of [{}, { CF_PAGES: '1' }, { CF_PAGES: '1', PUNLAND_DEV_SITE: '1' }]) {
      expect(policyOf(await builtHtml(env))).toBeUndefined();
    }
  });
});

describe('apiBase in app vs web', () => {
  it('returns the production API in the app build even under https://localhost', () => {
    expect(apiBase({ app: true, dev: true, envBase: undefined, host: 'localhost' })).toBe(PROD_API);
    expect(apiBase({ app: true, dev: false, envBase: undefined, host: 'localhost' })).toBe(PROD_API);
  });

  it('keeps local dev and web production behavior unchanged', () => {
    expect(apiBase({ app: false, dev: true, envBase: undefined, host: 'localhost' })).toBe('http://localhost:8000');
    expect(apiBase({ app: false, dev: true, envBase: undefined, host: '127.0.0.1' })).toBe('http://localhost:8000');
    expect(apiBase({ app: false, dev: false, envBase: undefined, host: 'localhost' })).toBe(PROD_API);
    expect(apiBase({ app: false, dev: false, envBase: undefined, host: 'punland.interstellarai.net' })).toBe(PROD_API);
    expect(apiBase({ app: true, dev: false, envBase: 'https://custom.example/', host: 'localhost' })).toBe(
      'https://custom.example',
    );
  });
});
