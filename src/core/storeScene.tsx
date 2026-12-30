/** The scene at the top of a game's sheet in the Catalogue: the same composition as Découvrir's sheet in NovaHome (its
 * DiscoverStage, `sheet` size) — the store's one scene. The game's wide picture over the scene's whole width, under a veil
 * of the ink from the left (the ink whole under the words, thinning to nothing at 72 % of the width) and a fade to the ink
 * at its foot; on the ink at the left, never over the bare picture, the game's logo (else its title), the main offer's line
 * (« Catalogue · Installé »), its facts (genres · year · publisher) and its qualities. A game with only a cover: a lower
 * scene, the cover sharp at its own size on the left, the words beside it — never a cover stretched or blurred.
 * A logo too dark for the ink gives way to the title, or is drawn light when it is of one colour (sceneLogo.logoLook). With the setting « Bande-annonce sur les
 * fiches », Steam's trailer of the game takes the picture's place after 3 s (gameTrailer), muted, under the same veil.
 * Every colour is a token of the kit with its fallback: the same drawing with and without the theme. Only opacity moves. */
import { useEffect, useState, type CSSProperties, type ReactNode } from 'react';
import { cx, cxDur, cxFont, cxMix } from '../ui/gd';
import { gameBannerArtwork } from './gameBannerArtwork';
import { judge, SceneLogo, type Judged } from './sceneLogo';
import { gameShot } from './storeGameModel';
import { GameTrailer } from './gameTrailer';

/** The sheet's scene: 320 px high, 240 px with a cover only (NovaHome's SHEET_H and SHEET_COMPACT_H). */
export const SCENE_H = 320, SCENE_COMPACT_H = 240, SCENE_COVER_H = 192;
/** The words' column: 560 px at most, from the scene's left edge (aligned with the sections' titles). */
export const SCENE_TEXT_W = 560;
/** The ink's veil over the picture, from the left: whole under the words (to `solid` px), `half` of the ink at the column's
 * end (`edge` px), nothing from `clear` of the width on — NovaHome's STAGE_VEIL. */
export const SCENE_VEIL = { solid: SCENE_TEXT_W - 96, edge: SCENE_TEXT_W + 48, half: 62, clear: '72%' } as const;
export const sceneVeil = () => `linear-gradient(90deg, ${cx.ink} 0, ${cx.ink} ${SCENE_VEIL.solid}px, ${cxMix(cx.ink, SCENE_VEIL.half)} ${SCENE_VEIL.edge}px, ${cxMix(cx.ink, 0)} ${SCENE_VEIL.clear})`;

/** Steam's own logo of a game (its store's « logo.png »), '' without a Steam number. */
export function steamLogo(appid: unknown): string {
  const id = Number(appid);
  return Number.isSafeInteger(id) && id > 0 && id < 0x80000000 ? `https://steamcdn-a.akamaihd.net/steam/apps/${id}/logo.png` : '';
}
/** The logos to try, the source's own first (SteamGridDB, IGDB), then Steam's. */
export function sceneLogos(art: any, appid: unknown): string[] {
  return [...new Set([gameShot(art?.logo), steamLogo(appid)].filter(Boolean))];
}

export function StoreScene({ title, art, appid, logos: given, lead, facts, qualities, trailer = false, children }: { title: string; art: any; appid?: unknown;
  /** the logos to try, in order (the sheet's model: Steam's, then the source's); else the source's then Steam's */ logos?: string[];
  /** the main offer's line: « Catalogue · Installé » */ lead?: ReactNode; /** genres · year · publisher */ facts?: string;
  /** the game's qualities (controller, modes, playing together) */ qualities?: ReactNode; trailer?: boolean; children?: ReactNode }) {
  const [failed, setFailed] = useState<Record<string, true>>({});
  const [logo, setLogo] = useState<{ url: string; look: Judged } | null>(null);
  const [playing, setPlaying] = useState(false);
  const pictures = gameBannerArtwork(art, appid).filter((p) => !failed[p.url]);
  const wide = pictures.find((p) => p.kind !== 'cover');
  const cover = wide ? '' : pictures.find((p) => p.kind === 'cover')?.url || '';
  const compact = !wide && !!cover;
  const logos = given?.length ? given : sceneLogos(art, appid);
  // the logo: the first that loads and reads on the ink, decided once; the title stands meanwhile, in the logo's place
  useEffect(() => {
    let alive = true; setLogo(null);
    void (async () => { for (const u of logos) { const look = await judge(u); if (look.ok) { if (alive) setLogo({ url: u, look }); return; } } })();
    return () => { alive = false; };
  }, [logos.join('|')]);
  const broken = (url: string) => setFailed((old) => (old[url] ? old : { ...old, [url]: true }));
  const fade = (on: boolean): CSSProperties => ({ opacity: on ? 1 : 0, transition: `opacity ${cxDur('base')} ${cx.ease}` });
  const meta: CSSProperties = { margin: '4px 0 0', fontSize: cxFont('meta'), fontWeight: 400, lineHeight: 1.35, color: cx.dim, fontVariantNumeric: 'tabular-nums' };
  const left = compact ? Math.round((SCENE_COVER_H * 2) / 3) + 32 : 0;
  return <div data-gd-game-scene={compact ? 'compact' : 'wide'} aria-label={title}
    style={{ position: 'relative', height: compact ? SCENE_COMPACT_H : SCENE_H, borderRadius: cx.radius, overflow: 'hidden', background: cx.ink, flex: '0 0 auto' }}>
    {compact ? <img data-gd-scene-cover src={cover} alt="" aria-hidden="true" draggable={false} decoding="async" onError={() => broken(cover)}
      style={{ position: 'absolute', left: 0, top: '50%', transform: 'translateY(-50%)', height: SCENE_COVER_H, width: 'auto', maxWidth: SCENE_COVER_H, objectFit: 'contain', borderRadius: cx.radius }} /> : null}
    {wide ? <div data-gd-scene-pictures aria-hidden="true" style={{ position: 'absolute', inset: 0 }}>
      <img key={wide.url} data-gd-scene-picture src={wide.url} alt="" draggable={false} decoding="async" onError={() => broken(wide.url)}
        onLoad={(e) => { const img = e.currentTarget; if (img.naturalWidth > 0 && (img.naturalWidth < 900 || img.naturalWidth / img.naturalHeight < 1.4) && pictures.some((p) => p.url !== wide.url && p.kind !== 'cover')) broken(wide.url); }}
        style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'center 30%', ...fade(!playing) }} />
      {trailer ? <div style={{ position: 'absolute', inset: 0, ...fade(playing) }}><GameTrailer appid={appid} onShown={setPlaying} /></div> : null}
    </div> : null}
    {wide ? <div data-gd-scene-veil aria-hidden="true" style={{ position: 'absolute', inset: 0, background: sceneVeil() }} /> : null}
    {wide ? <div aria-hidden="true" style={{ position: 'absolute', inset: 0, background: `linear-gradient(180deg, transparent 60%, ${cx.ink} 100%)` }} /> : null}
    <div data-gd-scene-text style={{ position: 'absolute', left, top: 24, bottom: 24, width: `min(${SCENE_TEXT_W}px, calc(100% - ${left + 32}px))`,
      display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
      {/* the logo's place (72 px, 96 for a compact logo) kept from the start: the title it replaces never makes the lines under it jump */}
      <div data-gd-scene-head style={{ minHeight: 72, display: 'flex', alignItems: 'flex-end' }}>
        {logo ? <SceneLogo url={logo.url} look={logo.look} title={title} />
          : <h1 data-gd-scene-title style={{ margin: 0, fontSize: cxFont('h1'), fontWeight: 600, lineHeight: 1.15, color: cx.text, overflowWrap: 'anywhere' }}>{title}</h1>}
      </div>
      {lead ? <div data-gd-scene-lead style={{ margin: '8px 0 0', fontSize: cxFont('body'), fontWeight: 500, lineHeight: 1.35, color: cx.text, fontVariantNumeric: 'tabular-nums' }}>{lead}</div> : null}
      {facts ? <div data-gd-scene-facts style={meta}>{facts}</div> : null}
      {qualities ? <div data-gd-scene-qualities style={meta}>{qualities}</div> : null}
      {children}
    </div>
  </div>;
}

