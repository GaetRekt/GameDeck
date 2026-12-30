import * as ui from '@decky/ui';
import { registerTelemetrySource } from './frontendTelemetry';
import { DECKY_UI_NAMES, missingExports, missingExportsLine, staticLookups } from './deckyExportNames';
import { watchSteamGlobals } from './steamGlobals';
import { clientKind, deckyDfl, status as steamInternalsStatus } from '../ui/steamInternals';

let missing: string[] | null = null;

/** The exports GameDeck needs and those the library no longer has; looked at once, warned once for the report. */
export function deckyExportsStatus(): { checked: number; missing: string[] } {
  if (missing === null) {
    try { missing = missingExports(ui as unknown as Record<string, unknown>); } catch { missing = []; }
    if (missing.length) console.warn(missingExportsLine(missing));
  }
  return { checked: DECKY_UI_NAMES.length, missing };
}

/** Called when GameDeck opens: the check is made and its result joins the diagnostic report. */
export function watchDeckyExports(): void {
  registerTelemetrySource('decky_ui_exports', deckyExportsStatus);
  // Which client and DFL run, and how each search of Steam's insides found its piece (global, export, scope, alias, none)
  registerTelemetrySource('steam_internals', steamInternalsReport);
  deckyExportsStatus();
  watchSteamGlobals();  // Steam's own undocumented objects, the same way.
}

/** For the diagnostic report: the client (webpack or esm), Decky's DFL (4 or 5) and each search of the shared module. */
export function steamInternalsReport(): { client: string; dfl: number; found: Record<string, { via: string; ms: number }> } {
  let client = 'unknown', dfl = 0, found: Record<string, { via: string; ms: number }> = {};
  try { client = clientKind(); } catch { /* unknown */ }
  try { dfl = deckyDfl(); } catch { /* 0 */ }
  try { found = steamInternalsStatus(); } catch { found = {}; }
  // GameDeck's own way to Steam, the library's static tables, joins the searches (it was `found: {}`)
  try { found = { ...staticLookups(ui as unknown as Record<string, unknown>), ...found }; } catch { /* the searches alone */ }
  return { client, dfl, found };
}
