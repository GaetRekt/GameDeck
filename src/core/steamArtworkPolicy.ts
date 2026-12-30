/** Two essential library formats; no hero/logo flood in catalogue background work. */
export function steamPresentationKinds(game: any): string[] {
  const art = game?.artwork || {}, kinds: string[] = [];
  if (art.header || art.hero || art.cover) kinds.push('cover','header');
  return kinds;
}

/** Steam's current account scopes local asset checks; never send this ID to a provider. */
export function currentSteamAccountId(): number {
  try {
    const raw = String((window as any).App?.m_CurrentUser?.strSteamID || '');
    if (!/^\d{17}$/.test(raw)) return 0;
    return Number(BigInt(raw) & 0xffffffffn);
  } catch { return 0; }
}

/** Repair recent games first, without reading friends or adding a UI observer. */
export function steamArtworkPriority(game: any): number {
  try {
    const row=(window as any).appStore?.GetAppOverviewByAppID?.(Number(game?.steam_appid||0));
    const at=Number(row?.rt_last_time_locally_played||row?.rt_last_time_played||game?.last_played||0);
    return Number.isFinite(at)&&at>0?at:0;
  } catch { return 0; }
}

/** IGDB artworks and role fallbacks need a title; official/manual capsules keep their design. */
export function steamCapsuleNeedsTitle(asset:any,game:any,kind:string):boolean {
  const manual=asset?.artwork_meta?.manual||Array.isArray(game?.artwork_manual)&&game.artwork_manual.includes('header');
  return kind==='header'&&!manual&&!!(asset?.source_kind||asset?.artwork_meta?.catalogRole==='artwork');
}
