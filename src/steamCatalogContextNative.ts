import { nativeSupplementLayoutInset } from './steamCatalogNativePlacement';
import { onCapture } from './core/inputBus';
import { nativeTabsGuard } from './steamCatalogNativeTabsGuard';
import { useEffect, useLayoutEffect, useState, type RefObject } from 'react';
import { matchNativeTab, tabMutationsAreRelevant, type SteamContextTab } from './steamCatalogContextTabs';
export { tabMutationsAreRelevant } from './steamCatalogContextTabs';
/** Reuse Steam's native app-details tabs without adding another focus island. */
export function useSteamNativeContextTabs(gameId: string, bridgeRef: RefObject<HTMLSpanElement>) {
  const [tab, setTab] = useState<SteamContextTab>('activity');
  const [activeTab,setActiveTab]=useState<HTMLElement|null>(null);
  const [nativeHost, setNativeHost] = useState<HTMLElement | null>(null);
  useEffect(() => setTab('activity'), [gameId]);
  useLayoutEffect(() => {
    const doc = bridgeRef.current?.ownerDocument;
    if (!doc) return;
    let host: HTMLElement | null = null;
    let observer: MutationObserver | null = null;
    let classObserver: MutationObserver | null = null;
    let watchedTabs: HTMLElement[] = [];
    let raf = 0;
    const guard = nativeTabsGuard(doc, () => schedule());
    const selector = 'button,[role="button"],[role="tab"],[tabindex="0"]';
    const scan = () => {
      const byId = new Map<SteamContextTab, HTMLElement>();
      for (const el of Array.from(doc.querySelectorAll(selector)) as HTMLElement[]) {
        const id = matchNativeTab(el);
        if (id && !byId.has(id)) byId.set(id, el);
      }
      const ids: SteamContextTab[] = ['activity', 'custom', 'community', 'info'];
      // Steam's app-details tabs vary by build, game type and locale. Requiring all
      // four tabs made the GameDeck supplement disappear entirely on valid non-Steam
      // pages where Steam exposes only a subset. Use every recognized native tab and
      // keep the bridge alive as long as at least one real tab exists.
      const presentIds = ids.filter((id) => byId.has(id));
      if (!presentIds.length) return;
      const els = presentIds.map((id) => byId.get(id)!) as HTMLElement[];
      const sameTabs = watchedTabs.length === els.length && watchedTabs.every((el, i) => el === els[i]);
      if (!sameTabs) {
        classObserver?.disconnect();
        watchedTabs = els;
        const Mutation = doc.defaultView?.MutationObserver;
        if (Mutation) {
          classObserver = new Mutation((records) => { if (tabMutationsAreRelevant(records)) schedule(); });
          for (const el of els) classObserver.observe(el, { attributes: true, attributeOldValue: true, attributeFilter: ['class'] });
        }
      }
      // Smallest element holding every recognized tab. The old « tighter » pass walked
      // UP from that element when the tabs were its direct children (or when only one tab
      // existed) and ended on <html>: the supplement was then never inserted at all.
      let bar: HTMLElement | null = els[0].parentElement;
      while (bar && bar !== doc.body && !els.every((el) => bar!.contains(el))) bar = bar.parentElement;
      if (!bar || bar === doc.body) return;
      if (!host || !host.isConnected) {
        host = doc.createElement('div');
        host.id = 'gamedeck-native-tab-supplement';
        host.dataset.gamedeckNativeSupplement = '1';
        host.style.width = '100%';
        host.style.boxSizing = 'border-box';
        host.style.pointerEvents='none';
        host.setAttribute('data-gamedeck-noninteractive', '1');
        setNativeHost(host);
      }
      let activeId: SteamContextTab = presentIds.includes('activity') ? 'activity' : presentIds[0];
      let activeEl = byId.get(activeId)!;
      for (const id of presentIds) {
        const el = byId.get(id)!;
        const cls = String(el.className || '').toLowerCase();
        if (el.getAttribute('aria-selected') === 'true' || el.getAttribute('aria-pressed') === 'true' || /(^|\s)(active|selected)(\s|$)/.test(cls)) {
          activeId = id;
          activeEl = el;
          break;
        }
      }
      setTab(activeId);setActiveTab(activeEl);
      let panel: HTMLElement | null = null;
      const controls = String(activeEl.getAttribute('aria-controls') || '').trim();
      if (controls) panel = doc.getElementById(controls);
      if (!panel) {
        const labelled = String(activeEl.id || '').trim();
        if (labelled) {
          try { panel = doc.querySelector(`[role="tabpanel"][aria-labelledby="${CSS.escape(labelled)}"]`) as HTMLElement | null; } catch {}
        }
      }
      if (!panel) {
        const candidates = Array.from((bar.parentElement || doc.body).querySelectorAll('[role="tabpanel"]')) as HTMLElement[];
        panel = candidates.find((x: any) => x.getAttribute('aria-hidden') !== 'true' && x.style?.display !== 'none') || null;
      }
      // Never inject *inside* Steam's Activity panel: older builds could blank the
      // page and steal the controller. For Activity we attach the supplement as a
      // sibling immediately after the native panel, preserving Steam's own subtree.
      // Other tabs keep the historical in-panel placement.
      if (activeId === 'activity' && panel && !bar.contains(panel) && panel.parentElement) {
        const parent = panel.parentElement, next = panel.nextSibling;
        if (host.parentElement !== parent || host.previousSibling !== panel) parent.insertBefore(host, next);
      } else if (panel && !bar.contains(panel)) {
        if (host.parentElement !== panel || panel.firstElementChild !== host) panel.insertBefore(host,panel.firstChild);
      } else {
        const parent = bar.parentElement;
        if (parent) {
          const next=bar.nextSibling;
          if (host.parentElement !== parent || host.previousSibling !== bar) parent.insertBefore(host,next);
        }
      }
      // Theme tab bars may overlap the next flow sibling. Inset only our own host.
      if(host?.isConnected){
        const inset=nativeSupplementLayoutInset(bar,host);
        const value=inset+'px';if(host.style.paddingTop!==value)host.style.paddingTop=value;}
    };
    const schedule = () => {
      if (raf || guard.held()) return;
      raf = (doc.defaultView?.requestAnimationFrame || requestAnimationFrame)(() => { raf = 0; guard.ran(); scan(); });
    };
    const onClick = () => schedule();
    // Steam mutates its page all the time (clock, friends, animations) and the
    // supplement's own renders are mutations too: each one cost a scan of every button of
    // the document. Structural changes are only element additions/removals outside the
    // supplement, and they are coalesced to one scan per 300 ms. Clicks and tab class
    // changes still rescan on the next frame.
    let structuralTimer: any = null;
    const structural = (records: MutationRecord[]) => {
      if (structuralTimer) return;
      const relevant = records.some((r) => {
        if (host && host.contains(r.target)) return false;
        if (r.type === 'attributes') return true;
        const elements = (nodes: NodeList) => Array.from(nodes).some((n) => n.nodeType === 1 && !(host && (n === host || host.contains(n))));
        return elements(r.addedNodes) || elements(r.removedNodes);
      });
      if (!relevant) return;
      structuralTimer = (doc.defaultView || window).setTimeout(() => { structuralTimer = null; schedule(); }, 300);
    };
    scan();
    const Mutation = doc.defaultView?.MutationObserver;
    if (Mutation) {
      observer = new Mutation(structural);
      observer.observe(doc.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['aria-selected', 'aria-pressed'] });
    }
    const offClick = onCapture(doc, 'click', onClick, 'steamCatalogContextNative');
    return () => {
      if (raf) { try { (doc.defaultView?.cancelAnimationFrame || cancelAnimationFrame)(raf); } catch {} }
      if (structuralTimer) { try { (doc.defaultView || window).clearTimeout(structuralTimer); } catch {} structuralTimer = null; }
      observer?.disconnect(); guard.stop();
      classObserver?.disconnect();
      watchedTabs = [];
      offClick();
      try { host?.remove(); } catch {}
      setNativeHost(null);
    };
  }, [gameId, bridgeRef]);
  return { tab, nativeHost, activeTab };
}
