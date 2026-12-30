/** Immediate, local install badge of a Store grid row. The catalogue index is rebuilt
 * after every install/uninstall and the grid keeps its previous cards meanwhile. */
type Row = { id: string; installed: boolean; installed_game_id: string; update_available: boolean };

export function patchInstalled<T extends Row>(rows: T[], id: string, installed: boolean, gameId = ''): T[] {
  if (!id || !rows.some(row => row.id === id && (row.installed !== installed || (installed && !!gameId && row.installed_game_id !== gameId)))) return rows;
  return rows.map(row => row.id !== id ? row : {
    ...row, installed, installed_game_id: installed ? (gameId || row.installed_game_id) : '',
    update_available: installed ? row.update_available : false,
  });
}

/** Reasons carried by `gamedeck-catalog-changed` that end an installation. */
export const removalReason = (reason: unknown): boolean => reason === 'uninstalled' || reason === 'detached';

/** Adult content out of the Catalogue — Sélection (« Au hasard » included), « Tous les jeux »
 * and the search — unless the player shows it (setting `catalog_show_adult`, off by default), as Découvrir does. A card is adult
 * by its data only (`adult: true`, set by the backend: core/adult_content.py). The merged store keeps receiving the mark: its
 * own setting decides there. Here, beside the grid's other pure rules: the benches load the screens with their imports. */
export const showsAdult = (settings: any): boolean => settings?.catalog_show_adult === true;

const isAdult = (x: any): boolean => !!x && typeof x === 'object' && x.adult === true;
/** A title whose letters were lost on the way — storeSourceFacts.lostLetters, written again here since this module imports
 *  nothing (the benches load it alone); a test gives both the same titles. */
export function lostLetters(title: string): boolean {
  const t = String(title || '').trim();
  if (/\?{2,}|\?[\p{L}\p{N}]/u.test(t)) return true;
  return /\s\?$/.test(t) && !/^(?:qui|que|quoi|où|ou|quand|comment|pourquoi|combien|est-ce|who|what|where|when|why|how|which|do|does|are|is|can|will)\b/i.test(t);
}
/** A card whose title lost its letters on the way (« Ninja Gaiden ? », « 1/2 Summer /???????? ») is no card of the
 *  Catalogue, whatever the setting: the merged store does not take it either. */
const lostCard = (x: any): boolean => !!x && typeof x === 'object' && typeof x.title === 'string' && typeof x.id === 'string'
  && lostLetters(x.title) && !(typeof x.display_title === 'string' && x.display_title.trim() && !lostLetters(x.display_title));

/** The same answer without its adult cards, in every list it holds (`items`, `results`, a shelf's `games`…), up to four
 * levels down; the answer itself when the player shows adult content or nothing was taken away. */
export function withoutAdult<T>(answer: T, show = false, depth = 0): T {
  if (depth > 4 || !answer || typeof answer !== 'object') return answer;
  if (Array.isArray(answer)) {
    let changed = false;
    const kept: any[] = [];
    for (const x of answer) {
      if ((!show && isAdult(x)) || lostCard(x)) { changed = true; continue; }
      const y = withoutAdult(x, show, depth + 1);
      if (y !== x) changed = true;
      kept.push(y);
    }
    return (changed ? kept : answer) as any;
  }
  let out: any = null;
  for (const [key, value] of Object.entries(answer as any)) {
    if (!value || typeof value !== 'object') continue;
    if (!show && isAdult(value) && key !== 'game') continue;
    const next = withoutAdult(value, show, depth + 1);
    if (next !== value) { out = out || { ...(answer as any) }; out[key] = next; }
  }
  return (out || answer) as T;
}

/** The folded filters of « Tous les jeux » say what is chosen. */
/** What the folded « Filtres » button says: the filters that differ from « everything », in a few words. */
export function filtersSummary(state: string, provider: string, category: string, labels: { state: (v: string) => string; provider: (v: string) => string; category: (v: string) => string }): string {
  const parts = [state !== 'all' ? labels.state(state) : '', provider !== 'all' ? labels.provider(provider) : '', category !== 'all' ? labels.category(category) : ''].filter(Boolean);
  return parts.join(' · ');
}
