/** Transfers that justify the fast refresh cadence. A paused transfer is unfinished but
 * does not move: its change (resume, removal) arrives by push or the idle interval. */
const DIRECT_DONE = new Set(['complete', 'cancelled', 'error', 'failed']);
const TORRENT_DONE = new Set(['installed', 'cancelled', 'torrent-error', 'error', 'failed']);
const moving = (done: Set<string>) => (row: any) => { const status = String(row?.status || ''); return !done.has(status) && status !== 'paused'; };

export function activeTransfers(downloads: any[], torrentJobs: any[]): number {
  return (downloads || []).filter(moving(DIRECT_DONE)).length + (torrentJobs || []).filter(moving(TORRENT_DONE)).length;
}
