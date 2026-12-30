/** A shelf of the Selection: its title and how many games it holds, then one row of tiles the width of the page exactly (six on a
 * television, five on a smaller screen: storeLayout.columnsOf). ▶ goes on to the next games; past twelve, the last tile shows them
 * all, in place. Its tiles stand in ONE row of the controller's grid (the same marks as ControllerGrid: a game opened from it is
 * found again by its slot). Only what is on screen is drawn at first, the rest once the player comes to the shelf. */
import { useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { Focusable } from '@decky/ui';
import { FaTh } from 'react-icons/fa';
import { SHELF, TILE } from '../shared/storeLayout';
import { ControllerGrid, NAV_MAINTAIN_X } from '../controllerGrid';
import { linearRowButton } from '../controllerLinearNav';
import { cx, cxFont } from '../ui/gd';
import { counted, tr } from './i18n';
import { shelfMargins, useStorePages } from './storePage';

/** The games of a row before « Tout afficher », the least a shelf holds to be shown, and the room the ring takes around a tile. */
export const ROW_MOST = 12, SHELF_LEAST = 4, RING_ROOM = 18;
/** The height of the parts' buttons, all the same. */
export const PART_BUTTON = 60;
/** The shelves worth a title: one of two games leaves three quarters of the screen empty. */
export const fullShelves = <T extends { items: readonly unknown[] }>(shelves: readonly T[]): T[] => shelves.filter((s) => s.items.length >= SHELF_LEAST);

/** A title of the page (a shelf's, a part's): one line, what it counts beside it. */
export function ShelfHead({ title, note }: { title: string; note?: string }) {
  return <div data-gd-store-shelf-head style={{ height: `calc(${SHELF.title}px * ${cx.textScale})`, marginBottom: SHELF.toCovers, display: 'flex', alignItems: 'baseline', gap: 12, whiteSpace: 'nowrap', overflow: 'hidden' }}>
    <h2 style={{ margin: 0, fontSize: cxFont('title'), fontWeight: 500, lineHeight: `calc(${SHELF.title}px * ${cx.textScale})`, color: cx.text }}>{title}</h2>
    {note ? <span style={{ fontSize: cxFont('meta'), color: cx.dim, fontVariantNumeric: 'tabular-nums' }}>{note}</span> : null}</div>;
}
/** « Tout afficher »: a tile's frame, not a button beside a title (it took every ▼ and dropped the focus at the far right). */
function MoreTile({ onMore, margins }: { onMore: () => void; margins: CSSProperties }) {
  return <Focusable noFocusRing data-gd-store-shelf-more onActivate={onMore} onOKActionDescription={tr('Tout afficher', 'Show all')} style={{ minWidth: 0, cursor: 'pointer', ...margins }}>
    <div data-gd-tile-cover className="cx-item" style={{ aspectRatio: '2 / 3', boxSizing: 'border-box', border: `1px solid ${cx.line}`, borderRadius: TILE.radius, transformOrigin: '50% 100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 12, padding: 12,
      textAlign: 'center', fontSize: cxFont('meta'), fontWeight: 500, color: cx.text }}><FaTh aria-hidden="true" style={{ fontSize: 24 }} />{tr('Tout afficher', 'Show all')}</div>
  </Focusable>;
}

export function StoreShelf<T extends { id: string }>({ title, items, index, open = false, onMore, renderTile, first = false, reach = 0 }: { title: string; items: readonly T[]; index: number | string; /** every game, in rows */ open?: boolean; onMore?: () => void;
  renderTile: (game: T, slot: number, root: () => HTMLDivElement | null) => ReactNode; /** the page's first: closer to the scene */ first?: boolean; /** the slot the player had left: drawn from the start */ reach?: number }) {
  const { shelf, ...pages } = useStorePages(), grid = useRef<HTMLDivElement>(null), [near, setNear] = useState(false);
  const margins = shelfMargins({ shelf, ...pages }), root = () => grid.current;
  const more = !open && !!onMore && items.length > ROW_MOST, row = open ? items : items.slice(0, more ? ROW_MOST - 1 : ROW_MOST), drawn = near || open ? row : row.slice(0, Math.max(shelf.columns, reach) + 1);
  return <section data-gd-store-shelf data-gd-discovery-shelf={index} style={{ marginTop: first ? SHELF.above : SHELF.toNext }}>
    <ShelfHead title={title} note={counted(items.length, 'jeu', 'jeux', 'game', 'games')} />
    {open ? <ControllerGrid gridRef={grid} items={row} columns={shelf.columns} minItemWidth={135} gap={TILE.gap} renderItem={(g, slot) => renderTile(g, slot, root)} />
      : <Focusable ref={grid} data-gd-grid="1" data-gd-grid-columns={drawn.length} flow-children="column" onFocus={near ? undefined : () => setNear(true)}
        style={{ margin: `-${RING_ROOM}px -${RING_ROOM}px 0`, overflowX: 'auto', overflowY: 'hidden', scrollbarWidth: 'none', scrollPaddingInline: RING_ROOM }}>
        <Focusable data-gd-grid-row="1" flow-children="row" navEntryPreferPosition={NAV_MAINTAIN_X} onButtonDown={linearRowButton} style={{ display: 'grid', gridAutoFlow: 'column', gridAutoColumns: shelf.tile.w, gap: TILE.gap, padding: `${RING_ROOM}px ${RING_ROOM}px 0`, width: 'max-content' }}>
          {drawn.map((g, slot) => renderTile(g, slot, root))}
          {more && drawn.length === row.length ? <MoreTile onMore={onMore!} margins={margins} /> : null}
        </Focusable></Focusable>}
  </section>;
}
/** A part of the page that is no shelf (the moods, the categories). */
export function StorePart({ title, note, children, name }: { title: string; note?: string; children: ReactNode; name?: string }) {
  return <section data-gd-store-shelf data-gd-store-part={name || ''} style={{ marginTop: SHELF.toNext }}><ShelfHead title={title} note={note} />{children}</section>;
}
/** The frames of a shelf whose games are awaited, at their places. */
export function ShelfWaiting() {
  const { shelf } = useStorePages();
  return <section aria-hidden="true" style={{ marginTop: SHELF.above }}><div style={{ width: 240, height: `calc(${SHELF.title}px * ${cx.textScale})`, marginBottom: SHELF.toCovers, borderRadius: 8, background: cx.raised }} />
    <div style={{ display: 'flex', gap: TILE.gap }}>{Array.from({ length: shelf.columns }, (_, n) => <div key={n} style={{ width: shelf.tile.w }}>
      <div style={{ height: shelf.tile.h, borderRadius: TILE.radius, background: cx.raised }} /><div style={{ width: '70%', height: 18, marginTop: 14, borderRadius: 8, background: cx.raised }} /></div>)}</div></section>;
}
/** The parts after the shelves (the moods, the categories): a page of their own, as tall as the window at least. The focus in it,
 * the scene goes (`enter`) and the first part stands at the page's top, in one movement (its first row's margins). */
export function StoreParts({ children, enter }: { children: ReactNode; enter?: () => void }) {
  const { shelf, window: win } = useStorePages(), room = shelf.limit - win.top, top = SHELF.above + SHELF.title * win.scale + SHELF.toCovers;
  return <div data-gd-store-parts onFocus={enter} style={{ minHeight: room + SHELF.toNext - SHELF.above, paddingBottom: TILE.gap, boxSizing: 'border-box', display: 'flow-root',
    '--gd-part-button': `${PART_BUTTON}px`, '--gd-part-top': `${top}px`, '--gd-part-under': `${Math.max(0, Math.floor(room - top - PART_BUTTON * win.scale))}px` } as CSSProperties}>{children}</div>;
}
/** The room under the last shelf: it too can stand at the first one's place. */
export function ShelvesFoot() { const { shelf } = useStorePages(); return <div aria-hidden="true" style={{ height: shelf.limit - shelf.foot }} />; }
