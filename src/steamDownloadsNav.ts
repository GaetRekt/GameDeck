import { takeSteamFocus } from './core/steamFocus';
import { takeFirstSteamFocus } from './core/steamFocus';
import { drawnNeighbours } from './core/steamGeometryNav';
import { take } from './core/inputBus';
export { takeSteamFocus, takeFirstSteamFocus };

/**
 * Steam's stops around a GameDeck line on the Downloads page, resolved from what is drawn.
 *
 * Steam's gamepad graph does not follow what is drawn once GameDeck's lines sit among Steam's, so the
 * neighbours come from the geometry the user sees (core/steamGeometryNav), only controls Steam can really focus.
 * Steam's top bar (search, notifications) is never a target: only the page is searched.
 * A focusable section that remembers an old child (« Scheduled (2) ») or an empty full-width shell
 * (« Up Next (0) ») is never a stop; a real queue line always carries artwork or controls.
 */
export const DIR_UP = 9, DIR_DOWN = 10;
const OURS = '[data-gd-transfer-id],[data-gd-downloads-host],[data-gamedeck-downloads-panel]';

/** A visible Steam/plugin dialog owns input, including while our retries are pending. */
export function downloadsNavigationAvailable(panel: HTMLElement): boolean {
  if (!panel.isConnected) return false;
  return !Array.from(panel.ownerDocument.querySelectorAll<HTMLElement>('.ModalOverlayContent.active,[role="dialog"]')).some(el => {
    const box = el.getBoundingClientRect(), style = el.ownerDocument.defaultView?.getComputedStyle(el);
    return box.width > 5 && box.height > 5 && style?.display !== 'none' && style?.visibility !== 'hidden';
  });
}

function likelyNativeStop(el: HTMLElement): boolean {
  if (el.matches('button,a[href],input,select,textarea,[role="button"]')) return true;
  if (el.classList.contains('Focusable')) return true;
  const ti = el.getAttribute('tabindex');
  return ti != null && ti !== '-1';
}

/** A section container wrapping another wide stop restores its last child: keep the concrete line instead. */
function isCompositeSection(el: HTMLElement, pool: HTMLElement[]): boolean {
  let outer: DOMRect;
  try { outer = el.getBoundingClientRect(); } catch { return false; }
  if (outer.width < 40 || outer.height < 40) return false;
  for (const child of pool) {
    if (child === el || !el.contains(child)) continue;
    let inner: DOMRect;
    try { inner = child.getBoundingClientRect(); } catch { continue; }
    if (inner.width >= outer.width * 0.55 && inner.height >= 28 && inner.height < outer.height - 8) return true;
  }
  return false;
}

function isSectionShell(el: HTMLElement, line: DOMRect, pool: HTMLElement[]): boolean {
  // A Steam section that holds GameDeck's lines (« Up Next » with ours at its end) is a wrapper, never a stop.
  if (el.querySelector(OURS) || isCompositeSection(el, pool)) return true;
  if (el.matches('button,a[href],input,select,textarea,[role="button"]')) return false;
  if (el.querySelector('img,svg,button,[role="button"],input,select,textarea,a[href]')) return false;
  try { return el.getBoundingClientRect().width >= line.width * 0.9; } catch { return false; }
}

/** Steam's stops drawn below (dir=1) or above (dir=-1) ``origin`` in ``scope``, nearest first, GameDeck's left out. */
export function steamStops(origin: HTMLElement, scope: HTMLElement, dir: 1 | -1): HTMLElement[] {
  const raw = drawnNeighbours(origin, dir, { scope, skip: el => !!el.closest(OURS) });
  const line = origin.getBoundingClientRect();
  const usable = raw.filter(el => !isSectionShell(el, line, raw));
  const concrete = usable.filter(likelyNativeStop);
  const list = concrete.length ? concrete : usable;
  // A real queue line before a narrow section action such as « Clear all », both ways.
  const wide = line.width * 0.55;
  return [...list.filter(el => el.getBoundingClientRect().width >= wide), ...list.filter(el => el.getBoundingClientRect().width < wide)];
}

export function stopNav(evt: any, into?: any, owner = 'steamDownloadsNav') { take(evt, owner, into); }

export function buttonOf(evt: any): number {
  return Number(evt?.detail?.button ?? -1);
}
