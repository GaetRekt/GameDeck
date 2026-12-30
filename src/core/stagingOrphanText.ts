/** The wording of the abandoned-download row of the Storage screen (core/stagingOrphans.tsx). */
import { tr } from './i18n';
export type Orphan = { name: string; reason: string; title: string; bytes: number; first: string };
const SHOWN = 5;

/** What the confirmation names: the game when a transfer still tells it, else the first file of the folder. */
export function orphanLabel(o: Orphan, bytes: (n: number) => string): string {
  const what = o.title || o.first || o.name;
  const why = o.reason === 'installed' ? tr('jeu installé','game installed') : o.reason === 'cancelled' ? tr('téléchargement annulé','download cancelled') : tr('sans transfert','no transfer');
  return `${what} (${why}, ${bytes(o.bytes)})`;
}

export function orphansQuestion(items: Orphan[], bytes: (n: number) => string): string {
  const listed = items.slice(0, SHOWN).map((o) => orphanLabel(o, bytes)).join(' ; ');
  const rest = items.length - SHOWN;
  const more = rest > 0 ? tr(` ; et ${rest} autre${rest > 1 ? 's' : ''}`,`; and ${rest} more`) : '';
  return tr(`Supprimer ${items.length > 1 ? `ces ${items.length} dossiers` : 'ce dossier'} de téléchargement ? ${listed}${more}. Aucun jeu installé n’est touché.`,`Delete ${items.length > 1 ? `these ${items.length} download folders` : 'this download folder'}? ${listed}${more}. No installed game is touched.`);
}

export function orphansRow(count: number): string {
  return tr(`${count} dossier${count > 1 ? 's' : ''} que plus aucun transfert n’utilise. Appuyer pour voir la liste et les supprimer.`,`${count} folder${count > 1 ? 's' : ''} no transfer uses any more. Press to see the list and delete them.`);
}

export function orphansResult(result: any, bytes: (n: number) => string): string {
  const kept = Array.isArray(result?.refused) ? result.refused.length : 0;
  if (!Array.isArray(result?.removed) || !result.removed.length) return tr('Rien n’a été supprimé','Nothing was deleted');
  return tr(`${bytes(Number(result.bytes) || 0)} libérés` + (kept ? ` · ${kept} dossier${kept > 1 ? 's' : ''} gardé${kept > 1 ? 's' : ''}, repris par un transfert` : ''),`${bytes(Number(result.bytes) || 0)} freed` + (kept ? ` · ${kept} folder${kept > 1 ? 's' : ''} kept, taken back by a transfer` : ''));
}
