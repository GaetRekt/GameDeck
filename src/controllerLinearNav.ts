import { takeSteamFocus } from './core/steamFocus';
import { traceUi } from './core/uiTrace';
import { take } from './core/inputBus';

/** Decky/GamepadButton D-pad values (same enum family as ControllerScreen). */
export const DIR_LEFT = 11;
export const DIR_RIGHT = 12;

const FOCUSABLE = 'button,[role="button"],[tabindex],a[href],input,select,.Focusable';

function visible(el: HTMLElement): boolean {
  try {
    if (el.getAttribute('aria-hidden') === 'true') return false;
    if (el.getAttribute('tabindex') === '-1' && !el.classList.contains('Focusable')) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) return false;
    const s = el.ownerDocument.defaultView?.getComputedStyle(el);
    return !(s && (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity || 1) === 0));
  } catch { return false; }
}

/**
 * Direct navigation stops in a horizontal GameDeck action row.
 *
 * Steam's spatial navigator occasionally treats a wide card + a compact action/dropdown
 * as two vertical zones (↓ was required to reach the control drawn on the right).
 * This helper only handles an explicit ←/→ press and never runs on timers/renders, so it
 * does not recreate the old focus-yanking behaviour. Up/Down are left entirely to Steam.
 */
function enabled(el: HTMLElement): boolean {
  return !(el as HTMLButtonElement).disabled && el.getAttribute('aria-disabled') !== 'true';
}

export function linearRowCandidates(row: HTMLElement): HTMLElement[] {
  const all = Array.from(row.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(visible);
  return all.filter((el) => {
    let p = el.parentElement;
    while (p && p !== row) {
      if (p.matches?.(FOCUSABLE) && visible(p)) return false;
      p = p.parentElement;
    }
    return true;
  });
}

export function moveLinearRow(row: HTMLElement | null, target: HTMLElement | null, button: number, evt?: any): boolean {
  if (button !== DIR_LEFT && button !== DIR_RIGHT || !row || !target || !row.contains(target)) return false;
  const items = linearRowCandidates(row);
  if (items.length < 2) return false;
  const index = items.findIndex((el) => el === target || el.contains(target) || target.contains(el));
  if (index < 0) return false;
  const step = button === DIR_LEFT ? -1 : 1;
  let next = index + step;
  while (next >= 0 && next < items.length && !enabled(items[next])) next += step;
  if (next < 0 || next >= items.length) return false; // allow Steam to leave the row at its edge
  // A responsive action bar may wrap; horizontal intent must not cross its rows.
  const originBox = items[index].getBoundingClientRect(), nextBox = items[next].getBoundingClientRect();
  if (Math.min(originBox.bottom, nextBox.bottom) <= Math.max(originBox.top, nextBox.top)) return false;
  // Same rule as earlier vertical hand-offs: never cancel Steam's own move until
  // its navigation tree confirms that the destination really accepted controller focus.
  // A bare DOM focus() can visually focus an element while Steam's gamepad cursor stays put.
  const ok = takeSteamFocus(items[next], true);
  traceUi('rangée GameDeck ←/→', `${index + 1} → ${next + 1} / ${items.length} · ${ok ? 'focus pris' : 'refusé → navigation Steam'}`);
  if (!ok) return false;
  take(evt, 'controllerLinearNav', items[next]);
  return true;
}

export function linearRowButton(evt: any): boolean {
  const b = Number(evt?.detail?.button ?? -1);
  return moveLinearRow(evt?.currentTarget as HTMLElement | null, evt?.target as HTMLElement | null, b, evt);
}

/** The cell of a ControllerGrid's last row in the column of item ``slot`` (the last cell when that row is
 * shorter); null without a grid. Rows are the grid's children marked ``data-gd-grid-row``, its column count
 * ``data-gd-grid-columns``. */
export function lastRowCell(grid: Element | null | undefined, slot: number): HTMLElement | null {
  if (!grid) return null;
  const all = Array.from(grid.children || []), marked = all.filter((el) => el.hasAttribute?.('data-gd-grid-row')), rows = marked.length ? marked : all;
  const last = rows[rows.length - 1], columns = Number(grid.getAttribute?.('data-gd-grid-columns')) || rows[0]?.children?.length || 0;
  if (!last || !columns || !last.children?.length) return null;
  const column = slot >= 0 ? slot % columns : 0;
  return (last.children[Math.min(column, last.children.length - 1)] as HTMLElement | undefined) || null;
}

/** ▲ from the row under a grid (« Précédent » · « Suivant ») lands in the column the player went down
 * from — Steam kept the X of the centred button, the middle column. ``slot`` is the last item focused in the grid. False (Steam
 * moves as it would) for another button, or when that cell does not take the focus. */
export function upToColumn(grid: () => Element | null | undefined, slot: () => number) {
  return (evt: any): boolean => {
    if (Number(evt?.detail?.button) !== 9) return false;
    const cell = lastRowCell(grid(), slot());
    const control = cell && (cell.matches?.('button, [tabindex]') ? cell : cell.querySelector?.<HTMLElement>('button, [tabindex]'));
    if (!control || !takeSteamFocus(control, true)) return false;
    take(evt, 'controllerLinearNav', control);
    return true;
  };
}
