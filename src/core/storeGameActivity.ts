import { withDirectTransferMetrics } from './transferProgressState';
const blocksInstall=(row:any)=>!['error','failed'].includes(String(row?.status||''));
/** Reuse App's live snapshots; no per-sheet poller or extra GameSourceHub call. */
export function storeGameActivity(catalogId: unknown, torrentJobs: any[] = [], downloads: any[] = []) {
  if (!catalogId) return null;
  const matches = (rows: any[]) => rows.filter(row => row && String(row.catalog_id || '') === String(catalogId)
    && !['installed','cancelled','complete'].includes(String(row.status || '')));
  // A pipeline job is authoritative once the same HTTP transfer has materialised.
  const jobs=matches(torrentJobs),http=matches(downloads);
  const activeJob=jobs.find(blocksInstall),activeHttp=http.find(blocksInstall);
  const job=activeJob||(!activeHttp?jobs[0]:null),download=activeHttp||http[0];
  const row=job?withDirectTransferMetrics(job,new Map(downloads.map(row=>[String(row?.id||''),row]))):download;
  return row?{...row,blocksInstall:blocksInstall(row)}:null;
}
