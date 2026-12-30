import { addEventListener, removeEventListener } from '@decky/api';
import { rpcWithTimeout } from './rpc';
import { onAppLifetime, steamRunningAppIds } from './gameActivity';
import { watchLobby, withLobby } from './steamLobby';
import { withoutLobbySaid } from './lobbyReason';
import { withLan, withRoom } from './lanParty';

/**
 * Event contract with DeckLink: GameDeck says when the state of one of its
 * games changes, with `deck-presence:update` on `window`, so that a social plugin no longer has to ask GameDeck
 * every few seconds during a game. Sent when the plugin loads, in answer to `deck-presence:request`, when Steam
 * starts or stops one of GameDeck's games, and when a launcher's wrapper receives its mode. Never on a timer.
 *
 * The backend builds `activity` (identities only: no path, no session, no address of a download). Joinability is
 * never « ready » in an event. An app that is not GameDeck's is not announced at all.
 */
export const PRESENCE_UPDATE = 'deck-presence:update';
export const PRESENCE_REQUEST = 'deck-presence:request';
const MAX_DETAIL_BYTES = 16 * 1024;

export type PresenceDetail = {
  contract: 1; provider: 'gamedeck'; providerVersion: string; at: number; nonce: string;
  appid: number; state: 'running' | 'stopped' | 'idle'; activity?: Record<string, unknown>;
};

function nonce(): string {
  try { const bytes = new Uint8Array(8); crypto.getRandomValues(bytes); return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join(''); }
  catch { return Math.random().toString(16).slice(2, 18).padEnd(16, '0'); }
}

let recheck: (() => void) | null = null;

/** ConsoleDeck's launch curtain (0.13.0) writes « Lancement de Plutonium… » under the game's logo when told which
 * launcher opens first. Its contract: `consoledeck:launcher` on `window`, `{ appid, name }`. GameDeck knows the launcher
 * of the community shortcuts it made (Plutonium, CB Launcher…), by the same reading as the presence: it says so once,
 * when Steam starts that shortcut. Without ConsoleDeck nobody listens and nothing happens. */
export const CURTAIN_LAUNCHER = 'consoledeck:launcher';
export function launcherNameOf(activity: any): string {
  const name = activity?.launcherInfo?.launcher?.name;
  return typeof name === 'string' ? name.trim().slice(0, 40) : '';
}

/** GameDeck removed an association: what was announced for its shortcut, if anything still is, no longer holds. */
export function presenceChanged() { try { recheck?.(); } catch {} }

/** A launcher's mode is « the one asked for at launch »: of this launch. The backend keeps the last one asked for, and
 * when a shortcut starts again its answer arrives before the new question has been put (« running · solo » 0.8 s after the second start, the dialog still open). A mode asked for before this launch
 * began — five seconds of margin for Steam's own notice — is the one of the launch before: it is left out. */
export function modeOfThisLaunch(activity: any, startedAt?: number): any {
  activity = serverOfThisLaunch(activity, startedAt);
  const info = activity?.launcherInfo, played = info?.mode_played;
  if (!startedAt || !played || typeof played.requested_at !== 'number' || played.requested_at * 1000 + 999 >= startedAt - 5000) return activity;
  const reason = String(activity.joinReason || ''), tail = ' · ' + String(played.label || '');
  return { ...activity, joinReason: tail.length > 3 && reason.endsWith(tail) ? reason.slice(0, -tail.length) : reason, launcherInfo: { ...info, mode_played: null } };
}

/** The server is « the one GameDeck was asked to join »: for this launch too. The backend keeps the last one asked
 * for, whatever the day; a social plugin now offers to join it (`deck-presence:join`), and a server asked for in an
 * earlier session would send a friend where the player is not. Twenty seconds of margin: the join is asked for, the
 * mode armed, then Steam starts the shortcut. */
export function serverOfThisLaunch(activity: any, startedAt?: number): any {
  const server = activity?.serverInfo;
  if (!startedAt || !server || (typeof server.requested_at === 'number' && server.requested_at * 1000 + 999 >= startedAt - 20000)) return activity;
  const info = activity.launcherInfo;
  return { ...activity, serverInfo: null, ...(info && typeof info === 'object' ? { launcherInfo: { ...info, server: null } } : {}) };
}

/** Started once when the plugin loads; `remove` stops it. */
export function startPresenceEvents(frontendVersion = '', win: any = window): { remove: () => void } {
  let last: PresenceDetail | null = null, live = true, version = String(frontendVersion).slice(0, 40), turn = 0;
  const started = new Map<number, number>();   // when each running app was seen to start, by this interface
  let base: any = null;   // the activity last read from the backend, before the lobby Steam holds for it
  let lobbyTimer: any = null, lan: any = null, room: any = null, lanTimer: any = null, lanApp = 0;
  // What is announced: the backend's activity, the lobby Steam holds, the party hosted here, the room opened by a code.
  const said = () => withoutLobbySaid(withRoom(withLan(withLobby(base), lan), room));
  // Steam does not always say when a lobby opens (the opening went unannounced). While
  // a game that plays under a borrowed identity runs — and only then — Steam's own store is looked at every five
  // seconds: one field read, nothing asked of the backend or of the network. An event is still sent only on a change.
  const watchWhilePlaying = () => {
    const wanted = live && last?.state === 'running' && !!base?.steamIdentity;
    if (wanted && lobbyTimer === null) lobbyTimer = setInterval(() => onLobby(), 5000);
    else if (!wanted && lobbyTimer !== null) { clearInterval(lobbyTimer); lobbyTimer = null; }
    if (!(live && last?.state === 'running' && last.appid === lanApp)) { if (lanTimer !== null) clearInterval(lanTimer); lanTimer = null; lan = room = null; lanApp = 0; }
  };
  // A game known to host on the local network or to open rooms by a code: the backend is asked
  // once when it starts, then every ten seconds while it runs — is its port open on this console, does its log name an
  // open room? An event is sent only when the party or the room opens, changes or closes.
  const lookLan = async (appid: number, first: boolean) => {
    let reply: any = null;
    try { reply = await rpcWithTimeout('get_lan_party', [appid, started.get(appid) || 0], 6000); } catch { return; }   // the launch's start: a log of the session before says nothing
    if (!live || last?.state !== 'running' || last.appid !== appid || reply?.ok !== true) return;
    if (first) { if (reply.capable !== true) return; lanApp = appid; if (lanTimer === null) lanTimer = setInterval(() => void lookLan(appid, false), 10000); }
    if (lanApp !== appid) return;
    const before = JSON.stringify([lan || null, room || null]); lan = reply.lanInfo || null; room = reply.roomInfo || null;
    if (JSON.stringify([lan, room]) !== before && base) send('running', appid, said());
  };
  const send = (state: PresenceDetail['state'], appid: number, activity?: Record<string, unknown>) => {
    if (!live) return;
    const detail: PresenceDetail = { contract: 1, provider: 'gamedeck', providerVersion: version, at: Math.max(Date.now(), (last?.at || 0) + 1), nonce: nonce(),
      appid: state === 'idle' ? 0 : appid >>> 0, state, ...(activity && state !== 'idle' ? { activity } : {}) };
    try { if (JSON.stringify(detail).length > MAX_DETAIL_BYTES) delete detail.activity; } catch { return; }
    last = detail;
    watchWhilePlaying();
    try { win.dispatchEvent(new win.CustomEvent(PRESENCE_UPDATE, { detail })); } catch {}
  };
  /** The first of these apps that is one of GameDeck's games is announced; `orIdle` says so when none is. One call. */
  const announce = async (appids: number[], orIdle: boolean) => {
    const mine = ++turn;
    let reply: any = { ok: true, known: false };
    if (appids.length) {
      try { reply = await rpcWithTimeout('get_presence_activities', [appids.slice(0, 8)], 6000); } catch { return; }  // Backend reloading: nothing rather than a wrong « idle ».
      if (!live || mine !== turn) return;  // A newer change is being read: its answer is the one to send.
      if (reply?.version) version = String(reply.version).slice(0, 40);
      if (reply?.ok !== true) return;
    }
    if (reply.known && reply.activity && typeof reply.activity === 'object') {
      const appid = Number(reply.app_id) >>> 0;
      base = modeOfThisLaunch(reply.activity, started.get(appid));
      if (lanApp !== appid) lan = room = null;
      send('running', appid, said());
      if (lanApp !== appid && !reply.activity.launcherInfo) void lookLan(appid, true);
      return;
    }
    if (orIdle) send('idle', 0);
  };
  // Steam's own list when it can be read; « idle » is only said on its word, never when the list is unknown.
  const current = () => { const ids = steamRunningAppIds(); void announce(ids || (last?.state === 'running' ? [last.appid] : []), ids !== null); };
  const onMode = () => { if (last?.state === 'running') void announce([last.appid], false); else current(); };
  // A lobby opens or closes during the game: Steam says so, and the same activity is announced again with or without it.
  const onLobby = () => {
    if (last?.state !== 'running' || !base) return;
    const next = said();
    if (String(next?.lobbyInfo?.lobby || '') !== String((last.activity as any)?.lobbyInfo?.lobby || '')) send('running', last.appid, next);
  };
  let lifetime: any = null, modes: any = null, lobbies: any = null;
  try {
    win.addEventListener(PRESENCE_REQUEST, current);
    lobbies = watchLobby(onLobby);
    modes = addEventListener('gamedeck_launch_mode_started', onMode);
    lifetime = onAppLifetime((appid, running) => {
      if (running) started.set(appid >>> 0, Date.now()); else started.delete(appid >>> 0);
      if (running) void announce([appid], false).then(() => {
        const name = last?.state === 'running' && last.appid === appid ? launcherNameOf(last.activity) : '';
        if (live && name) try { win.dispatchEvent(new win.CustomEvent(CURTAIN_LAUNCHER, { detail: { appid, name } })); } catch {}
        // A launcher's mode is known a few seconds after its shortcut starts. The backend says so by an event, but
        // backend events can be lost (another plugin connecting to GameDeck replaces its listeners in Decky Loader,
        // a console): one reading, once, ten seconds later, for a launcher whose mode is still unknown.
        const info: any = last?.state === 'running' && last.appid === appid ? last.activity?.launcherInfo : null;
        if (info && !info.mode_played) setTimeout(() => { if (live && last?.state === 'running' && last.appid === appid && !(last.activity as any)?.launcherInfo?.mode_played) onMode(); }, 10000);
      });
      else if (last?.state === 'running' && last.appid === appid) send('stopped', appid, last.activity);
    });
  } catch { lifetime = null; }
  // The catalogue changed (a game installed, uninstalled, adopted): only worth a word while something is announced.
  const onChange = () => { if (last && last.state !== 'idle') current(); };
  try { win.addEventListener('gamedeck-catalog-changed', onChange); } catch {}
  recheck = onChange;
  current();
  return { remove: () => {
    live = false;
    watchWhilePlaying();
    if (recheck === onChange) recheck = null;
    try { win.removeEventListener(PRESENCE_REQUEST, current); win.removeEventListener('gamedeck-catalog-changed', onChange); } catch {}
    try { if (modes) removeEventListener('gamedeck_launch_mode_started', modes); } catch {}
    try { lifetime?.(); } catch {}
    try { lobbies?.(); } catch {}
  } };
}
