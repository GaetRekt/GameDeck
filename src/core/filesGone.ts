import { counted, tr } from './i18n';

export { filesGone } from './storeSourceFacts';
/** A row of the library (all of them installed once): the same, said by the library itself. */
export const rowGone = (row: any): boolean => row?.installation_state === 'missing';
/** « 11 jeux · 8 aux fichiers introuvables »: a game whose files are gone is not one of the installed ones. */
export function libraryCount(rows: any[]): string {
  const gone = rows.filter(rowGone).length;
  return [counted(rows.length - gone, 'jeu', 'jeux', 'game', 'games'), gone ? tr(`${gone} aux fichiers introuvables`, `${gone} with missing files`) : ''].filter(Boolean).join(' · ');
}
