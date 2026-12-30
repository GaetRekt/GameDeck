import { nativeSearchAppId } from './nativeSearchArtworkTargets';

export type SearchPortal = { host: HTMLElement; rows: any[]; query: string };
/** Own nodes only, beside the native grid, never inside its virtualized rows. */
export function createSteamSearchSurface(doc: Document, id: string) {
  let lastQuery = '', seen = new Set<number>();
  return (rows: any[], query: string): SearchPortal | null => {
    if (query !== lastQuery) { lastQuery = query; seen.clear(); }
    const selected = doc.querySelector<HTMLElement>('[role="tablist"] [role="tab"][aria-selected="true"]');
    const control = selected?.getAttribute('aria-controls') || '';
    const panel = control ? doc.getElementById(control) : null;
    // Measured ARIA identities on a console: do not inject game offers into Friends,
    // Library or Tools, or guess a target from translated text / hashed classes.
    const allowed = /(?:All|Store)_Content$/.test(control);
    const win = doc.defaultView, box = panel?.getBoundingClientRect();
    if (!allowed || !panel || panel.getAttribute('role') !== 'tabpanel' || !box?.width || !box.height || !win) {
      doc.getElementById(id)?.remove(); return null;
    }
    const grid = panel.querySelector<HTMLElement>('[role="grid"]');
    for (const image of Array.from(panel.querySelectorAll<HTMLImageElement>('[role="grid"] img')).slice(0, 512)) {
      if (image.closest('[data-gamedeck-search-panel]')) continue;
      const appid = nativeSearchAppId(image);
      if (appid && seen.size < 2048) seen.add(appid);
    }
    const ids = new Set<string>();
    const extra = rows.filter(row => {
      if (!row?.id || ids.has(row.id)) return false;
      ids.add(row.id);
      const appid = Number(row.steam_appid) >>> 0;
      return !appid || !seen.has(appid);
    }).slice(0, 8);
    if (!extra.length) { doc.getElementById(id)?.remove(); return null; }
    const parent = grid?.parentElement || panel;
    // A grid in a wrapping/clipped theme cannot safely accept an inline sibling.
    // Quick Access still exposes the same results when the native shape is unknown.
    const style = win.getComputedStyle(parent);
    if (grid && (!['block','flow-root'].includes(style.display) || /hidden|clip/.test(style.overflowY))) {
      doc.getElementById(id)?.remove(); return null;
    }
    let host = doc.getElementById(id) as HTMLDivElement | null;
    if (!host) { host = doc.createElement('div'); host.id = id; }
    Object.assign(host.style, { position: 'relative', width: '100%', boxSizing: 'border-box',
      padding: grid ? '24px 0 48px' : '24px 3vw 48px', color: 'inherit', fontFamily: 'inherit' });
    if (host.parentElement !== parent || parent.lastElementChild !== host) parent.appendChild(host);
    return { host, rows: extra, query };
  };
}

export function sameSearchPortal(a: SearchPortal | null, b: SearchPortal | null): boolean {
  return a === b || !!a && !!b && a.host === b.host && a.query === b.query
    && a.rows.length === b.rows.length && a.rows.every((row, i) => row === b.rows[i]);
}
