import { tr } from './i18n';
/**
 * A party hosted on the local network, announced and joined through a social plugin.
 *
 * The joins the two consoles made by hand are made again through DeckLink.
 * Stardew Valley listens on a known port once « Host » is chosen; the backend says so (core/lan_party.py) and this
 * console's private address travels in `deck-presence:update`. On the friend's console the social plugin sends it
 * back with `deck-presence:join`; GameDeck writes it where the game keeps the last address typed and starts the game.
 * The game has no argument to enter by itself: three presses are left in its menu, and the answer says which.
 */
export type LanInfo = { address: string; port: number; protocol: string; store_appid: number; game: string };
export type LanJoinDeps = {
  rpc: (method: string, args: any[]) => Promise<any>; running: () => number[] | null; run: (appid: number) => boolean;
  wait: (ms: number) => Promise<unknown>; isActive: () => boolean; startSeconds?: number;
};
type Result = { ok: boolean; error?: string; name?: string; note?: string };
const ADDRESS = /^(?:\d{1,3}\.){3}\d{1,3}$/;

/** What a party description must be. The backend decides whether the address and the port are acceptable. */
export function readLan(value: any): LanInfo | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const { address, port, protocol, store_appid, game } = value;
  if (typeof address !== 'string' || !ADDRESS.test(address) || !Number.isInteger(port) || port < 1 || port > 65535) return null;
  if ((protocol !== 'udp' && protocol !== 'tcp') || !Number.isInteger(store_appid) || store_appid < 1 || store_appid >= 0x80000000) return null;
  if (game !== undefined && (typeof game !== 'string' || game.length > 240)) return null;
  return { address, port, protocol, store_appid, game: String(game || '') };
}

/** The activity with the party this console hosts, when it hosts one and no Steam lobby is announced. */
export function withLan(activity: any, lan: any): any {
  const info = readLan(lan);
  if (!activity || typeof activity !== 'object' || !info || activity.lobbyInfo) return activity;
  return { ...activity, joinability: 'lan', lanInfo: info };
}

export async function joinLan(lan: LanInfo, deps: LanJoinDeps): Promise<Result> {
  const found = await deps.rpc('find_lan_game', [lan]);
  if (found?.ok !== true) return { ok: false, error: tr('Le Catalogue ne répond pas ; rien n’a été lancé.','The Catalog is not answering; nothing was launched.') };
  if (found.invalid === true) return { ok: false, error: tr('Partie locale invalide.','Invalid local game.') };
  const shortcut = Number(found.app_id) >>> 0, name = String(found.title || lan.game || '').slice(0, 80);
  if (found.known !== true || shortcut < 0x80000000) return { ok: false, error: tr(`${lan.game || 'Ce jeu'} n’est pas installé ici ; rien n’a été lancé.`,`${lan.game || 'This game'} is not installed here; nothing was launched.`) };
  // The game reads the address when it starts, and writes its preferences again when it closes.
  if ((deps.running() || []).includes(shortcut)) return { ok: false, name, error: tr('Le jeu tourne déjà : le fermer, puis rejoindre de nouveau.','The game is already running: close it, then join again.') };
  const ready = await deps.rpc('prepare_lan_join', [lan]);
  if (ready?.ok !== true || ready.known !== true) return { ok: false, name, error: String(ready?.error || tr('Préparation refusée ; rien n’a été lancé.','Preparation refused; nothing was launched.')).slice(0, 200) };
  if (!deps.isActive() || !deps.run(shortcut)) return { ok: false, name, error: tr('Steam n’a pas accepté le lancement.','Steam did not accept the launch.') };
  for (let i = 0; i < (deps.startSeconds ?? 60) && deps.isActive() && !(deps.running() || []).includes(shortcut); i++) await deps.wait(1000);
  if (!(deps.running() || []).includes(shortcut)) return { ok: false, name, error: tr('Le jeu n’a pas démarré ; rien n’a été rejoint.','The game did not start; nothing was joined.') };
  return { ok: true, name, note: String(ready.note || '').slice(0, 200) };
}

/**
 * A room opened by its code (ROUNDS): the backend reads the code in the game's own log
 * (core/room_code.py). The friend's console starts its copy of the game; the code is typed in the game by the player —
 * the answer says where.
 */
export type RoomInfo = { code: string; store_appid: number; game: string };
const CODE = /^[A-Z0-9]{4,8}$/;

export function readRoom(value: any): RoomInfo | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const { code, store_appid, game } = value;
  if (typeof code !== 'string' || !CODE.test(code) || !Number.isInteger(store_appid) || store_appid < 1 || store_appid >= 0x80000000) return null;
  if (game !== undefined && (typeof game !== 'string' || game.length > 240)) return null;
  return { code, store_appid, game: String(game || '') };
}

/** The activity with the room this console opened, when nothing else is announced to join it by. */
export function withRoom(activity: any, room: any): any {
  const info = readRoom(room);
  if (!activity || typeof activity !== 'object' || !info || activity.lobbyInfo || activity.lanInfo) return activity;
  return { ...activity, joinability: 'code', roomInfo: info };
}

export async function joinRoom(room: RoomInfo, deps: LanJoinDeps): Promise<Result> {
  const ready = await deps.rpc('prepare_room_join', [room]);
  if (ready?.ok !== true) return { ok: false, error: String(ready?.error || tr('Le Catalogue ne répond pas ; rien n’a été lancé.','The Catalog is not answering; nothing was launched.')).slice(0, 200) };
  const shortcut = Number(ready.app_id) >>> 0, name = String(ready.title || room.game || '').slice(0, 80);
  if (ready.known !== true || shortcut < 0x80000000) return { ok: false, error: tr(`${room.game || 'Ce jeu'} n’est pas installé ici ; rien n’a été lancé.`,`${room.game || 'This game'} is not installed here; nothing was launched.`) };
  const note = String(ready.note || '').slice(0, 200);
  if ((deps.running() || []).includes(shortcut)) return { ok: true, name, note };   // the code is typed in the running game
  if (!deps.isActive() || !deps.run(shortcut)) return { ok: false, name, error: tr('Steam n’a pas accepté le lancement.','Steam did not accept the launch.') };
  for (let i = 0; i < (deps.startSeconds ?? 60) && deps.isActive() && !(deps.running() || []).includes(shortcut); i++) await deps.wait(1000);
  if (!(deps.running() || []).includes(shortcut)) return { ok: false, name, error: tr('Le jeu n’a pas démarré ; rien n’a été rejoint.','The game did not start; nothing was joined.') };
  return { ok: true, name, note };
}
