import React from 'react';
import { DIR_DOWN, DIR_UP, buttonOf, downloadsNavigationAvailable, steamStops, stopNav } from './steamDownloadsNav';
import { takeVerifiedSteamFocus, takeFirstSteamFocus } from './core/steamFocus';
import { onCapture } from './core/inputBus';
import { drawnNeighbours } from './core/steamGeometryNav';
import { focusedElement } from './core/uiTraceDescribe';
import { downloadsFocusRetry } from './core/downloadsFocusRetry';
import { traceUi } from './core/uiTrace';

/**
 * Up and Down follow the order DRAWN on Steam's Downloads page, Steam's lines and GameDeck's mixed.
 *
 * GameDeck's lines sit among Steam's (before « Up Next », in it, in « Scheduled », in « Completed »), but they are
 * not children of Steam's list in its navigation tree. One capture listener resolves each press from the screen:
 * the nearest stop drawn in that direction — a Steam stop (through its navigation tree, empty section shells left
 * out) or a GameDeck line. Steam → Steam stays Steam's own move; as soon as one side is GameDeck's, the move is
 * GameDeck's, and it is cancelled for Steam only once the focus really moved. Nothing runs on a refresh.
 */
export const ROW = '[data-gd-transfer-id]';

/** The stops of a GameDeck line, as Steam's own: the line itself (column 0), then its round buttons. */
export const rowStops = (row: HTMLElement) => [row, ...Array.from(row.querySelectorAll<HTMLElement>('.gd-steam-action'))];

export function rowAction(row: HTMLElement | null, column = 0): HTMLElement | null {
  if (!row) return null;
  const stops = rowStops(row);
  return stops[Math.min(Math.max(0, column), stops.length - 1)] || null;
}

function columnOf(row: HTMLElement, current: HTMLElement): number {
  const i = rowStops(row).findIndex((el, index) => el === current || (index > 0 && (el.contains(current) || current.contains(el))));
  return i < 0 ? 0 : i;
}

const FOLLOWS = 4, PRECEDES = 2;  // Node.DOCUMENT_POSITION_FOLLOWING / _PRECEDING
const ahead = (a: Node, b: Node, dir: 1 | -1) => !!(a.compareDocumentPosition(b) & (dir > 0 ? FOLLOWS : PRECEDES)) && !a.contains(b) && !b.contains(a);

/**
 * The next GameDeck line in that direction (when it comes before Steam's next stop), and Steam's stops, nearest first.
 * On this page the document order IS the drawn order (header, then the list top to bottom); geometry alone is
 * ambiguous where the scrolled list slides under Steam's fixed header (bench).
 */
export function drawnOrder(scope: HTMLElement, current: HTMLElement, dir: 1 | -1) {
  const from = current.closest<HTMLElement>(ROW), origin = from || current;
  let row: HTMLElement | null = null;
  for (const el of Array.from(scope.querySelectorAll<HTMLElement>(ROW))) {
    if (el === from || !el.isConnected || el.getBoundingClientRect().height < 8 || !ahead(origin, el, dir)) continue;
    if (dir > 0) { row = el; break; }
    row = el;  // the last one before
  }
  const steam = steamStops(origin, scope, dir);
  return { from, row: row && (!steam[0] || ahead(row, steam[0], dir)) ? row : null, steam };
}

export function useNativeDownloadsNavigation(scopeRef: React.MutableRefObject<HTMLElement | null>, count: number) {
  React.useEffect(() => {
    const scope = scopeRef.current, doc = scope?.ownerDocument;
    if (!scope || !doc || !count) return;
    const retries = downloadsFocusRetry(doc, () => scopeRef.current === scope && downloadsNavigationAvailable(scope));
    const onButton = (evt: any) => {
      const b = buttonOf(evt);
      if ((b !== DIR_DOWN && b !== DIR_UP) || !downloadsNavigationAvailable(scope)) return;
      const current = focusedElement(doc) as HTMLElement | null;
      if (!current || !scope.contains(current)) return;
      const dir = b === DIR_DOWN ? 1 : -1, { from, row, steam } = drawnOrder(scope, current, dir);
      if (row) {
        const dest = rowAction(row, from ? columnOf(from, current) : 0);
        if (!dest) return;
        const focus = () => { if (!dest.isConnected || !takeVerifiedSteamFocus(dest)) return false; dest.scrollIntoView({ block: 'nearest', inline: 'nearest' }); return true; };
        stopNav(evt, dest, 'steamDownloadsNativeNav');
        const ok = focus(); if (!ok) retries.frame(focus, 3);
        traceUi('Téléchargements · ligne suivante à l’écran', `Catalogue · ${ok ? 'focus pris' : 'focus différé'}`);
        return;
      }
      if (!from) return;  // Steam → Steam: Steam's own move.
      // Steam's own stop: its navigation tree says whether it took the focus (Steam draws it on the next frame).
      // Nothing drawn above the first line of the page: Steam's top bar, as from Steam's own first line.
      const top = steam.length || dir > 0 ? [] : drawnNeighbours(from, -1, { skip: el => scope.contains(el) || el.getBoundingClientRect().bottom > scope.getBoundingClientRect().top + 4 });
      const ok = takeFirstSteamFocus(steam.length ? steam : top);
      traceUi('Téléchargements · ligne suivante à l’écran', ok ? 'Steam' : 'rien au-delà → la ligne garde le focus');
      // Never Steam's graph order from a GameDeck line: it jumps back into Steam's list.
      stopNav(evt, undefined, 'steamDownloadsNativeNav');
    };
    const off = onCapture(doc, 'vgp_onbuttondown', onButton, 'steamDownloadsNativeNav');
    return () => { retries.remove(); off(); };
  }, [count]);
}
