/**
 * The Steam lobby of a game that plays under a borrowed identity (two consoles join
 * each other through DeckLink for games whose multiplayer fix speaks to Steam).
 *
 * Measured on a console (Stick Fight, identity 480): once the game has opened a lobby, Steam's own interface
 * holds it for the local player — `m_gameid` is the borrowed AppID and `m_game_lobby_id` the lobby — and it says when
 * that changes. GameDeck reads it there: nothing is asked of the game, of the network or of the account.
 * What is announced is the lobby and the game's identities; never an account.
 */
const LOBBY = /^[1-9]\d{14,19}$/;

function persona(store: any): any { return store?.m_FriendsUIFriendStore?.m_self?.m_persona || null; }

/** The lobby Steam knows for the local player while they play under `appid`; '' when there is none. */
export function localLobby(appid: number, store: any = (globalThis as any).friendStore): string {
  try {
    const p = persona(store);
    if (!p || !Number.isInteger(appid) || appid <= 0 || String(p.m_gameid) !== String(appid)) return '';
    const lobby = String(p.m_game_lobby_id ?? '');
    return LOBBY.test(lobby) ? lobby : '';
  } catch { return ''; }
}

/** Whether Steam says the local player is in a game under `appid`: the game has opened its Steam session. */
export function playingUnder(appid: number, store: any = (globalThis as any).friendStore): boolean {
  try { return String(persona(store)?.m_gameid ?? '') === String(appid); } catch { return false; }
}

/** The name Steam shows for the local player, as Steam's interface holds it; '' when it does not say. Given to a game
 * that still has the name its client gives everyone: never an account name. */
export function localPlayerName(store: any = (globalThis as any).friendStore): string {
  try { const name = persona(store)?.m_strPlayerName; return typeof name === 'string' ? name.slice(0, 64) : ''; } catch { return ''; }
}

export type LobbyInfo = { appid: number; lobby: string; store_appid: number; game: string };

/** A valid lobby description — the one a console announced, sent back as it was by a social plugin — or null. */
export function readLobby(value: any): LobbyInfo | null {
  if (!value || typeof value !== 'object') return null;
  const appid = value.appid, store = value.store_appid ?? 0, game = value.game ?? '';
  if (!Number.isInteger(appid) || appid <= 0 || appid >= 0x80000000 || typeof value.lobby !== 'string' || !LOBBY.test(value.lobby)) return null;
  if (!Number.isInteger(store) || store < 0 || store >= 0x80000000 || typeof game !== 'string' || game.length > 240) return null;
  return { appid, lobby: value.lobby, store_appid: store, game: game.slice(0, 120) };
}

/** `activity` with the lobby Steam holds for it, when the game plays under a borrowed identity and has one open. */
export function withLobby(activity: any, lobbyOf: (appid: number) => string = localLobby): any {
  const identity = activity?.steamIdentity, borrowed = identity?.borrowed;
  if (!identity || !Number.isInteger(borrowed) || borrowed <= 0) return activity;
  const info = readLobby({ appid: borrowed, lobby: lobbyOf(borrowed), store_appid: identity.store_appid || 0, game: String(activity.game || '') });
  return info ? { ...activity, joinability: 'lobby', lobbyInfo: info } : activity;
}

/** Calls `changed` whenever Steam reports a persona change (a lobby opened or closed is one); returns the stop. */
export function watchLobby(changed: () => void, store: any = (globalThis as any).friendStore): () => void {
  try {
    const handle = store?.m_FriendsUIFriendStore?.AddPersonaStateChangedCallback?.(() => { try { changed(); } catch {} });
    return () => { try { handle?.Unregister?.(); } catch {} };
  } catch { return () => {}; }
}
