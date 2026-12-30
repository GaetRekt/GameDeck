/**
 * A game that does not read a gamepad gets Steam's keyboard-and-mouse layout by itself.
 *
 * What can be
 * done with what Steam ships: for a pad of the Xbox or PlayStation family its only template with a pointer is
 * « Clavier (ZQSD) et souris », which gives the game a keyboard and a mouse and no gamepad at all. So it is set for
 * the games listed here only — measured on a console not to answer a gamepad in their menus — and a game
 * that plays with a gamepad is left as it is: taking its gamepad away for one screen would break it.
 *
 * Done once per shortcut and per Steam account, when its Steam page is shown, the game stopped, one pad connected:
 * the same guards as for a launcher (Steam's own default only — a layout someone chose is never replaced), and never
 * a second time, so that someone who picks another layout afterwards keeps it.
 */
import { useEffect, useState } from 'react';
import { currentSteamAccountId } from './steamArtworkPolicy';
import { shortcutId } from './communityShortcutIdentity';
import { keyboardMouseProfile, CommunityInputResult } from './communityController';
import { GD_LAUNCHER_MARKER, isCommunityLauncherPath } from '../steamCatalogShortcut';
import { notify } from '../controllerFiles';
import { tr } from './i18n';

/** Steam store AppIDs of the games seen not to read a gamepad, a pad connected before they start: Call of Duty 2, Call of Duty 4: Modern Warfare, Call of Duty: World at War — in their menus
 * and their « create a profile » boxes neither the d-pad nor a stick moves anything. */
export const KEYBOARD_GAMES: ReadonlySet<number> = new Set([2630, 7940, 10090]);
/** Games that read only the keyboard's arrows and Z/X/C — Undertale (A → Z would otherwise be
 * bound by hand). They get GameDeck's « flèches et Z/X/C » layout, derived from Steam's own template by the backend. */
export const ARROW_GAMES: ReadonlySet<number> = new Set([391540]);
export const ARROW_PROFILE_SAID = tr('Ce jeu ne lit que le clavier : le Catalogue a choisi pour lui la disposition « flèches et Z/X/C ». Croix et stick gauche pour se déplacer, A pour valider (Z), B pour annuler (X), Y pour le menu (C). Elle se change dans les paramètres de manette de Steam.','This game reads only the keyboard: the Catalog chose its “arrows and Z/X/C” layout. D-pad and left stick to move, A to confirm (Z), B to cancel (X), Y for the menu (C). It can be changed in Steam’s controller settings.');
export const KEYBOARD_PROFILE_SAID = tr('Ce jeu ne lit pas la manette : le Catalogue a choisi pour lui le profil Steam « clavier et souris ». Stick gauche pour avancer, stick droit pour viser et déplacer le curseur, gâchette droite pour tirer et valider, bouton Menu pour revenir. Il se change dans les paramètres de manette de Steam.','This game does not read the controller: the Catalog chose Steam’s “keyboard and mouse” profile for it. Left stick to move, right stick to aim and move the cursor, right trigger to shoot and confirm, Menu button to go back. It can be changed in Steam’s controller settings.');
/** The notification: the line on the page stands below what the screen shows. */
export const KEYBOARD_PROFILE_TOLD = tr('Ce jeu ne lit pas la manette : profil « clavier et souris » choisi. Stick droit pour le curseur, gâchette droite pour valider, stick gauche pour avancer.','This game does not read the controller: “keyboard and mouse” profile chosen. Right stick for the cursor, right trigger to confirm, left stick to move.');
const KEY = 'gamedeck.keyboard-profile.v1', MAX_KEPT = 128;
type Store = { getItem: (key: string) => string | null; setItem: (key: string, value: string) => void };
export type GameInputResult = CommunityInputResult | { state: 'done-before' };

function storage(given?: Store | null): Store | null {
  if (given !== undefined) return given;
  try { return window.localStorage; } catch { return null; }
}

function kept(store: Store | null): string[] {
  try {
    const rows = JSON.parse(store?.getItem(KEY) || '[]');
    return Array.isArray(rows) ? rows.filter((row) => typeof row === 'string' && /^\d{1,10}:\d{10}$/.test(row)) : [];
  } catch { return []; }
}

function remember(mark: string, store: Store | null): void {
  try { store?.setItem(KEY, JSON.stringify([...kept(store).filter((row) => row !== mark), mark].slice(-MAX_KEPT))); } catch {}
}

export function isKeyboardGame(game: any): boolean {
  const store = Number(game?.store_appid);
  return Number.isInteger(store) && (KEYBOARD_GAMES.has(store) || ARROW_GAMES.has(store));
}
const arrows = (game: any) => ARROW_GAMES.has(Number(game?.store_appid));

/** The shortcut's program is one of GameDeck's own game launchers (never a launcher association's). */
export function ownsGameLauncher(details: any): boolean {
  let value = String(details?.strShortcutExe || '').trim();
  for (let i = 0; i < 2 && value.startsWith('"') && value.endsWith('"'); i++) value = value.slice(1, -1);
  return value.startsWith('/') && value.includes(GD_LAUNCHER_MARKER) && value.endsWith('.sh') && !value.includes('/../') && !isCommunityLauncherPath(value);
}

const pending = new Map<string, Promise<GameInputResult>>();
/** The backend writes GameDeck's layout beside Steam's templates, per controller family; undefined when it cannot. */
async function arrowLayout(): Promise<((family: string) => string) | undefined> {
  const { safeRpc } = await import('../steamCatalogState');
  const ready = new Set<string>();
  for (const family of ['xbox360', 'xboxone', 'neptune', 'ps4', 'ps5', 'generic']) { const r: any = await safeRpc('ensure_keyboard_layout', family); if (r?.ok) ready.add(family); }
  return ready.size ? (family: string) => 'template://gamedeck_keyboard_arrows_' + family + '.vdf' : undefined;   // a family not ready: Steam refuses it, « unconfirmed »
}

export async function prepareGameKeyboardProfile(game: any, appId: number, isActive: () => boolean, store?: Store | null): Promise<GameInputResult> {
  if (!game?.installed || !isKeyboardGame(game)) return { state: 'not-required' };
  const account = currentSteamAccountId(), id = shortcutId(appId);
  if (!account || !id) return { state: 'not-required' };      // Steam's own application, or no account: Steam's layouts apply
  const mark = account + ':' + id, target = storage(store);
  if (!target) return { state: 'manual', reason: 'capability' };   // nothing to remember with: never done twice, so not done
  if (kept(target).includes(mark)) return { state: 'done-before' };
  if (pending.has(mark)) return pending.get(mark)!;
  const active = () => isActive() && currentSteamAccountId() === account;
  const layout = arrows(game) ? await arrowLayout() : undefined;
  if (arrows(game) && !layout) return { state: 'manual', reason: 'unavailable' };
  const work = keyboardMouseProfile(id, active, ownsGameLauncher, layout)
    .catch((e: any): GameInputResult => active() ? { state: 'manual', reason: e?.message === 'timeout' ? 'timeout' : 'unavailable' } : { state: 'cancelled' })
    .then((result) => { if (result.state === 'applied' || result.state === 'already' || result.state === 'preserved') remember(mark, target); return result; });
  pending.set(mark, work);
  try { return await work; } finally { pending.delete(mark); }
}

/** For the game's Steam page: what to say once the profile has just been set, else ''. It is told once in a
 * notification as well. */
export function useKeyboardProfile(game: any, appId: number, idle: boolean, say: (title: string, body: string) => void = notify): string {
  const [said, setSaid] = useState('');
  const wanted = !!game?.installed && idle && isKeyboardGame(game);
  useEffect(() => {
    if (!wanted) return;
    let alive = true;
    prepareGameKeyboardProfile(game, appId, () => alive).then((result) => {
      if (!alive || result.state !== 'applied') return;
      setSaid(arrows(game) ? ARROW_PROFILE_SAID : KEYBOARD_PROFILE_SAID);
      try { say(tr(`${String(game?.title || '').trim().slice(0, 60) || 'Jeu'} · manette`,`${String(game?.title || '').trim().slice(0, 60) || 'Game'} · controller`), KEYBOARD_PROFILE_TOLD); } catch {}
    }).catch(() => {});
    return () => { alive = false; };
  }, [wanted, appId, game?.id]);
  return said;
}
