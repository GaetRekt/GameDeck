import { addEventListener, removeEventListener } from '@decky/api';
import { registerTelemetrySource } from './frontendTelemetry';

/**
 * Transfer state pushed by the backend (gamedeck_transfers, see
 * gamedeck/domains/transfer_events.py). Every surface that used to poll the same feed
 * (Downloads panel, Steam game pages, background notifier) is woken by this event and
 * keeps only a slow safety poll while the push is alive. Older Decky loaders without
 * events simply never mark the push alive: the historical polling stays in force.
 */
export const TRANSFER_EVENT = 'gamedeck-transfer-changed';
const ALIVE_MS = 25000;
// The backend sends the feed only when it changed, and otherwise a heartbeat without the feed — every minute, every
// two minutes in game. Each push says the longest gap (`alive_s`); the push stays « alive » that long plus a margin.
const ALIVE_MARGIN_MS = 30000;
let lastFeed: any = null, lastAt = 0, feedAt = 0, aliveMs = ALIVE_MS, received = 0, heartbeats = 0;
registerTelemetrySource('transfer_push', () => ({ alive: pushAlive(), received, heartbeats, alive_s: Math.round(aliveMs / 1000), last_age_s: lastAt ? Math.round((Date.now() - lastAt) / 1000) : null }));

export function pushAlive(): boolean { return lastAt > 0 && Date.now() - lastAt < aliveMs; }
/** Latest pushed Downloads feed when fresh enough to skip an RPC, else null. A heartbeat does not refresh it. */
export function pushedFeed(maxAgeMs = 2500): any { return lastFeed && Date.now() - feedAt < maxAgeMs ? lastFeed : null; }
/** Poll interval: the historical one, or the slow safety poll while the push is alive. */
export function pollInterval(historicalMs: number, safetyMs = 15000): number { return pushAlive() ? Math.max(historicalMs, safetyMs) : historicalMs; }

export function startTransferPush(): { remove: () => void } {
  const onFeed = (feed: any) => {
    if (!feed || typeof feed !== 'object') return;
    lastAt = Date.now();
    const promised = Number(feed.alive_s);
    aliveMs = Number.isFinite(promised) && promised > 0 ? Math.max(ALIVE_MS, promised * 1000 + ALIVE_MARGIN_MS) : ALIVE_MS;
    if (feed.heartbeat === true) { heartbeats++; return; }  // alive, nothing changed: nobody is woken
    lastFeed = feed; feedAt = lastAt; received++;
    try { window.dispatchEvent(new CustomEvent(TRANSFER_EVENT, { detail: { count: Number(feed.count || 0), pushed: true, feed } })); } catch {}
  };
  let handle: any = null;
  try { handle = addEventListener('gamedeck_transfers', onFeed); } catch { return { remove: () => {} }; }
  return { remove: () => {
    try { removeEventListener('gamedeck_transfers', handle || onFeed); } catch {}
    // Do not let a just-unloaded listener look "alive" for another 25 s. That stale
    // state could slow every fallback poll during a Decky hot reload or failed rebind.
    lastFeed = null; lastAt = 0;
    feedAt = 0; aliveMs = ALIVE_MS;
  } };
}

/** Calls back only when the pushed transfer rows change (id/status/progress); heartbeats are ignored. */
export function subscribeTransferChanges(callback: () => void): () => void {
  let signature = '';
  const onPush = (event: any) => {
    const items = event?.detail?.feed?.items;
    if (!Array.isArray(items)) return;
    const next = items.map((x: any) => `${x?.id}:${x?.status}:${x?.progress}`).join('|');
    if (next === signature) return;
    signature = next; callback();
  };
  window.addEventListener(TRANSFER_EVENT, onPush);
  return () => window.removeEventListener(TRANSFER_EVENT, onPush);
}
