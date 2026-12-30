/** Shared across every transport/source: unknown is distinct from measured zero. */
export function transferProgressValue(row: any): number | null {
  const metadata = row?.status !== 'installing' && (row?.kind === 'torrent' || row?.type === 'torrent' || row?.hash) && ['queued','downloading','paused','verifying'].includes(String(row?.status || '')) && (['metaDL','stoppedDL','pausedDL'].includes(String(row?.state || ''))) && !(Number(row?.size) > 0);
  if (metadata) return null;
  const extracting=row?.status==='installing'&&row?.install_stage==='extract'&&Object.prototype.hasOwnProperty.call(row,'install_stage_progress');
  const value = extracting ? row.install_stage_progress : row?.status === 'installing' ? row?.install_progress : row?.progress;
  return value == null || value === '' || !Number.isFinite(Number(value)) ? null : Math.max(0, Math.min(100, Number(value)));
}

export function transferIndeterminate(row: any): boolean {
  if (!['installing', 'queued', 'downloading', 'verifying', 'paused'].includes(String(row?.status || ''))) return false;
  const flag = row?.status === 'installing' ? row?.install_progress_indeterminate : row?.progress_indeterminate;
  return flag === true || transferProgressValue(row) === null;
}

/** Keep the parent's volume percentage; merge the current HTTP volume's measured data. */
export function withDirectTransferMetrics(row: any, children: Map<string, any>): any {
  const child = row?.type === 'direct' && ['downloading', 'queued'].includes(row?.status) ? children.get(String(row.current_download_id || '')) : null;
  const merged = { ...row };
  if (child) for (const field of ['dlspeed', 'eta', 'size', 'downloaded', 'progress_indeterminate']) if (child[field] != null) merged[field] = child[field];
  return merged;
}

/** What holds a transfer that is neither paused nor failed: the console has no network, or the torrent downloader is
 * stopped. Both end by themselves, and what was received is kept (backend: network_wait, qbit_silent). */
export function transferHeld(row: any): '' | 'network' | 'downloader' {
  if (!['queued', 'downloading'].includes(String(row?.status || ''))) return '';
  return row.waiting_network === true ? 'network' : row.qbit_silent === true ? 'downloader' : '';
}

/** A held transfer as it is shown: the engine's last words (its state, its sources, the minutes without progress, the
 * message that repeats the state) say nothing true any more, so they go. The progress and the sizes stay. */
export function heldView<T>(row: T): T {
  if (!transferHeld(row)) return row;
  return { ...(row as any), state: '', num_seeds: undefined, num_leechs: undefined, last_progress_at: 0, install_message: '', dlspeed: 0, eta: 0, hoster_retry_at: 0, sources_alone: false };
}
