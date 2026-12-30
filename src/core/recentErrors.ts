/**
 * The errors of the frontend, of the backend and of Steam, each named by where it comes from.
 *
 * « Diagnostics & maintenance » had a Journal of the backend's last 30 lines, every level mixed, and nothing of the
 * frontend: an action the backend refused left no trace once its inline message was gone, and a refusal of Steam
 * (a shortcut, a collection) was only in the console. The frontend events were read by the certification only.
 */
import { readFrontendEvents, recordFrontendEvent } from './frontendTelemetry';

export type ErrorSource = 'Backend' | 'Interface' | 'Appel refusé' | 'Steam';
export type RecentError = { t: string; source: ErrorSource; msg: string };

/** An action the backend refused or did not answer, as the screen that asked showed it. */
export function recordRefusedCall(name: string, label: string, detail: string) {
  recordFrontendEvent('error', `[GameDeck] RPC ${name}${label ? ` (${label})` : ''} : ${detail}`);
}

const STEAM = /\bSteamClient\b|\bSteam\s*(?:API|UI|refuse|a refusé|n['’]a pas)|\b(?:AddShortcut|SetShortcut\w*|RemoveShortcut|collectionStore|appStore)\b/i;

export function sourceOf(msg: string): ErrorSource {
  if (/^\[GameDeck\] RPC /.test(msg)) return 'Appel refusé';
  return STEAM.test(msg) ? 'Steam' : 'Interface';
}

/** The last errors of both sides, newest first: the backend's from its journal rows, the frontend's from its ring. */
export function recentErrors(logs: any[], limit = 12): RecentError[] {
  const rows: RecentError[] = [];
  for (const x of Array.isArray(logs) ? logs : []) {
    if (x && typeof x === 'object' && String(x.level).toLowerCase() === 'error')
      rows.push({ t: String(x.time || ''), source: 'Backend', msg: String(x.message || '') });
  }
  for (const e of readFrontendEvents()) {
    if (e.level !== 'error') continue;
    rows.push({ t: e.t, source: sourceOf(e.msg), msg: e.msg.replace(/^\[GameDeck\]\s*(?:RPC\s+)?/, '') });
  }
  // The backend writes its local time without a zone, the frontend an ISO time in UTC: both compared as instants.
  const at = (t: string) => { const v = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(t) ? t : t.replace(' ', 'T')); return Number.isFinite(v) ? v : 0; };
  return rows.sort((a, b) => at(b.t) - at(a.t)).slice(0, Math.max(1, limit));
}

export function clock(t: string, now = Date.now()): string {
  const v = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(t) ? t : t.replace(' ', 'T'));
  if (!Number.isFinite(v)) return '';
  const d = new Date(v), two = (n: number) => String(n).padStart(2, '0');
  const time = [d.getHours(), d.getMinutes(), d.getSeconds()].map(two).join(':');
  // An error of another day says its day: the backend's journal keeps yesterday's lines.
  return d.toDateString() === new Date(now).toDateString() ? time : `${two(d.getDate())}/${two(d.getMonth() + 1)} ${time}`;
}
