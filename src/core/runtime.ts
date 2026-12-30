import { tr } from './i18n';

export const runners = ['native', 'wine', 'proton', 'umu'];

export function systemPackageHint(os: any, label = tr('Ce composant','This component')) {
  const family = String(os?.family || os?.id || '').toLowerCase();
  if (family === 'cachyos' || family === 'arch') return tr(`${label} est fourni par le système : l’installer avec pacman, puis relancer le diagnostic du Catalogue.`,`${label} comes with the system: install it with pacman, then run the Catalog check-up again.`);
  if (family === 'bazzite') return tr(`${label} est fourni par le système : le Catalogue ne modifie pas l’image Bazzite. Utiliser une méthode prise en charge par Bazzite pour ce composant, puis relancer le diagnostic.`,`${label} comes with the system: the Catalog doesn’t change the Bazzite image. Use a method Bazzite supports for this component, then run the check-up again.`);
  if (family === 'steamos') return tr(`${label} est fourni par le système : le Catalogue ne déverrouille pas la base SteamOS. Utiliser une méthode utilisateur/portable adaptée, puis relancer le diagnostic.`,`${label} comes with the system: the Catalog doesn’t unlock the SteamOS base. Use a suitable user or portable method, then run the check-up again.`);
  if (family === 'fedora-atomic') return tr(`${label} est fourni par le système : le Catalogue ne modifie pas la base Fedora Atomic. Préférer Flatpak, Toolbx/Distrobox ou une méthode portable ; le layering rpm-ostree reste manuel.`,`${label} comes with the system: the Catalog doesn’t change the Fedora Atomic base. Prefer Flatpak, Toolbx/Distrobox or a portable method; rpm-ostree layering stays manual.`);
  return tr(`${label} est fourni par le système : l’installer avec les outils de la distribution, puis relancer le diagnostic du Catalogue.`,`${label} comes with the system: install it with your distribution’s tools, then run the Catalog check-up again.`);
}

const statusLabel: Record<string, string> = tr({
  queued: 'En file',
  downloading: 'Téléchargement',
  paused: 'En pause',
  ready: 'Téléchargé · prêt à installer',
  installing: 'Installation en cours',
  'needs-selection': 'Choix de l’exécutable requis',
  'awaiting-finalize': 'Installateur lancé · à finaliser',
  'installer-launched': 'Script lancé · finalisation manuelle',
  'torrent-error': 'Erreur du téléchargeur',
  installed: 'Installé',
  cancelled: 'Annulé',
  error: 'Erreur',
}, {
  queued: 'Queued', downloading: 'Downloading', paused: 'Paused', ready: 'Downloaded · ready to install', installing: 'Installing',
  'needs-selection': 'Pick the executable', 'awaiting-finalize': 'Installer started · to finalize', 'installer-launched': 'Script started · manual finalize',
  'torrent-error': 'Downloader error', installed: 'Installed', cancelled: 'Cancelled', error: 'Error',
});

export const st = (value: string) => statusLabel[value] || value || '—';

const GD_NOTIFICATION_SEEN_KEY = 'gamedeck-notification-seen-v1';
const GD_NOTIFICATION_TTL = 7 * 24 * 60 * 60 * 1000;
export function shouldNotifyPersisted(signature: string, ttl = GD_NOTIFICATION_TTL) {
  const sig = String(signature || '').trim();
  if (!sig) return false;
  try {
    const now = Date.now();
    const raw = localStorage.getItem(GD_NOTIFICATION_SEEN_KEY);
    const doc = raw ? JSON.parse(raw) : {};
    const seen = doc && typeof doc === 'object' ? doc : {};
    const previous = Number(seen[sig] || 0);
    if (previous > 0 && now - previous < ttl) return false;
    seen[sig] = now;
    for (const [key, value] of Object.entries(seen)) {
      if (now - Number(value || 0) > 30 * 24 * 60 * 60 * 1000) delete seen[key];
    }
    const entries = Object.entries(seen)
      .sort((a, b) => Number(b[1]) - Number(a[1]))
      .slice(0, 250);
    localStorage.setItem(GD_NOTIFICATION_SEEN_KEY, JSON.stringify(Object.fromEntries(entries)));
    return true;
  } catch {
    return true;
  }
}

export function shortDuration(seconds: number) {
  const value = Math.max(0, Math.round(Number(seconds) || 0));
  if (value < 60) return `${value}s`;
  const minutes = Math.floor(value / 60);
  const hours = Math.floor(minutes / 60);
  return hours ? `${hours}h${String(minutes % 60).padStart(2, '0')}` : `${minutes} min`;
}

export function steamRuntimeIndexRows(limit = 30000) {
  const rows: any[] = [];
  const seen = new Set<number>();
  const add = (raw: any, key: any) => {
    if (rows.length >= limit) return;
    const appId = Number(raw?.appid ?? raw?.app_id ?? raw?.nAppID ?? key ?? 0) >>> 0;
    // Native Steam AppIDs occupy the low half. GameDeck/non-Steam shortcuts have
    // the high bit set and must never become exact-match candidates.
    if (!appId || appId >= 0x80000000 || seen.has(appId)) return;
    const name = String(raw?.display_name ?? raw?.strDisplayName ?? raw?.strAppName ?? raw?.name ?? '').trim();
    if (!name) return;
    seen.add(appId);
    rows.push({ appid: appId, name });
  };
  try {
    const map = (window as any).appStore?.m_mapApps;
    if (map?.forEach) map.forEach((value: any, key: any) => add(value, key));
    else if (Array.isArray(map)) map.forEach((value: any, index: number) => add(value, index));
  } catch {}
  return rows;
}


export async function steamRuntimeIndexRowsCooperative(limit = 12000, batchSize = 192) {
  const rows: any[] = [];
  const seen = new Set<number>();
  const map = (window as any).appStore?.m_mapApps;
  if (!map?.entries) return steamRuntimeIndexRows(Math.min(limit, 4000));
  try {
    const it = map.entries();
    let done = false;
    while (!done && rows.length < limit) {
      for (let i = 0; i < batchSize && rows.length < limit; i++) {
        const next = it.next(); done = Boolean(next.done); if (done) break;
        const [key, raw] = next.value || [];
        const appId = Number(raw?.appid ?? raw?.app_id ?? raw?.nAppID ?? key ?? 0) >>> 0;
        if (!appId || appId >= 0x80000000 || seen.has(appId)) continue;
        const name = String(raw?.display_name ?? raw?.strDisplayName ?? raw?.strAppName ?? raw?.name ?? '').trim();
        if (!name) continue;
        seen.add(appId); rows.push({ appid: appId, name });
      }
      if (!done) await new Promise<void>((resolve) => setTimeout(resolve, 0));
    }
  } catch { return steamRuntimeIndexRows(Math.min(limit, 4000)); }
  return rows;
}

export const sourceTypes = ['auto', 'manifest', 'gsh-store', 'hydra', 'gitea', 'github', 'flathub', 'localfolder', 'itch', 'gog'];
export const remoteSourceTypes = ['auto', 'manifest', 'gsh-store', 'hydra', 'gitea', 'github'];
export const sourceLabel: Record<string, string> = {
  auto: 'Auto',
  manifest: tr('Manifeste du Catalogue (catalogue en ligne)','Catalog manifest (online catalog)'),
  'gsh-store': tr('Catalogue en ligne · à la demande','Online catalog · on demand'),
  hydra: 'Hydra-compatible',
  gitea: 'Gitea Releases',
  github: 'GitHub Releases',
  flathub: 'Flathub / Flatpak',
  localfolder: tr('Dossier local / réseau','Local / network folder'),
  itch: 'itch.io (butler)',
  gog: tr('GOG (session Heroic)','GOG (Heroic session)'),
};
