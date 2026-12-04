import { chromium, type FullConfig } from '@playwright/test';

/**
 * CI draws WebGL with Mesa's llvmpipe (lavapipe, through ANGLE's Vulkan backend), several times
 * faster than Chromium's own SwiftShader on a hosted runner. Chromium falls back to SwiftShader
 * without a word when it can't load lavapipe, which would only make the run slow again, so when
 * PLAYWRIGHT_LAVAPIPE is set this fails the run unless the browser really draws with llvmpipe.
 */
export default async function webglCheck(config: FullConfig): Promise<void> {
  if (!process.env.PLAYWRIGHT_LAVAPIPE) return;
  const browser = await chromium.launch(config.projects[0]?.use.launchOptions);
  try {
    const page = await browser.newPage();
    const renderer = await page.evaluate(() => {
      const gl = document.createElement('canvas').getContext('webgl2');
      const info = gl?.getExtension('WEBGL_debug_renderer_info');
      return gl && info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : 'no WebGL2';
    });
    console.log(`WebGL renderer: ${renderer}`);
    if (!/llvmpipe/i.test(renderer)) {
      throw new Error(`PLAYWRIGHT_LAVAPIPE is set but WebGL draws with ${renderer}, not llvmpipe (is VK_ICD_FILENAMES lavapipe's?)`);
    }
  } finally {
    await browser.close();
  }
}
