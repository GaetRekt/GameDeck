/** The state of a history entry, drawn as the charter's icon before it (screens/history.tsx: never a « ✓ » or « ✕ »
 * written in the text). Statuses seen in real histories:
 * ok, installed, complete — done; queued, paused — waiting; cancelled; error. A finished torrent
 * (`installed`) or download (`complete`) must never be drawn as a failure. */
const DONE = new Set(['ok', 'installed', 'complete', 'completed', 'done', 'success']);
const WAITING = new Set(['queued', 'paused', 'running', 'pending', 'downloading']);
const STOPPED = new Set(['cancelled', 'canceled']);
const FAILED = new Set(['error', 'failed', 'failure']);
export type HistoryState = 'done' | 'waiting' | 'stopped' | 'failed' | '';
export function historyMark(status: unknown): HistoryState {
  const value = String(status ?? '').trim().toLowerCase();
  return DONE.has(value) ? 'done' : WAITING.has(value) ? 'waiting' : STOPPED.has(value) ? 'stopped' : FAILED.has(value) ? 'failed' : '';
}
