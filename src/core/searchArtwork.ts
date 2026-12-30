import { projectArtwork } from './artworkRoles';

export type SearchImage = { url: string; fit: 'cover' | 'contain'; role: string };
/** Presentation only: no title matching, enrichment RPC or shortcut-ID CDN guess. */
export function searchArtworkCandidates(game: any): SearchImage[] {
  const art = projectArtwork(game).artwork, result: SearchImage[] = [];
  const push = (raw: any, role: string) => {
    const value = typeof raw === 'string' ? raw : raw?.url || raw?.href;
    if (typeof value !== 'string' || value.length > 4096) return;
    try {
      const url = new URL(value);
      if (url.protocol !== 'https:' || url.username || url.password) return;
      if ([...url.searchParams.keys()].some(key => /^(auth|token|access_token|passkey|api_key|key|sig|signature|x-amz-.+)$/i.test(key))) return;
      if (!result.some(item => item.url === url.href)) result.push({ url: url.href, role, fit: ['cover','icon'].includes(role) ? 'contain' : 'cover' });
    } catch { /* Keep a finite fallback chain, including for malformed source artwork. */ }
  };
  for (const role of ['header','cover','hero']) if (game?.artwork_manual?.includes(role)) push(art[role], role);
  push(art.header, 'header');
  const appid = Number(game?.store_appid || game?.external_ids?.steam_appid || 0);
  if (!game?.identity_unreliable && Number.isSafeInteger(appid) && appid > 0 && appid < 0x80000000)
    push(`https://steamcdn-a.akamaihd.net/steam/apps/${appid}/header.jpg`, 'header');
  // The compact native cache has no artwork URLs. Its exact linked shortcut can
  // still reuse Steam's local portrait, without confusing that ID with a store app.
  const shortcut = Number(game?.steam_appid || 0), native = shortcut >>> 0;
  if (Number.isInteger(shortcut) && shortcut >= -0x80000000 && shortcut <= 0xffffffff && native >= 0x80000000) {
    push(`https://steamloopback.host/customimages/${native}p.jpg`, 'cover');
    push(`https://steamloopback.host/customimages/${native}p.png`, 'cover');
  }
  push(art.hero, 'hero'); push(art.cover, 'cover');
  push(game?.artwork?.igdb_cover, 'cover'); push(art.icon, 'icon');
  return result.slice(0, 8);
}
