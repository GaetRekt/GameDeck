/** « Tous les jeux », the results of a search, a mood, a category: ONE page, whatever the door. One line of tools — the search field,
 * « Filtres » (which says what is chosen), « Tri », the count — then two whole rows of games (storeLayout.listPage): no scroll, no title
 * over them, no « Précédent » nor « Suivant ». LT / RT turn the page, ▼ from the last row goes on in the same column, ▲ from the
 * first one comes back to the page before — to the tools on the first page; a direction held stops at the page's edge. The filters and the sort open Steam's own menus: nothing unfolds in the page. */
import { useLayoutEffect, useRef, type CSSProperties, type ReactNode, type RefObject } from 'react';
import { Focusable, Menu, MenuGroup, MenuItem, MenuSeparator, TextField, showContextMenu } from '@decky/ui';
import { FaCheck, FaFilter, FaSearch } from 'react-icons/fa';
import { LIST, TILE, TOP } from '../shared/storeLayout';
import { ControllerGrid, gridIndexOf, gridItemElement } from '../controllerGrid';
import { linearRowButton } from '../controllerLinearNav';
import { cx, cxFont } from '../ui/gd';
import { StoreAction } from './storeAction';
import { count, counted, tr } from './i18n';
import { take } from './inputBus';
import { takeSteamFocus } from './steamFocus';
import { useStorePages } from './storePage';

export type StoreChoice = { data: string; label: string };
/** A filter or the sort: what it is called, its choices, the one in place; `all` is the choice that filters nothing. */
export type StoreFilter = { id: string; label: string; value: string; all: string; options: StoreChoice[]; choose: (value: string) => void };

/** What the « Filtres » button says of the filters in place, in a few words (« Action · PC »); '' for none. */
export const filtersSaid = (filters: readonly StoreFilter[]): string => filters.filter((f) => f.value !== f.all).map((f) => f.options.find((o) => o.data === f.value)?.label || f.value).join(' · ');
const Choice = ({ on, label }: { on: boolean; label: string }) => <span style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
  <span aria-hidden="true" style={{ width: 16, display: 'inline-flex' }}>{on ? <FaCheck /> : null}</span>{label}</span>;
const items = (f: StoreFilter) => f.options.map((o) => <MenuItem key={o.data} selected={o.data === f.value} onSelected={() => f.choose(o.data)}><Choice on={o.data === f.value} label={o.label} /></MenuItem>);
/** One menu for all the filters, each under its name with what it is on; `clear` takes them all away. */
export function openFilters(filters: readonly StoreFilter[], clear: () => void, at?: EventTarget): void {
  const title = tr('Filtres', 'Filters'), name = (f: StoreFilter) => `${f.label} : ${f.options.find((o) => o.data === f.value)?.label || f.value}`, chosen = filters.some((f) => f.value !== f.all);
  // A Steam that no longer gives its sub-menus: the same list, each line opening the menu of its filter
  const line = (f: StoreFilter) => (MenuGroup ? <MenuGroup key={f.id} label={tr(name(f), name(f).replace(' : ', ': '))}>{items(f)}</MenuGroup>
    : <MenuItem key={f.id} onSelected={() => { setTimeout(() => showContextMenu(<Menu label={f.label}>{items(f)}</Menu>, at), 0); }}>{tr(name(f), name(f).replace(' : ', ': '))}</MenuItem>);
  showContextMenu(<Menu label={title}>{filters.filter((f) => f.options.length > 1).map(line)}{chosen ? <MenuSeparator /> : null}
    {chosen ? <MenuItem onSelected={clear}>{tr('Tout effacer', 'Clear all')}</MenuItem> : null}</Menu>, at);
}
export const openSort = (sort: StoreFilter, at?: EventTarget): void => { showContextMenu(<Menu label={sort.label}>{items(sort)}</Menu>, at); };

/** The field of the search: a pill, Steam's own keyboard; empty, it says what it is for (drawn here: Steam's field shows no hint). */
export function StoreSearchField({ value, onChange, onEnter }: { value: string; onChange: (value: string) => void; onEnter?: () => void }) {
  const label = tr('Rechercher un jeu', 'Search for a game');
  return <div data-gd-store-search style={{ position: 'relative', flex: '1 1 0', minWidth: 150, maxWidth: 560 }}>
    <FaSearch aria-hidden="true" style={{ position: 'absolute', left: 21, top: '50%', transform: 'translateY(-50%)', fontSize: 18, color: value ? cx.text : cx.dim, pointerEvents: 'none', zIndex: 1 }} />
    {value ? null : <span data-gd-search-hint aria-hidden="true" style={{ position: 'absolute', left: 52, right: 20, top: '50%', transform: 'translateY(-50%)', fontSize: cxFont('body'), lineHeight: 1.25, color: cx.dim, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', pointerEvents: 'none', zIndex: 1 }}>{label}</span>}
    <TextField {...({ spellCheck: false } as object)} aria-label={label} value={value} onChange={(event: any) => onChange(String(event.target.value))} onKeyDown={(event: any) => { if (event.key === 'Enter') { event.preventDefault(); onEnter?.(); } }} /></div>;
}

export type StoreListTools = { /** the field typed in, or the button that leads to it */ search: string; onSearch?: (value: string) => void; toSearch?: () => void; onEnter?: () => void;
  filters: readonly StoreFilter[]; clear: () => void; sort?: StoreFilter; /** « Aller à la lettre »: opened from its button; `letter`: the one the page is at, by name */ toLetter?: (at: Element | null) => void; letter?: string };
/** The line of tools. `said`: the count or the page, at its end. */
export function StoreListBar({ tools, said, anchor }: { tools: StoreListTools; said: string; anchor?: string }) {
  const { filters, sort } = tools, chosen = filtersSaid(filters), pill: CSSProperties = { minHeight: LIST.control, padding: '0 20px', whiteSpace: 'nowrap', flex: '0 0 auto' };
  return <Focusable data-gd-store-bar data-gd-discovery-anchor={anchor} flow-children="row" onButtonDown={linearRowButton} style={{ display: 'flex', alignItems: 'center', gap: 12, height: LIST.control }}>
    {tools.onSearch ? <StoreSearchField value={tools.search} onChange={tools.onSearch} onEnter={tools.onEnter} />
      : <StoreAction data-gd-store-to-search onOKActionDescription={tr('Rechercher', 'Search')} onClick={tools.toSearch} style={{ ...pill, flex: '1 1 0', minWidth: 180, maxWidth: 560, justifyContent: 'flex-start', fontWeight: 400 }}><FaSearch />{tr('Rechercher un jeu', 'Search for a game')}</StoreAction>}
    {filters.length ? <StoreAction data-gd-store-filters onOKActionDescription={tr('Filtrer', 'Filter')} onClick={(e: any) => openFilters(filters, tools.clear, e?.currentTarget)} style={{ ...pill, flex: '0 1 auto', minWidth: `calc(128px * ${cx.textScale})`, maxWidth: 420 }}><FaFilter style={{ flex: '0 0 auto' }} /><span style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{tr('Filtres', 'Filters')}{chosen ? <b data-gd-store-chosen style={{ fontWeight: 500, marginLeft: 10 }}>{chosen}</b> : null}</span></StoreAction> : null}
    {sort ? <StoreAction data-gd-store-sort onOKActionDescription={tr('Trier', 'Sort')} onClick={(e: any) => openSort(sort, e?.currentTarget)} style={pill}><span>{sort.label}<span data-gd-store-sorted style={{ fontWeight: 400, marginLeft: 10 }}>{sort.options.find((o) => o.data === sort.value)?.label}</span></span></StoreAction> : null}
    {tools.toLetter ? <StoreAction data-gd-store-letter aria-label={tr('Aller à la lettre', 'Go to a letter')} onOKActionDescription={tr('Aller à la lettre', 'Go to a letter')} onClick={(e: any) => tools.toLetter!(e?.currentTarget || null)} style={pill}><span>{tr('Lettre', 'Letter')}{tools.letter ? <span style={{ fontWeight: 400, marginLeft: 10 }}>{tools.letter}</span> : null}</span></StoreAction> : null}
    <span data-gd-store-count role="status" style={{ marginLeft: 'auto', paddingLeft: 8, whiteSpace: 'nowrap', fontSize: cxFont('meta'), color: cx.dim, fontVariantNumeric: 'tabular-nums' }}>{said}</span>
  </Focusable>;
}
/** The page around both: the tools at their place under Steam's bar. */
export function StoreListPage({ children, boxRef }: { children: ReactNode; /** the page's box, there before its games are */ boxRef?: RefObject<HTMLDivElement> }) {
  const { list } = useStorePages();   // a window lower than a console's scrolls: its last row then keeps clear of the page's end
  return <div ref={boxRef} data-gd-store-list style={{ paddingTop: LIST.bar - TOP, paddingBottom: list.foot > list.limit ? TILE.gap : 0 }}>{children}</div>;
}
/** The least between the words of a row and the covers of the next: with the largest text, the covers give it, a few pixels each. */
const ROW_AIR = 10;
/** « Page 1 sur 412 », or how many games there are when one page holds them all: said once. */
export const listSaid = (page: number, pages: number, total: number): string => (pages > 1 ? tr(`Page ${count(page + 1)} sur ${count(pages)}`, `Page ${count(page + 1)} of ${count(pages)}`) : total ? counted(total, 'jeu', 'jeux', 'game', 'games') : '');

/** The games of a page: two whole rows, at their places before they are known. ▼ from the last row turns the page, ▲ from the first
 * one turns it back (`first`: there is none before), both in the same column. `empty`: what is said when there is none. */
export function StoreListGrid<T>({ games, gridRef, renderTile, turn, more, first, waiting, empty, stamp }: { games: readonly T[]; gridRef: RefObject<HTMLDivElement>; renderTile: (game: T, slot: number) => ReactNode; turn: (by: number) => void; /** a page after this one */ more: boolean; /** none before it */ first: boolean;
  waiting?: boolean; empty?: ReactNode; /** changes when another page's games are there */ stamp: unknown }) {
  const { list, window: win } = useStorePages(), arrival = useRef<{ up: boolean; column: number } | null>(null);
  // the page turned by ▼ or ▲: its nearest row takes the focus, in the column the player came from, once its games are there
  useLayoutEffect(() => {
    const from = arrival.current;
    if (!from || !games.length) return;
    arrival.current = null;
    const at = Math.min((from.up ? (Math.ceil(games.length / list.columns) - 1) * list.columns : 0) + from.column, games.length - 1), cell = gridItemElement(gridRef.current, at);
    if (cell) takeSteamFocus(cell);
  }, [stamp]);
  const edge = (event: any): void => {
    const button = Number(event?.detail?.button), up = button === 9;
    if (up ? first : button !== 10 || !more) return;
    const slot = gridIndexOf(gridRef.current, event.target), row = Math.floor(slot / list.columns);
    if (slot < 0 || row !== (up ? 0 : Math.ceil(games.length / list.columns) - 1)) return;
    take(event, 'storeList');
    if (event.detail.is_repeat) return;
    arrival.current = { up, column: slot % list.columns }; turn(up ? -1 : 1);
  };
  const place: CSSProperties = { marginTop: LIST.top - LIST.bar - LIST.control }, air = list.row - list.tile.h - TILE.under - TILE.between - (TILE.line + TILE.title) * win.scale, rowGap = Math.max(ROW_AIR, air), cut = Math.max(0, Math.ceil((ROW_AIR - air) / 1.5));
  if (waiting && !games.length) return <div data-gd-store-list-waiting aria-hidden="true" style={{ ...place, display: 'grid', gridTemplateColumns: `repeat(${list.columns}, minmax(0, 1fr))`, columnGap: LIST.gap, rowGap: list.row - list.tile.h }}>
    {Array.from({ length: list.size }, (_, n) => <div key={n} style={{ height: list.tile.h, borderRadius: TILE.radius, background: cx.raised }} />)}</div>;
  if (!games.length) return <div data-gd-store-list-empty style={{ paddingTop: 88, maxWidth: 640 }}>{empty}</div>;
  return <Focusable onButtonDown={edge} style={cut ? { ...place, '--gd-cover-cut': `${cut}px` } as CSSProperties : place}>
    <ControllerGrid gridRef={gridRef} items={games} columns={list.columns} minItemWidth={135} gap={LIST.gap} rowGap={rowGap} renderItem={renderTile} /></Focusable>;
}
/** Nothing to show: one sentence, one line under it, one way out at most. */
export function StoreEmpty({ title, hint, children }: { title: string; hint?: string; children?: ReactNode }) {
  return <><h1 style={{ margin: 0, fontSize: cxFont('h1'), fontWeight: 500, lineHeight: 1.15, color: cx.text, textWrap: 'balance' } as CSSProperties}>{title}</h1>
    {hint ? <p style={{ margin: '10px 0 0', fontSize: cxFont('body'), lineHeight: 1.45, color: cx.dim }}>{hint}</p> : null}
    {children ? <Focusable flow-children="row" onButtonDown={linearRowButton} style={{ display: 'flex', flexWrap: 'wrap', gap: 16, marginTop: 24 }}>{children}</Focusable> : null}</>;
}
