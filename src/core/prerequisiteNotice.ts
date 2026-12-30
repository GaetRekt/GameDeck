import { rpcWithTimeout } from './rpc';
import { onAppLifetime } from './gameActivity';
import { notify } from '../controllerFiles';
import { tr } from './i18n';

/**
 * The first launch of a Windows game may install the components found in its folder (DirectX, redistributables)
 * before the game: for a minute the screen is black (the player could not tell a
 * preparation from a launch that had failed). When Steam starts a shortcut, the backend is asked three times in the
 * first fifteen seconds whether such a preparation is under way; when it is, it is said once, in a notification.
 * Nothing is asked for an application of Steam's own, nor once the game has stopped.
 */
export const PREPARING = tr('Composants Windows en installation, première fois seulement : l’écran peut rester noir une minute, le jeu démarre ensuite seul.','Windows components installing, first time only: the screen may stay black for a minute, then the game starts by itself.');
/** Microsoft's .NET Framework 4.8, put in the game's prefix by winetricks, takes about ten minutes. */
export const PREPARING_FRAMEWORK = tr('.NET Framework 4.8 en installation, première fois seulement : environ dix minutes d’écran noir, le jeu démarre ensuite seul.','.NET Framework 4.8 installing, first time only: about ten minutes of black screen, then the game starts by itself.');
export const LOOKS = [2500, 7000, 15000];

type Deps = {
  rpc: (method: string) => Promise<any>; lifetime: (cb: (appid: number, running: boolean) => void) => () => void;
  later: (run: () => void, ms: number) => any; cancel: (timer: any) => void;
};
const real: Deps = { rpc: (method) => rpcWithTimeout(method, [], 6000), lifetime: onAppLifetime, later: (run, ms) => setTimeout(run, ms), cancel: (timer) => clearTimeout(timer) };

/** Started once when the plugin loads; `remove` stops it. */
export function startPrerequisiteNotice(say: (title: string, body: string) => void = notify, deps: Deps = real): { remove: () => void } {
  let live = true;
  const timers = new Map<number, any[]>(), said = new Set<number>();
  const stop = (appid: number) => { for (const timer of timers.get(appid) || []) deps.cancel(timer); timers.delete(appid); };
  const look = async (appid: number) => {
    let reply: any = null;
    try { reply = await deps.rpc('get_windows_components_working'); } catch { return; }
    if (!timers.has(appid) || reply?.ok !== true || reply.working !== true || !Number.isInteger(reply.since) || said.has(reply.since)) return;
    said.add(reply.since); stop(appid);                     // once for this preparation, and nothing more asked
    try { say(tr(`${String(reply.title || '').trim().slice(0, 60) || 'Jeu'} · préparation`,`${String(reply.title || '').trim().slice(0, 60) || 'Game'} · preparing`), reply.framework === true ? PREPARING_FRAMEWORK : PREPARING); } catch {}
  };
  let off: (() => void) | null = null;
  try {
    off = deps.lifetime((id, running) => {
      const appid = Number(id) >>> 0;
      stop(appid);
      if (live && running && appid >= 0x80000000) timers.set(appid, LOOKS.map((ms) => deps.later(() => void look(appid), ms)));
    });
  } catch { off = null; }
  return { remove: () => { live = false; for (const appid of [...timers.keys()]) stop(appid); try { off?.(); } catch {} } };
}
