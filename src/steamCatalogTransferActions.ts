import { refreshCatalogCache, safeRpc, safeRpcWithin } from './steamCatalogState';
import { syncCatalogShortcut } from './steamCatalogSync';
import { sanitizeFrontendError } from './core/frontendError';
import { STOP_TRANSFER, KEEP_TRANSFER, TRANSFER_CANCEL_CONFIRM } from './core/transferUx';
import { tr, said } from './core/i18n';
import { confirmDestructive } from './core/destructiveConfirm';

/**
 * Transfer controls of the Steam game page (Continuer / Finaliser / Pause /
 * Reprendre / Annuler).
 *
 * An earlier version called the raw Decky callable here: a backend exception (backend restarting,
 * job lock, RPC failure) rejected the promise inside a ``void`` handler, the busy label
 * flashed and nothing else happened — « Continuer l'installation ne fait rien ». Every
 * call now goes through the error-safe wrapper and always ends with a visible message.
 * Archive extraction runs synchronously inside install/finalize, so those keep a very
 * long bound instead of the 30 s bridge default (a timeout must not claim a failure
 * while 7-Zip is still working). Cancel deletes GameDeck's temporary files: the UI now
 * says so, and the page's ✕/Annuler buttons ask first.
 */
const LONG_MS = 6 * 3600 * 1000;

export function buildTransferActions(args: any) {
  const { g, setG, setBusy, setMsg, transfer, setTransfer, setProgress } = args;
  const fail = (e: any, fallback: string) => setMsg(said.error(sanitizeFrontendError(e) || fallback));
  const installedNow = async (label: string) => {
    const fresh = await safeRpc('get_catalog_entry', g.id);
    if (fresh?.id) await syncCatalogShortcut(fresh, true);
    await refreshCatalogCache();
    const latest = await safeRpc('get_catalog_entry', g.id);
    if (latest?.id) setG(latest); else if (fresh?.id) setG(fresh);
    setTransfer(null); setMsg(label);
  };
  const continueInstall = async () => {
    const job = transfer;
    if (!job?.id) return;
    setBusy(tr('Analyse / installation…','Analysis / install…')); setMsg('');
    try {
      const a = await safeRpcWithin(120000, 'analyze_torrent_job', job.id);
      if (!a?.ok) { if (a?.job) { setTransfer(a.job); setProgress(Number(a?.job?.progress || 0)); } setMsg(said.error(a?.error || tr('Analyse impossible','Analysis failed'))); return; }
      const rec = a?.analysis?.recommended;
      if (!rec) { setMsg(said.error(tr('Aucun exécutable/installateur détecté · ouvrir Catalogue › Téléchargements','No program/installer found · open Catalog › Downloads'))); return; }
      const r = await safeRpcWithin(LONG_MS, 'install_torrent_job', job.id, rec.relative || '', rec.runner || 'auto', '');
      if (r?.installing) { setTransfer(r?.job || { ...job, status: 'installing', install_progress: 0 }); setProgress(Number(r?.job?.install_progress || 0)); setMsg(said.ok(tr('Installation automatique lancée','Automatic install started'))); }
      // Keep synchronous preflight failures (notably YSI disk space) visible in the ready transfer card.
      else if (!r?.ok) { if(r?.job)setTransfer(r.job); setMsg(said.error(r?.error || tr('Échec installation','Install failed'))); }
      else if (r?.awaiting_finalize || r?.manual_finalize) setMsg(said.ok(tr('Installateur lancé · le terminer puis utiliser Finaliser dans Catalogue › Téléchargements','Installer started · finish it, then use Finalize in Catalog › Downloads')));
      else if (r?.needs_selection) setMsg(tr('Sélection manuelle nécessaire dans Catalogue › Téléchargements','Manual selection needed in Catalog › Downloads'));
      else if (r?.game) await installedNow(said.ok(tr('Installation terminée','Install complete')));
      else setMsg(said.ok(tr('Installation traitée · vérifier Catalogue › Téléchargements','Install handled · check Catalog › Downloads')));
    } catch (e) { fail(e, tr('Échec installation','Install failed')); } finally { setBusy(''); }
  };
  const finalizeInstall = async () => {
    const job = transfer;
    if (!job?.id) return;
    setBusy(tr('Finalisation…','Finalizing…')); setMsg('');
    try {
      const r = await safeRpcWithin(LONG_MS, 'finalize_torrent_job', job.id, '', '');
      if (r?.needs_selection) setMsg(tr('Sélection de l’exécutable nécessaire dans Catalogue › Téléchargements','Pick the program in Catalog › Downloads'));
      else if (r?.ok && r?.game) await installedNow(said.ok(tr('Installation finalisée','Install finalized')));
      else setMsg(said.error(r?.error || tr('Finalisation impossible','Finalize failed')));
    } catch (e) { fail(e, tr('Finalisation impossible','Finalize failed')); } finally { setBusy(''); }
  };
  const pauseTransfer = async () => {
    if (!transfer?.id) return;
    const r = await safeRpc('pause_torrent_job', transfer.id);
    setMsg(r?.ok ? said.ok(tr('Téléchargement en pause','Download paused')) : said.error(r?.error || tr('Pause impossible','Pause failed')));
  };
  const resumeTransfer = async () => {
    if (!transfer?.id) return;
    const r = await safeRpc('resume_torrent_job', transfer.id);
    setMsg(r?.ok ? said.ok(tr('Téléchargement repris','Download resumed')) : said.error(r?.error || tr('Reprise impossible','Resume failed')));
  };
  const cancelTransfer = async () => {
    if (!transfer?.id) return;
    const r = await safeRpcWithin(120000, 'cancel_torrent_job', transfer.id, true);
    if (r?.ok) { const wasInstall = transfer?.status === 'installing'; setTransfer(null); setProgress(0); setMsg(wasInstall ? said.ok(tr('Installation annulée · fichiers temporaires supprimés','Install cancelled · temporary files deleted')) : said.ok(tr('Téléchargement annulé · fichiers temporaires supprimés','Download cancelled · temporary files deleted'))); }
    else setMsg(said.error(r?.error || tr('Annulation impossible','Cancel failed')));
  };
  const confirmCancelTransfer = async () => {
    if (!transfer?.id) return;
    if (await confirmDestructive(tr('Arrêter le transfert','Stop the transfer'), TRANSFER_CANCEL_CONFIRM, STOP_TRANSFER, KEEP_TRANSFER)) await cancelTransfer();
  };
  return { continueInstall, finalizeInstall, pauseTransfer, resumeTransfer, cancelTransfer, confirmCancelTransfer };
}
