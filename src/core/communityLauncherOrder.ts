import { tr } from './i18n';
/**
 * The launchers' page lists first what the player already uses.
 *
 * Seen on a console: the first card was
 * Northstar — « 0 jeu prêt à associer » — and the two launchers with games associated came after it; their cards said
 * « 4 jeux prêts à associer » of games that were associated already. The order is now: launchers with an associated
 * game, then those with a game ready to associate, then the other configurable ones, then the profiles in preparation
 * each group in the order the backend gives. The card says what is associated and what is still to associate.
 */
type Counts = { associated: number; ready: number };

export function launcherCounts(profile: any): Counts {
  const games: any[] = Array.isArray(profile?.games) ? profile.games : [];
  return { associated: games.filter((game) => game?.associated === true).length, ready: games.filter((game) => game?.ready === true && game?.associated !== true).length };
}

export function launcherRank(profile: any): number {
  const { associated, ready } = launcherCounts(profile);
  return associated ? 0 : ready ? 1 : profile?.configurable ? 2 : 3;
}

export function orderLaunchers<T>(items: T[]): T[] {
  return (Array.isArray(items) ? items : []).map((profile, index) => ({ profile, index, rank: launcherRank(profile) }))
    .sort((a, b) => a.rank - b.rank || a.index - b.index).map((row) => row.profile);
}

export function launcherState(profile: any): string {
  if (!profile?.configurable) return tr('Profil en préparation','Profile in preparation');
  const { associated, ready } = launcherCounts(profile);
  // A client without a base game: its games are installed, not associated.
  if (profile?.standalone) return [associated ? `${associated} ${associated > 1 ? tr('jeux installés','installed games') : tr('jeu installé','installed game')}` : '', ready ? tr(`${ready} à installer`,`${ready} to install`) : ''].filter(Boolean).join(' · ');
  const parts = [associated ? `${associated} ${associated > 1 ? tr('jeux associés','associated games') : tr('jeu associé','associated game')}` : '', ready ? tr(`${ready} ${ready > 1 ? 'jeux prêts' : 'jeu prêt'} à associer`,`${ready} ${ready > 1 ? 'games' : 'game'} ready to associate`) : ''].filter(Boolean);
  return parts.join(' · ') || tr('Aucun jeu installé à associer','No installed game to associate');
}

/**
 * The launchers' page opened for one launcher: the game's page offers « associer <launcher> » for a game a
 * launcher is ready for, and the page it opens shows that launcher at once. Asked once, consumed once.
 */
const LAUNCHER_ID = /^[a-z0-9][a-z0-9-]{0,39}$/;
let requested = '';

export function requestLauncher(id: unknown): boolean {
  requested = typeof id === 'string' && LAUNCHER_ID.test(id) ? id : '';
  return !!requested;
}

export function consumeRequestedLauncher(): string {
  const id = requested;
  requested = '';
  return id;
}
