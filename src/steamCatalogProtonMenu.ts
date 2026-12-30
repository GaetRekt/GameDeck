import { confirmAction } from './controllerUx';
import { rpc } from './steamCatalogState';
import { protonChoiceWords } from './core/protonChoice';
import { sanitizeFrontendError } from './core/frontendError';
import { tr, said } from './core/i18n';

/** « Proton du jeu… » in the Manage menu of an installed game's page: what its Proton is, and — when the newest GE-Proton
 * is advised, or a way back is open — the change, after a confirmation that says it is for this game only (backend:
 * core/proton_choice.py). Asked when chosen, never while the menu is drawn. */
export function protonMenuItems(g: any, setMsg: (text: string) => void): any[] {
  const id = String(g?.installed_game_id || '');
  if (!g?.installed || !id || g?.steam_native_link) return [];
  return [{ label: tr('Proton du jeu…', 'Game’s Proton…'), group: 'files', onSelected: async () => {
    try {
      const r = await rpc('get_proton_choice')(id), words = protonChoiceWords(r?.ok ? r.choice : null);
      if (!words.line) { setMsg(tr('Ce jeu ne démarre pas par un Proton qui lui est propre.', 'This game does not start with a Proton of its own.')); return; }
      if (!words.which) { setMsg(words.line); return; }
      if (!await confirmAction(tr('Proton du jeu', 'Game’s Proton'), `${words.line} ${words.confirm}`, words.action)) return;
      const done = await rpc('set_proton_choice')(id, words.which);
      setMsg(done?.ok ? said.ok(tr('Réglé. Il s’applique au prochain lancement.', 'Set. It applies on the next launch.')) : said.error(sanitizeFrontendError(done?.error || tr('Proton inchangé.', 'Proton unchanged.'))));
    } catch (e) { setMsg(said.error(sanitizeFrontendError(e))); }
  } }];
}
