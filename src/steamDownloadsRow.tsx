import React from 'react';
import { Focusable } from '@decky/ui';
import { FaTimes, FaInfoCircle, FaDownload } from 'react-icons/fa';
import { TransferRow, primaryAction, canCancel, type Transfer } from './steamDownloadsModel';
import { BusyButton } from './controllerBusyButton';
import { STOP_TRANSFER, KEEP_TRANSFER, TRANSFER_CANCEL_CONFIRM } from './core/transferUx';
import { openDownloadGame } from './steamDownloadsGame';
import { openRequestedStoreEntry } from './core/storeNavigation';
import { requestStoreContentFocus } from './core/storeEntryFocus';
import { takeVerifiedSteamFocus } from './core/steamFocus';
import { DIR_LEFT, DIR_RIGHT } from './controllerLinearNav';
import { buttonOf, stopNav } from './steamDownloadsNav';
import { rowStops } from './steamDownloadsNativeNav';
import type { RowSkin } from './steamDownloadsSkin';
import type { Runtime } from './steamDownloadsContext';
import { tr } from './core/i18n';
import { confirmDestructive } from './core/destructiveConfirm';

const cx = (...names: (string | undefined | false)[]) => names.filter(Boolean).join(' ');

/** Details of a transfer (GameDeck's page for it), or the game's own page for an update or a finished install. */
export function useRowActions(runtime: Runtime, remember: (id: string) => void) {
  const { busy, cancelItem } = runtime;
  // Cancel deletes GameDeck's staging — both ✕ and X confirm, with the real consequence.
  const confirmCancel = async (item: Transfer) => {
    if (busy[item.id]) return;
    const staged = item.kind === 'torrent' || item.kind === 'direct';
    if (await confirmDestructive(tr('Arrêter le transfert','Stop the transfer'), `${item.title || tr('Ce transfert', 'This transfer')} · ${staged ? TRANSFER_CANCEL_CONFIRM : tr('Arrêter ce téléchargement ?', 'Stop this download?')}`, STOP_TRANSFER, KEEP_TRANSFER)) void cancelItem(item);
  };
  const details = (item: Transfer) => {
    const id = String(item.id || ''); remember(id);
    if (item.kind === 'completed' || item.kind === 'update') { openDownloadGame(item); return; }
    if (/^[A-Za-z0-9:_-]{1,180}$/.test(id)) requestStoreContentFocus('downloads', `[data-gd-download-id="${id}"]`);
    openRequestedStoreEntry('downloads');
  };
  return { confirmCancel, details };
}

/** ←/→ walk the line's stops; at an edge Steam keeps its own move. */
export function sideways(evt: any) {
  const b = buttonOf(evt), row = evt?.currentTarget as HTMLElement | null, target = evt?.target as HTMLElement | null;
  if ((b !== DIR_LEFT && b !== DIR_RIGHT) || !row || !target) return;
  const stops = rowStops(row), i = stops.findIndex(el => el === target || (el !== row && el.contains(target)));
  const next = stops[(i < 0 ? 0 : i) + (b === DIR_RIGHT ? 1 : -1)];
  if (next && takeVerifiedSteamFocus(next)) stopNav(evt, next, 'steamDownloadsRow');
}

export type RowProps = { item: Transfer; runtime: Runtime; locale?: string; skin: RowSkin | null; place: string; rowRef: (el: HTMLDivElement | null) => void; actions: ReturnType<typeof useRowActions> };

export function DownloadRow({ item, runtime, locale, skin, place, rowRef, actions }: RowProps) {
  const { busy, messages, runPrimary } = runtime, a = primaryAction(item), cancel = canCancel(item), s = skin || null;
  const open = item.kind === 'update' ? tr('Voir la mise à jour', 'See the update') : item.kind === 'completed' ? tr('Ouvrir la fiche du jeu', 'Open the game page') : tr('Voir les détails', 'See the details');
  // A on the line does what Steam's A does on its own: the line's main action, else its page.
  // A click on a round button bubbles here too: the button did its own action, the line must not do another.
  const activate = (e?: any) => { if (e?.target?.closest?.('.gd-steam-action')) return; if (a) void runPrimary(item); else actions.details(item); };
  const button = (key: string, label: string, icon: React.ReactNode, run: () => void, extra: Record<string, any> = {}) =>
    <div key={key} className={cx(s?.buttonWrap, 'gd-dl-button')}>
      <BusyButton {...extra} className={cx(s?.button, 'gd-steam-action', extra.className)} aria-label={`${item.title || tr('Transfert','Transfer')} · ${label}`} title={label} onOKActionDescription={label} busy={key !== 'details' && !!busy[item.id]} onClick={run}>{icon}<span>{label}</span></BusyButton>
    </div>;
  return <Focusable ref={rowRef as any} className={cx(s?.row, 'gd-dl-row', !s && 'gd-dl-own')} role="button" data-gd-transfer-id={item.id} data-gd-transfer-kind={item.kind} data-gd-transfer-details="" data-gd-place={place}
    aria-label={`${item.title || tr('Transfert','Transfer')} · ${tr('Catalogue','Catalog')}`} noFocusRing onActivate={activate} onOKActionDescription={a ? a.label : item.kind === 'update' ? tr('Mettre à jour', 'Update') : open} onButtonDown={sideways}
    {...(cancel ? { onSecondaryButton: () => void actions.confirmCancel(item), onSecondaryActionDescription: tr('Annuler', 'Cancel') } : {})}>
    <div className={cx(s?.inner, 'gd-dl-inner')}>
      <div className={cx(s?.grid, 'gd-dl-grid')}>
        <TransferRow item={item} locale={locale} message={messages[item.id] || ''} skin={s as any}/>
        {(item.kind !== 'completed' || a || cancel) && <div className={cx(s?.buttons, 'gd-dl-buttons')}><div className={cx(s?.buttonBox, 'gd-dl-button-box')}>   {/* A finished line has no button: its time takes Steam's place */}
          {item.kind !== 'completed' && button('details', open, item.kind === 'update' ? <FaDownload/> : <FaInfoCircle/>   /* Steam's own download icon */, () => actions.details(item), { 'data-gd-transfer-open': '' })}
          {a && button('primary', a.label, a.icon, () => void runPrimary(item), { 'data-gd-transfer-primary': '' })}
          {cancel && button('cancel', STOP_TRANSFER, <FaTimes/>, () => void actions.confirmCancel(item), { className: 'gd-steam-cancel' })}
        </div></div>}
      </div>
    </div>
  </Focusable>;
}
