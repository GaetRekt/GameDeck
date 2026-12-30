import type { ScreenCtx } from '../app';
import { actionableTransferError, transferPrimaryLabel, transferProgress, transferSummary, KEEP_TRANSFER, STOP_TRANSFER, TRANSFER_CANCEL_CONFIRM } from '../core/transferUx';
import { StoreDownloads } from '../core/storeDownloads';
import { storeTransfers } from '../core/storeDownloadsModel';
import { InstallationProgress, installationMessage } from '../core/installationProgress';
import { tr } from '../core/i18n';
import { gdFont, said } from '../ui/gd';
import { Focusable } from '@decky/ui';
import { linearRowButton } from '../controllerLinearNav';
import { FaUsb } from 'react-icons/fa';
import { LOCAL_FILE_HINT, LOCAL_FILE_LABEL, openLocalFileInstall } from '../core/localFileInstall';
import { confirmDestructive } from '../core/destructiveConfirm';
import { playCatalogGame } from '../core/catalogPlay';
import { PlaySettingsButton } from '../core/playSettings';

/** « Jouer » of the moment that ends a transfer: the game's catalogue entry, then its Steam shortcut or GameDeck's launch. */
export async function playInstalledGame(ctx: Pick<ScreenCtx, 'actionRpc' | 'setMsg' | 'runSteamShortcut'>, row: any) {
  const { actionRpc, setMsg } = ctx;
  const entry = row?.catalog_id ? await actionRpc('get_catalog_entry', [String(row.catalog_id)], tr('Fiche du jeu','Game details'), 15000).catch(() => null)
    : await actionRpc('get_game', [row?.installed_game_id], tr('Jeu local','Local game'), 10000).then((game: any) => game?.id && { ...game, id: '', installed: true, installed_game_id: game.id }).catch(() => null);
  if (!entry?.id && !entry?.installed_game_id) { setMsg(said.error(tr('Le jeu installé est introuvable dans le Catalogue.','The installed game is not in the Catalog.'))); return; }
  const r = await playCatalogGame(entry, { actionRpc, runSteamShortcut: ctx.runSteamShortcut });
  setMsg(r.ok ? said.ok(r.text) : said.error(r.text));
}

let openTurn = 0;  // The latest transfer opened from this screen: a late analysis of an earlier one is dropped.
export function renderDownloads(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, FaDownload, PanelSection, PanelSectionRow, actionRpc, downloads, fullscreen, goBack, header, qm, refreshLive, setMsg, setSelectedTorrentJob, setTorrentAnalysis, setView, settings, torrentJobs } = ctx;
  const transfers = storeTransfers(downloads, torrentJobs);
  const directRows = transfers.filter(item => item.kind === 'direct').map(item => item.row);
  const jobRows = transfers.filter(item => item.kind === 'job').map(item => item.row);
  const cancelDownload = async (x: any, ask = false) => {
    if (ask && !(await confirmDestructive(tr('Arrêter le téléchargement','Stop the download'), `${x.title || tr('Ce téléchargement','This download')} · ${TRANSFER_CANCEL_CONFIRM}`, STOP_TRANSFER, KEEP_TRANSFER))) return false;
    setMsg(tr(`Arrêt de ${x.title || 'ce téléchargement'}…`,`Stopping ${x.title || 'this download'}…`));
    const r = await actionRpc('cancel_download', [x.id], tr('Arrêt','Stopping'), 30000);
    if (r && r.ok === false && !r.rpc_error) setMsg(said.error(actionableTransferError(r.error || tr('Arrêt impossible','Could not stop it'))));
    else if(r?.ok)setMsg(said.ok(tr('Arrêt demandé','Stop requested')));
    await refreshLive();
    return r?.ok === true;
  };
  const cancelJob = async (x: any) => {
    if (!(await confirmDestructive(tr('Arrêter le transfert','Stop the transfer'), `${x.title || tr('Ce transfert','This transfer')} · ${TRANSFER_CANCEL_CONFIRM}`, STOP_TRANSFER, KEEP_TRANSFER))) return false;
    const r = await actionRpc('cancel_torrent_job', [x.id, true], tr('Arrêt','Stopping'), 30000);
    setMsg(r?.ok ? said.ok(tr('Arrêt demandé','Stop requested')) : said.error(actionableTransferError(r?.error || tr('Arrêt impossible','Could not stop it'))));
    await refreshLive();
    return r?.ok === true;
  };
  /** Y on a transfer: paused, or going on again — without its page. */
  const pauseJob = async (x: any) => {
    const resume = x?.status === 'paused';
    const r = await actionRpc(resume ? 'resume_torrent_job' : 'pause_torrent_job', [x.id], resume ? tr('Reprise','Resuming') : tr('Pause','Pausing'), 30000);
    if (r && r.ok === false && !r.rpc_error) setMsg(said.error(r.error || (resume ? tr('Reprise impossible','Resume failed') : tr('Pause impossible','Pause failed'))));
    await refreshLive();
  };
  const playInstalled = (row: any) => playInstalledGame(ctx, row);
  const openJob = async (x: any) => {
    // The sheet first, with what is already known: the analysis of a large payload can take two minutes, during
    // which nothing used to be shown. Its result fills the sheet in when it comes —
    // unless another transfer was opened meanwhile.
    const mine = ++openTurn;
    setSelectedTorrentJob(x);
    setTorrentAnalysis(x.analysis || null);
    setView('torrent:' + x.id);
    const a = await actionRpc('analyze_torrent_job', [x.id], tr('Analyse','Reading'), 120000);
    if (mine === openTurn && a?.ok) setTorrentAnalysis(a.analysis);
  };
return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen} actionHint="Voir / continuer" secondaryHint="Annuler">
        {!fullscreen && header(tr('Téléchargements','Downloads'))}
        {!fullscreen && qm && !qm.managed && !settings.qbittorrent?.username && (
          <PanelSection>
            <PanelSectionRow>
              <ButtonItem layout="below" description={tr("Pour les sources qui passent par les torrents · installé en un appui","For the sources that use torrents · installed in one press")} onClick={() => setView('qbit')}>
                <FaDownload /> {tr('Installer le téléchargeur','Install the downloader')}
              </ButtonItem>
            </PanelSectionRow>
          </PanelSection>
        )}
        {fullscreen ? <StoreDownloads ready={ctx.transfersReady !== false} items={transfers} finished={(torrentJobs || []).filter((x: any) => x?.status === 'installed')} play={playInstalled}
          open={item => item.kind === 'job' ? void openJob(item.row) : setView('operations')}
          cancel={item => item.kind === 'job' ? cancelJob(item.row) : cancelDownload(item.row, true)}
          pause={item => pauseJob(item.row)}
          browse={() => setView('catalog-alternative')} /> : <PanelSection>
          {!transfers.length && (
              <PanelSectionRow>{tr('Aucun transfert du Catalogue actif.','No active Catalog transfers.')}</PanelSectionRow>
            )}
          {directRows.map((x: any) => (
            <PanelSectionRow key={x.id}>
              <ButtonItem
                layout="below"
                description={`${transferSummary(x)}${x.error ? ` · ${actionableTransferError(x.error)}` : ''}`}
                onSecondaryButton={() => void cancelDownload(x, true)} onSecondaryActionDescription={STOP_TRANSFER}
                onClick={() => setView('operations')}
              >
                <div style={{width:'100%'}}>
                  <b>{x.title || x.id}</b>
                  <div style={{fontSize:gdFont.meta,opacity:.68,marginTop:2}}>{transferPrimaryLabel(x)}</div>
                  <InstallationProgress row={x} value={transferProgress(x)} />
                </div>
              </ButtonItem>
            </PanelSectionRow>
          ))}
          {jobRows
            .filter((x: any) => !['installed', 'cancelled'].includes(x.status))
            .map((x: any) => (
              <PanelSectionRow key={x.id}>
                <ButtonItem layout="below"
                  onSecondaryButton={() => void cancelJob(x)} onSecondaryActionDescription={STOP_TRANSFER}
                  description={`${transferSummary(x)}${x.error ? ` · ${actionableTransferError(x.error)}` : ''}`}
                  onClick={() => void openJob(x)}
                >
                  <div style={{width:'100%'}}><b>{x.title || 'Torrent'}</b>
                    <div style={{fontSize:gdFont.meta,opacity:.8,marginTop:4}}>{installationMessage(x) || transferPrimaryLabel(x)}</div>
                    <InstallationProgress row={x} value={transferProgress(x)} />
                  </div>
                </ButtonItem>
              </PanelSectionRow>
            ))}
        </PanelSection>}
        {/* After the transfers, so the first control the rubric gives the focus to stays a transfer */}
        {/* Full screen, the screen's button (the kit's) with what it does under it; in the panel, Steam's row */}
        {fullscreen && ctx.DialogButton ? <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 8, marginTop: 24 }}>
          <Focusable flow-children="row" onButtonDown={linearRowButton} style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-start', gap: 16 }}><PlaySettingsButton settings={settings} persistSetting={ctx.persistSetting} />
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 8 }}><ctx.DialogButton data-gd-local-file-install onClick={() => void openLocalFileInstall(ctx)}><FaUsb /> {LOCAL_FILE_LABEL}</ctx.DialogButton>
              <span style={{ fontSize: gdFont.meta, opacity: .74 }}>{LOCAL_FILE_HINT}</span></div></Focusable>
          {qm && !qm.managed && !settings.qbittorrent?.username && <p style={{ margin: '12px 0 0', fontSize: gdFont.meta, opacity: .74 }}>{tr('Certaines sources passent par les torrents : installer le téléchargeur dans Paramètres › Téléchargements.','Some sources use torrents: install the downloader in Settings › Downloads.')}</p>}</div> : <PanelSection>
          <PanelSectionRow>
            <ButtonItem layout="below" data-gd-local-file-install description={<span style={{ fontSize: gdFont.meta }}>{LOCAL_FILE_HINT}</span>}   /* The screen's meta size, 16 px full screen */ onClick={() => void openLocalFileInstall(ctx)}>
              <FaUsb /> {LOCAL_FILE_LABEL}
            </ButtonItem>
          </PanelSectionRow>
        </PanelSection>}
      </ControllerScreen>
    );
}
