import { useEffect, useState } from 'react';
import { currentSteamAccountId } from './steamArtworkPolicy';
import { gameRunning } from './gameActivity';
import { runSteamShortcut } from '../steamCatalogShortcut';
import { safeRpc } from '../steamCatalogState';
import { requestLauncher } from './communityLauncherOrder';
import { openRequestedStoreEntry } from './storeNavigation';
import { tr } from './i18n';

/** « Jouer via Plutonium » on the base game's page.
 * A game played through a community launcher has two entries in Steam; the first gets one button per launcher shortcut
 * this account already has, and the button runs that shortcut — its own « Jouer », mode choice included. */
export type LauncherPlay = { pair: string; name: string; appId: number };
const PAIR = /^community-[0-9a-f]{24}$/;
export const MAX_LAUNCHER_PLAYS = 2;

/** What the backend lists, kept only when Steam really has that shortcut. */
export function launcherPlaysOf(reply: any, present: (appId: number) => boolean): LauncherPlay[] {
  if (!reply?.ok || !Array.isArray(reply.items)) return [];
  const out: LauncherPlay[] = [];
  for (const row of reply.items) {
    const appId = Number(row?.app_id) >>> 0, name = String(row?.name || '').trim().slice(0, 40), pair = String(row?.pair_id || '');
    if (!name || !PAIR.test(pair) || !Number.isInteger(row?.app_id) || appId < 0x80000000 || out.some(x => x.appId === appId)) continue;
    let there = false; try { there = present(appId); } catch { there = false; }
    if (there) out.push({ pair, name, appId });
  }
  return out.slice(0, MAX_LAUNCHER_PLAYS);
}

export function shortcutInSteam(appId: number): boolean {
  const store = (window as any).appStore;
  return !!(store?.GetAppOverviewByAppID?.(appId) || store?.m_mapApps?.get?.(appId));
}

/** Runs the launcher's shortcut; '' when it started, else what to tell the person. */
export function playViaLauncher(play: LauncherPlay, running: () => boolean = gameRunning, run: (appId: number) => boolean = runSteamShortcut): string {
  if (running()) return tr('Un jeu est déjà en cours : le quitter avant de lancer celui-ci.','A game is already running: quit it before launching this one.');
  return run(play.appId) ? '' : tr(`Lancement de ${play.name} indisponible : réessayer, ou ouvrir Catalogue › Clients tiers.`,`Launching ${play.name} is unavailable: try again, or open Catalog › Third-party clients.`);
}

/** The launcher this game's own « Jouer » goes through, or null. The
 * « Jouer » of a game that only starts by its launcher (four Call of Duty) runs that launcher.
 * The backend says so (`through`) when the game's sessions showed that its own program does not start it. */
type LauncherPlan = { plays: LauncherPlay[]; through: LauncherPlay | null };
const emptyPlan: LauncherPlan = { plays: [], through: null };
export function launcherPlanOf(reply: any, present: (appId: number) => boolean = shortcutInSteam): LauncherPlan {
  const plays = launcherPlaysOf(reply, present);
  return { plays, through: reply?.through === true ? plays[0] ?? null : null };
}
export function throughOf(reply: any, present: (appId: number) => boolean = shortcutInSteam): LauncherPlay | null {
  return launcherPlanOf(reply, present).through;
}
export function useLauncherPlan(game: any): LauncherPlan {
  const id = game?.installed ? String(game.installed_game_id || '') : '';
  const account = currentSteamAccountId();
  const [plan, setPlan] = useState<{ id: string; account: number; value: LauncherPlan }>();
  useEffect(() => {
    let alive = true;
    if (!id || !account) return;
    void Promise.resolve(safeRpc('get_community_launcher_plays', id, account))
      .then((reply: any) => {
        if (!alive) return;
        setPlan({ id, account, value: launcherPlanOf(reply) });
      }).catch(() => {});
    return () => { alive = false; };
  }, [id, account]);
  return plan?.id === id && plan.account === account ? plan.value : emptyPlan;
}

/** « Associer <launcher> » on the page of a game a launcher is ready for and not associated with yet. */
export type LauncherOffer = { id: string; name: string };
const OFFER_ID = /^[a-z0-9][a-z0-9-]{0,39}$/;

/** What the backend lists, without the launchers this account already plays the game through. */
export function launcherOffersOf(reply: any, plays: LauncherPlay[] = []): LauncherOffer[] {
  if (!reply?.ok || !Array.isArray(reply.items)) return [];
  const out: LauncherOffer[] = [], seen = new Set<string>();
  for (const row of reply.items) {
    const id = typeof row?.launcher_id === 'string' ? row.launcher_id : '', name = String(typeof row?.name === 'string' ? row.name : '').trim().slice(0, 40);
    if (!OFFER_ID.test(id) || !name || seen.has(id)) continue;
    seen.add(id);                                           // a launcher is judged once, by its first line
    if (!plays.some(play => play.name === name)) out.push({ id, name });
  }
  return out.slice(0, MAX_LAUNCHER_PLAYS);
}

export function useLauncherOffers(game: any, plays: LauncherPlay[]): LauncherOffer[] {
  const [offers, setOffers] = useState<LauncherOffer[]>([]);
  const id = game?.installed ? String(game.installed_game_id || '') : '';
  useEffect(() => {
    let alive = true;
    setOffers([]);
    if (!id) return;
    void Promise.resolve(safeRpc('get_community_launcher_offers', id)).then((reply: any) => { if (alive) setOffers(launcherOffersOf(reply)); }).catch(() => {});
    return () => { alive = false; };
  }, [id]);
  return offers.filter(offer => !plays.some(play => play.name === offer.name));
}

/** Opens the launchers' page on that launcher; '' when it opened, else what to tell the person. */
export function openLauncherOffer(offer: LauncherOffer, request: (id: string) => boolean = requestLauncher, open: (view: string) => boolean = openRequestedStoreEntry): string {
  return request(offer.id) && open('community-launchers') ? '' : tr('Ouverture indisponible : ouvrir le Catalogue, rubrique « Clients tiers ».','Opening unavailable: open the Catalog, “Third-party clients” section.');
}
