import { defineConfig } from 'vitest/config';
import base from './vite.config';

/** Plays every interaction and cutscene and watches who faces whom and where the camera goes (tests/staging/). */
export default defineConfig({
  ...base,
  test: {
    environment: 'jsdom',
    include: ['tests/staging/**/*.test.ts'],
    setupFiles: ['tests/staging/setup.ts'],
    testTimeout: 600_000,
  },
});
