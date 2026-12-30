const TRANSFER_CACHE_MS = 10 * 60 * 1000;
const lastTransfers = new Map<string, { t: any | null; at: number }>();

export function readCachedTransfer(id: string, maxAge = TRANSFER_CACHE_MS): any | null {
  const hit = lastTransfers.get(String(id || ''));
  return hit && Date.now() - hit.at < maxAge ? hit.t : null;
}

export function writeCachedTransfer(id: string, transfer: any | null) {
  if (!id) return;
  lastTransfers.set(String(id), { t: transfer, at: Date.now() });
  if (lastTransfers.size > 64) lastTransfers.delete(lastTransfers.keys().next().value as string);
}
