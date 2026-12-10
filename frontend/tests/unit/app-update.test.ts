// The Play app offers Play's newer version: a card asks "Want to update?", Update opens Play's
// update screen, Later closes it; with no newer version (or no Play) nothing is offered.
import { describe, expect, it, vi } from 'vitest';
import { type AppUpdater, playUpdate } from '../../src/services/appUpdate';
import { offerUpdate } from '../../src/app/update';

function updater(info: Awaited<ReturnType<AppUpdater['getAppUpdateInfo']>>, immediate?: () => Promise<unknown>): AppUpdater {
  return {
    getAppUpdateInfo: async () => info,
    performImmediateUpdate: vi.fn(immediate ?? (async () => ({ code: 0 }))),
    openAppStore: vi.fn(async () => {}),
  };
}

describe('Play in-app updates', () => {
  it('offers nothing when Play has no newer version, or cannot be asked', async () => {
    expect(await playUpdate(updater({ updateAvailability: 1 }))).toBeNull();
    const broken: AppUpdater = {
      getAppUpdateInfo: async () => {
        throw new Error('not installed from Play');
      },
      performImmediateUpdate: async () => ({}),
      openAppStore: async () => {},
    };
    expect(await playUpdate(broken)).toBeNull();
  });

  it("opens Play's update screen, or the store page when Play won't update in the app", async () => {
    const plugin = updater({ updateAvailability: 2, immediateUpdateAllowed: true, availableVersionCode: '812' });
    const update = await playUpdate(plugin);
    expect(update?.version).toBe('812');
    await update?.install();
    expect(plugin.performImmediateUpdate).toHaveBeenCalledTimes(1);
    expect(plugin.openAppStore).not.toHaveBeenCalled();

    const store = updater({ updateAvailability: 2, immediateUpdateAllowed: false });
    await (await playUpdate(store))?.install();
    expect(store.performImmediateUpdate).not.toHaveBeenCalled();
    expect(store.openAppStore).toHaveBeenCalledTimes(1);

    const failing = updater({ updateAvailability: 2, immediateUpdateAllowed: true }, async () => {
      throw new Error('update failed');
    });
    await (await playUpdate(failing))?.install();
    expect(failing.openAppStore).toHaveBeenCalledTimes(1);
  });

  it('asks the player, and Update installs while Later just closes the card', async () => {
    const install = vi.fn(async () => {});
    const card = offerUpdate(document, { version: '812', install });
    expect(card.textContent).toContain('Want to update?');
    card.querySelector<HTMLButtonElement>('button.later')?.click();
    expect(document.querySelector('#update-offer')).toBeNull();
    expect(install).not.toHaveBeenCalled();

    offerUpdate(document, { version: '812', install }).querySelector('button')?.click();
    expect(install).toHaveBeenCalledTimes(1);
    expect(document.querySelector('#update-offer')).toBeNull();
  });
});
