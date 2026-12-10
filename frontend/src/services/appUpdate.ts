// Google Play in-app updates for the Android app (Capacitor): is a newer version of the app
// on Play, and Play's own update screen to install it. Only the Play-installed app has them:
// in a browser, a sideloaded APK or when Play can't answer, there is no update to offer.

/** The part of @capawesome/capacitor-app-update this uses. */
export interface AppUpdater {
  getAppUpdateInfo(): Promise<{
    updateAvailability: number;
    immediateUpdateAllowed?: boolean;
    availableVersionCode?: string;
  }>;
  performImmediateUpdate(): Promise<unknown>;
  openAppStore(): Promise<void>;
}

/** AppUpdateAvailability.UPDATE_AVAILABLE in the plugin. */
const UPDATE_AVAILABLE = 2;

export interface PlayUpdate {
  /** Play's version code of the newer version. */
  version: string | null;
  /** Opens Play's update screen (or the store page); the app restarts on the new version. */
  install(): Promise<void>;
}

async function capacitorUpdater(): Promise<AppUpdater> {
  const { AppUpdate } = await import('@capawesome/capacitor-app-update');
  return AppUpdate;
}

/** The newer version on Play, or null when there is none (or no way to ask). */
export async function playUpdate(updater?: AppUpdater): Promise<PlayUpdate | null> {
  try {
    const plugin = updater ?? (await capacitorUpdater());
    const info = await plugin.getAppUpdateInfo();
    if (info.updateAvailability !== UPDATE_AVAILABLE) return null;
    return {
      version: info.availableVersionCode ?? null,
      async install() {
        if (info.immediateUpdateAllowed === false) return plugin.openAppStore();
        try {
          await plugin.performImmediateUpdate();
        } catch {
          await plugin.openAppStore();
        }
      },
    };
  } catch {
    return null;
  }
}
