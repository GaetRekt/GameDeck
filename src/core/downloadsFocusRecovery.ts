import { useLayoutEffect, useRef } from 'react';
import { takeFirstVerifiedSteamFocus, takeVerifiedSteamFocus } from './steamFocus';
import { focusedElement } from './uiTraceDescribe';
import { onCapture } from './inputBus';
import { downloadsNavigationAvailable, steamStops } from '../steamDownloadsNav';

/** A disappearing transfer/action returns to its line (Details), never to another game's install/cancel. */
export function useDownloadsFocusRecovery(panel: { current: HTMLElement | null }, rows: { current: (HTMLDivElement | null)[] }, _count: number, steam: { current: HTMLElement | null } = panel) {
  const mark = useRef<{ node: HTMLElement; index: number; id: string; rect: DOMRect; base: number } | null>(null);
  const doc = panel.current?.ownerDocument;
  const current = doc ? focusedElement(doc) as HTMLElement | null : null;
  if (current && panel.current?.contains(current)) {
    // The line itself is a stop (Steam's lines too, in the same page: those clear the mark).
    const action = current.closest<HTMLElement>('.gd-steam-action,[data-gd-transfer-id]');
    const index = action ? rows.current.findIndex(row => !!row?.contains(action)) : -1;
    mark.current = action && index >= 0 ? { node: action, index, id: rows.current[index]?.dataset.gdTransferId || '', rect: rows.current[index]!.getBoundingClientRect(), base: (steam.current || panel.current)!.getBoundingClientRect().top } : null;
  } else if (current?.isConnected && current.matches('button,[role="button"],[role="link"],input,select,textarea,a[href]')) mark.current = null;
  useLayoutEffect(() => {
    const saved = mark.current, root = panel.current, view = root?.ownerDocument.defaultView;
    if (!saved || saved.node.isConnected || !root || !view) return;
    let frame = view.requestAnimationFrame(() => {
      frame = 0; mark.current = null;
      if (!downloadsNavigationAvailable(root) || root.ownerDocument.visibilityState === 'hidden') return;
      const live = rows.current.filter((row): row is HTMLDivElement => !!row?.isConnected);
      const same = live.find(row => saved.id && row.dataset.gdTransferId === saved.id);
      if (same) { if (takeVerifiedSteamFocus(same)) same.scrollIntoView({ block: 'nearest', inline: 'nearest' }); return; }
      // The line is gone (GameDeck's lines sit among Steam's): the stop now drawn where it was — the line that took
      // its place, else the nearest one, Steam's or GameDeck's. The place moves with the page if the page scrolled.
      const scope = steam.current || root, r = saved.rect, top = r.top + scope.getBoundingClientRect().top - saved.base, probe = root.ownerDocument.createElement('div');
      // The probe stands above the whole page, so that every Steam stop of its column is « below » it, the one now drawn there included.
      probe.style.cssText = `position:fixed;left:${r.left}px;top:-100000px;width:${r.width}px;height:${r.height}px;visibility:hidden;pointer-events:none`;
      root.ownerDocument.body.appendChild(probe);
      const middle = (el: HTMLElement) => { const b = el.getBoundingClientRect(); return Math.abs(b.top + b.height / 2 - top - r.height / 2) + (b.width < r.width * 0.55 ? 10000 : 0); };  // lines before narrow actions
      try { takeFirstVerifiedSteamFocus([...live, ...steamStops(probe, scope, 1)].sort((a, b) => middle(a) - middle(b))); } finally { probe.remove(); }
    });
    const cancel = () => { if (frame) view.cancelAnimationFrame(frame); frame = 0; mark.current = null; };
    const off = onCapture(root.ownerDocument, ['keydown','vgp_onbuttondown','pointerdown'], cancel, 'downloadsFocusRecovery');
    return () => { if (frame) view.cancelAnimationFrame(frame); off(); };
  });
}
