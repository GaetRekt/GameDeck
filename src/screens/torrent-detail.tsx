import type { ScreenCtx } from '../app';
import { DirectRetryControl } from '../core/directRetryControl';
import { Focusable } from '@decky/ui';
import { KEEP_TRANSFER, STOP_TRANSFER, actionableTransferError, transferSummary, transferProgress } from '../core/transferUx';
import { InstallationProgress, installationMessage } from '../core/installationProgress';
import { InstallerRuntimeChoice } from '../core/installerRuntimeChoice';
import { takeSteamFocus } from '../core/steamFocus';
import { tr } from '../core/i18n';
import { CxMessage, said } from '../ui/gd';
import { confirmDestructive } from '../core/destructiveConfirm';
import { gx } from '../core/gdLook';
export function renderTorrentDetail(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, PanelSection, PanelSectionRow, actionRpc, compat, fullscreen, goBack, header, msg, refresh, refreshCatalogCache, refreshLive, replaceView, selectedTorrentJob, setMsg, setTorrentAnalysis, st, syncCatalogShortcut, syncSteamShortcut, torrentAnalysis, torrentJobs, view } = ctx;

    const id = view.slice(8),
      j = torrentJobs.find((x: any) => x.id === id) || (selectedTorrentJob?.id === id ? selectedTorrentJob : null),
      a = torrentAnalysis || j?.analysis;
    if (!j) return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header(tr('Téléchargement','Download'))}
        <PanelSection><PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)'}}>{tr('Ce transfert n’existe plus ou vient de se terminer.','This transfer no longer exists or has just finished.')}</div></PanelSectionRow></PanelSection>
      </ControllerScreen>
    );
    const refreshAnalysis = async () => {
      const r = await actionRpc('analyze_torrent_job',[id],tr('Lecture du téléchargement','Reading the download'),120000);
      if (r?.ok) setTorrentAnalysis(r.analysis);
      setMsg(r?.ok ? said.ok(tr('Contenu analysé','Content analyzed')) : said.error(r?.error || tr('Analyse impossible','Analysis failed')));
      await refresh();
    };
    const choose = async (c: any, runner = 'auto', tool = '') => {
      // This action may remove every candidate when registration completes. Hand off
      // first, while the owned status node still belongs to Steam's navigation tree.
      if(transferEntry)takeSteamFocus(transferEntry,true);
      setMsg(tr('Installation…','Installing…'));
      const windows = String(c.kind).startsWith('windows-');
      const r =
        j?.status === 'awaiting-finalize'
          ? await actionRpc('finalize_torrent_job',[id,c.relative,c.runner],tr('Finalisation du jeu','Finishing the game'),1800000)
        : await actionRpc('install_torrent_job',[id,c.relative,windows?runner:c.runner,windows?tool:''],tr('Installation du jeu','Installing the game'),21600000);
      if (r?.needs_selection) {
        setTorrentAnalysis(r.analysis);
        setMsg(tr('Choisir l’exécutable / installateur','Choose the executable / installer'));
      } else if (r?.installing) {
        setMsg(''); // The live job owns progress and completion; no stale launch acknowledgement.
      } else if (r?.awaiting_finalize) {
        setMsg(said.ok(tr('Installateur lancé · le terminer puis appuyer sur Finaliser','Installer started · finish it, then press Finalize')));
      } else if (r?.manual_finalize) {
        setMsg(said.ok(tr('Script lancé · finalisation manuelle nécessaire','Script started · needs a manual finalize')));
      } else if (r?.ok && r?.game) {
        setMsg(said.ok(tr('Installé dans le Catalogue','Installed in the Catalog')));
        if (j?.catalog_id) {
          const cg = await actionRpc('get_catalog_entry',[j.catalog_id],tr('Catalogue','Catalog'),15000);
          if (cg) await syncCatalogShortcut(cg, true);
          await refreshCatalogCache();
        } else await syncSteamShortcut(r.game);
      } else setMsg(said.error(r?.error || tr('Échec','Failed')));
      await refresh();
    };
    let transferEntry: HTMLElement | null = null;
    return (
      <ControllerScreen onBack={view !== 'home' ? goBack : undefined} fullscreen={fullscreen}>
        {header(j?.title || 'Torrent')}
        <PanelSection title={tr('État','Status')}>
          <PanelSectionRow>
            <Focusable ref={(node:any)=>{transferEntry=node;}} data-gd-transfer-entry data-gd-store-fact="transfer-state" tabIndex={0} role="group" aria-label={tr('État du téléchargement','Download status')} onActivate={()=>{}} style={{ width: '100%' }}>
              <b>{st(j?.status)}</b>
              <div style={{ fontSize:'var(--gd-fs-meta,13px)', opacity: 0.65 }}>
                {transferSummary(j)}
              </div>
              <InstallationProgress row={j} value={transferProgress(j)} />
              {installationMessage(j)&&<div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.7}}>{installationMessage(j)}</div>}
              {j?.error && <div style={{ fontSize:'var(--gd-fs-meta,13px)', color: gx.error, marginTop: 4 }}>{actionableTransferError(j.error)}</div>}
            </Focusable>
          </PanelSectionRow>
          {/* One slot for Pause ⇄ Reprendre so the focused row survives the flip. */}
          {/* An earlier version hid the button for direct (HTTP) payloads, which could not be paused; they can now. */}
          {j?.status === 'installing' && j?.install_kind === 'inno' && <PanelSectionRow>
            <ButtonItem layout="below" description={tr('Arrête uniquement cet installeur et conserve les fichiers téléchargés, le dossier de travail et le préfixe pour diagnostic ou nouvelle tentative.','Stops only this installer and keeps the downloaded files, the work folder and the prefix for a diagnostic or a new try.')}
              onClick={async () => {
                if(transferEntry)takeSteamFocus(transferEntry,true);
                const r = await actionRpc('stop_torrent_installer', [id], tr('Arrêt de l’installeur','Stopping the installer'), 30000);
                setMsg(r?.ok ? said.ok(tr('Installeur arrêté · fichiers conservés','Installer stopped · files kept')) : said.error(r?.error || tr('Arrêt non confirmé','Stop not confirmed')));
                await refresh();
              }}>{tr('Arrêter l’installeur · conserver les fichiers','Stop the installer · keep the files')}</ButtonItem>
          </PanelSectionRow>}
          {['downloading', 'queued', 'paused'].includes(j?.status) && (
            <PanelSectionRow key="pause-resume">
              <ButtonItem
                onClick={async () => {
                  const resume = j?.status === 'paused';
                  setMsg(resume?tr('Reprise du téléchargement…','Resuming the download…'):tr('Mise en pause…','Pausing…'));
                  const r = await actionRpc(resume ? 'resume_torrent_job' : 'pause_torrent_job', [id], resume ?tr('Reprise','Resuming'):tr('Pause','Pausing'), 30000);
                  if (r?.ok === true) setMsg(''); // The live job now owns the transfer state.
                  if (r && r.ok === false && !r.rpc_error) setMsg(said.error(r.error || (resume ? tr('Reprise impossible','Resume failed') : tr('Pause impossible','Pause failed'))));
                  await refresh();
                }}
              >
                {j?.status === 'paused' ? tr('Reprendre','Resume') : 'Pause'}
              </ButtonItem>
            </PanelSectionRow>
          )}
          <DirectRetryControl key={j.id} row={j} ButtonItem={ButtonItem} actionRpc={actionRpc} refresh={refreshLive} setMsg={setMsg}
            beforeStart={()=>{if(transferEntry)takeSteamFocus(transferEntry,true);}}/>
          {j.status!=='installed'&&<PanelSectionRow>
            <ButtonItem
              onClick={async () => {
                if (!await confirmDestructive(tr('Arrêter le transfert','Stop the transfer'), tr('Arrêter ce transfert, le retirer du téléchargeur et supprimer les fichiers temporaires du Catalogue ?','Stop this transfer, remove it from the downloader and delete the Catalog’s temporary files?'),STOP_TRANSFER,KEEP_TRANSFER)) return;   // The other button kept the download, and said « Annuler »
                setMsg(tr('Arrêt du transfert…','Stopping the transfer…'));
                const r = await actionRpc('cancel_torrent_job', [id, true], tr('Annulation','Cancelling'), 120000);
                if (r && r.ok === false) { if (!r.rpc_error) setMsg(said.error(r.error || tr('Arrêt impossible','Could not stop it'))); return; }
                await refreshLive();
                replaceView('downloads');
              }}
            >
              {STOP_TRANSFER}
            </ButtonItem>
          </PanelSectionRow>}
        </PanelSection>
        {['ready', 'needs-selection', 'awaiting-finalize', 'installing'].includes(j?.status) && (
          <PanelSection title={tr('Installation','Install')}>
            {j?.status === 'installing' ? (
              <PanelSectionRow>
                <div style={{width:'100%'}}>
                  <b>{j?.install_name || j?.title || tr('Installation','Install')}</b>
                  <div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.65}}>{installationMessage(j) || tr('Extraction en cours','Extracting')}{j?.install_eta ? ` · ${tr('reste','left')} ${j.install_eta}` : ''}</div>
                </div>
              </PanelSectionRow>
            ) : (
              <PanelSectionRow>
                <ButtonItem onClick={refreshAnalysis}>{tr('Analyser le contenu','Analyze the content')}</ButtonItem>
              </PanelSectionRow>
            )}
            {j?.status === 'awaiting-finalize' && (
              <PanelSectionRow>
                <ButtonItem
                  onClick={async () => {
                    const r = await actionRpc('finalize_torrent_job',[id,'',''],tr('Finalisation du jeu','Finishing the game'),1800000);
                    if (r?.needs_selection) {
                      setTorrentAnalysis(r.analysis);
                      setMsg(tr('Choisir l’exécutable installé','Choose the installed executable'));
                    } else if (r?.ok) {
                      setMsg(said.ok(tr('Installation finalisée','Install finalized')));
                      if (r.game) {
                        if (j?.catalog_id) {
                          const cg = await actionRpc('get_catalog_entry',[j.catalog_id],tr('Catalogue','Catalog'),15000);
                          if (cg) await syncCatalogShortcut(cg, true);
                          await refreshCatalogCache();
                        } else await syncSteamShortcut(r.game);
                      }
                    } else setMsg(said.error(r?.error || tr('Échec','Failed')));
                    await refresh();
                  }}
                >
                  {tr('Finaliser après l’installateur','Finalize after the installer')}
                </ButtonItem>
              </PanelSectionRow>
            )}
            {<InstallerRuntimeChoice busy={j?.status==='installing'} retry={!!j?.error} launcher={j?.install_kind==='inno'&&j?.installer_exit_code===0&&!j?.update_mode} key={id} candidates={a?.candidates||[]} compat={compat} ButtonItem={ButtonItem} onChoose={choose}/>}
          </PanelSection>
        )}
        {msg && !j?.error && <CxMessage text={msg}/>}
      </ControllerScreen>
    );
  
}
