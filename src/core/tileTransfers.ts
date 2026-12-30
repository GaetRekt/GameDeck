/** The transfers under way as the tiles say them: a card's own by its catalogue entry, an online card's by the game's name. Read
 * from the app's live lists: nothing is asked. */
import { transferProgress } from './transferUx';
import { plainTitle } from './storeSourceFacts';

const OVER = new Set(['installed', 'cancelled', 'complete', 'error', 'failed', 'torrent-error']);
export type TileTransfer = { id: string; percent: number };
export function tileTransfers(jobs: any[] = [], downloads: any[] = []): (card: { id: string; title: string }) => TileTransfer | undefined {
  const byEntry = new Map<string, TileTransfer>(), byName = new Map<string, TileTransfer>();
  for (const row of [...(Array.isArray(downloads) ? downloads : []), ...(Array.isArray(jobs) ? jobs : [])]) {   // the pipeline's own row, last, is the one that counts
    if (!row?.id || OVER.has(String(row.status || ''))) continue;
    const one = { id: String(row.id), percent: Math.round(transferProgress(row)) };
    if (row.catalog_id) byEntry.set(String(row.catalog_id), one);
    const name = plainTitle(String(row.title || ''));
    if (name) byName.set(name, one);
  }
  return (card) => (byEntry.size || byName.size ? byEntry.get(card.id) || (/^gd-/.test(card.id) ? undefined : byName.get(plainTitle(card.title))) : undefined);
}
