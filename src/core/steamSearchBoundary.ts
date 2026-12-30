import { nativeSearchAppId } from './nativeSearchArtworkTargets';
import { take } from './inputBus';
const ACTION = 'button:not(:disabled):not([aria-disabled="true"])';
export const searchElementVisible = (el: HTMLElement) => {
  const rect = el.getBoundingClientRect(), style = el.ownerDocument.defaultView?.getComputedStyle(el);
  return el.isConnected && rect.width > 5 && rect.height > 5 && style?.display !== 'none' && style?.visibility !== 'hidden';
};
export function nativeSearchCard(el: HTMLElement | null): HTMLElement | null {
  const card = el?.closest<HTMLElement>('[role="link"].Focusable');
  const image = card?.querySelector<HTMLImageElement>('img');
  const src = image?.currentSrc || image?.src || '';
  return image && (/\/steam\/apps\/|steamloopback\.host\/customimages\//i.test(src)
    || /^data:image\/svg\+xml/i.test(src) && nativeSearchAppId(image) > 0) ? card || null : null;
}
const center = (el: HTMLElement) => { const r = el.getBoundingClientRect(); return r.left + r.width / 2; };
const nearest = (items: HTMLElement[], origin: HTMLElement) => items.sort((a, b) => Math.abs(center(a) - center(origin)) - Math.abs(center(b) - center(origin)))[0] || null;

/** Explicit vertical boundary only. Native interior movement and tabs stay Steam-owned. */
export function inlineSearchButton(root: HTMLElement, back: { current: HTMLElement | null }, evt: any,
  focus: (el: HTMLElement) => boolean): boolean {
  const button = Number(evt?.detail?.button ?? -1), doc = root.ownerDocument;
  if (![2, 9, 10].includes(button)) return false;
  const active = doc.activeElement as HTMLElement | null;
  const target = active && root.contains(active) ? active : evt.target as HTMLElement | null;
  if (!target) return false;
  const actions = Array.from(root.querySelectorAll<HTMLElement>(ACTION)).filter(searchElementVisible);
  const cards = Array.from(doc.querySelectorAll<HTMLElement>('[role="link"].Focusable'))
    .filter(card => !root.contains(card) && !!nativeSearchCard(card) && searchElementVisible(card));
  let next: HTMLElement | null = null, origin: HTMLElement | null = null;
  if (root.contains(target) && (button === 9 || button === 2)) {
    const point = target.getBoundingClientRect();
    if (button === 9 && actions.some(action => action !== target && action.getBoundingClientRect().bottom <= point.top + 2)) return false;
    if (back.current && searchElementVisible(back.current)) next = back.current;
    else {
      const bottom = Math.max(...cards.map(card => card.getBoundingClientRect().bottom));
      next = nearest(cards.filter(card => card.getBoundingClientRect().bottom >= bottom - 5), target)
        || doc.querySelector<HTMLElement>('[role="tablist"] [role="tab"][aria-selected="true"]')
        || doc.querySelector<HTMLElement>('input[type="search"]');
    }
  } else if (!root.contains(target) && button === 10) {
    origin = nativeSearchCard(target);
    if (origin) {
      const box = origin.getBoundingClientRect(), grid = origin.closest('[role="grid"]');
      if (grid && grid.getBoundingClientRect().bottom > box.bottom + 60) return false;
      if (cards.some(card => card !== origin && card.getBoundingClientRect().top >= box.bottom - 2)) return false;
      const top = Math.min(...actions.map(action => action.getBoundingClientRect().top));
      next = nearest(actions.filter(action => action.getBoundingClientRect().top <= top + 5), origin);
    } else if (!cards.length && (target.matches('input[type="search"]') || target.getAttribute('role') === 'tab')) next = actions[0] || null;
  }
  if (!next || !searchElementVisible(next) || !focus(next)) return false;
  if (origin) back.current = origin;
  next.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  take(evt, 'steamSearchBoundary', next); return true;
}
