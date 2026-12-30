import { useLayoutEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { catalogByAppId } from '../steamCatalogCache';
import { isSearchSurface, queryFromSurface, surfaceGate } from '../steamNativeV2State';
import { outsideGames, steamUiIdle } from './gameActivity';
import { SearchArtworkImage } from './searchArtworkImage';
import { onCapture } from './inputBus';
import { nativeSearchArtworkTargets, searchArtworkMutationRelevant, type SearchArtworkTarget } from './nativeSearchArtworkTargets';

/** Cache-only visual fallback: no artwork writes, RPC, global CSS or Steam mutation. */
export function NativeSearchArtwork({ realm }: { realm: { current: HTMLElement | null } }) {
  const [targets, setTargets] = useState<SearchArtworkTarget[]>([]);
  useLayoutEffect(() => {
    const doc = realm.current?.ownerDocument, win = doc?.defaultView;
    if (!doc || !win) return;
    let stopped = false, timer: number | null = null, previous: SearchArtworkTarget[] = [];
    const scan = () => {
      if (stopped) return;
      const next = !isSearchSurface(doc) || queryFromSurface(doc).length < 2 ? []
        : steamUiIdle(doc) ? previous : nativeSearchArtworkTargets(doc, catalogByAppId);
      if (next.length === previous.length && next.every((row, i) => row.image === previous[i].image && row.container === previous[i].container && row.game === previous[i].game && row.key === previous[i].key)) return;
      previous = next; setTargets(next);
    };
    const schedule = () => { if (!stopped && timer === null) timer = win.setTimeout(() => { timer = null; scan(); }, 300); };
    const gate = surfaceGate(() => isSearchSurface(doc), win, () => schedule());
    const observer = new win.MutationObserver(records => {
      if (!previous.length && !gate.seen()) return;
      if (searchArtworkMutationRelevant(records) || records.some(record => record.type === 'characterData' && previous.some(row => row.container.contains(record.target)))) schedule();
    });
    const off = onCapture(doc, ['input','change','visibilitychange','scroll'], schedule, 'nativeSearchArtwork');
    const windowEvents = ['popstate','hashchange','gamedeck-catalog-changed'];
    windowEvents.forEach(event => win.addEventListener(event, schedule));
    if (window !== win) window.addEventListener('gamedeck-catalog-changed', schedule);
    // The whole-document observer is off during a game (outsideGames); one scan when it ends.
    const offGame = outsideGames(() => { observer.observe(doc.documentElement, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['src'] }); return () => observer.disconnect(); }, schedule);
    schedule();
    return () => {
      stopped = true; if (timer !== null) win.clearTimeout(timer); observer.disconnect(); gate.stop(); offGame();
      off();
      windowEvents.forEach(event => win.removeEventListener(event, schedule));
      if (window !== win) window.removeEventListener('gamedeck-catalog-changed', schedule);
    };
  }, [realm]);
  return <>{targets.filter(row => row.container.isConnected).map(row => createPortal(<SearchArtworkImage game={row.game} fill />, row.container, row.key))}</>;
}
