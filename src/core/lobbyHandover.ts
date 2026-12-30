/**
 * What Steam does with a lobby request, seen from its interface (see lobbyJoin.ts).
 *
 * A request Steam does not deliver to the running game becomes a launch of the borrowed identity: a game action
 * « LaunchApp » for that AppID starts, fails — the application « is already running » — and Steam shows an error box
 * on that application's page, in front of the game. Cancelled as it starts, the launch ends in a fraction of a second
 * and no box is shown; the page stays, and « return to the running game » leaves it.
 *
 * Stick Fight on a console: handed 3 s or 6 s after the game opened its Steam session, the request became that
 * launch; handed 10 s or 20 s after, the game was in the lobby within a second. Between the two moments Steam's
 * interface shows no change: the session is open, the application « running », its window focused since the third
 * second, no launch action left. On a console a first press had ended on the error box and a second press,
 * five minutes later, entered in 7 s.
 */
type Watch = { refused: () => boolean; reset: () => void; remove: () => void };

/** Cancels the launch Steam starts for `appid` while a lobby is handed, and remembers that it happened. */
export function watchRefusal(appid: number, win: any = window): Watch {
  let refused = false, sub: any = null;
  const apps = win?.SteamClient?.Apps;
  try {
    sub = apps?.RegisterForGameActionStart?.((action: number, gameid: unknown, kind: unknown) => {
      if (String(gameid) !== String(appid) || kind !== 'LaunchApp') return;   // someone else's launch is not ours to stop
      refused = true;
      try { apps.CancelGameAction?.(action); } catch {}
      try { win.setTimeout?.(() => { try { backToGame(appid, win); } catch {} }, 300); } catch {}   // the identity's page is left at once, not a second later
    }) || null;
  } catch {}
  return { refused: () => refused, reset: () => { refused = false; }, remove: () => { try { sub?.unregister?.(); } catch {} sub = null; } };
}

/** Back to the game when Steam shows the page of the borrowed identity over it; any other page is left alone. */
export function backToGame(appid: number, win: any = window): void {
  const main = win?.SteamUIStore?.WindowStore?.GamepadUIMainWindowInstance;
  if (main?.m_history?.location?.pathname === `/library/app/${appid}` && typeof main.NavigateToRunningApp === 'function') main.NavigateToRunningApp();
}

type Handing = {
  openUrl: (url: string) => boolean; wait: (ms: number) => Promise<unknown>; isActive: () => boolean; lobbyOf: (appid: number) => string;
  stillRuns: () => boolean; backToGame?: (appid: number) => void; watch?: (appid: number) => Watch; showGame?: () => void;
  joinSeconds?: number; retrySeconds?: number; handovers?: number; progress?: (step: 'retrying') => void;
};

/**
 * Hands the lobby to Steam until the game is in it: again a few seconds after a request Steam refused, once more
 * after a longer wait when the request was taken and the game did not enter — six times at most, never once the game
 * has closed (Steam would then start the borrowed identity itself). `count`: how many times the lobby was handed.
 */
export async function handLobby(info: { appid: number; lobby: string }, deps: Handing): Promise<{ joined: boolean; count: number; closed?: boolean; held?: boolean }> {
  const watch = deps.watch?.(info.appid);
  const joined = () => { try { deps.backToGame?.(info.appid); } catch {} return deps.lobbyOf(info.appid) === info.lobby; };
  let count = 0, taken = 0, held = false;   // held: the latest request reached the game, which has not entered yet (lobbyPatience.ts)
  try {
    while (count < (deps.handovers ?? 6) && taken < 2 && deps.isActive()) {
      if (count && !deps.stillRuns()) return { joined: false, count, closed: true };
      watch?.reset();
      if (!deps.openUrl(`steam://joinlobby/${info.appid}/${info.lobby}`)) break;
      if (++count > 1) deps.progress?.('retrying');
      for (let waited = 0; waited < (deps.joinSeconds ?? 12) && deps.isActive() && !joined(); waited++) {
        if (watch?.refused() && waited >= (deps.retrySeconds ?? 4)) break;
        if (waited === (deps.retrySeconds ?? 4)) { try { deps.showGame?.(); } catch {} }   // delivered: the game may wait for the player
        await deps.wait(1000);
      }
      if (joined()) return { joined: true, count };
      if ((held = !watch?.refused())) taken++;
    }
  } finally { try { watch?.remove(); } catch {} }
  return { joined: false, count, held };
}
