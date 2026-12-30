import type { Feed, Transfer } from './steamDownloadsModel';

/**
 * Each GameDeck line goes where Steam shows the same state on its Downloads page.
 *   now       — under way (download, unpacking, install, verification, an error that asks for an action): before « Up Next »,
 *               or in Steam's large header when Steam itself downloads nothing;
 *   next      — waiting, paused, files ready to install: in « Up Next », after Steam's own lines;
 *   scheduled — an update found and not started: in « Scheduled »;
 *   completed — finished during this Steam session: in « Completed ».
 * No import at run time: the bench loads this file as it is.
 */
export type DownloadPlace = 'now' | 'next' | 'scheduled' | 'completed';
export const PLACES: DownloadPlace[] = ['now', 'next', 'scheduled', 'completed'];
const WAITING = new Set(['queued', 'paused', 'ready', 'needs-selection']);

export function placeOf(item: Transfer): DownloadPlace {
  if (item.kind === 'update') return 'scheduled';
  if (item.kind === 'completed') return 'completed';
  const status = String(item.status || '');
  if (item.error || item.identity_mismatch) return 'now';
  // A finished download whose automatic install is about to start is already « Preparing the install ».
  if (status === 'ready' && item.auto_install_requested === true && !item.auto_install_attempted_at) return 'now';
  return WAITING.has(status) ? 'next' : 'now';
}

/** Steam lists « Terminé » newest first. A finished GameDeck line is ranked by its date
 * among Steam's: the ones newer than every Steam line go above Steam's list (`first`), the others under it, newest first.
 * `steamNewest`: the newest completion time of Steam's own lines, in seconds (0: Steam has none; null: unknown — ours
 * then stay under its list, nothing says they are newer). */
export function downloadPlaces(feed: Feed, steamNewest: number | null = null): Record<DownloadPlace, Transfer[]> & { first: Transfer[] } {
  const out: Record<DownloadPlace, Transfer[]> & { first: Transfer[] } = { now: [], next: [], scheduled: [], completed: [], first: [] };
  for (const item of [...(feed.items || []), ...(feed.updates || []), ...(feed.completed || [])]) out[placeOf(item)].push(item);
  out.completed.sort((a, b) => Number(b.completed_at || 0) - Number(a.completed_at || 0));
  while (steamNewest !== null && out.completed.length && Number(out.completed[0].completed_at || 0) > steamNewest) out.first.push(out.completed.shift()!);
  return out;
}
/** The newest completion time of Steam's own finished downloads: 0 when it has none, null when its store cannot be read. */
export function steamNewestCompleted(w: any = typeof window === 'undefined' ? null : window): number | null {
  try { const done = w?.downloadsStore?.m_rgRecentlyCompleted; if (!done || typeof done[Symbol.iterator] !== 'function') return null; return Math.max(0, ...Array.from(done).map((x: any) => Number(x?.completed_time) || 0)); } catch { return null; }
}
