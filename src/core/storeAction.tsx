import { DialogButton } from '@decky/ui';
import type { ComponentProps } from 'react';
import { GdButton, cx, cxFont, cxMix, cxSpace } from '../ui/gd';
import { tr } from './i18n';
/** A game's sheet of the Catalogue is the kit's (4.1, as Découvrir's): its frame, sections, stops and offer lines. */
export { CxSheet as StoreSheet, CxSheetSection as StoreSheetSection, CxSheetStop as StoreSheetStop, CxOffer as StoreOffer } from '../ui/gd';

/** A button of the Catalogue (its rubrics, a game's page, a dialog over them): the console's own (GdButton, the kit's CxButton),
 * an outline at rest and the accent's fill under the focus, with and without a theme — never Steam's grey square. It
 * keeps DialogButton's props; its width is its words', never Steam's 100 % and 160 px minimum. */
export function StoreAction({style,...props}:Record<string, any>) {
  return <GdButton {...props} style={{minWidth:0,...style}}/>;
}

/** A control of GameDeck's panels drawn inside Steam's own game page (its context: videos, screenshots, news, links): it
 * keeps the look of Steam's page around it — Steam's DialogButton, its colours and focus — with only the compact geometry,
 * never Steam's 100 % width and 160 px minimum. */
export function SteamPageAction({style,...props}:ComponentProps<typeof DialogButton>) {
  return <DialogButton {...props} style={{display:'inline-flex',alignItems:'center',justifyContent:'center',
    width:'auto',minWidth:0,minHeight:40,padding:'8px 12px',fontSize:'var(--gd-fs-body, calc(18px * var(--cx-text-scale, 1)))',lineHeight:'22px',...style}}/>;
}

/** Said beside an English description on a French console, when there is no French one. */
export const inEnglish = () => tr('En anglais', 'In English');
/** « À propos du jeu » as Découvrir lays it out: the description in the body's size in a column of 600 px at most (65 to 75
 * signs a line), the table of facts beside it (its labels dim, its values in the body's size). */
export function StoreAbout({ paragraphs, facts, english = false }: { paragraphs: string[]; facts: [string, string][]; english?: boolean }) {
  return <div data-gd-store-about style={{ display: 'grid', gridTemplateColumns: paragraphs.length ? 'minmax(0, 600px) minmax(0, 1fr)' : 'minmax(0, 1fr)', columnGap: cxSpace('xxl'), rowGap: cxSpace('l'), alignItems: 'start' }}>
    {paragraphs.length ? <div data-gd-about-text style={{ fontSize: cxFont('body'), lineHeight: 1.5, color: cxMix(cx.text, 88), maxWidth: cx.measure, overflowWrap: 'break-word' }}>
      {english ? <div data-gd-about-english style={{ marginBottom: cxSpace('s'), fontSize: cxFont('meta'), color: cx.dim }}>{inEnglish()}</div> : null}
      {paragraphs.map((p, n) => <p key={n} lang={english ? 'en' : undefined} style={{ margin: n ? `${cxSpace('m')} 0 0` : 0 }}>{p}</p>)}</div> : null}
    {facts.length ? <dl data-gd-about-facts style={{ margin: 0, display: 'grid', gridTemplateColumns: '200px minmax(0, 1fr)', columnGap: cxSpace('l'), rowGap: cxSpace('xs'), maxWidth: 760 }}>
      {facts.map(([label, value]) => <div key={label} style={{ display: 'contents' }}>
        <dt style={{ fontSize: cxFont('meta'), color: cx.dim, lineHeight: '32px' }}>{label}</dt>
        <dd style={{ margin: 0, fontSize: cxFont('body'), color: cx.text, lineHeight: 1.35, padding: '5px 0', fontVariantNumeric: 'tabular-nums' }}>{value}</dd>
      </div>)}
    </dl> : null}
  </div>;
}

/** The screenshots of a sheet as Découvrir shows them: ONE stop of the focus, four places of the lines' width (fewer leave
 * their places on the ink). A enlarges them; ◀ ▶ go from one to the next in the viewer. */
export function StoreShots({ shots, title }: { shots: string[]; title: string }) {
  return <div data-gd-sheet-shots style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: cxSpace('xl'), width: '100%' }}>
    {shots.slice(0, 4).map((u, i) => <img key={u} src={u} alt={tr(`Image ${i + 1} de ${title}`, `Image ${i + 1} of ${title}`)} draggable={false} decoding="async" loading="lazy"
      style={{ display: 'block', width: '100%', height: 'auto', aspectRatio: '16 / 9', objectFit: 'cover', borderRadius: cx.radius, minWidth: 0, background: cx.surface }} />)}
  </div>;
}
