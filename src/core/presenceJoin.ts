import { rpcWithTimeout } from './rpc';
import { joinCommunityServer } from './communityJoin';
import { sanitizeFrontendError } from './frontendError';
import { readLobby } from './steamLobby';
import { joinLobby } from './lobbyJoin';
import { backToGame, watchRefusal } from './lobbyHandover'; import { STUCK, showGame } from './lobbyPatience'; import { notify } from '../controllerFiles'; import { progressTeller } from './joinProgress';
import { joinLan, joinRoom, readLan, readRoom } from './lanParty';
import { steamRunningAppIds } from './gameActivity';
import { runSteamShortcut } from '../steamCatalogShortcut';
import { tr } from './i18n';

/**
 * Joining a friend's game from a social plugin (contract proposed to DeckLink).
 *
 * `deck-presence:update` already says which public server GameDeck was asked to join (`activity.serverInfo`). On the
 * other console, the social plugin sends that address back with `deck-presence:join`; GameDeck answers with
 * `deck-presence:join-result`. Only the address is read, and it is not believed either: the backend looks it up in
 * the launcher's public directory, finds which game of this console runs that client, and the join is the one of
 * « Rejoindre un serveur ». One request at a time; a request that arrives meanwhile is answered « busy ».
 */
export const PRESENCE_JOIN = 'deck-presence:join';
export const PRESENCE_JOIN_RESULT = 'deck-presence:join-result';
const ADDRESS = /^\d{1,3}(\.\d{1,3}){3}:\d{2,5}$/, NONCE = /^[A-Za-z0-9_-]{8,64}$/;
const rpc = (method: string, args: any[]) => rpcWithTimeout(method, args, 30000);
const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));
const openUrl = (url: string) => { try { const run = (window as any).SteamClient?.URL?.ExecuteSteamURL; if (typeof run !== 'function') return false; run.call((window as any).SteamClient.URL, url); return true; } catch { return false; } };

type Result = { ok: boolean; error?: string; name?: string; handed?: number; note?: string };

/** Started once when the plugin loads; `remove` stops it. */
export function startPresenceJoin(win: any = window, say: (title: string, body: string) => void = notify): { remove: () => void } {
  let live = true, busy = false;
  const answer = (nonce: string, result: Result) => {
    const detail = { contract: 1, provider: 'gamedeck', nonce, ok: result.ok === true,
      ...(result.ok ? {} : { error: String(result.error || tr('Jonction refusée ; rien n’a été lancé.','Join refused; nothing was launched.')).slice(0, 240) }),
      ...(result.name ? { name: String(result.name).slice(0, 80) } : {}), ...(result.ok && result.note ? { note: String(result.note).slice(0, 200) } : {}) };
    try { win.dispatchEvent(new win.CustomEvent(PRESENCE_JOIN_RESULT, { detail })); } catch {}
  };
  const join = async (address: string): Promise<Result> => {
    const found = await rpc('find_community_server', [address]);
    if (!found?.ok || typeof found.pair_id !== 'string') return { ok: false, error: found?.error || tr('Serveur non confirmé ; rien n’a été lancé.','Server not confirmed; nothing was launched.') };
    if (found.full) return { ok: false, error: tr('Ce serveur est complet pour le moment.','This server is full for the moment.'), name: found.name };
    let result: any = await joinCommunityServer(found.pair_id, address, rpc, () => live);
    // A launch just given up may still be closing: Steam says « running » for a moment.
    for (let i = 0; i < 5 && !result.ok && result.running && live; i++) { await wait(600); result = await joinCommunityServer(found.pair_id, address, rpc, () => live); }
    return { ok: result.ok === true, error: result.error, name: result.name || found.name };
  };
  const onJoin = (event: any) => {
    const d = event?.detail;
    if (!live || !d || d.contract !== 1 || typeof d.nonce !== 'string' || !NONCE.test(d.nonce)) return;   // not ours to answer
    // A Steam lobby (a game under a borrowed identity), a party on the local network, or a launcher's public server.
    const lobby = d.lobby === undefined ? null : readLobby(d.lobby), lan = d.lan === undefined ? null : readLan(d.lan);
    if (d.lobby !== undefined && !lobby) { answer(d.nonce, { ok: false, error: tr('Salon invalide.','Invalid lobby.') }); return; }
    if (d.lan !== undefined && !lobby && !lan) { answer(d.nonce, { ok: false, error: tr('Partie locale invalide.','Invalid local game.') }); return; }
    const room = d.room === undefined ? null : readRoom(d.room), party = { rpc, running: steamRunningAppIds, run: runSteamShortcut, wait, isActive: () => live };
    if (d.room !== undefined && !lobby && !lan && !room) { answer(d.nonce, { ok: false, error: tr('Salon invalide.','Invalid lobby.') }); return; }
    if (!lobby && !lan && !room && (typeof d.address !== 'string' || !ADDRESS.test(d.address))) { answer(d.nonce, { ok: false, error: tr('Adresse de serveur invalide.','Invalid server address.') }); return; }
    if (busy) { answer(d.nonce, { ok: false, error: tr('Une autre jonction est en cours ; réessayer dans un instant.','Another join is under way; try again in a moment.') }); return; }
    busy = true;
    // The outcome of a lobby join is also written to the backend's log: the social plugin's page may be gone by then.
    const noted = (result: Result) => { if (lobby) void rpc('note_lobby_join', [lobby.appid, result.ok === true, String(result.error || ''), Number(result.handed) || 0]).catch(() => {}); return result; };
    (lobby ? joinLobby(lobby, { rpc, running: steamRunningAppIds, run: runSteamShortcut, wait, isActive: () => live, openUrl, backToGame, watch: watchRefusal, showGame: () => showGame(win), progress: progressTeller(win, d.nonce, () => live), stuck: (name) => say(tr(`${name || 'Jeu'} · salon pas encore rejoint`,`${name || 'Game'} · lobby not joined yet`), STUCK) }).then(noted) : lan ? joinLan(lan, party) : room ? joinRoom(room, party) : join(d.address)).then((result) => { if (live) answer(d.nonce, result); })
      .catch((e) => { if (live) answer(d.nonce, { ok: false, error: sanitizeFrontendError(e) }); })
      .finally(() => { busy = false; });
  };
  try { win.addEventListener(PRESENCE_JOIN, onJoin); } catch {}
  return { remove: () => { if (!live) return; live = false; try { win.removeEventListener(PRESENCE_JOIN, onJoin); } catch {} } };
}
