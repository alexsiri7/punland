/** True in the native app's build (PUNLAND_APP=1, vite.config.ts). */
declare const __APP__: boolean;
/** True in the dev site's build (PUNLAND_DEV_SITE=1, vite.config.ts). */
declare const __DEV_SITE__: boolean;
/** True where #draft= links play: the dev site, and builds outside Cloudflare Pages (vite.config.ts). */
declare const __DRAFTS__: boolean;
