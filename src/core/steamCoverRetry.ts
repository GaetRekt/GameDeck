/** Duck Game, installed by GameDeck, had no cover in Steam's library nor on PS5
 * Dashboard's tiles. The automatic repair had given up after three failed tries (the picture service did not answer
 * then) and marked the shortcut done for good, while GameDeck had the cover all along. Steam's own record says whether
 * a shortcut has its portrait cover: one still without it is tried again, at most once a day. */
export const COVER_RETRY_MS = 86_400_000;

export function steamCoverMissing(appId: number, store: any = (globalThis as any).appStore): boolean {
  try {
    const app = appId ? store?.GetAppOverviewByAppID?.(appId) : null;
    if (!app || typeof store.GetCustomVerticalCapsuleURLs !== 'function') return false;
    const urls = store.GetCustomVerticalCapsuleURLs(app);
    return Array.isArray(urls) && urls.length === 0;
  } catch { return false; }
}

export function coverRetryDue(appId: number, last: number | undefined, now = Date.now(), store?: any): boolean {
  return (!last || now - last >= COVER_RETRY_MS) && steamCoverMissing(appId, store);
}

/** A shortcut the automatic repair marked done (`seen` holds its fingerprint) goes back in the queue when its cover is
 * still missing and was not retried in the last day; the date is kept so that it is not tried again before then. */
export function requeueGivenUp(state: { seen: Record<string, string>; retried?: Record<string, number> }, id: string, fp: string,
  appId: number, now = Date.now(), store?: any): boolean {
  if (state.seen[id] !== fp) return false;
  const retried = state.retried || (state.retried = {});
  if (!coverRetryDue(appId, retried[id], now, store)) return false;
  retried[id] = now; delete state.seen[id]; return true;
}

/** 1 499 shortcuts had a header in their portrait slot — Steam's record only says an
 * image is there. GameDeck lists, once per start, the shortcuts whose portrait picture is landscape; one marked done goes
 * back in the queue. */
export function requeueWideCover(state: { seen: Record<string, string> }, id: string, fp: string, appId: number,
  wide: Set<number> | null): boolean {
  if (!wide || state.seen[id] !== fp || !wide.has(appId)) return false;
  delete state.seen[id]; return true;
}
