/** The program a game starts is gone (its state « degraded ») and one sure copy is in its folder: « Utiliser le nouveau programme »
 * takes the place of « Réparer l’installation » (core/program_moved.py says which one). A shortcut's own target is Steam's to change:
 * its program alone, never its start folder nor its options, then read again. */
import { useEffect, useState } from 'react';
import { sanitizeFrontendError } from './frontendError';
import { tr, said } from './i18n';

export type ProgramDeps = { rpc: (name: string, ...args: any[]) => Promise<any>; info: (appId: number, fresh: boolean) => Promise<any> };
/** Steam's part of a change of program, undone whole when a step fails; '' when it is done, else why not. */
export async function changeShortcutProgram(deps: ProgramDeps, appId: number, catalogId: string, r: any): Promise<string> {
  const sid = Number(r?.steam_appid || appId || 0), next = String(r?.executable || ''), previous = String(r?.previous_executable || '');
  const apps = (window as any).SteamClient?.Apps, setter = apps?.SetShortcutExe;
  if (!sid || typeof setter !== 'function') return tr('Steam ne permet pas de modifier la cible de ce raccourci', 'Steam does not allow changing the target of this shortcut');
  const set = async (path: string) => { await Promise.resolve(setter.call(apps, sid, `"${path.replace(/"/g, '\\"')}"`)); return deps.rpc('refresh_adopted_shortcut', catalogId, await deps.info(sid, true)); };
  try {
    const refreshed = await set(next);
    if (!refreshed?.ok) throw new Error(refreshed?.error || tr('Relecture Steam impossible', 'Could not read Steam again'));
    const recorded = await deps.rpc('record_adopted_executable_recovery_for_catalog', catalogId, previous, next);
    if (!recorded?.ok) throw new Error(recorded?.error || tr('Historique impossible', 'Could not record the history'));
    return '';
  } catch (e: any) {
    if (previous) try { await set(previous); } catch { /* Steam keeps what it has */ }
    return tr('Changement annulé · ancien .exe restauré · ', 'Change cancelled · old .exe restored · ') + sanitizeFrontendError(e?.message || e);
  }
}
/** « Utiliser le nouveau programme »: done at once; '' when it is, else why not. */
export async function startNewProgram(deps: ProgramDeps, appId: number, catalogId: string): Promise<string> {
  const r = await deps.rpc('use_moved_program_for_catalog', catalogId).catch((e: any) => ({ ok: false, error: sanitizeFrontendError(e?.message || e) }));
  if (!r?.ok) return String(r?.error || tr('Modification refusée', 'Change refused'));
  return r.requires_steam_update ? changeShortcutProgram(deps, appId, catalogId, r) : '';
}
/** A game's page: the new program of a game whose own is gone ('' when there is none, or more than one), and what its first button does. */
export function useNewProgram(deps: ProgramDeps, page: { g: any; appId: number; setG: (g: any) => void; setBusy: (text: string) => void; setMsg: (text: any) => void }) {
  const { g, appId, setG, setBusy, setMsg } = page, gone = g.installation_state === 'degraded', [movedProgram, setFound] = useState('');
  useEffect(() => {
    let live = true; setFound('');
    if (gone && g.id) void deps.rpc('get_moved_program_for_catalog', g.id).then((r) => { if (live && r?.ok) setFound(String(r.relative || '')); }, () => undefined);
    return () => { live = false; };
  }, [g.id, gone]);
  const takeNewProgram = async () => {
    setBusy(tr('Application…', 'Applying…')); setMsg('');
    try {
      const why = await startNewProgram(deps, appId, g.id), fresh = await deps.rpc('get_catalog_entry', g.id);
      if (fresh?.id) setG(fresh);
      setMsg(why ? said.error(why) : said.ok(tr('Nouveau programme en place', 'New program in place')));
    } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e))); } finally { setBusy(''); }
  };
  return { movedProgram, takeNewProgram };
}
export const newProgramWords = () => tr('Utiliser le nouveau programme', 'Use the new program');
/** The first action of an installed game that cannot start, on its page of the library: it opens the Catalogue's options. */
export const repairWords = (state: unknown): string => state === 'offline' ? tr('Reconnecter / gérer', 'Reconnect / manage') : state === 'missing' ? tr('Réinstaller…', 'Reinstall…') : tr('Réparer l’installation', 'Repair the install');
