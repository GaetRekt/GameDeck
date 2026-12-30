/** A tile of the Catalogue, drawn as Découvrir draws its own (src/shared/storeLayout.ts gives both their measures): the game's cover
 * alone, never a word on it; under it ONE line, the same on every tile (tileWords: « PC · 2019 », and at its end what the player has
 * of the game), then its title on two lines whose room is kept, so that a row stands level.
 * A game without a picture is a quiet card that says its title once, in the card. */
import { memo, useEffect, useRef, useState, type CSSProperties } from 'react';
import { Focusable } from '@decky/ui';
import { FaCheck, FaDownload, FaExclamationTriangle, FaPuzzlePiece, FaSyncAlt } from 'react-icons/fa';
import { TILE, tileLine, type Line } from '../shared/storeLayout';
import { cx, cxFont, cxLegend } from '../ui/gd';
import { queueCover } from './catalogCoverPool';
import { requestSteamCapsule, steamCapsule } from './steamCapsules';
import { firstVerb, gameWays, type TileVerb } from './gameWays';
import { onItsWay, stateFacts } from '../shared/storeOffers';
import { fitTile, platformNames, wordsLine, wordWidth, type Mark, type TileState, type TileWords } from './tileWords';
import { useStorePages } from './storePage';
import { addOn, originYear, shownArtwork, tileSteamNumber, tileTitle } from './storeSourceFacts';
import { fitLine } from './storeWords';
import { tilePicture } from './tilePicture';
import { gameShot } from './storeGameModel';
import { namedCover } from './namedCovers';
import { tr } from './i18n';

export type Card = {
  artwork_meta?: Record<string,any>;
  id: string; title: string; installed: boolean; installed_game_id: string; /** (filesGone) */ files_gone?: boolean;
  source_count: number; providers: string[]; genres: string[]; store_appid: number;
  stale: boolean; update_available: boolean; identity_unreliable: boolean;
  artwork: { cover?: string; header?: string; hero?: string };
  /** the system it is of, « pc » when none is said */ platform?: string; /** its size, or the least and the most of its versions (the scene's and the sheet's, never its tile's); its year */ size?: { min: number; max?: number; estimate?: boolean }; year?: number;
  // Discovery may provide an optional gallery; local SQLite cards can omit it.
  screenshots?: unknown[];
};

const failedArtwork = new Map<string, number>();
export function rememberStoreArtworkFailure(url: string, at = Date.now()): number {
  failedArtwork.delete(url); failedArtwork.set(url, at + 60_000);
  while (failedArtwork.size > 256) failedArtwork.delete(failedArtwork.keys().next().value!);
  return failedArtwork.size;
}
export function artworkFailed(url: string, at: number): boolean {
  const expiry = failedArtwork.get(url);
  if (expiry === undefined) return false;
  if (expiry <= at) { failedArtwork.delete(url); return false; }
  return true;
}
/** The tile's picture: Steam's portrait capsule (recent games keep it under a hashed path), then the game's own (tilePicture). */
export function picture(g: Card, at = Date.now()): string {
  const id = tileSteamNumber(g), art = shownArtwork(g), failed = (url: string) => artworkFailed(url, at);
  // a wide picture alone (Black Ops 4): the cover the online catalogue has of that very name comes before it
  const named = id || gameShot(art?.cover) ? '' : namedCover(g.title);
  return named && !failed(named) ? named : tilePicture(art, id, id ? steamCapsule(id) : '', failed);
}

/** A name as Steam writes it may go to the next line after its colon (« Bodycam:Adrenaline »), never in the middle of a word. */
export const breakable = (name: string): string => name.replace(/:(?=\p{L})/gu, ':\u200b');
/** What the line under the cover says of a game (tileWords): its platform and its year, whatever its page, then what the console has
 * of it — or that it is an add-on. Never a size (the scene, the sheet and the choice of a source say it) nor a price. */
export function tileSaid(game: Card, here: boolean, fr: boolean, installing?: number): TileWords {
  const first = gameWays(game, { here, installing })[0], mine = stateFacts(first, first.place === 'catalog' ? installing : undefined);
  const line = first.state === 'installing' && mine.installing === undefined ? onItsWay(fr) : tileLine(mine, fr);
  const mark: Mark = line?.check ? 'check' : first.state === 'installing' ? 'coming' : 'update';
  const state: TileState | null = line ? { text: line.text, tone: line.tone, mark, short: mine.installing === undefined ? '' : `${mine.installing}${fr ? '\u202f' : ''}%` }
    : first.gone ? { text: tr('Fichiers introuvables', 'Files missing'), tone: 'dim', mark: 'gone', short: tr('Introuvable', 'Missing') } : addOn(game) ? { text: tr('Extension', 'Add-on'), tone: 'dim', mark: 'extra', short: '' } : null;
  return { ...platformNames(game.platform), year: String(originYear(game) || ''), state };
}
/** X's word on a tile: what it does at once, the first way to have the game (gameWays). */
export const tileVerb = (game: Card, here: boolean, installing?: number): TileVerb => firstVerb(gameWays(game, { here, installing }));
/** A cover fills its frame, IGDB's 3 : 4 too (a sixteenth less on each side, as in Découvrir); a box almost square, a banner stand
 * whole on the frame's ground. */
export const fillsCover = (w: number, h: number) => w > 0 && h > 0 && w / h > 1 / TILE.ratio - 0.05 && w / h < 0.78;

/** The line under a cover of « Clients tiers ». Its height is kept when it says nothing. */
export function TileLine({ line, style }: { line: Line | null; style?: CSSProperties }) {
  const tall = `calc(${TILE.line}px * ${cx.textScale})`;
  return <div style={{ containerType: 'inline-size', height: tall, ...style } as CSSProperties}>
    <div data-gd-tile-line style={{ display: 'flex', alignItems: 'center', gap: 7, height: tall, lineHeight: tall, whiteSpace: 'nowrap', overflow: 'hidden', fontSize: line ? fitLine(line.text, cxFont('meta'), line.check ? 3 : 0) : undefined,
      fontWeight: 500, fontVariantNumeric: 'tabular-nums', color: line?.tone === 'accent' ? cx.accent : line?.tone === 'dim' ? cx.dim : cx.text }}>
      {line?.check ? <FaCheck aria-hidden="true" style={{ color: cx.ok, flex: '0 0 auto' }} /> : null}{line ? <span>{line.text}</span> : null}
    </div></div>;
}
const MARKS = { check: FaCheck, update: FaSyncAlt, coming: FaDownload, extra: FaPuzzlePiece, gone: FaExclamationTriangle };
/** The line under a game's cover: its platform and its year on the left, quiet, then the state, whole or by its mark (tileWords.fitTile). */
function GameLine({ words, width, scale }: { words: TileWords; width: number; scale: number }) {
  const tall = `calc(${TILE.line}px * ${cx.textScale})`, fit = fitTile(words, width, 16 * scale, wordWidth), tone = words.state?.tone, Icon = fit.state?.mark && MARKS[fit.state.mark];
  return <div style={{ containerType: 'inline-size', height: tall, marginTop: TILE.under } as CSSProperties}>
    <div data-gd-tile-line style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, height: tall, lineHeight: tall, whiteSpace: 'nowrap', overflow: 'hidden', fontSize: fitLine('', cxFont('meta'), fit.letters),
      fontWeight: 500, fontVariantNumeric: 'tabular-nums' }}>
      <span data-gd-tile-kind style={{ color: cx.dim }}>{fit.line}</span>{fit.state ? <span data-gd-tile-state={words.state!.mark} title={words.state!.text} style={{ flex: '0 0 auto', display: 'flex', alignItems: 'center', gap: 7, color: tone === 'accent' ? cx.accent : tone === 'dim' ? cx.dim : cx.text }}>
        {Icon ? <Icon aria-hidden="true" style={{ flex: '0 0 auto', ...(fit.state.mark === 'check' ? { color: cx.ok } : {}) }} /> : null}{fit.state.text ? <span>{fit.state.text}</span> : null}</span> : null}
    </div></div>;
}
export type TileProps = { game: Card; slot: number; open: (g: Card) => void; focus: (slot: number, id: string) => void; preferred: boolean; language?: string;
  /** the tile came on screen or close to it (storeTilesLive.useSteamLive) */ near?: (g: Card) => void;
  /** changes when Steam's store told more of the games: the tile reads their names and genres again */ told?: number;
  /** the console has the game through a shortcut of Steam's library (catalogHere.useShortcutsHere) */ here?: boolean;
  /** what tells the game from another of its very name on the page (storeSourceFacts.yearsApart) */ year?: number;
  /** how far its install is, in percent, when one runs */ installing?: number;
  /** X: what the game's line offers, done at once; Y: the search; ≡: the game's own menu (tileMenu) */ act?: (g: Card) => void; find?: () => void; options?: (g: Card, at?: EventTarget | null) => void;
  /** where it stands once brought into view (storePage.shelfMargins) */ margins?: { scrollMarginTop: number; scrollMarginBottom: number } };

function TileView({ game, slot, open, focus, preferred, language = 'english', here = false, near, year, installing, act: quick, find, options, margins }: TileProps) {
  const [, setCapsuleTick] = useState(0), fr = String(language).startsWith('fr');
  const pages = useStorePages(), said = tileSaid(game, here, fr, installing), spoken = [wordsLine(said), said.state?.text].filter(Boolean).join(', ');
  const src = picture(game), title = tileTitle(game, fr), name = year ? `${title} (${year})` : title;
  const [failed, setFailed] = useState(() => artworkFailed(src, Date.now()));
  // No portrait yet (missing fixed cover, or a banner shown instead): ask the store for the app's capsule once.
  const askCapsule = () => { const id = tileSteamNumber(game); if (id && steamCapsule(id) === undefined) requestSteamCapsule(id, () => setCapsuleTick(n => n + 1)); };
  const [allowed, setAllowed] = useState(false), [fills, setFills] = useState(true);
  const anchor = useRef<HTMLDivElement>(null);
  const releaseRef = useRef<(() => void) | null>(null);
  const nearRef = useRef(near); nearRef.current = near;
  useEffect(() => {
    // Same slot, next game: forget the previous picture's state before loading this one.
    setFailed(artworkFailed(src, Date.now())); setAllowed(false); setFills(true);
    let cancel = () => {};
    let release = () => {};
    let timeout: ReturnType<typeof setTimeout> | null = null;
    const grant = () => {
      nearRef.current?.(game);
      if (!src || artworkFailed(src, Date.now())) return;
      cancel = queueCover((done) => {
        release = done; releaseRef.current = done;
        setAllowed(true);
        // Hidden/dropped connections cannot block all subsequent cards forever.
        timeout = setTimeout(done, 12000);
      });
    };
    const node = anchor.current;
    let observer: IntersectionObserver | null = null;
    if (node && typeof IntersectionObserver !== 'undefined') {
      observer = new IntersectionObserver((entries) => {
        if (entries.some((entry) => entry.isIntersecting)) { observer?.disconnect(); grant(); }
      }, { rootMargin: '120px' });
      observer.observe(node);
    } else grant();
    return () => { observer?.disconnect(); cancel(); release(); releaseRef.current = null; if (timeout) clearTimeout(timeout); };
  }, [src, game.id]);
  // every address failed (the network was not there): they are tried again when they may be, not at the player's next move
  useEffect(() => { if (src || !failedArtwork.size) return; const t = setTimeout(() => setCapsuleTick((n) => n + 1), 61_000); return () => clearTimeout(t); }, [src]);
  const finished = () => { releaseRef.current?.(); releaseRef.current = null; };
  const bare = !src || failed, verb = quick ? tileVerb(game, here, installing) : undefined;
  const words: CSSProperties = { display: '-webkit-box', WebkitBoxOrient: 'vertical', overflow: 'hidden', overflowWrap: 'break-word' };
  return <Focusable noFocusRing data-gd-store-tile data-gd-store-game-id={game.id} preferredFocus={preferred || undefined} onFocus={() => focus(slot, game.id)}
    onActivate={() => open(game)} onOKButton={() => open(game)} aria-label={`${name}, ${spoken}`}
    onSecondaryButton={quick ? () => quick(game) : undefined} onOptionsButton={find} onMenuButton={options ? (e: any) => options(game, e?.currentTarget) : undefined}
    {...cxLegend({ ok: tr('Voir la fiche', 'View game'), ...(verb ? { x: verb.word } : {}), ...(find ? { y: tr('Rechercher', 'Search') } : {}), ...(options ? { menu: tr('Options du jeu', 'Game options') } : {}) })}
    focusWithinClassName="gpfocuswithin" style={{ minWidth: 0, cursor: 'pointer', ...margins }}>
    <div ref={anchor} data-gd-tile-cover className="cx-item" style={{ width: 'calc(100% - var(--gd-cover-cut, 0px))', aspectRatio: '2 / 3', position: 'relative', overflow: 'hidden', borderRadius: TILE.radius, background: cx.raised, transformOrigin: '50% 100%' }}>
      {!bare && allowed && <img key={src} src={src} alt="" loading="lazy" decoding="async" draggable={false} data-gd-store-cover={fills ? 'portrait' : 'whole'}
        onLoad={event => { const image = event.currentTarget; setFills(fillsCover(image.naturalWidth, image.naturalHeight)); finished(); if (image.naturalWidth > image.naturalHeight * 1.05) askCapsule(); }}
        onError={() => { finished(); rememberStoreArtworkFailure(src); askCapsule(); setFailed(true); }}
        style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: fills ? 'cover' : 'contain' }} />}
      {bare && <div data-gd-tile-card style={{ position: 'absolute', inset: 0, boxSizing: 'border-box', padding: 14, border: `1px solid ${cx.line}`, borderRadius: 'inherit' }}>
        <div data-gd-store-tile-title style={{ ...words, WebkitLineClamp: 6, fontSize: cxFont('body'), fontWeight: 500, lineHeight: 1.25, color: cx.text }}>{breakable(name)}</div></div>}
    </div>
    <GameLine words={said} width={margins ? pages.shelf.tile.w : pages.list.tile.w} scale={pages.window.scale} />
    {/* Two lines kept: « The Legend of Zelda: Breath of the Wild » and its expansion read the same on one */}
    <div data-gd-tile-name style={{ marginTop: TILE.between, height: `calc(${TILE.title}px * ${cx.textScale})` }}>
      {!bare && <div data-gd-store-tile-title title={name} style={{ ...words, WebkitLineClamp: 2, fontSize: cxFont('meta'), lineHeight: `calc(${TILE.title / 2}px * ${cx.textScale})`, color: cx.text, textWrap: 'balance' } as CSSProperties}>{breakable(name)}</div>}
    </div>
  </Focusable>;
}
/** Drawn again only when something of the tile changed: a screen that redraws (a message, a transfer that goes on) leaves its
 * tiles alone. The screens give it handlers that stay the same (useTileActions). */
export const Tile = memo(TileView);
