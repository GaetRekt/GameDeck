import { useLayoutEffect } from 'react';
import { takeVerifiedSteamFocus } from './steamFocus';
import { onCapture } from './inputBus';

let intent: { query: string; id: string; at: number; departed: boolean } | null = null;
/** Session-only intent, created by activating a card, never by a refresh. */
export function rememberSearchCard(root: HTMLElement | null, query: string, target: Element | null) {
  const card = target?.closest<HTMLElement>('[data-gd-search-id]');
  const id = card?.getAttribute('data-gd-search-id');
  if (card && root?.contains(card) && id && card.getAttribute('aria-disabled') !== 'true')
    intent = { query, id, at: Date.now(), departed: false };
}

export function useSteamSearchFocusReturn(ref: { current: HTMLElement | null }, query: string) {
  useLayoutEffect(() => {
    const root = ref.current, doc = root?.ownerDocument, win = doc?.defaultView;
    if (!root || !doc || !win) return;
    let frame = 0;
    if (intent && (intent.query !== query || Date.now() - intent.at > 120000)) intent = null;
    if (intent?.departed) {
      const id = intent.id; intent = null;
      frame = win.requestAnimationFrame(() => {
        frame = 0;
        const card = Array.from(root.querySelectorAll<HTMLElement>('[data-gd-search-id]')).find(el => el.getAttribute('data-gd-search-id') === id);
        if (card && takeVerifiedSteamFocus(card)) card.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      });
    }
    const cancel = () => { if (frame) win.cancelAnimationFrame(frame); frame = 0; };
    const off = onCapture(doc, ['keydown', 'vgp_onbuttondown', 'pointerdown'], cancel, 'steamSearchFocusReturn');
    return () => {
      cancel(); off();
      // Query changes, virtualization and theme reparenting are not a game visit.
      if (intent?.query === query && !/\/search(?:[/?#]|$)/i.test(win.location.pathname + win.location.hash)) intent.departed = true;
    };
  }, [ref, query]);
}
