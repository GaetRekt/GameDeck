import { createElement, useLayoutEffect, useRef } from 'react';
import { readTelemetrySource, registerTraceCollector } from './frontendTelemetry';
import { attachUiActivity } from './uiActivity';
import { outsideGames } from './gameActivity';
import { inputBusStatus, onCapture } from './inputBus';
import { BUTTON_NAMES, describe, focusedElement, gameDeckBlocks, navAround, screenMap } from './uiTraceDescribe';

/**
 * Navigation & display trace for the rapport de diagnostic.
 *
 * Records, in memory only, what is needed to fix a controller/layout bug without the
 * console: every controller press with the focused element before → after (Steam
 * or GameDeck, label, geometry), the decisions GameDeck took (hand-offs, placements), the
 * routes visited, and per route a snapshot of the screen (every focusable stop top to
 * bottom, focus marker, GameDeck blocks) plus Steam's navigation order around the focus.
 *
 * Transparent by design: capture listeners only (never preventDefault), no DOM/style
 * write, snapshots debounced and bounded. Snapshots are taken on the page itself, so a
 * report exported later from the Quick Access panel still shows the page that had the bug.
 */
type Press = { t: string; route: string; button: string; before: string; after?: string; notes: string[]; cert_run_id?: string };
type Snapshot = { t: string; route: string; reason: string; screen: string[]; steam_order: string[]; gamedeck_blocks: string[]; cert_run_id?: string };

const MAX_PRESSES = 250, MAX_NOTES = 150, MAX_ROUTES = 40, MAX_SNAPSHOT_ROUTES = 6;
const presses: Press[] = [];
const notes: string[] = [];
const routes: { t: string; route: string }[] = [];
const snapshots = new Map<string, Snapshot>();
const attached = new Map<Document, () => void>();
let lastPress: Press | null = null, lastPressAt = 0, snapTimer: any = null;
let certificationRunId = '';
export function setUiTraceCertificationRunId(runId: string) { certificationRunId = String(runId || '').slice(0, 120); }

const now = () => new Date().toISOString().slice(11, 23);
const routeOf = (doc: Document) => { try { const l = doc.defaultView?.location; return `${l?.pathname || ''}${l?.hash || ''}`.slice(0, 160); } catch { return ''; } };
/** Where the focus lives: the page itself, the Quick Access menu or Steam's main menu. */
function contextOf(doc: Document): string {
  let el: Element | null = focusedElement(doc);
  for (let i = 0; el && i < 40; i++, el = el.parentElement) {
    const c = String((el as HTMLElement).className || '').toLowerCase();
    if (c.includes('quickaccess')) return 'menu accès rapide';
    if (c.includes('mainmenu')) return 'menu Steam';
  }
  return 'page';
}

/** GameDeck code explains a decision; attached to the press being handled when there is one. */
export function traceUi(kind: string, detail: any = '') {
  let text = '';
  try { text = typeof detail === 'string' ? detail : JSON.stringify(detail); } catch { text = String(detail); }
  const line = `${kind}${text ? ' · ' + text.slice(0, 400) : ''}`;
  if (lastPress && Date.now() - lastPressAt < 400) { if (lastPress.notes.length < 8) lastPress.notes.push(line); return; }
  notes.push(`${now()} ${line}`);
  if (notes.length > MAX_NOTES) notes.splice(0, notes.length - MAX_NOTES);
}

function snapshot(doc: Document, reason: string) {
  try {
    const ctx = contextOf(doc), route = routeOf(doc) + (ctx === 'page' ? '' : ` [${ctx}]`);
    const snap: Snapshot = { t: now(), route, reason, screen: screenMap(doc), steam_order: navAround(doc), gamedeck_blocks: gameDeckBlocks(doc), ...(certificationRunId?{cert_run_id:certificationRunId}:{}) };
    snapshots.delete(route); snapshots.set(route, snap);
    while (snapshots.size > MAX_SNAPSHOT_ROUTES) snapshots.delete(snapshots.keys().next().value as string);
  } catch {}
}

function scheduleSnapshot(doc: Document, reason: string, delay: number) {
  clearTimeout(snapTimer);
  // Snapshots are keyed by route + context: opening the Quick Access menu to export the
  // report never overwrites the snapshot of the page that showed the bug.
  // Taken once the user pauses (each press restarts the timer) and in idle time, so a
  // navigation burst never pays for it.
  snapTimer = setTimeout(() => {
    const idle = (doc.defaultView as any)?.requestIdleCallback;
    if (typeof idle === 'function') idle(() => snapshot(doc, reason), { timeout: 1500 }); else snapshot(doc, reason);
  }, delay);
}

export function attachTraceDocument(doc: Document | null | undefined): () => void {
  if (!doc || attached.has(doc)) return () => {};
  const view = doc.defaultView;
  let route = routeOf(doc);
  const onButton = (evt: any) => {
    try {
      const b = Number(evt?.detail?.button ?? -1);
      const ctx = contextOf(doc);
      const p: Press = { t: now(), route: routeOf(doc) + (ctx === 'page' ? '' : ` [${ctx}]`), button: BUTTON_NAMES[b] || `#${b}`, before: describe(focusedElement(doc)), notes: [], ...(certificationRunId?{cert_run_id:certificationRunId}:{}) };
      presses.push(p); if (presses.length > MAX_PRESSES) presses.splice(0, presses.length - MAX_PRESSES);
      lastPress = p; lastPressAt = Date.now();
      setTimeout(() => { try { p.after = describe(focusedElement(doc)); } catch {} }, 180);
      scheduleSnapshot(doc, `après ${p.button}`, 1200);
    } catch {}
  };
  const checkRoute = () => {
    const next = routeOf(doc);
    if (next === route) return;
    route = next; routes.push({ t: now(), route: next }); if (routes.length > MAX_ROUTES) routes.splice(0, routes.length - MAX_ROUTES);
    scheduleSnapshot(doc, 'route', 900);
  };
  const offButton = onCapture(doc, 'vgp_onbuttondown', onButton, 'uiTrace');
  view?.addEventListener('popstate', checkRoute);
  // Steam's route does not move under a game; the look every 1.5 s waits for its end (then one look).
  const offPoll = view ? outsideGames(() => { const poll = view.setInterval(checkRoute, 1500); return () => view.clearInterval(poll); }, checkRoute) : () => {};
  routes.push({ t: now(), route });
  try { (view as any).GameDeckDebug = { screen: () => screenMap(doc).join('\n'), steamOrder: () => navAround(doc).join('\n'), trace: () => collectUiTrace(), input: () => inputBusStatus(), source: (name: string) => readTelemetrySource(name) }; } catch {}
  const detach = () => {
    try { delete (view as any).GameDeckDebug; } catch {}   // The debug hook keeps this instance otherwise
    offButton();
    view?.removeEventListener('popstate', checkRoute);
    offPoll();
    attached.delete(doc);
  };
  attached.set(doc, detach);
  return detach;
}

export function collectUiTrace(): any {
  const live: Snapshot[] = [];
  for (const doc of attached.keys()) {
    try { live.push({ t: now(), route: routeOf(doc), reason: 'au moment du rapport', screen: screenMap(doc, 80), steam_order: navAround(doc), gamedeck_blocks: gameDeckBlocks(doc), ...(certificationRunId?{cert_run_id:certificationRunId}:{}) }); } catch {}
  }
  return {
    attached_documents: attached.size,
    presses: presses.slice(-120).map((p) => `${p.t}${p.cert_run_id?` [CERT ${p.cert_run_id}]`:''} ${p.route} [${p.button}] ${p.before}  →  ${p.after ?? '?'}${p.notes.length ? '\n      notes: ' + p.notes.join(' | ') : ''}`),
    notes: notes.slice(-80),
    routes: routes.slice(-MAX_ROUTES).map((r) => `${r.t} ${r.route}`),
    snapshots: [...Array.from(snapshots.values()).reverse(), ...live],
  };
}

/** Invisible global component: gives the trace Steam's own document (the page you see). */
export function UiTraceRealm() {
  const ref = useRef<HTMLSpanElement | null>(null);
  useLayoutEffect(() => { const doc = ref.current?.ownerDocument, a = attachTraceDocument(doc), b = attachUiActivity(doc); return () => { a(); b(); }; }, []);
  return createElement('span', { ref, 'data-gamedeck-ui-trace': '1', style: { display: 'none' } });
}

registerTraceCollector(collectUiTrace);
