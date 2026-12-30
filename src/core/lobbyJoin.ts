import { LobbyInfo, localLobby, playingUnder } from './steamLobby';
import { handLobby } from './lobbyHandover';
import { HELD, NOT_TAKEN, keptAsking } from './lobbyPatience'; import type { JoinStep } from './joinProgress';
import { tr } from './i18n';

/**
 * Joining a friend's Steam lobby with this console's own copy of the game (see steamLobby.ts).
 *
 * The backend finds the copy: same borrowed identity, same game. The copy is started by its own Steam shortcut when
 * it is not running; GameDeck waits until Steam says the player is in a game under the borrowed identity — the game
 * has opened its Steam session — and hands the lobby to Steam, as an invitation accepted in Steam's own friends list
 * would. The answer is « joined » only when Steam then holds that very lobby for the local player.
 *
 * A game that has just started does not take the lobby yet, and nothing Steam shows tells when it will, except the
 * launch Steam starts instead: lobbyHandover.ts hands the lobby, and hands it again.
 *
 * A game on its first start may sit on screens of its own before its menu (Lethal Company on a console,
 * Brightness, microphone, « LAUNCH MODE »): no number of handovers passes them. The refusal says
 * what to do — pass them, then press « Rejoindre » again, which entered in one second.
 */
export type LobbyJoinDeps = {
  rpc: (method: string, args: any[]) => Promise<any>; running: () => number[] | null; run: (appid: number) => boolean;
  openUrl: (url: string) => boolean; wait: (ms: number) => Promise<unknown>; isActive: () => boolean;
  playing?: (appid: number) => boolean; lobbyOf?: (appid: number) => string; backToGame?: (appid: number) => void;
  watch?: (appid: number) => { refused: () => boolean; reset: () => void; remove: () => void }; showGame?: () => void; stuck?: (name: string) => void; progress?: (step: JoinStep) => void;
  startSeconds?: number; sessionSeconds?: number; settleSeconds?: number; joinSeconds?: number; retrySeconds?: number; handovers?: number; patienceSeconds?: number; againSeconds?: number;
};
type Result = { ok: boolean; error?: string; name?: string; handed?: number };

export async function joinLobby(info: LobbyInfo, deps: LobbyJoinDeps): Promise<Result> {
  const playing = deps.playing || playingUnder, lobbyOf = deps.lobbyOf || localLobby, say = (step: JoinStep) => { try { deps.progress?.(step); } catch {} };
  const found = await deps.rpc('find_lobby_game', [info.appid, info.store_appid, info.game]);
  if (found?.ok !== true) return { ok: false, error: tr('Le Catalogue ne répond pas ; rien n’a été lancé.','The Catalog is not answering; nothing was launched.') };
  const shortcut = Number(found.app_id) >>> 0, name = String(found.title || info.game || '').slice(0, 80);
  if (found.known !== true || shortcut < 0x80000000) return { ok: false, error: tr(`${info.game || 'Ce jeu'} n’est pas installé ici dans une version qui joue en ligne par Steam ; rien n’a été lancé.`,`${info.game || 'This game'} is not installed here in a version that plays online through Steam; nothing was launched.`) };
  if (lobbyOf(info.appid) === info.lobby) return { ok: true, name };
  const until = async (seconds: number, done: () => boolean) => { for (let i = 0; i < seconds && deps.isActive(); i++) { if (done()) return true; await deps.wait(1000); } return deps.isActive() && done(); };
  const started = !(deps.running() || []).includes(shortcut);
  if (started) {
    if (!deps.isActive() || !deps.run(shortcut)) return { ok: false, name, error: tr('Steam n’a pas accepté le lancement.','Steam did not accept the launch.') }; say('starting');
    if (!await until(deps.startSeconds ?? 60, () => (deps.running() || []).includes(shortcut))) return { ok: false, name, error: tr('Le jeu n’a pas démarré ; rien n’a été rejoint.','The game did not start; nothing was joined.') };
  }
  if (!playing(info.appid)) say('session'); if (!await until(deps.sessionSeconds ?? 120, () => playing(info.appid))) return { ok: false, name, error: tr('Le jeu n’a pas ouvert sa session Steam ; rejoindre depuis son menu.','The game did not open its Steam session; join from its menu.') };
  if (started) await deps.wait((deps.settleSeconds ?? 8) * 1000);   // the session is open; the game's own menu follows
  const asking = { ...deps, lobbyOf, stillRuns: () => (deps.running() || []).includes(shortcut), stuck: () => deps.stuck?.(name), progress: say }; say('asked');
  const handed = await keptAsking(info, asking, await handLobby(info, asking));   // waited for, and asked again, while it runs
  if (handed.joined) { say('joined'); try { deps.showGame?.(); } catch {} return { ok: true, name, handed: handed.count }; }   // in the lobby: the game is what the player wants to see
  return { ok: false, name, handed: handed.count, error: handed.closed ? tr('Le jeu s’est fermé avant d’entrer dans le salon.','The game closed before entering the lobby.')
    : !handed.count ? tr('Steam n’a pas accepté la demande de salon.','Steam did not accept the lobby request.') : handed.held ? HELD : NOT_TAKEN };
}
