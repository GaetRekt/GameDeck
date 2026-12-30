import { tr } from './i18n';
/**
 * Recommendation nº 12 of the ROMDeck session: a game that speaks to Steam under another application's
 * identity shows that application's name — often « Spacewar » — in the player's status and in Steam's own notification,
 * and nothing said why. Said once per game while the plugin runs, and only when the identity is really used: the account
 * has the application and the game runs under it. A name that cannot be read says nothing.
 */
const said = new Set<string>();

export function borrowedNameNotice(title: string, appid: number, store: any = (globalThis as any).appStore): { title: string; body: string } | null {
  let name = '';
  try { name = String(store?.GetAppOverviewByAppID?.(appid)?.display_name || '').trim().slice(0, 40); } catch { return null; }
  const game = String(title || tr('Ce jeu','This game')).slice(0, 80), key = `${game}:${appid}`;
  if (!name || said.has(key)) return null;
  said.add(key);
  // The notification shows about thirty-five characters of the body: what the player sees first.
  return { title: tr(`${game} · Steam affiche « ${name} »`,`${game} · Steam shows “${name}”`),
    body: tr(`Les amis voient « ${name} » : ce jeu se présente à Steam sous l’application ${appid} pour jouer en ligne. C’est normal, rien à faire.`,`Your friends see you on “${name}”: this game presents itself to Steam as app ${appid} to play online. This is normal, nothing to do.`) };
}
