/** The trailer on a game's page (setting « Bande-annonce sur les fiches », off by default).
 *
 * The art stays 3 s; then, when Steam already holds the game's trailer, it fades in over the art, muted, never looping,
 * while the game's identity (poster, or cover and title) slides into the bottom-left corner (`data-gd-trailer-on` on the
 * banner, see gameMediaBanner). Leaving the page, another game, a game started, the trailer's end or an error, and the
 * art comes back. Nothing during a game, nothing when the console or the system asks for less motion (ConsoleDeck's
 * « Animations réduites », --cx-motion: 0; `prefers-reduced-motion`), nothing without a Steam AppID.
 *
 * Where it comes from — no request of GameDeck's own, the same method as NovaHome's trailer (NovaHome/src/trailer.ts):
 *  - the address is only READ in Steam's store-item cache (`CStoreItemCache`, the store data Steam already loaded for
 *    its own pages) with `GetApp(appid)`. `QueueAppRequest` is never called and the store's API is never asked: an app
 *    the cache does not hold, or holds without trailers, has no trailer here;
 *  - the video is the file Steam's own player loads, on Steam's video servers (`*.steamstatic.com`) only, the smallest
 *    one: the microtrailer, else the 480p trailer, webm before mp4. A trailer Steam only has in DASH/HLS is not played. */
import { useEffect, useRef, useState } from 'react';
import { appCache } from '../ui/steamInternals';
import { gameRunning, onGameActivity } from './gameActivity';
import { consoleMotionOff } from './reducedMotion';

export const TRAILER_DELAY = 3000;

const field = (o: any, k: string): any => { try { return o?.[k]; } catch { return undefined; } };
const invoke = (o: any, k: string): any => { try { const f = field(o, k); return typeof f === 'function' ? f.call(o) : undefined; } catch { return undefined; } };
const listOf = (v: any): any[] => { try { return v && typeof v !== 'string' && typeof v.length === 'number' ? Array.from(v as ArrayLike<any>) : []; } catch { return []; } };

/** Whether an export of Steam's code is its store-item cache: the instance, or the class with its static `Get()`. */
export function trailerCacheOf(e: any): any {
  try {
    if (e && typeof e === 'object' && typeof field(e, 'GetApp') === 'function' && typeof field(e, 'QueueAppRequest') === 'function') return e;
    if (typeof e === 'function' && typeof field(e, 'Get') === 'function' && typeof field(field(e, 'prototype'), 'GetApp') === 'function'
      && typeof field(field(e, 'prototype'), 'QueueAppRequest') === 'function') return e.Get();
  } catch { /* not it */ }
  return null;
}

const HOST = /^https:\/\/([a-z0-9-]+\.)*steamstatic\.com\//i;
const PROGRESSIVE = /\.(webm|mp4)(\?|$)/i;

/** A source as Steam gives it (a string, or { filename, type }), made an address — only on Steam's video servers. */
function trailerAddress(src: any, format: string): string {
  const f = typeof src === 'string' ? src : String(field(src, 'filename') ?? field(src, 'url') ?? '');
  if (!f) return '';
  const url = /^https:\/\//i.test(f) ? f : format && format.includes('${FILENAME}') ? format.split('${FILENAME}').join(f) : '';
  return HOST.test(url) && PROGRESSIVE.test(url) ? url : '';
}

/** The trailers of a store item, however Steam's version holds them. */
function trailers(item: any): any[] {
  const t = invoke(item, 'GetAllTrailers') ?? invoke(item, 'GetTrailers') ?? field(item, 'm_Trailers') ?? field(item, 'trailers');
  if (!t) return [];
  const list = listOf(t);
  if (list.length) return list;
  return [...listOf(invoke(t, 'GetHighlightTrailers') ?? field(t, 'highlights')), ...listOf(invoke(t, 'GetOtherTrailers') ?? field(t, 'other_trailers'))];
}

/** The smallest playable trailer of a store item: a microtrailer, else a 480p one; '' when none. */
export function pickTrailer(item: any): string {
  const all = trailers(item);
  for (const kind of [['GetMicroTrailer', 'microtrailer'], ['GetTrailer480p', 'trailer_480p']]) {
    for (const t of all) {
      const format = String(field(t, 'trailer_url_format') ?? '');
      const srcs = invoke(t, kind[0]) ?? field(t, kind[1]);
      const list = typeof srcs === 'string' ? [srcs] : listOf(srcs);
      const ordered = [...list.filter((s) => /webm/i.test(String(field(s, 'type') ?? s))), ...list.filter((s) => !/webm/i.test(String(field(s, 'type') ?? s)))];
      for (const s of ordered) { const u = trailerAddress(s, format); if (u) return u; }
    }
  }
  return '';
}

/** A Steam AppID (a non-Steam shortcut's own AppID is not one), else 0. */
export const trailerAppId = (value: unknown) => { const id = Number(value); return Number.isInteger(id) && id > 0 && id < 2 ** 31 ? id : 0; };

/** The trailer of `appid` that Steam's cache already holds; '' when none (never loaded by GameDeck). */
export function lookupTrailer(cache: any, appid: unknown): string {
  const id = trailerAppId(appid);
  if (!cache || !id) return '';
  try { return pickTrailer(cache.GetApp(id)); } catch { return ''; }
}

let storeCache: any;
function steamStoreCache(): any {
  // The store's cache through the shared module (the export on the old client, the module's scope under Decky 4)
  if (!storeCache) { try { storeCache = trailerCacheOf(appCache((e: any) => !!trailerCacheOf(e))) || null; } catch { storeCache = null; } }
  return storeCache;
}
// The console's « Animations réduites » (--cx-motion: 0, ConsoleDeck › Apparence) as well as the system's
const systemReduced = () => consoleMotionOff();
/** One thing plays by itself at a time. Not over what MediaDeck plays (its contract:
 * globalThis.MediaDeckNowPlaying.get()), nor over a video or a sound another page element already plays, and a game's
 * trailer plays once per Steam session: coming back to its page shows the art. */
export function otherMediaPlays(doc: any = (globalThis as any).document): boolean {
  try { if ((globalThis as any).MediaDeckNowPlaying?.get?.()?.playing) return true; } catch { /* MediaDeck absent */ }
  try { return Array.from(doc?.querySelectorAll?.('video,audio') || []).some((el: any) => !el.hasAttribute?.('data-gd-trailer') && !el.paused && !el.ended && !el.muted); } catch { return false; }
}
const playedThisSession = new Set<number>();

type Env = { cache?: () => any; running?: () => boolean; reduced?: () => boolean; watch?: (cb: (running: boolean) => void) => () => void; media?: () => boolean; played?: Set<number> };

/** The video over the art. `onShown(true)` once it really plays (the banner then moves the game's identity aside),
 * `onShown(false)` when it stops for any reason. Its file is let go when it stops: no download left running. */
export function GameTrailer({ appid, onShown, env = {} }: { appid: unknown; onShown: (shown: boolean) => void; env?: Env }) {
  const id = trailerAppId(appid);
  const [url, setUrl] = useState('');
  const [busy, setBusy] = useState(() => (env.running || gameRunning)());
  const video = useRef<any>(null);
  useEffect(() => (env.watch || onGameActivity)((running) => setBusy(!!running)), []);
  useEffect(() => {
    setUrl(''); onShown(false);
    const played = env.played || playedThisSession;
    if (!id || busy || played.has(id) || (env.reduced || systemReduced)()) return undefined;
    const later = setTimeout(() => { if ((env.media || otherMediaPlays)()) return; const found = lookupTrailer((env.cache || steamStoreCache)(), id); if (found) played.add(id); setUrl(found); }, TRAILER_DELAY);
    return () => clearTimeout(later);
  }, [id, busy]);
  useEffect(() => {
    const el = video.current;
    if (!url || !el) return undefined;
    try { el.muted = true; el.volume = 0; void el.play?.()?.catch?.(() => onShown(false)); } catch { /* gone */ }
    return () => { onShown(false); try { el.pause(); el.removeAttribute('src'); el.load(); } catch { /* gone */ } };
  }, [url]);
  if (!url) return null;
  const stop = () => { onShown(false); setUrl(''); };
  return <video ref={video} key={url} src={url} data-gd-trailer muted playsInline preload="auto" disablePictureInPicture aria-hidden="true"
    onPlaying={() => onShown(true)} onEnded={stop} onError={stop} />;
}
