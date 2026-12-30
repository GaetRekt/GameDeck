import { showManageMenu } from './steamLike';
import { rpc } from './steamCatalogState';
import { sanitizeFrontendError } from './core/frontendError';
import { tr, said } from './core/i18n';

/** « Programme lancé… » — a console: Torchlight II had been registered with its
 * diagnostic tool, and nothing in the interface let the player name the game's real program; the game had to be
 * imported a second time. The entry lists the programs of the game's own folder, the current one ticked; nothing
 * changes unless another one is picked. A game started by a client, an adopted shortcut and a Steam game have none. */
export function programChoiceMenuItem(g: any, setMsg: (message: string) => void, anchor?: () => EventTarget | undefined) {
  const id = String(g?.installed_game_id || '');
  if (!id || !g?.installed || g.adopted_shortcut || g.adopted_external || g.steam_native_link || typeof anchor !== 'function') return null;
  return { id: 'program-choice', label: tr('Programme lancé…','Launched program…'), onSelected: async () => {
    try {
      const listed = await rpc('get_game_programs')(id), rows = Array.isArray(listed?.items) ? listed.items : [];
      if (!listed?.ok || !rows.length) { setMsg(said.error(listed?.error || tr('Aucun programme trouvé dans le dossier du jeu','No program found in the game folder'))); return; }
      const shown = showManageMenu(anchor(), tr('Programme lancé','Launched program'), rows.map((row: any) => ({ label: String(row.relative || ''), current: !!row.current, onSelected: async () => {
        if (row.current) return;
        try {
          const done = await rpc('set_game_executable')(id, String(row.path || ''));
          setMsg(done?.ok ? said.ok(tr('Programme lancé : ','Launched program: ')) + String(row.relative || '') : said.error(done?.error || tr('Changement impossible','Could not change it')));
        } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e))); }
      } })));
      if (!shown) setMsg(said.error(tr('Menu indisponible','Menu unavailable')));
    } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e))); }
  } };
}
