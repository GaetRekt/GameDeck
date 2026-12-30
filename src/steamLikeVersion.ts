import { tr, said } from './core/i18n';
// Version ordering is intentionally deterministic across semantic-ish, calendar and pre-release labels.
const PRE_RELEASE = /(?:^|[\s._-])(alpha|beta|pre(?:view|release)?|rc|early[\s._-]?access|demo)(?:[\s._-]*\d+)?\b/i;
function calendarKey(v: string): [number, number, number] | null {
  const raw = v.trim();
  const valid = (y:number,m:number,d:number) => {
    if (y < 1980 || y > 2100 || m < 1 || m > 12 || d < 1 || d > 31) return false;
    const dt = new Date(Date.UTC(y, m - 1, d));
    return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d;
  };
  const candidates: Array<[number,number,number]> = [];
  if (/^\d{8}$/.test(raw)) {
    candidates.push([+raw.slice(0,4), +raw.slice(4,6), +raw.slice(6,8)]);
    candidates.push([+raw.slice(4,8), +raw.slice(2,4), +raw.slice(0,2)]);
  } else {
    const m = raw.match(/^(\d{1,4})[.\/_-](\d{1,2})[.\/_-](\d{1,4})$/);
    if (!m) return null;
    if (m[1].length === 4) candidates.push([+m[1], +m[2], +m[3]]);
    if (m[3].length === 4) candidates.push([+m[3], +m[2], +m[1]]);
  }
  return candidates.find(([y,m,d]) => valid(y,m,d)) || null;
}
function prereleaseRank(label: string): number {
  const k = label.toLowerCase().replace(/[._-]/g,' ').trim().split(/\s+/)[0];
  return ({alpha:0,early:1,demo:1,beta:2,pre:3,preview:3,prerelease:3,rc:4} as Record<string,number>)[k] ?? 2;
}
export function compareReleaseVersions(a: any, b: any): number {
  const sa = String(a || '').trim(), sb = String(b || '').trim();
  if (!sa || !sb) return sa ? 1 : sb ? -1 : 0;
  const ca = calendarKey(sa), cb = calendarKey(sb);
  if (!!ca !== !!cb) return ca ? -1 : 1; // date metadata never outranks a real version
  if (ca && cb) {
    for (let i=0;i<3;i++) { const d=ca[i]-cb[i]; if (d) return d > 0 ? 1 : -1; }
    return 0;
  }
  const pa = PRE_RELEASE.exec(sa), pb = PRE_RELEASE.exec(sb);
  const nums = (v:string) => (v.match(/\d+/g) || []).map((x) => parseInt(x,10));
  const na = nums(pa ? sa.replace(PRE_RELEASE,' ') : sa), nb = nums(pb ? sb.replace(PRE_RELEASE,' ') : sb);
  for (let i=0;i<Math.max(na.length,nb.length);i++) { const d=(na[i]||0)-(nb[i]||0); if (d) return d > 0 ? 1 : -1; }
  if (!!pa !== !!pb) return pa ? -1 : 1;
  if (pa && pb) {
    const rank=prereleaseRank(pa[1])-prereleaseRank(pb[1]); if (rank) return rank > 0 ? 1 : -1;
    const ra=nums(pa[0]), rb=nums(pb[0]);
    for (let i=0;i<Math.max(ra.length,rb.length);i++) { const d=(ra[i]||0)-(rb[i]||0); if (d) return d > 0 ? 1 : -1; }
  }
  return 0;
}

export function comparableReleaseVersions(a:any,b:any):boolean {
  const build=(v:any)=>/^\s*(?:build|bld)\s*[:#v-]?\s*\d/i.test(String(v||''));
  const dotted=(v:any)=>/\d+\.\d+/.test(String(v||''));
  return !((build(a)&&dotted(b))||(build(b)&&dotted(a)));
}

export function steamReferenceVersion(appId: any): string {
  const id = Number(appId || 0); if (!Number.isFinite(id) || id <= 0) return '';
  try {
    const d = (window as any).appDetailsStore?.GetAppDetails?.(id) || {};
    const o = (window as any).appStore?.GetAppOverviewByAppID?.(id) || (window as any).appStore?.m_mapApps?.get?.(id) || {};
    for (const v of [d?.strVersion, d?.m_strVersion, d?.strBranchVersion, d?.version, o?.strVersion, o?.m_strVersion, o?.version]) {
      const text = String(v ?? '').trim(); if (text && text !== '0' && text.length <= 64) return text;
    }
  } catch {}
  return '';
}
export function sameVersionLabel(sourceVersion: any, steamVersion: string): string {
  const clean = (v: any) => String(v ?? '').trim().replace(/^v(?=\d)/i, '').replace(/\s+/g, '').toLowerCase();
  const a = clean(sourceVersion), b = clean(steamVersion); if (!a || !b) return '';
  return a === b ? said.ok(tr('Même version que Steam','Same version as Steam')) : '';
}
export function steamPhase(t: any): { label: string; step: number } {
  const status = String(t?.status || ''), state = String(t?.state || ''), upd = !!t?.update_mode;
  // After transfer, pipeline state wins over the last qBittorrent state (e.g. stoppedUP).
  if (status === 'ready' || status === 'needs-selection') return { label: upd ? tr('Mise à jour téléchargée · prête à installer','Update downloaded · ready to install') : tr('Téléchargement terminé · prêt à installer','Download complete · ready to install'), step: 2 };
  if (status === 'installing') {
    const stage = String(t?.install_stage || '');
    const label = ({extract:tr('Décompression','Unpacking'),verify:tr('Vérification des fichiers','Verifying files'),overlay:tr('Application des fichiers','Applying files'),scan:tr('Finalisation','Finalizing'),prepare:tr('Préparation de l’installation','Preparing the install')} as Record<string,string>)[stage] || tr('Installation','Installing');
    return { label: upd ? tr('Mise à jour · ','Update · ')+label.toLowerCase() : label, step: 3 };
  }
  if (status === 'awaiting-finalize' || status === 'installer-launched') return { label: tr('Finalisation','Finalizing'), step: 4 };
  if (status === 'installed') return { label: tr('Prêt à jouer','Ready to play'), step: 5 };
  if (status === 'torrent-error' || status === 'error' || status === 'failed') return { label: tr('Erreur de téléchargement','Download error'), step: 1 };
  if (status !== 'paused' && t?.waiting_network === true) return { label: tr('En attente du réseau','Waiting for the network'), step: 1 };
  if (status !== 'paused' && t?.qbit_silent === true) return { label: tr('Téléchargeur arrêté','Downloader stopped'), step: 1 };
  if (status === 'paused' || /^(paused|stopped)/i.test(state)) return { label: tr('En pause','Paused'), step: 1 };
  if (/^queued/i.test(state) || (status === 'queued' && !state)) return { label: tr('En file d’attente','Queued'), step: 0 };
  if (status === 'verifying' || /^(checking|moving)/i.test(state)) return { label: tr('Vérification','Verifying'), step: 2 };
  return { label: upd ? tr('Mise à jour · téléchargement','Update · downloading') : tr('Téléchargement','Downloading'), step: 1 };
}
