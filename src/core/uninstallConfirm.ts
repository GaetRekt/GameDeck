/** Before a game's files go, the question says first what is lost and
 * whether its saves have a copy — GameDeck's own or Ludusavi's (backend: domains/saves_health.py, through
 * get_catalog_saves). A save kept in the game's folder goes with it. The question opens on « Garder ».
 * The line says what Ludusavi finds now — no save yet, a folder it does not cover,
 * saves never copied, no Ludusavi at all — and « Copier puis désinstaller » is offered when a copy can be made: the
 * files go only once the copy holds the saves. Without Ludusavi nothing changes in the way of the uninstall. */
import { chooseDestructive, confirmDestructive } from './destructiveConfirm';
import { tr } from './i18n';

type Call = (name: string) => (...args: any[]) => Promise<any>;

const dateOf = (at: number, locale?: string) => {
  const when = new Date(at * 1000);
  return { fr: `${when.toLocaleDateString(locale || 'fr-FR')} à ${when.toLocaleTimeString(locale || 'fr-FR', { hour: '2-digit', minute: '2-digit' })}`,
    en: `${when.toLocaleDateString(locale || 'en-GB')} at ${when.toLocaleTimeString(locale || 'en-GB', { hour: '2-digit', minute: '2-digit' })}` };
};

/** « Sauvegarde: aucune copie » or « Sauvegarde: copie du  à 18:11 (Ludusavi) ». */
export function savesLine(last: any, locale?: string, state?: string): string {
  const at = Number(last?.at) || 0;
  if (at) {
    const d = dateOf(at, locale), by = last?.by === 'ludusavi' ? tr(' (outil de sauvegarde)', ' (save tool)') : tr(' (Catalogue)', ' (Catalog)');
    if (state === 'changed') return tr(`Sauvegarde : copie du ${d.fr}${by}, plus ancienne que les dernières parties.`, `Saves: copy of ${d.en}${by}, older than the latest saves.`);
    return tr(`Sauvegarde : copie du ${d.fr}${by}.`, `Saves: copy of ${d.en}${by}.`);
  }
  if (state === 'pending') return tr('Sauvegarde : des parties existent, aucune copie.', 'Saves: saves exist, no copy.');
  if (state === 'no-save') return tr('Sauvegarde : pas encore de partie enregistrée.', 'Saves: no saved game yet.');
  if (state === 'not-covered') return tr('Sauvegarde : dossier des parties non couvert, rien n’est copié.', 'Saves: the saves folder is not covered, nothing is copied.');
  if (state === 'unavailable') return tr('Sauvegarde : indisponible, l’outil de sauvegarde n’est pas installé.', 'Saves: unavailable, the save tool is not installed.');
  return tr('Sauvegarde : aucune copie connue de ses parties.', 'Saves: no known copy of its saves.');
}

/** What the copy said, when it did not hold the saves. */
export function copyFailure(r: any): string {
  const error = String(r?.error || '');
  if (error === 'unavailable') return tr('L’outil de sauvegarde n’est pas installé : aucune copie possible.', 'The save tool is not installed: no copy can be made.');
  if (error === 'running') return tr('Un jeu est en cours : la copie attend sa fin.', 'A game is running: the copy waits for its end.');
  if (error === 'nothing') return tr('Aucune partie trouvée à copier.', 'No save found to copy.');
  return tr('La copie des parties a échoué.', 'Copying the saves failed.');
}

/** The confirm function `nativeRemovalAction` takes, for the catalogue game `catalogId`. */
export function uninstallConfirm(catalogId: string, call: Call) {
  return async (title: string, body: string, button: string) => {
    let saves = '', canCopy = false;
    // A game with no catalogue entry, or a backend that does not say, asks without the line (« aucune copie » would be a guess).
    if (catalogId) try {
      const r = await call('get_catalog_saves')(catalogId);
      if (r?.last_copy) saves = savesLine(r.last_copy, undefined, r?.saves?.state);
      canCopy = !!r?.can_copy;
    } catch { /* the question goes without it */ }
    const choice = await chooseDestructive({ title, loss: saves ? [saves] : [], body, confirm: button,
      ...(canCopy ? { alternative: tr('Copier puis désinstaller', 'Copy, then uninstall') } : {}) });
    if (choice !== 'alternative') return choice === 'confirm';
    let copied: any;
    try { copied = await call('copy_catalog_saves')(catalogId); } catch (e: any) { copied = { ok: false, error: String(e?.message || e) }; }
    if (copied?.ok) return true;
    // The copy did not hold the saves: nothing is removed without a second, plain question.
    return confirmDestructive({ title, loss: [copyFailure(copied)], body, confirm: button });
  };
}
