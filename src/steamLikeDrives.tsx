import { sanitizeFrontendError } from './core/frontendError';
import { useEffect, useState, useRef } from 'react';
import { DialogButton, Focusable, ProgressBar } from '@decky/ui';
import { call } from './steamLikeShared';
import { gib } from './steamLikeMetadata';
import { tr, said } from './core/i18n'; import { cx, cxMix } from './ui/gd';
import { gx } from './core/gdLook';

export function DriveList({ rows, selected, onSelect, need, recommendedNeed = 0, flat = false, preferred = false }: { rows: any[]; selected: string; onSelect: (p: string) => void; need: number; recommendedNeed?: number; flat?: boolean; preferred?: boolean }) {
  const buttons=rows.map((r: any) => {
        const short = need > 0 && Number(r.free || 0) < need;
        const marginShort = !short && recommendedNeed > need && Number(r.free || 0) < recommendedNeed;
        const on = r.path === selected;
        return (
          <DialogButton className={`gd-dialog-control${on?' gd-release-selected':''}`} aria-pressed={on} preferredFocus={preferred&&on} key={r.path} onClick={() => onSelect(r.path)}
            style={{textAlign:'left',padding:'9px 12px',minHeight:0,outline:on?`2px solid ${cx.accent}`:`1px solid ${cx.line}`,background:on?cxMix(cx.accent,10):cx.surface,opacity:short?0.6:1}}>
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10 }}>
              <span style={{fontWeight:on?750:600}}>{r.label||r.path}{r.recommended?tr(' · recommandé',' · recommended'):''}</span>
              <span style={{ opacity: 0.75, fontSize:'var(--gd-fs-meta,16px)' }}>{gib(r.free)} {tr('libres','free')}{r.total ? ` / ${gib(r.total)}` : ''}</span>
            </div>
            {Number(r.total || 0) > 0 && <ProgressBar nProgress={Math.min(100, Math.max(0, 100 * Number(r.used || (r.total - r.free) || 0) / Number(r.total)))} />}
            {(short || marginShort || r.warning) && <div style={{ fontSize:'var(--gd-fs-meta,16px)', color: short ? gx.error : gx.warn, marginTop: 3 }}>
              {short ? tr(`Espace insuffisant : ${gib(need)} requis`,`Not enough space: ${gib(need)} required`) : marginShort ? said.warn(tr(`Marge d’extraction conseillée : ~${gib(recommendedNeed)} (estimation, non bloquante)`,`Recommended extraction margin: ~${gib(recommendedNeed)} (estimate, not blocking)`)) : r.warning}
            </div>}
          </DialogButton>
        );
      });
  if(flat)return <div className="gd-drive-list">{buttons}</div>;
  return <Focusable flow-children="column" style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>{buttons}</Focusable>;
}

export function useDrives(enabled = true, refreshKey = 0, onError?: (message:string) => void) {
  const [rows, setRows] = useState<any[] | null>(null);
  const errorRef=useRef(onError);errorRef.current=onError;
  useEffect(() => {
    let alive = true;
    if (!enabled) { setRows(null); return () => { alive = false; }; }
    setRows(null); errorRef.current?.('');
    void call('get_storage_roots').then((r: any) => {
      if (!alive) return;
      if (Array.isArray(r)) { setRows(r.filter((x:any)=>!x.error)); return; }
      setRows([]);errorRef.current?.(sanitizeFrontendError(r?.error || tr('Réponse de stockage indisponible','Storage answer unavailable')));
    }).catch((error:any)=>{if(alive){setRows([]);errorRef.current?.(sanitizeFrontendError(error?.message || error));}});
    return () => { alive = false; };
  }, [enabled, refreshKey]);
  return rows;
}

export function defaultDrive(rows: any[]): string {
  return (rows.find((x) => x.selected) || rows.find((x) => x.recommended) || rows[0] || {}).path || '';
}

