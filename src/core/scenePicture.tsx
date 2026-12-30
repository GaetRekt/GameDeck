/** The picture of a scene (the Selection's, a game's sheet), as Découvrir draws it: sharp from the end of the words to the screen's
 * right edge and up to Steam's bar, with two fixed fades of the ink (at its left, at its foot) — no mask, no blur. The next
 * picture is loaded and decoded before it takes the place of the last one, by a fade of opacity alone.
 * Without a wide picture: a screenshot of the game, whole; without one: its cover, whole, as tall as the scene; both at the right edge, on a
 * ground of their own colour (sceneGround). Never stretched. */
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { PAGE, SCENE, TILE } from '../shared/storeLayout';
import { cx, cxDur } from '../ui/gd';
import { gameBannerArtwork } from './gameBannerArtwork';
import { isLogo } from './plainPicture';
import { SceneGround } from './sceneGround';
import { gameShot } from './storeGameModel';

export type ScenePicture = { url: string; kind: 'wide' | 'shot' | 'cover' };
/** The pictures a scene may take, in order: the game's wide ones, its screenshots, its cover. */
export function scenePictures(art: any, appid: unknown, shots: unknown): ScenePicture[] {
  const all = gameBannerArtwork(art, appid), seen = new Set<string>();
  const list: ScenePicture[] = [...all.filter((p) => p.kind === 'hero').map((p) => ({ url: p.url, kind: 'wide' as const })),
    ...(Array.isArray(shots) ? shots : []).slice(0, 3).map((s) => ({ url: gameShot(s), kind: 'shot' as const })),
    ...all.filter((p) => p.kind !== 'hero').map((p) => ({ url: p.url, kind: p.kind === 'cover' ? 'cover' as const : 'wide' as const }))];
  return list.filter((p) => p.url && !seen.has(p.url) && !!seen.add(p.url));
}
type Size = { w: number; h: number } | null;
const sizes = new Map<string, Promise<Size>>();
/** How long a picture is awaited before the next one is tried, and how long the last game's stays under another's name. */
export const PICTURE_WAIT_MS = 7000, PICTURE_KEPT_MS = 600;
/** A picture's size once it is loaded and decoded, null when it does not load or does not answer; asked once a session (failures
 * again after a minute, a late one as soon as it is wanted). */
export function pictureSize(url: string): Promise<Size> {
  const known = sizes.get(url);
  if (known) return known;
  const asked = new Promise<Size>((resolve) => {
    try {
      const img = new Image();
      const done = () => { clearTimeout(late); resolve(img.naturalWidth > 0 ? { w: img.naturalWidth, h: img.naturalHeight } : null); };
      img.onload = () => { if (typeof img.decode === 'function') img.decode().then(done, done); else done(); };
      const late = setTimeout(() => { sizes.delete(url); resolve(null); }, PICTURE_WAIT_MS);
      img.onerror = () => { clearTimeout(late); setTimeout(() => sizes.delete(url), 60000); resolve(null); };
      img.src = url;
    } catch { resolve(null); }
  });
  if (sizes.size >= 256) sizes.delete(sizes.keys().next().value!);
  sizes.set(url, asked);
  return asked;
}
/** How much of a picture's detail is fine, from a crop's bytes (RGBA, `w` wide): under BLURRED it is a small picture made large (CS2D's banner:
 * 0.06, where Steam's banners start at 0.23). */
export const BLURRED = 0.12;
/** The player stayed on the game: only then its picture is looked at. */
const LOOKED_AFTER_MS = 500;
export function fineDetail(px: ArrayLike<number>, w: number, h: number): { fine: number; coarse: number } {
  let fine = 0, coarse = 0;
  const g = (i: number) => px[i * 4] * 0.299 + px[i * 4 + 1] * 0.587 + px[i * 4 + 2] * 0.114;
  for (let y = 0; y < h; y += 4) for (let x = 0, i = y * w; x < w - 4; x++, i++) { const v = g(i), bend = Math.abs(v - 2 * g(i + 1) + g(i + 2)); if (bend > 2) fine += bend; coarse += Math.abs(v - g(i + 4)); }
  return { fine, coarse };
}
const blurred = new Map<string, boolean>();
/** Whether a wide picture is a small one made large, read once a session, after it is shown (its pixels are asked apart). */
export async function isBlurred(url: string): Promise<boolean> {
  const known = blurred.get(url);
  if (known !== undefined) return known;
  let out = false;
  try {
    const img = new Image(); img.crossOrigin = 'anonymous'; img.src = url; await img.decode();
    const c = document.createElement('canvas'), w = 240, h = 160, all = { fine: 0, coarse: 0 };
    c.width = w; c.height = h;
    const g = c.getContext('2d', { willReadFrequently: true });
    if (g && img.naturalWidth >= 900) for (const at of [0.3, 0.6, 0.85]) {
      g.drawImage(img, Math.min(img.naturalWidth - w, img.naturalWidth * at - w / 2), Math.max(0, img.naturalHeight * 0.45 - h / 2), w, h, 0, 0, w, h);
      const d = fineDetail(g.getImageData(0, 0, w, h).data, w, h); all.fine += d.fine; all.coarse += d.coarse;
    }
    out = all.coarse > (3 * w * h) / 4 && all.fine / all.coarse < BLURRED;   // a picture almost plain says nothing
  } catch { /* cannot be read: shown as it is */ }
  if (blurred.size >= 512) blurred.clear();
  blurred.set(url, out);
  return out;
}
/** Whether a picture may fill a scene of its kind: a wide one 900 px at least (Steam's old header is 460), a screenshot wider than tall. */
export const sceneFits = (kind: ScenePicture['kind'], s: Size): boolean => !!s && (kind === 'cover' || (kind === 'wide' ? s.w >= 900 && s.w / s.h >= 1.4 : s.w >= 400 && s.w / s.h >= 1.2));
/** The first picture that fits, tried one after the other; null when `alive` says the scene has gone on to another game. */
export async function pickPicture(list: ScenePicture[], alive: () => boolean, measure: (url: string) => Promise<Size> = pictureSize): Promise<ScenePicture | null> {
  for (const p of list) { if (blurred.get(p.url) || (p.kind === 'shot' && await isLogo(p.url))) continue; const s = await measure(p.url); if (!alive()) return null; if (sceneFits(p.kind, s)) return p; }
  return null;
}

type Layers = { a: ScenePicture | null; b: ScenePicture | null; front: 'a' | 'b' };
/** `at`: where the picture starts, from the scene's left edge; `veil`: how far its left fade goes; `over`: what stands in the
 * picture's place when it plays (the trailer). `onKind`: what kind of picture is shown, once known. */
export function SceneArt({ name, pictures, at, height, veil = SCENE.veil, over, playing = false, kinds, onKind }: { name: string; pictures: ScenePicture[]; at: number; height: number; veil?: number;
  over?: ReactNode; playing?: boolean; /** the kinds this scene draws (a sheet draws its cover itself) */ kinds?: ScenePicture['kind'][]; onKind?: (kind: ScenePicture['kind'] | null) => void }) {
  const [layers, setLayers] = useState<Layers>({ a: null, b: null, front: 'a' }), shown = useRef(''), of = useRef(''), [tries, again] = useState(0);
  const list = kinds ? pictures.filter((p) => kinds.includes(p.kind)) : pictures, key = `${name}|${list.map((p) => p.url).join('|')}`;
  useEffect(() => {
    let alive = true, look: ReturnType<typeof setTimeout> | undefined;
    const put = (next: ScenePicture | null) => { shown.current = next?.url || ''; setLayers((l) => (l.front === 'a' ? { a: l.a, b: next, front: 'b' } : { a: next, b: l.b, front: 'a' })); };
    const bare = setTimeout(() => { if (alive && shown.current && of.current !== name) put(null); }, PICTURE_KEPT_MS);
    void pickPicture(list, () => alive).then((next) => {
      if (!alive) return;
      clearTimeout(bare); of.current = name;
      onKind?.(next?.kind || null);
      if (next?.kind === 'wide' && !blurred.has(next.url)) look = setTimeout(() => void isBlurred(next.url).then((soft) => { if (soft && alive) again((n) => n + 1); }), LOOKED_AFTER_MS);
      if ((next?.url || '') === shown.current) return;
      put(next);
    });
    return () => { alive = false; clearTimeout(bare); clearTimeout(look); };
  }, [key, tries]);
  const fade = (on: boolean): CSSProperties => ({ position: 'absolute', inset: 0, opacity: on ? 1 : 0, transition: `opacity ${cxDur('base')} ${cx.ease}` });
  return <div data-gd-scene-pictures aria-hidden="true" style={{ position: 'absolute', left: at, right: 0, top: 0, bottom: 0, overflow: 'hidden' }}>
    {(['a', 'b'] as const).map((side) => <div key={side} data-gd-scene-layer={layers.front === side && layers[side] ? layers[side]!.kind : undefined} style={fade(layers.front === side && !playing)}><Drawn picture={layers[side]} height={height} veil={veil} /></div>)}
    {over ? <div style={fade(playing)}>{over}<Veils veil={veil} /></div> : null}
  </div>;
}
const Veils = ({ veil }: { veil: number }) => <>
  <div data-gd-scene-veil style={{ position: 'absolute', left: -1, width: veil, top: 0, bottom: 0, background: `linear-gradient(90deg, ${cx.ink} 0, ${cx.ink} 20%, transparent)` }} />
  <div style={{ position: 'absolute', left: -1, right: 0, bottom: -1, height: SCENE.foot, background: `linear-gradient(0deg, ${cx.ink}, transparent)` }} />
</>;
export function Drawn({ picture, height, veil }: { picture: ScenePicture | null; height: number; veil: number }) {
  if (!picture) return null;
  if (picture.kind === 'wide') return <><img data-gd-scene-picture src={picture.url} alt="" draggable={false} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'center 25%' }} /><Veils veil={veil} /></>;
  return <><SceneGround url={picture.url} /><img data-gd-scene-picture src={picture.url} alt="" draggable={false} style={{ position: 'absolute', right: PAGE, top: 16, borderRadius: TILE.radius, ...(picture.kind === 'shot'
    ? { height: height - 16, maxWidth: `calc(100% - ${PAGE}px)`, objectFit: 'contain', objectPosition: 'right top' } : { height: height - 32, width: 'auto' }) }} /></>;
}
