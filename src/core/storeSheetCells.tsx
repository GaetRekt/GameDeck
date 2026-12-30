/** The four cells of a game's sheet: first the ways to have it — its place, what A does there, its figure (a size, a
 * state), a detail —, the recommended one first and under the focus; then facts, in the places left. Never an empty cell: a
 * fact that is not known gives its place to the next. Past four ways, the last cell leads to the rest (« Autres sources »). The ways
 * keep the store's order whoever answers first: the consoles' wait for Steam's word of the game (storeFullSheet). */
import { type CSSProperties, type ReactNode } from 'react';
import { Focusable } from '@decky/ui';
import { SHEET, TILE } from '../shared/storeLayout';
import type { Way } from '../shared/storeOffers';
import { linearRowButton } from '../controllerLinearNav';
import { cx, cxFont, cxLegend } from '../ui/gd';
import { FaSteam, FaStore, FaGamepad, FaListUl, FaTh } from 'react-icons/fa';
import { take } from './inputBus';
import { counted, tr } from './i18n';
import { fitLine } from './storeWords';

export type SheetWay = { id: string; icon?: 'catalog' | 'steam' | 'console' | 'library' | 'more'; place: string; /** what A does: the cell's word and the legend's */ verb: string; legend?: string;
  figure?: string; detail?: string; off?: boolean; act: () => void; /** where it stands among the ways to have the game */ way?: Way };
export type SheetFact = { id: string; label: string; value: string; detail?: string };
export const CELLS = 4;

/** The cells to draw: `ways` in the store's order, the facts after them. */
export function sheetCells(ways: readonly SheetWay[], facts: readonly SheetFact[], toRest: () => void): { ways: SheetWay[]; rest: SheetWay[]; facts: SheetFact[] } {
  if (ways.length <= CELLS) return { ways: [...ways], rest: [], facts: facts.slice(0, CELLS - ways.length) };
  const rest = ways.slice(CELLS - 1);
  return { ways: [...ways.slice(0, CELLS - 1), { id: 'rest', icon: 'more', place: tr('Autres sources', 'Other sources'), verb: counted(rest.length, 'autre source', 'autres sources', 'other source', 'other sources'), legend: tr('Voir', 'See'), act: toRest }], rest, facts: [] };
}

const ICONS = { catalog: FaStore, steam: FaSteam, console: FaGamepad, library: FaTh, more: FaListUl };
const line = (px: number): CSSProperties => ({ lineHeight: `calc(${px}px * ${cx.textScale})`, minWidth: 0, whiteSpace: 'nowrap', overflow: 'hidden' });
const strong = `calc(${cxFont('body')} * 1.11)`;
/** Text that is never cut: smaller, down to 16 px, when its cell is too narrow (`beside`: the letters written beside it). */
const Fit = ({ text, size, tall, beside = 0, style }: { text: string; size: string; tall: number; beside?: number; style?: CSSProperties }) => <span style={{ ...line(tall), fontSize: fitLine(text, size, beside), ...style }}>{text}</span>;

function Way({ way, main, legend }: { way: SheetWay; main: boolean; legend: Record<string, string> }) {
  const Icon = way.icon && ICONS[way.icon];
  return <Focusable data-gd-cell={way.id} {...(main ? { 'data-cx-sheet-main': '', 'data-gd-sheet-main': '', autoFocus: true, preferredFocus: true } : {})} noFocusRing aria-disabled={way.off || undefined} onActivate={() => { if (!way.off) way.act(); }}
    onGamepadFocus={(e: any) => { try { (e?.currentTarget?.closest('[data-cx-sheet]') as HTMLElement | null)?.scrollTo({ top: 0, behavior: 'auto' }); } catch { /* stays */ } }} {...cxLegend({ ...legend, ok: way.off ? '' : way.legend || way.verb })}
    style={{ display: 'grid', gridTemplateRows: 'auto auto auto', alignContent: 'space-between', boxSizing: 'border-box', padding: '12px 16px', borderRadius: TILE.radius, minWidth: 0, containerType: 'inline-size', cursor: 'pointer' } as CSSProperties}>
    <span data-gd-cell-dim style={{ display: 'flex', alignItems: 'center', gap: 8, ...line(22), fontSize: cxFont('meta') }}>{Icon ? <Icon aria-hidden="true" style={{ flex: '0 0 auto', fontSize: 16 }} /> : null}<Fit text={way.place} size={cxFont('meta')} tall={22} beside={Icon ? 3 : 0} /></span>
    <span style={{ display: 'flex', justifyContent: 'space-between', gap: 12, fontWeight: 500, fontVariantNumeric: 'tabular-nums' }}><Fit text={way.verb} size={strong} tall={30} beside={(way.figure?.length || 0) + 1} />{way.figure ? <Fit text={way.figure} size={strong} tall={30} beside={way.verb.length + 1} style={{ flex: '0 0 auto' }} /> : null}</span>
    <span data-gd-cell-dim style={{ display: 'flex', justifyContent: 'space-between', gap: 12, height: `calc(22px * ${cx.textScale})` }}><Fit text={way.detail || ''} size={cxFont('meta')} tall={22} /></span>
  </Focusable>;
}
const Fact = ({ fact }: { fact: SheetFact }) => <div data-gd-sheet-fact={fact.id} style={{ display: 'grid', gridTemplateRows: 'auto auto auto', alignContent: 'space-between', boxSizing: 'border-box', padding: '12px 16px 12px 20px', borderLeft: `1px solid ${cx.line}`, minWidth: 0, containerType: 'inline-size' } as CSSProperties}>
  <span style={{ ...line(22), fontSize: cxFont('meta'), color: cx.dim }}>{fact.label}</span>
  <Fit text={fact.value} size={strong} tall={30} style={{ fontWeight: 500, color: cx.text }} />
  <Fit text={fact.detail || ''} size={cxFont('meta')} tall={22} style={{ color: cx.dim, height: `calc(22px * ${cx.textScale})` }} /></div>;

/** The row of cells. ▲ on it is the sheet's top edge; ◀ ▶ go from one way to the next. */
export function SheetCells({ ways, facts, legend, waiting }: { ways: readonly SheetWay[]; facts: readonly SheetFact[]; legend: Record<string, string>; /** what comes takes the free places */ waiting?: boolean }) {
  const edge = (event: any) => { if (Number(event?.detail?.button) === 9) take(event, 'storeSheetCells'); else linearRowButton(event); };
  return <Focusable data-gd-sheet-cells flow-children="row" onButtonDown={edge} style={{ display: 'grid', gridTemplateColumns: `repeat(${CELLS}, minmax(0, 1fr))`, gap: SHEET.gap, marginTop: SHEET.toScene, height: `calc(${SHEET.offerPad}px + ${SHEET.offerLines}px * ${cx.textScale})` }}>
    {ways.map((w, n) => <Way key={w.id} way={w} main={n === 0} legend={legend} />)}{facts.map((f) => <Fact key={f.id} fact={f} />)}{waiting ? Array.from({ length: Math.max(0, CELLS - ways.length) }, (_, n) => <div key={n} aria-hidden="true" data-gd-cell-waiting style={{ borderRadius: TILE.radius, background: cx.raised, opacity: 0.5 }} />) : null}</Focusable>;
}
/** The captures under the cells: four places of the cells' width; fewer than four, facts take the places left. */
export function SheetShots({ shots, facts, title, height }: { shots: string[]; facts: readonly SheetFact[]; title: string; height: number }) {
  const shown = shots.slice(0, CELLS), free = CELLS - shown.length;
  const columns = Array.from({ length: free }, (_, n) => facts.slice(n * 3, n * 3 + 3)).filter((c) => c.length);
  return <div data-gd-sheet-shots style={{ display: 'grid', gridTemplateColumns: `repeat(${CELLS}, minmax(0, 1fr))`, gap: SHEET.gap }}>
    {shown.map((u, i) => <img key={u} src={u} alt={tr(`Image ${i + 1} de ${title}`, `Image ${i + 1} of ${title}`)} draggable={false} decoding="async" style={{ display: 'block', width: '100%', height, objectFit: 'cover', borderRadius: TILE.radius, background: cx.raised }} />)}
    {columns.map((list, n) => <dl key={n} style={{ margin: 0, padding: '2px 0 2px 20px', borderLeft: `1px solid ${cx.line}`, height, boxSizing: 'border-box', display: 'flex', flexDirection: 'column', gap: 14, overflow: 'hidden' }}>
      {list.map((f) => <div key={f.id}><dt style={{ fontSize: cxFont('meta'), color: cx.dim, lineHeight: 1.35 }}>{f.label}</dt><dd style={{ margin: 0, fontSize: cxFont('meta'), fontWeight: 500, lineHeight: 1.45, color: cx.text }}>{f.value}</dd></div>)}</dl>)}
  </div>;
}
/** The captures' places, before they are known. */
export const ShotsWaiting = ({ height }: { height: number }) => <div data-gd-sheet-shots aria-hidden="true" style={{ display: 'grid', gridTemplateColumns: `repeat(${CELLS}, minmax(0, 1fr))`, gap: SHEET.gap }}>
  {Array.from({ length: CELLS }, (_, n) => <div key={n} style={{ height, borderRadius: TILE.radius, background: cx.raised, opacity: 0.5 }} />)}</div>;
/** A section of the sheet: its title, one line, then what it holds. */
export function SheetSection({ name, title, children }: { name: string; title: string; children: ReactNode }) {
  return <section data-cx-sheet-section={name} style={{ marginTop: SHEET.toNext }}>
    <h2 style={{ margin: '0 0 16px', height: `calc(28px * ${cx.textScale})`, lineHeight: `calc(28px * ${cx.textScale})`, fontSize: cxFont('title'), fontWeight: 500, color: cx.text, whiteSpace: 'nowrap' }}>{title}</h2>{children}</section>;
}
