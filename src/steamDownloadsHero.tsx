import { STOP_TRANSFER } from './core/transferUx';
import React from 'react';
import { Focusable } from '@decky/ui';
import { FaTimes, FaInfoCircle, FaGamepad } from 'react-icons/fa';
import { primaryAction, canCancel, transferFacts, fmtSpeed, fmtEta, type Transfer } from './steamDownloadsModel';
import { InstallationProgress } from './core/installationProgress';
import { SearchArtworkImage } from './core/searchArtworkImage';
import { BusyButton } from './controllerBusyButton';
import { sideways, type useRowActions } from './steamDownloadsRow';
import type { Runtime } from './steamDownloadsContext';
import { tr } from './core/i18n';

/** Steam's local hero picture of a GameDeck shortcut (its own library artwork), then the catalogue's. */
function heroPictures(item: Transfer): string[] {
  const id = Number(item.steam_appid || 0) >>> 0, out: string[] = [];
  if (id >= 0x80000000) out.push(`https://steamloopback.host/customimages/${id}_hero.jpg`, `https://steamloopback.host/customimages/${id}_hero.png`);
  for (const key of ['hero', 'header']) { const url = String(item.artwork?.[key] || ''); if (/^https:\/\//.test(url)) out.push(url); }
  return out;
}

/** The speed of the last seconds as bars, right-aligned, as Steam draws its own network activity. */
function Bars({ values }: { values: number[] }) {
  const max = Math.max(1, ...values), last = values.slice(-60);
  return <svg className="gd-dl-hero-graph" viewBox="0 0 420 100" preserveAspectRatio="xMaxYMax meet" aria-hidden="true">
    {last.map((v, i) => { const h = Math.max(v > 0 ? 4 : 0, (v / max) * 100); return <rect key={i} x={420 - (last.length - i) * 7} y={100 - h} width="4" height={h} fill="currentColor"/>; })}
  </svg>;
}

function Backdrop({ item }: { item: Transfer }) {
  const pictures = heroPictures(item), [index, setIndex] = React.useState(0);
  React.useEffect(() => setIndex(0), [item.id]);
  const url = pictures[index];
  return url ? <img className="gd-dl-hero-backdrop" src={url} alt="" aria-hidden="true" referrerPolicy="no-referrer" onError={() => setIndex(i => i + 1)}/> : null;
}

/**
 * A GameDeck transfer under way in Steam's large header, when Steam itself downloads nothing — the place and
 * the shape Steam gives its own active download (picture on the left, measures, state, bar and round buttons).
 */
export function DownloadsHero({ item, runtime, history, rowRef, actions }: { item: Transfer; runtime: Runtime; history: number[]; rowRef: (el: HTMLDivElement | null) => void; actions: ReturnType<typeof useRowActions> }) {
  const { busy, runPrimary } = runtime, f = transferFacts(item), a = primaryAction(item), cancel = canCancel(item);
  const speed = f.installing ? Number(item.install_speed || 0) : f.speed;
  const left = f.installing ? (String(item.install_eta || '').trim() || (Number(item.install_eta_seconds || 0) > 0 ? fmtEta(Number(item.install_eta_seconds)) : '')) : (Number(item.eta || 0) > 0 ? fmtEta(Number(item.eta)) : '');
  const stats: [string, string][] = [[f.installing ? tr('Écriture', 'Writing') : tr('Réseau', 'Network'), speed > 0 ? fmtSpeed(speed) : '—'], [tr('Progression', 'Progress'), f.badge || '—'], [tr('Temps restant', 'Time left'), left && left !== '—' ? left : '—']];
  const activate = (e?: any) => { if (e?.target?.closest?.('.gd-steam-action')) return; if (a) void runPrimary(item); else actions.details(item); };
  const button = (key: string, label: string, icon: React.ReactNode, run: () => void, extra: Record<string, any> = {}) =>
    <BusyButton key={key} {...extra} className={`gd-steam-action gd-dl-round ${extra.className || ''}`} aria-label={`${item.title || tr('Transfert','Transfer')} · ${label}`} title={label} onOKActionDescription={label} busy={key !== 'details' && !!busy[item.id]} onClick={run}>{icon}<span>{label}</span></BusyButton>;
  return <Focusable ref={rowRef as any} className="gd-dl-row gd-dl-hero" role="button" data-gd-transfer-id={item.id} data-gd-transfer-kind={item.kind} data-gd-transfer-details="" data-gd-place="hero"
    aria-label={`${item.title || tr('Transfert','Transfer')} · ${tr('Catalogue','Catalog')}`} noFocusRing onActivate={activate} onOKActionDescription={a ? a.label : tr('Voir les détails', 'See the details')} onButtonDown={sideways}
    {...(cancel ? { onSecondaryButton: () => void actions.confirmCancel(item), onSecondaryActionDescription: tr('Annuler', 'Cancel') } : {})}>
    <div className="gd-dl-hero-art">
      <Backdrop item={item}/>
      <div className="gd-dl-hero-capsule"><div className="gd-steam-placeholder"><FaGamepad aria-hidden="true"/></div><SearchArtworkImage game={item} fill/></div>
      <Bars values={history}/>
    </div>
    <div className="gd-dl-hero-info">
      <div className="gd-dl-hero-stats">{stats.map(([label, value]) => <div key={label}><small>{label}</small><b>{value}</b></div>)}</div>
      <div className="gd-dl-hero-title"><b>{item.title || tr('Transfert','Transfer')}</b><small className="gd-dl-mark">{tr('Catalogue','Catalog')}</small></div>
      <div className="gd-dl-hero-state">{f.stateLabel}{f.installing ? ' · ' + f.line : f.sizes ? ' · ' + f.sizes : ''}</div>
      {!!item.error && <div className="gd-steam-row-error">{String(item.error)}</div>}
      <div className="gd-dl-hero-bar">
        <div className="gd-steam-progress-slot" data-gd-transfer-track>{f.ready || f.finalizing ? <span className="gd-steam-complete-line" aria-hidden="true"/> : <InstallationProgress row={item} value={f.pct}/>}</div>
        {button('details', tr('Voir les détails', 'See the details'), <FaInfoCircle/>, () => actions.details(item), { 'data-gd-transfer-open': '' })}
        {a && button('primary', a.label, a.icon, () => void runPrimary(item), { 'data-gd-transfer-primary': '' })}
        {cancel && button('cancel', STOP_TRANSFER, <FaTimes/>, () => void actions.confirmCancel(item), { className: 'gd-steam-cancel' })}
      </div>
    </div>
  </Focusable>;
}
