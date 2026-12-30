import { isManagedDirectChild } from './notificationPolicy';
import { actionableTransferError, formatTransferBytes, formatTransferSpeed, transferAmount, transferEnd, transferPayloadBytes, transferPhaseLabel, noSourceNote, transferPrimaryLabel, transferProgress, transferSummary, waitingForHoster, waitingForTorrentPeers } from './transferUx';
import { formatPercent, installationMessage } from './installationProgress';
import { heldView, transferIndeterminate, withDirectTransferMetrics } from './transferProgressState';
import { U } from './sizeUnits';
import { tr } from './i18n';

export type StoreTransfer = { key: string; kind: 'direct' | 'job'; row: any; state: 'active' | 'ready' | 'error' };
const READY = new Set(['ready', 'needs-selection', 'awaiting-finalize', 'installer-launched']);
const ERRORS = new Set(['error', 'failed', 'torrent-error']);

/** A file of the player's own just given to the Catalogue: it starts by itself (local_payload.start), nothing is asked of them. */
const starting = (row: any, now = Date.now()) => row?.type === 'local' && row.status === 'ready' && !row.error && now - Number(row.created_at || 0) * 1000 < 120_000;
/** One row per user operation: HTTP children of a managed pipeline are not separate games. */
export function storeTransfers(downloads: any[] = [], jobs: any[] = []): StoreTransfer[] {
  downloads = Array.isArray(downloads) ? downloads : []; jobs = Array.isArray(jobs) ? jobs : [];
  const rows: StoreTransfer[] = [];
  const append = (row: any, kind: 'direct' | 'job') => {
    if (!row?.id || ['cancelled', 'installed'].includes(row.status) || (kind === 'direct' && row.status === 'complete')) return;
    rows.push({ key: `${kind}:${row.id}`, kind, row, state: ERRORS.has(row.status) ? 'error' : READY.has(row.status) && !starting(row) ? 'ready' : 'active' });
  };
  for (const row of downloads) if (!isManagedDirectChild(row, jobs)) append(row, 'direct');
  const children = new Map(downloads.map(row => [String(row?.id || ''), row]));
  for (const row of jobs) {
    append(withDirectTransferMetrics(row, children), 'job');
  }
  return rows;
}

/** The measures of a card, in one line read from a sofa: how much of the whole, how far, when it ends (its speed is in the
 * page's title). An operation that gives no percentage says all it knows. */
function measured(row: any, progress: number, now?: number): string {
  const installing = row.status === 'installing', { done, total } = transferPayloadBytes(row);
  const end = row.status === 'paused' || waitingForTorrentPeers(row) || waitingForHoster(row) ? '' : transferEnd(installing ? row.install_eta_seconds : row.eta, now);
  return [installing ? '' : transferAmount(done, total) || (done > 0 ? formatTransferBytes(done) : ''), formatPercent(progress), end].filter(Boolean).join(' · ');
}

export function storeDownloadFacts(item: StoreTransfer, now?: number) {
  const row = heldView(item.row), installing = row.status === 'installing', transferring = ['downloading', 'queued'].includes(row.status);
  const progress = transferProgress(row);
  const known = (installing ? row.install_progress : row.progress) != null && Number.isFinite(Number(installing ? row.install_progress : row.progress));
  const indeterminate = transferIndeterminate(row);
  const speed = Number(row.dlspeed);
  // the line of the card after its state: the measures alone (the state said twice was « Transfert en cours · Téléchargement · 42 % »),
  // for what waits to be installed what it weighs, for a failure nothing but its reason
  const phase = `${transferPhaseLabel(row)} · `, whole = transferSummary(indeterminate ? { ...row, install_progress_indeterminate: true } : row), size = formatTransferBytes(row.size).replace(/[.,]0+(?= )/, '').replace(' ', '\u00a0');
  const begins = item.state === 'active' && row.status === 'ready';
  const line = begins ? tr('Préparation…','Getting ready…') : item.state === 'ready' ? tr(`Fichiers téléchargés${size ? `, ${size}` : ''}`, `Files downloaded${size ? `, ${size}` : ''}`)
    : item.state === 'error' && !(progress > 0) ? '' : !known && !indeterminate ? tr('Progression non fournie','Progress not provided') : item.state === 'active' && !indeterminate ? measured(row, progress, now) : whole.startsWith(phase) ? whole.slice(phase.length) : whole;
  const message = (begins ? '' : installationMessage(row)) || noSourceNote(row) || String(row.method_note || '');
  const title = String(row.title || (item.kind === 'job' ? tr('Jeu à installer','Game to install') : tr('Téléchargement','Download')));
  return {
    title, source: String(row.origin_source || row.catalog_provider || row.provider || tr('Source non précisée','Source not given')),
    transport: item.kind === 'direct' || row.type === 'direct' ? 'Direct' : 'Torrent',
    action: begins ? tr('Gérer','Manage') : item.kind === 'direct' ? tr('Voir les opérations','See the operations') : transferPrimaryLabel(row),
    progress: Number.isFinite(progress) ? progress : 0, indeterminate,
    // A ready payload is not a completed game installation. Keep that distinction visible.
    // a setup that says what it does and gives no percentage: its words and its moving bar are enough
    line: installing && message ? line.replace(/^(Progression non fournie|Progress not given)( · )?/, '') : line, summary: known || indeterminate ? transferSummary(indeterminate ? { ...row, install_progress_indeterminate: true } : row) : tr(`${transferPhaseLabel(row)} · Progression non fournie`,`${transferPhaseLabel(row)} · Progress not provided`),
    message, error: row.error ? actionableTransferError(row.error) : '',
    /** what it is doing when its state alone does not say it (« En attente de pairs ») */ waits: waitingForTorrentPeers(row) || waitingForHoster(row) ? transferPhaseLabel(row) : '',
    showProgress: item.state === 'active' && !begins && (known || row.status !== 'paused'),
    speed: transferring && Number.isFinite(speed) ? Math.max(0, speed) : 0,
  };
}

export function storeDownloadsSummary(items: StoreTransfer[]) {
  const counts = { active: 0, ready: 0, error: 0, paused: 0 };
  let speed = 0;
  for (const item of items) { counts[item.state]++; if (item.row.status === 'paused') counts.paused++; speed += storeDownloadFacts(item).speed; }
  return { ...counts, moving: speed > 0, speed: formatTransferSpeed(speed) || `0 ${U[0]}/s` };
}
