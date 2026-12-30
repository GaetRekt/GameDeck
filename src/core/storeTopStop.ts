import { take } from './inputBus';

/**
 * In every rubric of the Catalogue « up » from its first control (a tile of the first shelf, the search field, a transfer) went on
 * to Steam's own search field, which the full-screen Store covers: the focus was at the top of the window, on nothing that could be seen.
 * « Up » from a control with nothing focusable above it in the view is now consumed; the focus stays where it is.
 */
const CONTROLS = 'button, [tabindex]:not([tabindex="-1"]), input, select, textarea, a[href]';

export function storeTopStop(event: any): boolean {
  const main = event.currentTarget as HTMLElement | null, target = event.target as HTMLElement | null;
  if (Number(event.detail?.button) !== 9 || !main || !target || !main.contains(target)) return false;
  const content = main.querySelector('[data-gd-store-page-content]');
  if (!content || !content.contains(target) || target.closest?.('[data-cx-sheet]')) return false;
  const top = target.getBoundingClientRect().top;
  const above = [...content.querySelectorAll<HTMLElement>(CONTROLS)].some(el => {
    if (el === target || el.contains(target) || target.contains(el)) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.bottom <= top + 4;
  });
  if (above) return false;
  take(event, 'storeTopStop');
  return true;
}
