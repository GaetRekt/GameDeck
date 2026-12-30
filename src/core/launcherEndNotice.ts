import { notify } from '../controllerFiles';
import { tr } from './i18n';

/**
 * A launcher's game that closed a few seconds after its mode was chosen: said once (see the backend's
 * `launcher_short_end`). The answer to a game's stop carries `launcher_end` then; anything else says nothing.
 */
export const AGAIN = tr('S’il n’a pas été quitté volontairement : le relancer une fois. S’il se referme encore, ouvrir Clients tiers, ce jeu, puis « Vérifier le raccourci ».','If you did not quit it yourself: launch it once more. If it closes again, open Launchers, this game, then “Check the shortcut”.');
const said: string[] = [];

export function sayLauncherEnd(appId: number, reply: any, say: (title: string, body: string) => void = notify): boolean {
  const end = reply?.launcher_end;
  if (!end || typeof end.title !== 'string' || !end.title.trim() || !Number.isInteger(end.seconds) || end.seconds < 0 || end.seconds > 120 || !Number.isInteger(end.at)) return false;
  const key = `${Number(appId) >>> 0}:${end.at}`;
  if (said.includes(key)) return false;             // the same launch, told twice by Steam
  said.push(key); if (said.length > 32) said.shift();
  try { say(tr(`${end.title.trim().slice(0, 70)} · fermé après ${end.seconds} s`,`${end.title.trim().slice(0, 70)} · closed after ${end.seconds} s`), typeof end.hint === 'string' && end.hint.trim() ? end.hint.trim().slice(0, 240) : AGAIN); } catch {}
  return true;
}
