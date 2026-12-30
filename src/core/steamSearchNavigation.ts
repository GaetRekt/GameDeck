import { useEffect, useRef } from 'react';
import { takeVerifiedSteamFocus } from './steamFocus';
import { inlineSearchButton, nativeSearchCard } from './steamSearchBoundary';
import { onCapture, take } from './inputBus';

const CARD = '[role="link"].Focusable';
const ACTION = 'button:not(:disabled):not([aria-disabled="true"])';
type ReturnPoint = { current: HTMLElement | null };

function visible(el: HTMLElement): boolean {
  if (!el.isConnected) return false;
  const r = el.getBoundingClientRect();
  const s = el.ownerDocument.defaultView?.getComputedStyle(el);
  return r.width > 5 && r.height > 5 && s?.display !== 'none' && s?.visibility !== 'hidden';
}
function gameCard(el: HTMLElement | null): HTMLElement | null {
  return nativeSearchCard(el);
}

/** Cross only the boundary between Steam's search tiles and our separate portal tree. */
export function searchPanelButton(root: HTMLElement, back: ReturnPoint, evt: any,
  focus: (el: HTMLElement) => boolean = takeVerifiedSteamFocus): boolean {
  const button = Number(evt?.detail?.button ?? -1);
  if (![1, 2, 9, 10, 11, 12].includes(button) || !visible(root)) return false;
  const doc = root.ownerDocument;
  if (Array.from(doc.querySelectorAll<HTMLElement>('.ModalOverlayContent.active,[role="dialog"]')).some(visible)) return false;
  if (button === 1) {
    // Steam can draw the portal focus while routing OK to its native search tree.
    // Activate only our visibly focused, enabled button on this explicit A press.
    const action=(doc.activeElement as HTMLElement|null)?.closest<HTMLElement>(ACTION);
    if (!action || !root.contains(action) || !visible(action)) return false;
    take(evt, 'steamSearchNavigation', action);
    action.click();return true;
  }
  if (root.dataset?.gdSearchLayout === 'inline') return inlineSearchButton(root, back, evt, focus);
  const target = evt.target as HTMLElement | null;
  let next: HTMLElement | null = null;
  let origin: HTMLElement | null = null;
  if (button === 11 && target && root.contains(target)) {
    if (back.current && visible(back.current)) next = back.current;
  } else if (button === 12 && target && !root.contains(target)) {
    origin = gameCard(target);
    if (!origin || !visible(origin)) return false;
    const a = origin.getBoundingClientRect(), panel = root.getBoundingClientRect();
    if (panel.left < a.right - 4) return false;
    // Interior Steam moves remain native. Cross only from the last tile of this row.
    const interior = Array.from(doc.querySelectorAll<HTMLElement>(CARD)).some(el => {
      if (el === origin || root.contains(el) || !gameCard(el) || !visible(el)) return false;
      const r = el.getBoundingClientRect();
      return r.left > a.left + 4 && r.left < panel.left && Math.min(r.bottom, a.bottom) > Math.max(r.top, a.top);
    });
    if (interior) return false;
    next = Array.from(root.querySelectorAll<HTMLElement>(ACTION)).find(visible) || null;
  }
  if (!next || !focus(next)) return false;
  if (origin) back.current = origin;
  next.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  take(evt, 'steamSearchNavigation', next);
  return true;
}

export function useSteamSearchNavigation(ref: { current: HTMLElement | null }, query: string) {
  const back = useRef<HTMLElement | null>(null);
  useEffect(() => {
    back.current = null;
    const root = ref.current;
    if (!root) return;
    const doc = root.ownerDocument;
    const onButton = (evt: Event) => { searchPanelButton(root, back, evt); };
    const onKey = (evt: KeyboardEvent) => {
      const button = ({ ArrowUp: 9, ArrowDown: 10, ArrowLeft: 11, ArrowRight: 12, Enter: 1, Escape: 2 } as Record<string, number>)[evt.key];
      if (button) searchPanelButton(root, back, { target: evt.target, detail: { button }, native: evt });
    };
    const offButton = onCapture(doc, 'vgp_onbuttondown', onButton, 'steamSearchNavigation'), offKey = onCapture(doc, 'keydown', onKey, 'steamSearchNavigation');
    return () => { offButton(); offKey(); back.current = null; };
  }, [ref, query]);
}
