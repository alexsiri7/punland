/** What may hold the game still (dev mode's step back, app/rewind.ts); a session that can't leaves both out. */
export interface Holding {
  /** The game is held: no time passes in it, and what is up stays up. */
  readonly paused?: boolean;
  /** Told each time the game is held or goes on; returns the unsubscribe. */
  onPause?(listener: (paused: boolean) => void): () => void;
}

/** `setTimeout` in the game's time: while the game is held it doesn't run down. Returns the cancel. */
export function playTimeout(game: Holding, run: () => void, ms: number): () => void {
  if (!game.onPause) {
    const timer = setTimeout(run, ms);
    return () => clearTimeout(timer);
  }
  let left = ms;
  let since = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const go = () => {
    since = Date.now();
    timer = setTimeout(() => {
      stop();
      run();
    }, left);
  };
  const stop = game.onPause((paused) => {
    if (paused && timer !== undefined) {
      clearTimeout(timer);
      timer = undefined;
      left = Math.max(0, left - (Date.now() - since));
    } else if (!paused && timer === undefined) go();
  });
  if (!game.paused) go();
  return () => {
    clearTimeout(timer);
    stop();
  };
}
