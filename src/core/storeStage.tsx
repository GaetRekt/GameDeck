/** The scene at the top of the Selection: the game in focus, its picture from the end of the words to the screen's edge, its logo or
 * title, one line of facts, a sentence or two, then what can be done (the Catalogue's sources, never Steam's price). It keeps the page's top while the shelves
 * go under it, takes what the first shelf leaves (storeLayout.shelfPage) and gives way first: the description, then the facts —
 * never the title, the offer nor the shelf. It never takes the focus: X does what its button says, from the tile. */
import { useEffect, useMemo, useRef, useState, type CSSProperties } from 'react';
import { FONT, PAGE, SCENE, NARROW, sceneLines } from '../shared/storeLayout';
import { cx, cxDur, cxFont, cxMix } from '../ui/gd';
import { SceneLogo } from './sceneLogo';
import { useSceneLogo } from './useSceneLogo';
import { SceneArt, scenePictures } from './scenePicture';
import { useStorePages } from './storePage';
import { tileSteamNumber, tileTitle } from './storeSourceFacts';
import { tileVerb } from './storeTile';
import { shortWords, wholePieces } from './storeWords';
import { forgetStageFacts, readStageFacts, stageFactsKnown, stageLines, type StageOffer, type StoreStageFocus } from './storeStageFacts';
import { tr } from './i18n';

/** Under this height a scene has no room for a title and an offer: a window lower than any console's shows its shelves alone. */
export const STAGE_LEAST = 150;
/** A figure in a scene or on a sheet: the title's size, a little larger. */
export const priceFont = `calc(${cxFont('title')} * ${FONT.price})`;

/** One way to have the game: its place, its figure (a size, a state). */
function Offer({ offer, first, narrow }: { offer: StageOffer; first: boolean; narrow: boolean }) {
  return <div data-gd-stage-offer={offer.id} style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', whiteSpace: 'nowrap', padding: narrow ? '0 16px' : '0 24px', ...(first ? { paddingLeft: 0 } : { borderLeft: `1px solid ${cx.line}` }) }}>
    <span style={{ fontSize: cxFont('meta'), lineHeight: 1.25, color: cx.dim }}>{offer.place}</span>
    <span style={{ fontSize: priceFont, lineHeight: 1.15, fontWeight: 500, color: offer.accent ? cx.accent : cx.text, fontVariantNumeric: 'tabular-nums' }}>{offer.figure}</span>
  </div>;
}

export function StoreStage({ stage, french, call, act }: { stage: StoreStageFocus; french: boolean; call: (name: string, args: any[], ms: number) => Promise<any>; act: () => void }) {
  const { window: win, shelf } = useStorePages(), [, redraw] = useState(0);
  useEffect(() => { const off = stage.listen(() => redraw((n) => n + 1)); redraw((n) => n + 1); return () => { off(); stage.stop(); }; }, [stage]);
  const game = stage.engaged(), id = game?.card.id || '', away = stage.away(), [ask, again] = useState(0);
  // the page drawn again (back from a sheet, from another rubric), a game changed, an install ended: what the console has is asked again
  const forget = (which?: unknown) => { forgetStageFacts(String(which || '')); again((n) => n + 1); }, was = useRef<[string, boolean]>(['', false]);
  useEffect(() => {
    forgetStageFacts();
    const changed = (event: any) => { if (event?.detail?.reason !== 'platforms') forget(event?.detail?.id); }, view = typeof window === 'undefined' ? null : window;   // the consoles found say nothing of a scene
    view?.addEventListener?.('gamedeck-catalog-changed', changed);
    return () => view?.removeEventListener?.('gamedeck-catalog-changed', changed);
  }, []);
  // (Steam tells the game's number and its name a moment after the scene is drawn: said as soon as the tile says them)
  const installing = game?.installing !== undefined, app = game ? tileSteamNumber(game.card) : 0, told = game ? JSON.stringify([app, tileTitle(game.card, french)]) : '';
  useEffect(() => { const [of, ran] = was.current; was.current = [id, installing]; if (of === id && ran && !installing) forget(id); }, [id, installing]);
  useEffect(() => {
    if (!game) return;
    let alive = true;
    void readStageFacts(game.card, french, call, () => { if (alive) redraw((n) => n + 1); });
    return () => { alive = false; };
  }, [id, app, french, ask]);
  const facts = stageFactsKnown(id);
  const said = useMemo(() => (game ? stageLines(game, facts, french) : null), [game, facts.entry, facts.steam, french, ask, told]);
  const pictures = useMemo(() => (said ? scenePictures(said.art, said.appid, said.shots) : []), [said]);
  const logo = useSceneLogo(said?.logos || []);
  const height = Math.floor(shelf.scene), narrow = win.width < NARROW, width = narrow ? SCENE.wordsNarrow : SCENE.words;
  if (height < STAGE_LEAST) return null;
  const scale = win.scale, shown = said ? sceneLines(height - 16, scale, logo || said.title.length > 28 ? 2 : 1, said.about ? 2 : 0) : [];
  const verb = game ? tileVerb(game.card, game.here, game.installing) : null;
  const meta: CSSProperties = { margin: '8px 0 0', fontSize: cxFont('meta'), lineHeight: `calc(22px * ${cx.textScale})`, overflow: 'hidden', display: '-webkit-box', WebkitBoxOrient: 'vertical' };
  return <div data-gd-store-scene="" data-gd-stage-game={id} data-gd-scene-away={away ? '' : undefined} style={{ position: 'sticky', top: 0, zIndex: 3, opacity: away ? 0 : 1, pointerEvents: away ? 'none' : undefined, transition: `opacity ${cxDur('fast')} ${cx.ease}`, height, margin: `0 -${PAGE}px`, padding: `0 ${PAGE}px`, background: cx.ink, boxShadow: `0 -2px 0 ${cx.ink}`, boxSizing: 'border-box' }}>
    <SceneArt name={id} pictures={pictures} at={PAGE + (narrow ? SCENE.artNarrow : SCENE.art)} height={height} />
    {said && verb ? <div key={id} data-gd-stage-words="" style={{ position: 'absolute', left: PAGE, bottom: 0, width, display: 'flex', flexDirection: 'column', animation: `gd-stage-in ${cxDur('base')} ${cx.ease}` }}>
      {logo ? <SceneLogo url={logo.url} look={logo.look} title={said.title} />
        : <h1 data-gd-stage-title="" style={{ margin: 0, fontSize: cxFont('h1'), fontWeight: 500, lineHeight: 1.15, color: cx.text, overflowWrap: 'break-word', overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', textWrap: 'balance' } as CSSProperties}>{said.title}</h1>}
      {shown.includes('facts') && said.facts.length ? <div data-gd-stage-facts="" style={{ ...meta, color: cx.dim, WebkitLineClamp: 1 }}>{wholePieces(said.facts, Math.floor(width / (7.6 * scale)))}</div> : null}
      {shown.includes('about') && said.about ? <div data-gd-stage-about="" style={{ ...meta, color: cxMix(cx.text, 92), WebkitLineClamp: 2 }}>{shortWords(said.about, Math.floor((2 * width) / (8 * scale)))}</div> : null}
      <div data-gd-stage-buy="" style={{ display: 'flex', alignItems: 'stretch', marginTop: 16, minHeight: 52, width: 'max-content' }}>
        <div role="button" data-gd-stage-act={verb.id} onClick={act} style={{ display: 'flex', alignItems: 'center', gap: 10, height: 52, boxSizing: 'border-box', padding: narrow ? '0 18px 0 14px' : '0 22px 0 14px', marginRight: narrow ? 18 : 24, borderRadius: 26,
          background: cx.raised, border: `1px solid ${cxMix(cx.text, 28)}`, fontSize: cxFont('body'), fontWeight: 500, color: cx.text, whiteSpace: 'nowrap', cursor: 'pointer', alignSelf: 'center' }}>
          <span aria-hidden="true" style={{ display: 'inline-grid', placeItems: 'center', width: 24, height: 24, borderRadius: '50%', background: cx.accent, color: cx.onAccent, fontSize: 16, lineHeight: 1, flex: '0 0 auto' }}>X</span>{verb.word}</div>
        {said.offers.slice(0, scale >= 1.3 ? 1 : 2).map((o, n) => <Offer key={o.id} offer={o} first={n === 0} narrow={narrow} />)}
      </div>
    </div> : null}
  </div>;
}
/** The places of a scene and a shelf before their games are known: plain frames, nothing that shimmers, nothing that will move. */
export function StageWaiting() {
  const { shelf } = useStorePages(), height = Math.floor(shelf.scene), block = (w: number, h: number, top = 0, radius = 8) => <div style={{ width: w, height: h, marginTop: top, borderRadius: radius, background: cx.raised }} />;
  if (height < STAGE_LEAST) return null;
  return <div data-gd-store-scene="" data-gd-stage-waiting="" aria-label={tr('Chargement de la Sélection', 'Loading the Selection')} style={{ height, display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', boxSizing: 'border-box' }}>
    {block(300, 36)}{block(420, 18, 14)}{block(180, 52, 18, 26)}</div>;
}
