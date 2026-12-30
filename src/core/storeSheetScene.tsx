/** The scene of a game's sheet, as Découvrir's: the game's picture from the end of the words to the screen's edge and up to Steam's
 * bar; its logo or title, its state when the console has it, two lines of facts, up to three lines of what it is. A game without
 * a wide picture: its cover on the left, one screenshot whole on the right, the words between them — nothing stretched.
 * With « Bande-annonce sur les fiches », Steam's trailer takes the picture's place after 3 s, muted. */
import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { FaCheck, FaExclamationTriangle, FaGamepad } from 'react-icons/fa';
import { FONT, NARROW, PAGE, TILE } from '../shared/storeLayout';
import { cx, cxFont, cxSpace } from '../ui/gd';
import { inEnglish } from './storeAction';
import { GameTrailer } from './gameTrailer';
import { SceneLogo } from './sceneLogo';
import { useSceneLogo } from './useSceneLogo';
import { SceneArt, scenePictures, type ScenePicture } from './scenePicture';
import { useStorePages } from './storePage';
import { shortWords } from './storeWords';

/** The scene's words and where its picture starts, on a television and on a smaller screen. */
const WIDE = { words: 640, art: 560, about: 600 }, SMALL = { words: 580, art: 470, about: 560 };
/** What the words keep in `room` px: the title and the state always, a line of facts, two lines of description, the second line of
 * facts, then a third line of description. */
export function sheetLines(room: number, s: number, o: { title: number; state: boolean; facts: number; about: boolean }): { facts: number; about: number } {
  let left = room - o.title - (o.state ? 8 + 26 * s : 0);
  const give = (px: number) => (left >= px ? ((left -= px), true) : false);
  let facts = o.facts && give(10 + 22 * s) ? 1 : 0, about = o.about && give(14 + 52 * s) ? 2 : o.about && give(14 + 26 * s) ? 1 : 0;
  if (o.facts > 1 && facts && give(4 + 22 * s)) facts = 2;
  if (about === 2 && give(26 * s)) about = 3;
  return { facts, about };
}
export function SheetScene({ title, art, appid, shots, logos, state, gone = false, facts, about, abroad = false, trailer = false, waiting = false, less = 0, onBoxed }: { title: string; art: any; appid: number; shots: string[]; logos: string[]; state?: string; /** its files are no longer there: no tick */ gone?: boolean; facts: string[]; about: string; /** in English, for want of a French one */ abroad?: boolean; trailer?: boolean; /** no wide picture: the cover, the words, one capture whole */ onBoxed?: (boxed: boolean) => void; /** how much lower it is than a sheet's usual scene */ less?: number; /** its words are on their way: their lines are kept */ waiting?: boolean }) {
  const { sheet, window: win } = useStorePages(), size = win.width < NARROW ? SMALL : WIDE, height = Math.max(150, Math.floor(sheet.scene - less));
  const pictures = scenePictures(art, appid, shots), wides = pictures.filter((p) => p.kind === 'wide');
  const [kind, setKind] = useState<ScenePicture['kind'] | null | undefined>(undefined), [playing, setPlaying] = useState(false), logo = useSceneLogo(logos);
  const boxed = kind === undefined ? !wides.length && !waiting : kind === null, waited = useRef(waiting).current, cover = pictures.find((p) => p.kind === 'cover')?.url || '';
  useEffect(() => { onBoxed?.(boxed); }, [boxed]);
  const s = win.scale, words = boxed ? size.words - 40 : size.words, two = !logo && title.length > Math.floor(words / (21 * s));
  const keep = sheetLines(height - 24, s, { title: logo ? 76 : 46 * s * (two ? 2 : 1), state: !!state, facts: waited ? 2 : facts.length, about: waited || !!about });
  const clamp = (n: number): CSSProperties => ({ display: '-webkit-box', WebkitBoxOrient: 'vertical', WebkitLineClamp: n, overflow: 'hidden' });
  const text = <div data-gd-scene-text style={{ display: 'flex', flexDirection: 'column', ...(boxed ? { alignSelf: 'flex-end', flex: '1 1 0', minWidth: 0, paddingBottom: 12 } : { position: 'absolute', left: PAGE, bottom: 12, width: size.words }) }}>
    {logo ? <SceneLogo url={logo.url} look={logo.look} title={title} />
      : <h1 data-gd-scene-title style={{ margin: 0, fontSize: `calc(${cxFont('h1')} * ${FONT.title})`, fontWeight: 500, lineHeight: 1.15, color: cx.text, overflowWrap: 'break-word', textWrap: 'balance', ...clamp(2) } as CSSProperties}>{title}</h1>}
    {state ? <div data-gd-scene-state={gone ? 'gone' : 'here'} style={{ display: 'flex', alignItems: 'center', gap: 9, marginTop: 8, fontSize: cxFont('body'), fontWeight: 500, lineHeight: 1.4, color: cx.text }}>{gone ? <FaExclamationTriangle aria-hidden="true" style={{ color: cx.dim, fontSize: 16, flex: '0 0 auto' }} /> : <FaCheck aria-hidden="true" style={{ color: cx.ok, fontSize: 16, flex: '0 0 auto' }} />}{state}</div> : null}
    {(waiting ? [] : facts).slice(0, keep.facts).map((f, n) => <div key={n} data-gd-scene-facts style={{ marginTop: n ? 4 : 10, fontSize: cxFont('meta'), lineHeight: `calc(22px * ${cx.textScale})`, color: cx.dim, ...clamp(boxed ? 2 : 1) }}>{f}</div>)}
    {waiting && !boxed ? <div aria-hidden="true" data-gd-scene-waiting style={{ height: `calc(${10 + 22 * keep.facts + 4 * (keep.facts - 1)}px * ${cx.textScale})` }} /> : null}
    {keep.about && (about || waited) ? <div data-gd-scene-about style={{ marginTop: 14, maxWidth: size.about, ...(waited && !boxed ? { minHeight: `calc(${26 * keep.about}px * ${cx.textScale})` } : {}), fontSize: cxFont('body'), lineHeight: `calc(26px * ${cx.textScale})`, color: cx.text, ...clamp(keep.about) }}>{!waiting && about && abroad ? <span data-gd-scene-english style={{ color: cx.dim }}>{inEnglish()} · </span> : null}{waiting ? null : about && shortWords(about, Math.floor((keep.about * (boxed ? 420 : size.about)) / (9 * s)))}</div> : null}
  </div>;
  // the kit's sheet keeps its own margins around what it holds: the scene goes over them, to the screen's edges
  const out: CSSProperties = { position: 'relative', height, margin: `calc(-1 * ${cxSpace('xl')}) calc(-1 * ${cxSpace('page')}) 0`, flex: '0 0 auto' };
  return <div data-gd-game-scene={boxed ? 'boxed' : 'wide'} aria-label={title} style={out}>
    {wides.length ? <SceneArt name={`${appid}`} pictures={pictures} kinds={['wide']} at={PAGE + size.art} height={height} veil={340} playing={playing} onKind={setKind} over={trailer ? <GameTrailer appid={appid} onShown={setPlaying} /> : undefined} /> : null}
    {boxed ? <div style={{ position: 'absolute', inset: `12px ${PAGE}px 0`, display: 'flex', gap: 32 }}>
      {cover ? <img data-gd-scene-cover src={cover} alt="" aria-hidden="true" draggable={false} style={{ height: '100%', width: 'auto', maxWidth: '26%', objectFit: 'contain', objectPosition: 'left bottom', borderRadius: TILE.radius, flex: '0 0 auto' }} />
        : <div data-gd-scene-cover="" aria-hidden="true" style={{ height: '100%', aspectRatio: '2 / 3', boxSizing: 'border-box', display: 'grid', placeItems: 'center', borderRadius: TILE.radius, background: cx.raised, border: `1px solid ${cx.line}`, color: cx.dim, flex: '0 0 auto' }}><FaGamepad style={{ fontSize: 56 }} /></div>}
      {text}
      {shots[0] ? <img data-gd-scene-shot src={shots[0]} alt="" aria-hidden="true" draggable={false} style={{ height: '100%', aspectRatio: '16 / 9', objectFit: 'cover', borderRadius: TILE.radius, flex: '0 0 auto' }} /> : null}
    </div> : text}
  </div>;
}
