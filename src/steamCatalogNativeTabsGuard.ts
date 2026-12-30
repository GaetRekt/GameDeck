import { registerWorker } from './core/backgroundWorkers';
import { onGameActivity } from './core/gameActivity';

/**
 * The block GameDeck places under the tabs of a game page, held while that game runs.
 *
 * The page of a game stays mounted under the game it started, Steam goes on changing its document there, and each
 * scan of the block reads every button of that document. The other scanners of Steam's pages were held by the
 * registry of background workers; this one was not in it. It follows the same rule, `front`: nothing while a game
 * runs unless Steam's window is in front of it, and one scan when the game ends if any was missed.
 */
export function nativeTabsGuard(doc: Document, rescan: () => void) {
  const worker = registerWorker('native-tabs', 'front', 'places the Catalog block under the tabs of a game page');
  let missed = false;
  const offGame = onGameActivity((running) => { if (!running && missed) { missed = false; rescan(); } });
  return {
    held() { if (!worker.held(doc)) return false; missed = true; return true; },
    ran() { worker.ran(); },
    stop() { offGame(); worker.stop(); },
  };
}
