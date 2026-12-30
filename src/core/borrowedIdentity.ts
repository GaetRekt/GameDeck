import { rpcWithTimeout } from './rpc';
import { onAppLifetime } from './gameActivity';
import { notify } from '../controllerFiles';
import { steamHistory, watchFixPage } from './fixPageReturn';
import { borrowedNameNotice } from './borrowedIdentityName';
import { tr } from './i18n';

/**
 * A game that speaks to Steam under another application's identity, on an account that does not have it.
 *
 * Seen with Pico Park: the release's multiplayer fix names a free Steam game as its identity
 * and GameDeck launches the game under it. The account did not have that game: « Failed to initialize Steam. », in
 * English, and nothing to say why. GameDeck knew the number and Steam's library knew it was missing.
 *
 * When Steam starts one of GameDeck's games, the backend is asked for the borrowed AppID, Steam's own library is
 * asked whether it has it, and when it has not the player is told what to add. Nothing is added to the account and
 * nothing is asked of the network. A library that cannot be read says nothing: no notice on a doubt.
 */
export function inSteamLibrary(appid: number, store: any = (globalThis as any).appStore): boolean | null {
  try { return typeof store?.GetAppOverviewByAppID === 'function' ? !!store.GetAppOverviewByAppID(appid) : null; } catch { return null; }
}

export function missingIdentityNotice(title: string, appid: number): { title: string; body: string } {
  return { title: tr(`${String(title || 'Ce jeu').slice(0, 80)} · identité Steam manquante`,`${String(title || 'This game').slice(0, 80)} · Steam identity missing`),
    // The notification shows about thirty-five characters of the body: the number first.
    body: tr(`Ajouter l’application Steam ${appid} à la bibliothèque (en général un jeu gratuit du Magasin Steam), puis relancer : ce jeu se présente à Steam sous ce numéro, absent de la bibliothèque.`,`Add the Steam app ${appid} to your library (usually a free game from the Steam Store), then launch again: this game presents itself to Steam under that number, which is missing from your library.`) };
}

/** Started once when the plugin loads; `remove` stops it. */
export function startBorrowedIdentity(say: (title: string, body: string, opts?: any) => void = notify, owned: (appid: number) => boolean | null = inSteamLibrary,
  history: () => any = steamHistory): { remove: () => void } {
  let live = true;
  const told = new Map<number, number>();   // one notice per start of a shortcut, not one per Steam notification
  const pages = new Map<number, () => void>();   // the watch of the fix's own page, per running shortcut
  const stop = onAppLifetime((appid, running) => {
    appid = appid >>> 0;
    if (!running) { told.delete(appid); pages.get(appid)?.(); pages.delete(appid); return; }
    if (appid < 0x80000000 || told.has(appid)) return;
    told.set(appid, Date.now());
    void (async () => {
      let reply: any;
      try { reply = await rpcWithTimeout('get_borrowed_identity', [appid], 6000); } catch { return; }
      const borrowed = Number(reply?.steam_appid);
      if (!live || reply?.ok !== true || reply.known !== true || !Number.isInteger(borrowed) || borrowed <= 0 || borrowed >= 0x80000000) return;
      if (told.has(appid) && !pages.has(appid)) pages.set(appid, watchFixPage(history(), () => say(tr(`${String(reply.title || 'Ce jeu').slice(0, 80)} · page web refermée`,`${String(reply.title || 'This game').slice(0, 80)} · web page closed`),
        tr('Le correctif du jeu a ouvert son site par-dessus le jeu ; le Catalogue est revenu au jeu.','The game’s fix opened its website over the game; the Catalog went back to the game.')), () => live && told.has(appid)));
      // The account has it: the identity is used and Steam shows its name (nº 12). A doubt (null) says nothing.
      if (owned(borrowed) === true) { const named = borrowedNameNotice(String(reply.title || ''), borrowed); if (named) say(named.title, named.body); }
      if (owned(borrowed) !== false) return;
      const notice = missingIdentityNotice(String(reply.title || ''), borrowed);
      say(notice.title, notice.body, { critical: true });
    })();
  });
  return { remove: () => { live = false; try { stop(); } catch {} told.clear(); pages.forEach((end) => end()); pages.clear(); } };
}
