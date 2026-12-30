/** « Diagnostic intégration Téléchargements » said « Downloads bridge ·
 * monté=oui · doc Steam=non · page=oui · … · filtre route=learning · https://… » — the build's names, keys and values, and an
 * address. It says now, in words, what was found: whether GameDeck's part is in Steam's Downloads page, whether Steam is
 * downloading, where GameDeck's list stands, how many times the page was looked at, and the last error. */
import { tr } from './i18n';

export type DownloadsBridgeStatus = {
  mounted?: boolean; steamDocument?: boolean; pageDetected?: boolean; nativeSteamDownload?: boolean; nativeMarkers?: number;
  queueSections?: number; placement?: string; scans?: number; lastScanMs?: number; skipped?: number; routeGate?: string; lastError?: string;
};

const PLACE: Record<string, [string, string]> = {
  embedded: ['dans la page Téléchargements de Steam', 'in Steam’s Downloads page'],
  fallback: ['sous la page Téléchargements de Steam', 'below Steam’s Downloads page'],
  route: ['sur une page à part', 'on a page of its own'],
  none: ['nulle part pour l’instant', 'nowhere yet'],
};

const yes = (v: unknown, fr: [string, string], en: [string, string]) => tr(v ? fr[0] : fr[1], v ? en[0] : en[1]);

export function downloadsIntegrationWords(d: DownloadsBridgeStatus): string {
  const place = PLACE[String(d?.placement || 'none')] || PLACE.none;
  const n = (v: unknown) => Math.max(0, Math.round(Number(v) || 0));
  const parts = [
    yes(d?.mounted, ['Intégration Téléchargements en place', 'Intégration Téléchargements absente'], ['Downloads integration in place', 'Downloads integration missing']),
    yes(d?.pageDetected, ['page Téléchargements reconnue', 'page Téléchargements pas encore reconnue'], ['Downloads page recognised', 'Downloads page not recognised yet']),
    yes(d?.nativeSteamDownload, [`Steam télécharge (${n(d?.nativeMarkers)} indices)`, 'Steam ne télécharge rien'], [`Steam is downloading (${n(d?.nativeMarkers)} signs)`, 'Steam is downloading nothing']),
    tr(`liste du Catalogue ${place[0]}`, `the Catalog’s list ${place[1]}`),
    tr(`${n(d?.queueSections)} sections`, `${n(d?.queueSections)} sections`),
    tr(`page lue ${n(d?.scans)} fois (${n(d?.lastScanMs)} ms la dernière), ${n(d?.skipped)} sautées`, `page read ${n(d?.scans)} times (${n(d?.lastScanMs)} ms the last one), ${n(d?.skipped)} skipped`),
    yes(d?.routeGate === 'on', ['suivi des pages actif', d?.routeGate === 'off' ? 'suivi des pages coupé' : 'suivi des pages en préparation'],
      ['page watch on', d?.routeGate === 'off' ? 'page watch off' : 'page watch getting ready']),
  ];
  const error = String(d?.lastError || '').trim();
  return parts.join(' · ') + (error ? tr(` · dernière erreur : ${error.slice(0, 160)}`, ` · last error: ${error.slice(0, 160)}`) : '');
}
