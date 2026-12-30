/**
 * Frontend side of the diagnostic report.
 *
 * Everything the backend cannot see: GameDeck console warnings/errors (all call sites
 * already prefix them with "[GameDeck]"), and live status snapshots of the Steam page
 * bridges (native Install button, search/store overlays, tile badges, Downloads page).
 * Bounded ring buffer, no network, nothing stored on disk; the backend redacts secrets
 * again before anything leaves the console.
 */
type TelemetryEvent = { t: string; level: 'warn' | 'error'; msg: string };

const MAX_EVENTS = 200;
const events: TelemetryEvent[] = [];
const sources = new Map<string, () => any>();
const discoveryDiagnostics: {
  phase: string; state: string; failure_reason: string; http_status: number;
  checked_at: number; last_success_at: number; latency_ms: number; attempts: number;
  answered_by: string; proxy_kind: string; base_source: string; route: string;
} = { phase: '', state: 'not_checked', failure_reason: '', http_status: 0,
  checked_at: 0, last_success_at: 0, latency_ms: 0, attempts: 0,
  answered_by: '', proxy_kind: '', base_source: '', route: '' };

/** Only explicitly classified, non-sensitive Discovery facts enter the support ZIP.
 * No upstream URLs, exception messages, query strings, or user search terms. */
const pick = (value: unknown, allowed: string[]): string => (typeof value === 'string' && allowed.includes(value) ? value : '');
export function recordDiscoveryDiagnostic(phase: string, response: any, latencyMs: number): void {
  const safePhases = ['capabilities', 'home', 'facets', 'games', 'metadata'];
  const safeReasons = ['access', 'missing', 'upstream', 'tls', 'dns', 'timeout',
    'invalid-json', 'connection', 'http', 'rate-limited', 'other'];
  const actualPhase = safePhases.includes(phase) ? phase : 'unknown';
  const success = response?.ok === true;
  const rawStatus = Number(response?.http_status || 0);
  const status = Number.isInteger(rawStatus) && rawStatus >= 400 && rawStatus <= 599 ? rawStatus : 0;
  const rawReason = String(response?.failure_reason || '').toLowerCase();
  let reason = safeReasons.includes(rawReason) ? rawReason : '';
  if (!success && !reason) {
    const hint = String(response?.error || '').toLowerCase();
    reason = /aucune source|non configur[ée]|no (?:\S+ )?source|not configured/i.test(hint) ? 'not-configured'
      : /d[ée]sactiv[ée]|disabled/i.test(hint) ? 'disabled'
      : /refus[ée]|refused|denied|403|401/.test(hint) ? 'access'
      : /introuvable|not found|404/.test(hint) ? 'missing'
      : /timeout|timed out|d[ée]lai|trop lent|too slow/.test(hint) ? 'timeout'
      : 'unknown';
  }
  const now = Date.now();
  Object.assign(discoveryDiagnostics, {
    phase: actualPhase, state: success ? 'ok' : 'error', failure_reason: success ? '' : reason,
    http_status: success ? 0 : status, checked_at: now,
    last_success_at: success ? now : discoveryDiagnostics.last_success_at,
    latency_ms: Math.max(0, Math.min(60000, Math.round(Number(latencyMs) || 0))),
    attempts: discoveryDiagnostics.attempts + 1,
    // Who refused (GameSourceHub or the reverse proxy in front of it) and which
    // root/route was used. Enum values only: no host, path or message is exported.
    answered_by: success ? '' : pick(response?.answered_by, ['gamesourcehub', 'proxy', 'none']),
    proxy_kind: success ? '' : pick(response?.proxy_kind, ['nginx', 'traefik', 'caddy', 'apache', 'cloudflare', 'other']),
    base_source: pick(response?.base_source, ['override', 'announced', 'media', 'resolver', 'provider']),
    route: pick(response?.route, ['discovery', 'media-alias']),
  });
}
export function discoveryDiagnosticStatus() { return { ...discoveryDiagnostics }; }
let traceCollector: (() => any) | null = null;
/** The navigation/display trace (core/uiTrace.ts) is a top-level report section. */
export function registerTraceCollector(fn: () => any) { traceCollector = fn; }
const startedAt = Date.now();
let pluginVersion = '';

function text(value: any): string {
  if (value instanceof Error) return `${value.name}: ${value.message}`;
  if (typeof value === 'string') return value;
  try { return JSON.stringify(value); } catch { return String(value); }
}

export function recordFrontendEvent(level: 'warn' | 'error', ...args: any[]) {
  const msg = args.map(text).join(' ').slice(0, 1200);
  events.push({ t: new Date().toISOString(), level, msg });
  if (events.length > MAX_EVENTS) events.splice(0, events.length - MAX_EVENTS);
}

/** A copy of the ring, for the « Erreurs récentes » of the Journal. */
export function readFrontendEvents(): TelemetryEvent[] { return events.slice(); }

/** Expose a live status object (cheap getter, called only when a report is built). */
export function registerTelemetrySource(name: string, getter: () => any) {
  sources.set(name, getter);
}

/** One live status by its name, for a screen that shows it; null when it is unknown or fails. */
export function readTelemetrySource(name: string): any {
  try { return sources.get(name)?.() ?? null; } catch { return null; }
}

/** Mirror "[GameDeck] …" console warnings/errors into the ring buffer. */
export function installFrontendTelemetry(version = ''): { remove: () => void } {
  if (version) pluginVersion = version;
  const c: any = typeof console !== 'undefined' ? console : null;
  if (!c || c.__gamedeckTelemetry) return { remove: () => {} };
  const original = { warn: c.warn, error: c.error };
  let active = true;
  const wrap = (level: 'warn' | 'error') => function (this: any, ...args: any[]) {
    try { if (active && typeof args[0] === 'string' && args[0].startsWith('[GameDeck]')) recordFrontendEvent(level, ...args); } catch {}
    return original[level].apply(this, args);
  };
  const owned = {warn:wrap('warn'),error:wrap('error')};
  c.warn = owned.warn; c.error = owned.error; c.__gamedeckTelemetry = true;
  return { remove: () => { active = false; for (const level of ['warn','error'] as const) if (c[level] === owned[level]) c[level] = original[level]; delete c.__gamedeckTelemetry; } };
}

export function collectFrontendTelemetry(frontendVersion = pluginVersion): any {
  const snapshot: Record<string, any> = {};
  for (const [name, getter] of sources) {
    try { snapshot[name] = getter(); } catch (e) { snapshot[name] = { error: text(e) }; }
  }
  const nav: any = typeof navigator !== 'undefined' ? navigator : {};
  const loc: any = typeof window !== 'undefined' ? window.location : {};
  return {
    frontend_version: frontendVersion,
    uptime_s: Math.round((Date.now() - startedAt) / 1000),
    route: String(loc?.pathname || loc?.href || '').slice(0, 200),
    visibility: typeof document !== 'undefined' ? document.visibilityState : '',
    user_agent: String(nav?.userAgent || '').slice(0, 200),
    events: events.slice(-MAX_EVENTS),
    sources: snapshot,
    ui_trace: (() => { try { return traceCollector ? traceCollector() : null; } catch (e) { return { error: text(e) }; } })(),
  };
}
