import { tr } from './i18n';

/** « Jouer » at the head of a game's page of the Catalogue. The game starts through its
 * Steam shortcut when it has one — Steam's own start, with its overlay, its time played and the Catalogue's actions under
 * Steam's Play button —, else through GameDeck's own launch. A game whose drive is offline or whose files are gone is not
 * started: the page says why and where to repair it. Nothing here imports Steam: the caller hands its calls in. */
export type PlayDeps = {
  actionRpc: (name: string, args?: any[], label?: string, timeoutMs?: number) => Promise<any>;
  runSteamShortcut: (appId: number) => boolean;
};
export type PlayOutcome = { ok: boolean; text: string; via: 'steam' | 'gamedeck' | 'none'; repair?: boolean };

/** Why the game cannot start as it is, or '' when it can. */
export function playBlocked(entry: any): { text: string; repair: boolean } | null {
  if (!entry?.installed) return { text: tr('Ce jeu n’est pas installé.', 'This game is not installed.'), repair: false };
  const state = String(entry?.installation_state || '');
  if (state === 'offline') return { text: tr('Le disque du jeu n’est pas branché : le reconnecter, puis réessayer.', 'The game’s drive is not connected: reconnect it, then try again.'), repair: false };
  if (entry?.install_present === false || state === 'missing' || state === 'degraded' || state === 'not-installed')
    return { text: tr('Les fichiers du jeu sont introuvables : ouvrir sa page pour réparer l’installation.', 'The game’s files are missing: open its page to repair the install.'), repair: true };
  return null;
}

export async function playCatalogGame(entry: any, deps: PlayDeps): Promise<PlayOutcome> {
  const blocked = playBlocked(entry);
  if (blocked) return { ok: false, text: blocked.text, via: 'none', repair: blocked.repair };
  const appId = Number(entry?.steam_appid || 0) >>> 0;
  if (appId > 0 && deps.runSteamShortcut(appId)) return { ok: true, text: tr(`Lancement de ${String(entry?.title || 'ce jeu')}…`, `Starting ${String(entry?.title || 'this game')}…`), via: 'steam' };
  // an adopted shortcut is Steam's: GameDeck has no launch of its own for it
  if (entry?.adopted_shortcut) return { ok: false, text: tr('Steam ne lance pas ce raccourci pour l’instant : ouvrir la page du jeu.', 'Steam does not start this shortcut right now: open the game page.'), via: 'none' };
  // a game installed from a file has no entry of the Catalogue: it is started by its own id
  const own = !entry?.id && entry?.installed_game_id;
  const r = await deps.actionRpc(own ? 'launch_game' : 'launch_catalog', own ? [own] : [String(entry?.id || ''), false], tr('Lancement', 'Starting'), 60000).catch(() => null);
  if (r?.ok) return { ok: true, text: r?.preparing && r?.message ? String(r.message) : tr(`Lancement de ${String(entry?.title || 'ce jeu')}…`, `Starting ${String(entry?.title || 'this game')}…`), via: 'gamedeck' };
  return { ok: false, text: String(r?.error || tr('Le jeu n’a pas pu démarrer.', 'The game could not start.')), via: 'none' };
}
