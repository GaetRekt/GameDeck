import { localDateTime } from './core/steamLanguage';
import {CatalogTransferMetrics} from './steamCatalogTransferMetrics';
import { useRef, useState } from 'react';
import { DialogButton } from '@decky/ui';
import { InstallationProgress, installationPercent, QUEUED_NOTE, queuedByClient } from './core/installationProgress';
import { BusyButton } from './controllerBusyButton';
import { nativePrimaryAction } from './steamCatalogNativeAction';
import { FaDownload, FaPlay, FaCog } from 'react-icons/fa';
import { gib, sourceFactRows, sourceMethodTitle, sourceTransport, steamPhase } from './steamLike';
import { actionableTransferError, heldNote, transferDiagnosticSummary } from './core/transferUx';
import { transferHeld } from './core/transferProgressState';
import { CatalogSteamContextPanel } from './steamCatalogPanels';
import { GAMEDECK_RESPONSIVE_CSS, primaryActionStyle, secondaryActionStyle, compactTextActionStyle } from './steamCatalogStyles';
import { GameDeckPlayShell } from './steamCatalogShell';
import { useNativeInstallDomBridge } from './steamCatalogNativeDom';
import { newProgramWords, repairWords } from './core/movedProgram';
import { playViaLauncher, useLauncherPlan } from './core/launcherPlay';
import { NativeManagedCompact, nativeUpdateLabel } from './steamCatalogNativeStatus';
import { installedOnText, tr, versionWords } from './core/i18n';
import { CxMessage } from './ui/gd';
import { gx } from './core/gdLook';
export function CatalogManagedView({ runtime, appId = 0, nativePlayPreserved = false }: { runtime: any; appId?: number; nativePlayPreserved?: boolean }) {
  const nativeStatusRef=useRef<HTMLSpanElement|null>(null);
  const [launchError,setLaunchError]=useState('');
  const {
    g, busy, progress, msg, transfer, capabilityBadges, minutes,
    source, releaseChoices, install, updateGame, continueInstall, finalizeInstall,
    pauseTransfer, resumeTransfer, cancelTransfer, confirmCancelTransfer, openManage, play,
  } = runtime;
  // Keep one inert marker mounted across compact/busy/transfer renders. The Steam
  // primary button itself remains the focus node; only its label/click semantics change.
  const updateLabel=nativeUpdateLabel(g,releaseChoices);
  const installState=String(g.installation_state||'');
  const installUnavailable=!!g.installed && (g.install_present===false || ['missing','degraded','offline'].includes(installState));
  const nativeAction=installUnavailable&&!transfer
    ? runtime.movedProgram?{label:newProgramWords(),run:runtime.takeNewProgram}:{label:repairWords(installState),run:openManage}
    : nativePrimaryAction(transfer,progress,{install,continueInstall,finalizeInstall,pauseTransfer,resumeTransfer});
  // A game that only starts by its launcher — Steam's own « Jouer » runs that launcher's shortcut.
  const {plays,through}=useLauncherPlan(g),viaLauncher=!!through&&!!g.installed&&!installUnavailable&&!transfer;
  const primaryAction=viaLauncher?{label:tr('Jouer','Play'),run:()=>setLaunchError(playViaLauncher(through!))}:nativeAction;
  const nativeOwnsPrimary=nativePlayPreserved&&(!g.installed||installUnavailable)||(nativePlayPreserved&&viaLauncher);
  useNativeInstallDomBridge(appId,nativeOwnsPrimary,!!busy,primaryAction.run,nativeStatusRef,primaryAction.label);
  const nativeMarker=nativeOwnsPrimary?<span ref={nativeStatusRef} aria-hidden="true" data-gamedeck-native-primary-status="1" data-gamedeck-appid={appId} data-gd-play-through={viaLauncher?through!.pair:undefined} style={{position:'absolute',width:1,height:1,opacity:0,pointerEvents:'none'}}>{primaryAction.label}</span>:null;
  const sourceFacts=source?[g.installed||sourceTransport(source)!=='unknown'?sourceMethodTitle(source):'',...sourceFactRows(source).filter((x:any)=>['source','version','size','date','content','languages'].includes(x.key)).map((x:any)=>x.value)].filter(Boolean).slice(0,7):[];
  // An installed game stays in the compact layout for its whole life on the Steam
  // page (idle, busy, update transfer). Swapping to the detailed panel while busy used to
  // unmount the very button the controller had just pressed.
  // Once Steam owns the native Play row, keep the whole GameDeck lifecycle in
  // the compact native layout. Falling back to the legacy detailed shell only while an
  // uninstalled game was downloading produced the huge empty/black app-details block
  // on screen: Play stayed at the top while GameDeck facts/actions were stretched far
  // below it. NativeManagedCompact already handles queued/downloading/installing/ready.
  if(nativePlayPreserved)return <>{nativeMarker}<NativeManagedCompact g={g} source={source} releaseChoices={releaseChoices} installState={installState} installUnavailable={installUnavailable} appId={appId} busy={busy} msg={msg} launchError={viaLauncher ? launchError : ''} launcherPlays={plays} nativeLauncher={viaLauncher ? through : null} transfer={transfer} progress={progress} actions={runtime}/></>;
  return <>
    {nativeMarker}
    <style>{GAMEDECK_RESPONSIVE_CSS}</style>
    <div className="gd-managed-details-root">
      <GameDeckPlayShell autoFocus={false}>
        <div className="gd-header-row">
          <div style={{minWidth:0}}>
            <div className="gd-subline">
              {versionWords(g.installed_version) ? `Version ${versionWords(g.installed_version)}` : g.installed && installedOnText((g as any).installed_at) ? installedOnText((g as any).installed_at) : (g.adopted_shortcut ? tr('Version locale inconnue','Unknown local version') : tr('Prêt à installer','Ready to install'))}
              {!!updateLabel && g.update_version ? tr(` · dernière détectée ${g.update_version}`,` · latest found ${g.update_version}`) : ''}{releaseChoices.length > 1 ? ` · ${releaseChoices.length} versions` : ''}
            </div>
            {(minutes > 0 || Number(g.last_played || 0) > 0) && <div className="gd-subline" style={{opacity:.7}}>
              {minutes > 0 ? tr('Temps de jeu : ','Play time: ')+(minutes >= 120 ? (minutes / 60).toFixed(1).replace('.', tr(',', '.')) + ' h' : minutes + ' min') : ''}
              {Number(g.last_played || 0) > 0 ? `${minutes > 0 ? ' · ' : ''}${tr('Dernière session : ','Last session: ')}${localDateTime(g.last_played, true)}` : ''}
            </div>}
          </div>
          <span className="gd-state-pill">{installUnavailable ? (installState==='offline'?tr('Stockage hors ligne','Storage offline'):installState==='degraded'?tr('Installation à vérifier','Install to check'):tr('Installation introuvable','Install not found')) : g.update_available ? tr('Mise à jour disponible','Update available') : g.update_unknown_version ? tr('Version disponible · version locale inconnue','Version available · unknown local version') : g.installed ? (installState==='degraded'?tr('Installation à vérifier','Install to check'):tr('Installé','Installed')) : (!g.installed && source?.size_bytes ? gib(source.size_bytes) : tr('Non installé','Not installed'))}</span>
        </div>
        {!!sourceFacts.length && <div className="gd-source-facts">{sourceFacts.map((x:string,i:number)=><span key={`${i}:${x}`} className={i===0?'gd-source-fact gd-source-method':'gd-source-fact'}>{x}</span>)}</div>}
        {!!capabilityBadges.length && <div style={{display:'flex',gap:6,flexWrap:'wrap',marginTop:5}}>
          {capabilityBadges.map((x:string) => <span key={x} data-gd-pill style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',fontWeight:700,padding:'3px 7px',borderRadius:999,background:`color-mix(in srgb,${gx.accent} 16%,transparent)`,border:`1px solid color-mix(in srgb,${gx.accent} 32%,transparent)`}}>{x}</span>)}
        </div>}
        {(busy || transfer) && <>
          <div className="gd-transfer-title">{busy || (transfer ? `${steamPhase(transfer).label}${['ready','awaiting-finalize','installer-launched','paused'].includes(String(transfer.status||'')) ? '' : ' · ' + installationPercent(transfer,progress)}` : '')}</div>
          {transfer && !transferHeld(transfer) && <CatalogTransferMetrics transfer={transfer}/>}
          <InstallationProgress row={transfer} value={progress} />
          {transferHeld(transfer)?<div data-gd-transfer-held style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',opacity:.75}}>{heldNote(transferHeld(transfer) as any)}</div>:null}
          {transfer && transfer.status !== 'installing' && Number(transfer.dlspeed||0)===0 && queuedByClient(transfer.state) && <div data-gd-client-queue style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',opacity:.65}}>{QUEUED_NOTE}</div>}
          {transfer && transfer.status !== 'installing' && Number(transfer.dlspeed||0)===0 && ['stalledDL','metaDL'].includes(String(transfer.state||'')) && <div style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',opacity:.65}}>{tr('Pas encore de débit : le téléchargement cherche des sources.','No speed yet: the download is looking for sources.')}</div>}
          {transfer && !['installing','paused'].includes(String(transfer.status||'')) && !queuedByClient(transfer.state) && Number(transfer.dlspeed||0)===0 && Number(transfer.last_progress_at||0)>0 && (Date.now()/1000-Number(transfer.last_progress_at))>120 && <div style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',opacity:.65}}>{tr('Aucune progression depuis ~','No progress for ~')}{Math.ceil((Date.now()/1000-Number(transfer.last_progress_at))/60)} min.</div>}
          {transfer && ['queued','downloading','paused','installing'].includes(String(transfer.status||'')) && <div className="gd-action-row gd-transfer-actions" data-gamedeck-linear-actions="1" style={{marginTop:6}}>
            {(transfer.status==='paused' ? <DialogButton className="gd-secondary-action" style={secondaryActionStyle} onClick={resumeTransfer}>{tr('Reprendre','Resume')}</DialogButton> : transfer.status!=='installing' && <DialogButton className="gd-secondary-action" style={secondaryActionStyle} onClick={pauseTransfer}>Pause</DialogButton>)}
            <DialogButton className="gd-secondary-action gd-danger-action" style={secondaryActionStyle} onClick={confirmCancelTransfer||cancelTransfer}>{transfer.status==='installing'?tr('Annuler l’installation','Cancel the install'):tr('Annuler','Cancel')}</DialogButton>
          </div>}
          {transfer && ['error','failed','torrent-error'].includes(String(transfer.status||'')) && <>
            <div className="gd-native-transfer-error-text">{actionableTransferError(transfer.error||transfer.install_message||tr('Échec du transfert','Transfer failed'))}</div>{transferDiagnosticSummary(transfer)&&<div className="gd-native-transfer-diagnostic">{transferDiagnosticSummary(transfer)}</div>}
            {!nativePlayPreserved && <BusyButton className="gd-primary-action" style={primaryActionStyle} busy={!!busy} onClick={install}><FaDownload /> {tr('Réessayer','Retry')}</BusyButton>}
          </>}
          {['ready','needs-selection'].includes(String(transfer?.status||'')) && <div className="gd-action-row gd-transfer-step-actions" data-gamedeck-linear-actions="1"><BusyButton className="gd-primary-action" style={primaryActionStyle} busy={!!busy} onClick={continueInstall}><FaDownload /> {tr('Continuer l’installation','Continue the install')}</BusyButton></div>}
          {transfer?.status === 'awaiting-finalize' && <div className="gd-action-row gd-transfer-step-actions" data-gamedeck-linear-actions="1"><BusyButton className="gd-primary-action" style={primaryActionStyle} busy={!!busy} onClick={finalizeInstall}><FaDownload /> {tr('Finaliser l’installation','Finalize the install')}</BusyButton></div>}
          {transfer?.status === 'installer-launched' && <div style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',opacity:.65}}>{tr('Installateur/script lancé · finaliser depuis Catalogue › Téléchargements si nécessaire.','Installer/script started · finalize from Catalog › Downloads if needed.')}</div>}
        </>}
        {!transfer && <div style={{ marginTop: 4 }}>
          {g.installed ? <div className="gd-action-row gd-installed-actions" data-gamedeck-linear-actions="1">
            {installUnavailable ? <BusyButton className="gd-primary-action" style={primaryActionStyle} onClick={openManage} busy={!!busy}><FaCog /> {repairWords(installState)}</BusyButton> : <>
              {!!updateLabel && <BusyButton className="gd-primary-action" style={primaryActionStyle} onClick={updateGame} busy={!!busy}><FaDownload /> {releaseChoices.length > 1 ? tr(`Choisir une version · ${releaseChoices.length}`,`Choose a version · ${releaseChoices.length}`) : (g.update_unknown_version ? tr('Appliquer la version','Apply the version') : tr('Mettre à jour','Update'))}{releaseChoices.length <= 1 && g.update_version ? ` · ${g.update_version}` : ''}</BusyButton>}
              <DialogButton className={!!updateLabel ? 'gd-secondary-action' : 'gd-primary-action'} style={!!updateLabel ? compactTextActionStyle : primaryActionStyle} onOKActionDescription={tr('Jouer','Play')} onClick={() => play(false)}><FaPlay /> {tr('Jouer','Play')}</DialogButton>
            </>}
            <BusyButton className="gd-secondary-action" style={secondaryActionStyle} aria-label={tr('Gérer','Manage')} onClick={openManage} busy={!!busy}><FaCog /> {tr('Options du Catalogue','Catalog options')}</BusyButton>
          </div> : <div className="gd-action-row" data-gamedeck-linear-actions="1"><BusyButton className="gd-primary-action" style={primaryActionStyle} onClick={install} busy={!!busy}><FaDownload /> {busy ? busy : tr('Installer','Install')}</BusyButton><BusyButton className="gd-secondary-action" style={secondaryActionStyle} aria-label={tr('Gérer','Manage')} onClick={openManage} busy={!!busy}><FaCog /> {tr('Options du Catalogue','Catalog options')}</BusyButton></div>}
        </div>}
        {msg && transfer?.status!=='installing' && <div className="gd-message"><CxMessage text={msg} style={{marginTop:0}}/></div>}
      </GameDeckPlayShell>
      <CatalogSteamContextPanel g={g}/>
    </div>
  </>;
}
