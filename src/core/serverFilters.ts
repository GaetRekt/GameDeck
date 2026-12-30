import { tr } from './i18n';
/**
 * Filters and order of a list of public servers (« plus détaillé, avec peut-être
 * des filtres aussi, un peu plus coloré »).
 *
 * The backend gives every server of the game's modes with what it says of itself (community_join.servers). The
 * screen filters and sorts them: by mode, by map, by room left, by distance; servers behind a password or of another
 * client version are hidden unless asked for. Each filter is one button that goes to its next value — no text field,
 * nothing a controller cannot do. The last choice is remembered for each game.
 */
export type Filters = { mode: string; map: string; places: 'all' | 'open' | 'busy'; ping: 0 | 60 | 120; locked: boolean; sort: 'players' | 'ping' | 'name' };
export type FilterKey = keyof Filters;
export const DEFAULT: Filters = { mode: '', map: '', places: 'all', ping: 0, locked: false, sort: 'players' };
export const KEYS: FilterKey[] = ['mode', 'map', 'places', 'ping', 'locked', 'sort'];
export const SHOWN = 60;
const PLACES: Filters['places'][] = ['all', 'open', 'busy'], PINGS: Filters['ping'][] = [0, 60, 120], SORTS: Filters['sort'][] = ['players', 'ping', 'name'];
const CODE = /^[a-z0-9_]{0,48}$/, MAPS = 12;
const key = (pair: string) => 'gd-server-filters:' + pair;

/** What is kept of a remembered choice: only values this screen can show again. */
export function sane(value: any): Filters {
  const v = value && typeof value === 'object' ? value : {};
  return {
    mode: typeof v.mode === 'string' && CODE.test(v.mode) ? v.mode : '', map: typeof v.map === 'string' && CODE.test(v.map) ? v.map : '',
    places: PLACES.includes(v.places) ? v.places : 'all', ping: PINGS.includes(v.ping) ? v.ping : 0, locked: v.locked === true, sort: SORTS.includes(v.sort) ? v.sort : 'players',
  };
}

export function readFilters(pair: string, storage: any = (globalThis as any).localStorage): Filters {
  try { return sane(JSON.parse(String(storage?.getItem?.(key(pair)) || '{}'))); } catch { return { ...DEFAULT }; }
}

export function saveFilters(pair: string, filters: Filters, storage: any = (globalThis as any).localStorage): void {
  try { storage?.setItem?.(key(pair), JSON.stringify(sane(filters))); } catch {}
}

/** The modes and maps the list holds, the most served first: `[code, name, servers]`. Twelve maps at most. */
export function present(rows: any[], field: 'gametype' | 'map'): [string, string, number][] {
  const found = new Map<string, [string, string, number]>();
  for (const row of rows || []) {
    const code = String(row?.[field] || '');
    if (!code || !CODE.test(code)) continue;
    const name = String(row?.[field === 'map' ? 'map_name' : 'mode_name'] || code);
    const known = found.get(code);
    if (known) known[2]++; else found.set(code, [code, name, 1]);
  }
  const sorted = [...found.values()].sort((a, b) => b[2] - a[2] || a[1].localeCompare(b[1]));
  return field === 'map' ? sorted.slice(0, MAPS) : sorted;
}

/** The same filters with one of them moved to its next value; a value the list no longer holds goes back to « all ». */
export function next(filters: Filters, which: FilterKey, rows: any[]): Filters {
  const cycle = <T,>(values: T[], now: T): T => values[(values.indexOf(now) + 1) % values.length];
  if (which === 'mode' || which === 'map') {
    const codes = ['', ...present(rows, which === 'mode' ? 'gametype' : 'map').map((x) => x[0])], at = codes.indexOf(filters[which]);
    return { ...filters, [which]: at < 0 ? '' : codes[(at + 1) % codes.length] };
  }
  if (which === 'places') return { ...filters, places: cycle(PLACES, filters.places) };
  if (which === 'ping') return { ...filters, ping: cycle(PINGS, filters.ping) };
  if (which === 'sort') return { ...filters, sort: cycle(SORTS, filters.sort) };
  return { ...filters, locked: !filters.locked };
}

/** What a filter's button says. */
export function label(filters: Filters, which: FilterKey, rows: any[]): string {
  const name = (field: 'gametype' | 'map', code: string, all: string) => code ? (present(rows, field).find((x) => x[0] === code)?.[1] || code) : all;
  if (which === 'mode') return tr('Mode : ','Mode: ') + name('gametype', filters.mode, tr('tous','all'));
  if (which === 'map') return tr('Carte : ','Map: ') + name('map', filters.map, tr('toutes','all'));
  if (which === 'places') return tr('Places : ','Slots: ') + ({ all: tr('toutes','all'), open: tr('non plein','not full'), busy: tr('avec des joueurs','with players') } as const)[filters.places];
  if (which === 'ping') return tr('Ping : ','Ping: ') + (filters.ping ? tr(`${filters.ping} ms au plus`,`${filters.ping} ms at most`) : tr('tous','all'));
  if (which === 'locked') return filters.locked ? tr('Non rejoignables : affichés','Not joinable: shown') : tr('Non rejoignables : masqués','Not joinable: hidden');
  return tr('Tri : ','Sort: ') + ({ players: tr('joueurs','players'), ping: 'ping', name: tr('nom','name') } as const)[filters.sort];
}

/** How full a server is: what its colour says. */
export function fill(row: any): 'empty' | 'open' | 'busy' | 'full' {
  const players = Number(row?.players) || 0, max = Number(row?.max) || 0;
  if (row?.full || (max > 0 && players >= max)) return 'full';
  if (!players) return 'empty';
  return max > 0 && players >= max * 0.75 ? 'busy' : 'open';
}

/** How far a server is: near under 60 ms, far from 120 ms; unknown when its host did not answer. */
export function distance(ms: any): 'near' | 'mid' | 'far' | 'unknown' {
  return typeof ms !== 'number' || !(ms > 0) ? 'unknown' : ms < 60 ? 'near' : ms < 120 ? 'mid' : 'far';
}

/** The servers to show, in order — sixty at most — and how many match in all. `pings`: distances by address. */
export function view(rows: any[], filters: Filters, pings: Record<string, number> = {}): { rows: any[]; total: number; joinable: number } {
  const ping = (row: any) => { const ms = pings?.[row.address] ?? row.ping; return typeof ms === 'number' && ms > 0 ? ms : null; };
  const all = (rows || []).filter((row) => row && typeof row === 'object' && typeof row.address === 'string').map((row) => ({ ...row, ping: ping(row) }));
  const kept = all.filter((row) => (filters.locked || row.compatible)
    && (!filters.mode || row.gametype === filters.mode) && (!filters.map || row.map === filters.map)
    && (filters.places === 'all' || (filters.places === 'open' ? !row.full : Number(row.players) > 0))
    && (!filters.ping || (row.ping !== null && row.ping <= filters.ping)));
  const by = { players: (a: any, b: any) => Number(b.players) - Number(a.players), ping: (a: any, b: any) => (a.ping ?? 9999) - (b.ping ?? 9999), name: () => 0 }[filters.sort];
  // Servers one can enter now stay first whatever the order asked for; names settle ties. A server marked `after` — it
  // may refuse the game's key, or makes the game download a mod first — comes after its equals; sorted by players, that
  // is: the peopled ones without such a cost, the peopled ones with it, then the empty rooms in the same two groups.
  const later = (row: any) => (Number(row.after) === 1 ? 1 : 0);
  const rank = filters.sort === 'players' ? (row: any) => (Number(row.players) > 0 ? 0 : 2) + later(row) : later;
  kept.sort((a, b) => Number(!a.compatible) - Number(!b.compatible) || Number(!!a.full) - Number(!!b.full) || rank(a) - rank(b) || by(a, b) || String(a.name).localeCompare(String(b.name)));
  return { rows: kept.slice(0, SHOWN), total: kept.length, joinable: all.filter((row) => row.compatible).length };
}
