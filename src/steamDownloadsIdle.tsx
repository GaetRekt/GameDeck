import { useDrives } from './steamLikeDrives';
import { U, num } from './core/sizeUnits';
import { tr } from './core/i18n';

/** With nothing downloading, the top of Steam's Downloads page was an empty band of
 * about 300 px — Steam's own header zone (its network graph), drawn empty at rest; neither the theme nor GameDeck made
 * it. GameDeck's places are there already (steamDownloadsPlacement: `hero`), so the band now says the free space of the
 * game drives (« 199 Go libres · Jeux · interne · sur 3,7 To ») — read only, nothing to press, no focus. A download of
 * Steam or of GameDeck takes the band back. */
const size = (n: number) => { let v = Math.max(0, Number(n) || 0), i = 0; while (v >= 1024 && i < U.length - 1) { v /= 1024; i++; } return `${num(v, v >= 100 || i === 0 ? 0 : 1)} ${U[i]}`; };

export function idleSpaceLines(rows: any[]): { label: string; free: string; of: string; used: number; short: boolean }[] {
  return (Array.isArray(rows) ? rows : []).filter((r) => Number(r?.total) > 0).slice(0, 3).map((r) => {
    const total = Number(r.total), free = Math.max(0, Number(r.free) || 0);
    return { label: String(r.label || r.path || ''), free: size(free), of: size(total), used: Math.round(Math.min(100, Math.max(0, 100 - (free / total) * 100))), short: free / total < 0.05 };
  });
}

export function DownloadsIdle() {
  const lines = idleSpaceLines(useDrives(true) || []);
  if (!lines.length) return null;
  return <div className="gd-dl-idle" data-gd-downloads-idle>
    {lines.map((l) => <div key={l.label} className="gd-dl-idle-drive" data-short={l.short || undefined}>
      <div className="gd-dl-idle-free"><b>{l.free}</b> {tr('libres', 'free')}</div>
      <div className="gd-dl-idle-label">{l.label} · {tr('sur', 'of')} {l.of}</div>
      <div className="gd-dl-idle-bar" aria-hidden="true"><span style={{ width: `${l.used}%` }}/></div>
    </div>)}
  </div>;
}
