/** GameDeck's source of the merged store, registered when GameDeck loads with what only the plugin can do: start an
 * installed game as « Jouer » of its sheet does, and show a job in the Downloads page. The returned function takes the source
 * away at unload. */
import { registerStore } from './novaStores';
import { rpcWithTimeout } from './rpc';
import { gameRunning } from './gameActivity';
import { openDiscoverySuggestion } from './storeDiscoveryEntry';
import { answeredEntry, gameDeckStore, type Shortcut } from './storeSource';
import { playCatalogGame } from './catalogPlay';
import { cachedShortcutInfo, runSteamShortcut, shortcutInfo, steamShortcutLooksGameDeck } from '../steamCatalogShortcut';
import { focusTransferRow } from './storeEntryFocus';
import { openRequestedStoreEntry } from './storeNavigation';

/** The reader waits 4 s for `play`: a launch of GameDeck's own still under way by then counts as started, so that the
 *  reader never starts the game a second time through the library. */
export const PLAY_SAID_MS = 3000;

export async function playFromStore(row: any, call = rpcWithTimeout, run = runSteamShortcut): Promise<boolean> {
  const id = typeof row?.id === 'string' ? row.id : '';
  if (!id) return false;
  let entry: any = null;
  try { entry = answeredEntry(id, await call('get_catalog_entry', [id], 2500)); } catch { entry = null; }
  if (!entry?.installed) return false;
  const started = playCatalogGame(entry, { actionRpc: (name, args = [], _label, ms) => call(name, args, ms || 15000), runSteamShortcut: run })
    .then((r) => r.ok, () => false);
  return new Promise<boolean>((done) => {
    const bound = setTimeout(() => done(true), PLAY_SAID_MS);
    void started.then((ok) => { clearTimeout(bound); done(ok); });
  });
}

/** The shortcuts of Steam's library that are not Steam's games nor GameDeck's own launchers: app id and name only (their
 *  program is asked for the few named as a game of an answer). */
export function libraryShortcuts(store: any = (globalThis as any).appStore): Shortcut[] {
  const out: Shortcut[] = [];
  try {
    store?.m_mapApps?.forEach?.((o: any, key: any) => {
      const appid = Number(o?.appid ?? key) >>> 0;
      const name = String(o?.display_name || '').trim();
      if (appid >= 0x80000000 && name && steamShortcutLooksGameDeck(appid) !== true) out.push({ appid, name });
    });
  } catch { /* no library: nothing claimed */ }
  return out;
}
/** A shortcut's program: what Steam has said already, else asked (Steam answers within 1.5 s; the source bounds the wait). */
export async function shortcutProgram(appid: number): Promise<string> {
  const known = cachedShortcutInfo(appid)?.executable;
  if (known) return String(known);
  return String((await shortcutInfo(appid))?.executable || '');
}

export function startGameDeckStore(): () => void {
  try {
    return registerStore(gameDeckStore(rpcWithTimeout, openDiscoverySuggestion, gameRunning, (globalThis as any).window || globalThis, {
      play: (row) => playFromStore(row),
      progress: (job) => { focusTransferRow(job); return openRequestedStoreEntry('downloads'); },
      shortcuts: () => libraryShortcuts(), exeOf: shortcutProgram, run: (appid) => runSteamShortcut(appid),
    }));
  } catch { return () => undefined; }
}
