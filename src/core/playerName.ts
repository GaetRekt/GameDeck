/**
 * The player's name in the games that keep one, chosen before the game starts. It is the setting « Pseudo dans les jeux » when it is filled, else one word the backend
 * draws from the name Steam shows. The backend never asks Steam: the interface tells it that name when the plugin
 * loads, and again a little later when Steam did not have it yet. Nothing else of the account is sent.
 */
import { rpcWithTimeout } from './rpc';
import { localPlayerName } from './steamLobby';
import { currentSteamAccountId } from './steamArtworkPolicy';

export const NAME_LOOKS = [4000, 15000, 60000];
export type PlayerName = { ok: boolean; name: string; explicit: boolean };
type Deps = { rpc: (method: string, args: any[]) => Promise<any>; shown: () => string; account: () => number; later: (run: () => void, ms: number) => any; cancel: (timer: any) => void };
const real: Deps = { rpc: (method, args) => rpcWithTimeout(method, args, 8000), shown: localPlayerName, account: currentSteamAccountId, later: (run, ms) => setTimeout(run, ms), cancel: (timer) => clearTimeout(timer) };

/** What the backend answers, read with care. */
export function playerNameOf(reply: any): PlayerName {
  const name = typeof reply?.name === 'string' && /^[A-Za-z0-9][A-Za-z0-9_.-]{1,13}[A-Za-z0-9]$/.test(reply.name) ? reply.name : '';
  return { ok: reply?.ok === true && !!name, name, explicit: reply?.ok === true && !!name && reply.explicit === true };
}

/** Tells the backend the name Steam shows; the name in use is answered. Never throws. */
export async function tellPlayerName(deps: Deps = real): Promise<PlayerName> {
  try {
    const shown = String(deps.shown() || '').slice(0, 64), account = Number(deps.account()) >>> 0;
    if (!shown.trim() || !account) return { ok: false, name: '', explicit: false };
    return playerNameOf(await deps.rpc('note_steam_name', [shown, account]));
  } catch { return { ok: false, name: '', explicit: false }; }
}

/** After the setting was saved: the backend takes the name again from its settings and applies it at once — asked
 * even when Steam has no name to tell (the chosen name does not depend on it). */
export async function applyPlayerName(deps: Deps = real): Promise<PlayerName> {
  try {
    let shown = ''; try { shown = String(deps.shown() || '').slice(0, 64); } catch { shown = ''; }
    let account = 0; try { account = Number(deps.account()) >>> 0; } catch { account = 0; }
    return playerNameOf(await deps.rpc('note_steam_name', [shown, account]));
  } catch { return { ok: false, name: '', explicit: false }; }
}

/** Started once when the plugin loads: looks until Steam has the name, three times at most. */
export function startPlayerName(deps: Deps = real): { remove: () => void } {
  let live = true;
  const timers: any[] = [];
  const stop = () => { for (const timer of timers.splice(0)) deps.cancel(timer); };
  for (const ms of NAME_LOOKS) timers.push(deps.later(() => { if (live) void tellPlayerName(deps).then((told) => { if (told.ok) stop(); }); }, ms));
  return { remove: () => { live = false; stop(); } };
}
