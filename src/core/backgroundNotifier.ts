import {requestedInstallDriver} from './requestedInstallDriver';
import { rpcWithTimeout } from './rpc';
import { shouldNotifyPersisted } from './runtime';
import { TOAST_DEDUPE_MS, isManagedDirectChild, notificationEvent, notificationKey, transferToastBody, type NotificationEvent } from './notificationPolicy';
import { transferJobNotification } from './transferNotifications';
import { finishedTransferBody } from './transferUx';
import { replayTransferStates } from './liveStateReplay';
import { replaceGameUpdates } from './gameUpdateStore';
import { notify } from '../controllerFiles';
import { silencedByTrial } from './trialRun';
import { TRANSFER_EVENT, pollInterval, pushAlive } from './transferPush';
import { registerTelemetrySource } from './frontendTelemetry';
import { onGameActivity, steamRunningAppIds } from './gameActivity';
import { registerWorker } from './backgroundWorkers';
import { activeTransfers } from './transferActivity';
import { tr } from './i18n';
import { novaHost } from './novaNotify';
import { checkSavesHealth } from './savesHealthNotice';

/**
 * GameDeck background notifications, independent of the Quick Access panel.
 *
 * Formerly transfer completion/errors, « Télécharger quand dispo » hits and game-update
 * notifications were produced by the QAM panel's polling only: if GameDeck had not been
 * opened in the Quick Access Menu since boot, none of them was ever shown. This poller is
 * started with the plugin (index.tsx) and owns those notifications; the panel then only
 * renders state. Same policy as the panel: persistent dedupe, short-window dedupe, DND
 * while a game runs with one summary when it ends, toast_notifications switch.
 */
const ACTIVE_MS = 3000, IDLE_MS = 10000, IN_GAME_IDLE_MS = 60000, UPDATE_CHECK_MS = 6 * 60 * 60 * 1000, FIRST_UPDATE_CHECK_MS = 45000;
// Settings changed in GameDeck arrive by event (gamedeck-settings-changed); the RPC is
// only a safety net. In game with the backend push alive, status changes wake the notifier
// immediately and Steam's lifetime events already keep the backend's game state exact
// (catalog_session_event), so the safety poll runs every 2 min instead of every minute.
const SETTINGS_REFRESH_MS = 5 * 60 * 1000, IN_GAME_PUSH_IDLE_MS = 120000;
// The two transfer lists weigh 350 KB on a console with fifty finished transfers and were read
// every 20 s with nothing running. While the backend push is alive and nothing is active they are read when the push
// reports a change of state, when a game ends, and otherwise every two minutes — the slow path every event path keeps.
const LISTS_SAFETY_MS = 120000;
const BACKGROUND_CODES = new Set(['download-complete', 'download-error', 'torrent-complete', 'torrent-error', 'install-complete', 'install-error', 'install-choice', 'availability', 'game-update', 'game-updates']);

let running = false;
const notificationStatus:any={running:false,delivered:0,suppressed_disabled:0,suppressed_persist:0,suppressed_dedupe:0,queued_dnd:0,flushed:0,pending:0,last:null};
registerTelemetrySource('notifications',()=>({...notificationStatus,running,pending:Number(notificationStatus.pending||0)}));
export function backgroundNotifierActive() { return running; }
/** Events of these kinds are delivered by the background notifier only. */
export function isBackgroundNotification(code: string) { return running && BACKGROUND_CODES.has(code); }

/** Work followed outside the transfer lists (a client's installation) says its end by the same way: the settings, « Ne pas
 * déranger » and the duplicates are judged here, once. */
let announcer: ((event: NotificationEvent) => void) | null = null;
export function announce(event: NotificationEvent) { announcer?.(event); }

type Pending = { title: string; body: string; critical?: boolean; key: string; artwork?: Record<string, unknown>; level?: NotificationEvent['level'] };

export function startBackgroundNotifier(
  rpc: (name: string, args?: any[], timeoutMs?: number) => Promise<any> = rpcWithTimeout,
  toast: (title: string, body: string, opts?: any) => void = notify,
  timing: { first?: number; active?: number; idle?: number; lists?: number } = {},
): { remove: () => void } {
  if (running) return { remove: () => {} };
  running = true; notificationStatus.running=true;
  let alive = true, timer: any = null, settings: any = {}, gameActive = false, settingsAt = 0, mismatchSeen = false;
  let listsAt = 0, listsDirty = true, wasActive = false;
  let previous: Record<string, string> = replayTransferStates();
  let nextUpdateCheck = Date.now() + FIRST_UPDATE_CHECK_MS;
  const automatic = requestedInstallDriver(rpc);
  const recent = new Map<string, number>();
  const pending: Pending[] = [];

  const deliver = (event: NotificationEvent) => {
    notificationStatus.last={at:new Date().toISOString(),title:String(event.title||'').slice(0,120),body:String(event.body||'').slice(0,240),key:String(notificationKey(event)||'').slice(0,160)};
    if (settings.toast_notifications === false) {notificationStatus.suppressed_disabled++;return;}
    if (event.persistKey && !shouldNotifyPersisted(event.persistKey, event.persistTtl)) {notificationStatus.suppressed_persist++;return;}
    const key = notificationKey(event), now = Date.now();
    if (key && now - (recent.get(key) || 0) < TOAST_DEDUPE_MS) {notificationStatus.suppressed_dedupe++;return;}
    if (key) recent.set(key, now);
    for (const [k, at] of recent) if (now - at > 60000) recent.delete(k);
    // ConsoleDeck there: its queue holds during a game under its own « Ne pas déranger » (core/novaNotify.ts), not this one
    if (settings.dnd_while_playing !== false && gameActive && !event.critical && !novaHost()) {
      if (!pending.some((x) => x.key === key)) {pending.push({ title: event.title, body: event.body, critical: event.critical, key, artwork: event.artwork, level: event.level });notificationStatus.queued_dnd++;}
      if (pending.length > 50) pending.splice(0, pending.length - 50);
      notificationStatus.pending=pending.length;return;
    }
    toast(event.title, event.body, { critical: !!event.critical, artwork: event.artwork, level: event.level });notificationStatus.delivered++;
  };
  announcer = deliver;
  const flushPending = () => {
    if (gameActive || !pending.length) return;
    const xs = pending.splice(0);notificationStatus.pending=0;
    if (settings.toast_notifications === false) {notificationStatus.suppressed_disabled+=xs.length;return;}
    if (xs.length === 1) toast(xs[0].title, xs[0].body, { critical: !!xs[0].critical, artwork: xs[0].artwork, level: xs[0].level });
    else toast(tr('Catalogue · activité','Catalog · activity'), tr(`${xs.length} ${xs.length>1?'notifications':'notification'} pendant la partie · détail dans le Centre d’opérations`,`${xs.length} ${xs.length>1?'notifications':'notification'} during your game · open the Operations center for details`));
    notificationStatus.delivered++;notificationStatus.flushed+=xs.length;
  };

  const checkGameUpdates = async () => {
    const result = await rpc('get_catalog_updates', [], 15000);
    const rows = Array.isArray(result) ? result : (Array.isArray(result?.items) ? result.items : []);
    replaceGameUpdates(rows);
    const fresh = rows.map((row: any) => notificationEvent('game-update', row)).filter((e: NotificationEvent) => e.persistKey && shouldNotifyPersisted(e.persistKey, e.persistTtl));
    if (fresh.length === 1) deliver({ ...fresh[0], persistKey: undefined });
    else if (fresh.length > 1) deliver(notificationEvent('game-updates', { count: fresh.length, signature: fresh.map((e: NotificationEvent) => e.dedupeKey).join('|') }));
  };

  const checkUpdates = async () => {
    try { await checkGameUpdates(); } catch {}
    await checkSavesHealth(rpc, deliver);  // Games whose saves nothing copies, said once
    // Same persisted signature as the panel: a plugin release is announced once.
    try {
      const st = await rpc('get_plugin_update_status', [], 20000);
      if (st?.ok && st.configured && st.config?.auto_check !== false) {
        const r = await rpc('check_plugin_update', [false], 45000);
        const sig = `plugin-update|${String(r?.latest?.version || '')}`;
        if (r?.ok && r.update_available && shouldNotifyPersisted(sig)) deliver(notificationEvent('legacy', { title: tr('Catalogue','Catalog'), body: tr(`Version ${r.latest?.version} disponible · Paramètres › Mises à jour du plugin`,`Version ${r.latest?.version} available · Settings › Plugin updates`) }));
      }
    } catch {}
  };
  const tick = async (): Promise<boolean> => {
    if (Date.now() - settingsAt > SETTINGS_REFRESH_MS) {
      try { const read = await rpc('get_settings', [], 8000); if (read && Object.keys(read).length) { settings = read; settingsAt = Date.now(); } } catch {}
    }
    if (!settingsAt) return false;  // The backend starts: whether anything may be announced is not known yet
    try {
      const controller = await rpc('get_controller_state', [], 5000);
      gameActive = !!controller?.game_active;
      // Compare Steam's exact running AppIDs with the backend snapshot. Boolean-only
      // comparison misses a lost A->B transition and can make file-safety checks target the
      // wrong game. Two consecutive mismatches are still required to ignore Steam transients.
      const steamIds = steamRunningAppIds();
      const backendIds = Array.isArray(controller?.active_app_ids)
        ? controller.active_app_ids.map((x:any)=>Number(x)).filter((x:number)=>x>0).sort((a:number,b:number)=>a-b)
        : null;
      const sortedSteam = steamIds === null ? null : steamIds.slice().sort((a,b)=>a-b);
      const mismatch = sortedSteam !== null && (backendIds === null
        ? (sortedSteam.length > 0) !== gameActive
        : sortedSteam.length !== backendIds.length || sortedSteam.some((id,i)=>id!==backendIds[i]));
      if (mismatch && mismatchSeen) {
        mismatchSeen = false;
        const r = await rpc('reconcile_running_apps', [sortedSteam], 5000);
        if (r && typeof r.game_active === 'boolean') gameActive = r.game_active;
      } else mismatchSeen = mismatch;
    } catch {}
    flushPending();
    const due = wasActive || listsDirty || !pushAlive() || Date.now() - listsAt >= (timing.lists ?? LISTS_SAFETY_MS);
    if (due) listsDirty = false;  // a push that arrives while they are read asks for another read
    const [d, tj, hits] = await Promise.all([
      due ? rpc('get_downloads', [], 8000).catch(() => null) : null,
      due ? rpc('get_torrent_jobs', [], 8000).catch(() => null) : null,
      rpc('consume_catalog_availability_hits', [], 5000).catch(() => null),
    ]);
    let active = false;
    if (due && !(Array.isArray(d) && Array.isArray(tj))) listsDirty = true;  // not read: asked again at the next tick
    if (Array.isArray(d) && Array.isArray(tj)) {
      listsAt = Date.now();
      const next: Record<string, string> = {};
      for (const x of d) {
        const key = 'd:' + x.id, state = String(x.status || ''); next[key] = state;
        const prev = previous[key];
        if (prev && prev !== state && ['complete', 'error'].includes(state) && !isManagedDirectChild(x, tj) && !silencedByTrial(x)) {
          const bad = state === 'error';
          deliver(notificationEvent(bad ? 'download-error' : 'download-complete', { ...x, body: transferToastBody(x, tr('Catalogue','Catalog'), bad) }));
        }
      }
      for (const x of tj) {
        const key = 't:' + x.id, state = String(x.status || ''); next[key] = state;
        const change = transferJobNotification(previous[key], x);
        if (change && silencedByTrial(x)) continue;   // A trial run is never announced
        // A finished update says what it took away of the previous version (recorded, never shown).
        if (change) deliver(notificationEvent(change.code, { ...x, body: finishedTransferBody(transferToastBody(x, tr('Catalogue','Catalog'), change.bad), x, !!change.bad) }));
      }
      // A paused transfer does not move: it kept this notifier at its fast pace for as long as it stayed paused —
      // days, on a console. Same rule as the panel's own refresh.
      active = activeTransfers(d, tj) > 0;
      automatic.offer(tj);
      previous = next;
    }
    for (const hit of (hits?.items || [])) deliver(notificationEvent('availability', { ...hit, body: String(hit?.title || `Steam App ${hit?.steam_appid || ''}`) }));
    // Beside the lane, never in it: it may take a minute, and an ended transfer is announced meanwhile
    if (Date.now() >= nextUpdateCheck) { nextUpdateCheck = Date.now() + UPDATE_CHECK_MS; void checkUpdates().catch(() => undefined); }
    return active;
  };
  const worker = registerWorker('notifier', 'slow', 'announces ended transfers and updates; one read a minute in game');
  // ONE lane, whatever wakes it: a wake received while a lap runs asks for one more lap at its end (`again`, the longest
  // wait asked), never for a second loop beside it.
  let lap = false, again = -1;
  const arm = (ms: number) => { clearTimeout(timer); timer = setTimeout(loop, ms); };
  const wake = (ms: number) => { if (lap) again = Math.max(again, ms); else arm(ms); };
  const loop = async () => {
    if (lap || !alive) return;
    lap = true;
    let active = false;
    try { active = await tick(); } catch { listsDirty = true; }
    wasActive = active; const inGame = worker.inGame(); worker.ran();
    // Nothing to announce during a game (DND) and no transfer running: 60 s safety poll.
    // Keyed on Steam's own state: a backend that wrongly believes a game runs keeps normal
    // ticks, so the two-tick resync above can repair it.
    const idle = Math.max(pollInterval(timing.idle ?? IDLE_MS, 20000), inGame ? (pushAlive() ? IN_GAME_PUSH_IDLE_MS : IN_GAME_IDLE_MS) : 0);
    const asked = again; lap = false; again = -1;
    if (alive) arm(asked >= 0 ? asked : active ? pollInterval(timing.active ?? ACTIVE_MS, 20000) : idle);
  };
  // With the backend push, notifications follow status CHANGES immediately and the
  // poll above is only a 20 s safety net. Progress-only pushes do not wake the notifier.
  let pushStates = '';
  const onPush = (e: any) => {
    const feed = e?.detail?.pushed ? e.detail.feed : null;
    if (!feed || !alive) return;
    const states = (Array.isArray(feed.items) ? feed.items : []).map((x: any) => `${x?.id}:${x?.status}`).join('|');
    if (states === pushStates) return;
    pushStates = states; listsDirty = true; wake(250);
  };
  try { window.addEventListener(TRANSFER_EVENT, onPush); } catch {}
  const onSettings = (e: any) => { if (e?.detail && typeof e.detail === 'object') { settings = e.detail; settingsAt = Date.now(); } };
  try { window.addEventListener('gamedeck-settings-changed', onSettings); } catch {}
  // The DND summary is shown as soon as the game closes, not at the next 60 s poll.
  const offGame = onGameActivity((running) => { if (!running && alive) { listsDirty = true; wake(4000); } });
  arm(timing.first ?? 1500);
  return { remove: () => {
    worker.stop(); automatic.remove();
    alive = false; running = false; announcer = null; notificationStatus.running=false;notificationStatus.pending=0; clearTimeout(timer); offGame();
    try { window.removeEventListener('gamedeck-settings-changed', onSettings); } catch {}
    try { window.removeEventListener(TRANSFER_EVENT, onPush); } catch {}
  } };
}
