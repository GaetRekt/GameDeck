/** Reuse existing artwork only: notification delivery never queries the catalog. */
export function notificationImages(artwork: Record<string, unknown> = {}): string[] {
  const images: string[] = [];
  for (const role of ['icon', 'cover', 'igdb_cover', 'header', 'hero']) {
    const raw: any = artwork?.[role];
    const value = typeof raw === 'string' ? raw : raw?.url || raw?.href;
    if (typeof value !== 'string' || value.length > 4096) continue;
    try {
      const url = new URL(value);
      if (url.protocol !== 'https:' || url.username || url.password) continue;
      if ([...url.searchParams.keys()].some(key => /^(auth|token|access_token|passkey|api_key|key|sig|signature|x-amz-.+)$/i.test(key))) continue;
      if (!images.includes(url.href)) images.push(url.href);
    } catch { /* Missing or invalid artwork keeps the GameDeck fallback. */ }
  }
  return images;
}
