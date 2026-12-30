import { useEffect, useRef } from 'react';
import { focusLost } from './focusReturn';
import { takeVerifiedSteamFocus } from './steamFocus';

/** One explicit hand-off of the controller focus after a user action whose control
 * disappears (genre, « Les plus populaires », « Réessayer… ») or whose screen remounts
 * (back from a game). The target is resolved on the renders that follow, used at most
 * once: forced in the first 800 ms (it beats Steam's mount autoFocus to the top of the
 * page), later only when nothing visibly holds the focus. Expires after 15 s.
 * Never a recovery loop on every render or timer. */
export const HANDOFF_FORCE_MS = 800;
export const HANDOFF_EXPIRY_MS = 15000;
/** An arrival (`still`): data that comes late may still take the focus for this long, and only while the focus sits
 * where the screen's mount left it — a press that moved it, or a control the user chose, is never overridden. */
export const HANDOFF_ARRIVAL_MS = 5000;

export function useFocusHandoff(report?: (sample: {age_ms:number;reason:string;accepted?:boolean}) => void) {
  const observer=useRef(report);observer.current=report;
  const pending = useRef<{ resolve: () => HTMLElement | null; at: number; still?: () => boolean } | null>(null);
  useEffect(() => {
    const p = pending.current;
    if (!p) return;
    const timer = setTimeout(() => {
      if (pending.current !== p) return;
      const now = Date.now();
      if (now - p.at > HANDOFF_EXPIRY_MS) { pending.current = null; observer.current?.({age_ms:now-p.at,reason:'expired'}); return; }
      let el: HTMLElement | null = null;
      try { el = p.resolve(); } catch { el = null; }
      if (!el || !el.isConnected) { observer.current?.({age_ms:now-p.at,reason:'target-not-ready'}); return; } // the next render tries again
      pending.current = null;
      let unmoved=false;
      if(p.still&&now-p.at<HANDOFF_ARRIVAL_MS){try{unmoved=!!p.still();}catch{unmoved=false;}}
      const allowed=now-p.at<HANDOFF_FORCE_MS||unmoved||focusLost(el.ownerDocument);
      const accepted=allowed?takeVerifiedSteamFocus(el):false;
      if(allowed&&!accepted)pending.current=p; // React's next render may register the target; no polling.
      observer.current?.({age_ms:now-p.at,reason:allowed?'attempt':'late-active-focus',accepted});
    }, 60);
    return () => clearTimeout(timer);
  });
  return (resolve: () => HTMLElement | null, still?: () => boolean) => { pending.current = { resolve, at: Date.now(), still }; };
}

/** First control Steam can focus inside ``el`` (the element itself when it is one). */
export function firstControl(el: Element | null | undefined): HTMLElement | null {
  if (!el) return null;
  const own = el as HTMLElement;
  if (own.matches?.('button, [tabindex]')) return own;
  // A pointer-only Back shortcut can have role=button without being focusable.
  return el.querySelector<HTMLElement>('button, [tabindex]');
}
