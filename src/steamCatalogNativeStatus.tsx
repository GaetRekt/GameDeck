import { U, num } from './core/sizeUnits';
import { FaDownload, FaPause, FaPlay, FaWrench, FaClock, FaHdd, FaUsers, FaExclamationTriangle } from 'react-icons/fa';
import { BusyButton } from './controllerBusyButton';
import { GAMEDECK_RESPONSIVE_CSS, primaryActionStyle, secondaryActionStyle } from './steamCatalogStyles';
import { gib, sourceMethodTitle, sourceTransport, steamPhase } from './steamLike';
import { CatalogSteamContextPanel } from './steamCatalogPanels';
import { useRef, useState } from 'react';
import { comparableReleaseVersions, compareReleaseVersions } from './steamLikeVersion';
import { InstallationProgress, installationPercent, installationMessage, QUEUED_CHIP, queuedByClient } from './core/installationProgress';
import { NativeGameHeading } from './steamCatalogNativeHeading';
import { NativePlayCompanionPortal } from './steamCatalogNativeCompanion';
import { useGameDeckPageNav } from './steamCatalogPageNav';
import { playViaLauncher, useLauncherOffers, type LauncherPlay } from './core/launcherPlay'; import { openOnlinePrepare } from './core/onlinePrepare';
import { useKeyboardProfile } from './core/gameKeyboardProfile';
import { newProgramWords, repairWords } from './core/movedProgram';
import { transferHeld } from './core/transferProgressState';
import { STOP_TRANSFER, KEEP_TRANSFER, heldNote, actionableTransferError, transferDiagnosticSummary, formatTransferSpeed, formatTransferEta, extractionWorkLabel, installerActivityLabel, transferPayloadBytes, TRANSFER_CANCEL_CONFIRM } from './core/transferUx';
import { installedOnText, tr, versionWords } from './core/i18n';
import { CxMessage, toneOf } from './ui/gd';
import { confirmDestructive } from './core/destructiveConfirm';

/** Label of the GameDeck update action for an installed game, or '' when none applies. */
/** GameDeck's options wear the Store's « G », not a second gear beside Steam's own
 * (two identical gears opened two different menus). */
const GdMark=()=><b aria-hidden="true" data-gd-mark style={{display:'inline-grid',placeItems:'center',width:24,height:24,boxSizing:'border-box',border:'1.5px solid currentColor',borderRadius:6,fontSize:16,fontWeight:700,lineHeight:1,flex:'0 0 auto'}}>G</b>;   // 16 px, the charter's floor
export function nativeUpdateLabel(g:any,releaseChoices:any[]):string{
  if(!g?.installed||!(g.update_available||g.update_unknown_version))return '';
  if(g.installed_version&&g.update_version&&(!comparableReleaseVersions(g.update_version,g.installed_version)||compareReleaseVersions(g.update_version,g.installed_version)<=0))return '';
  if(releaseChoices.length>1)return tr('Mettre à jour','Update');
  if(g.update_unknown_version)return tr('Appliquer la version','Apply the version')+(g.update_version?` · ${g.update_version}`:'');
  return tr('Mettre à jour','Update')+(g.update_version?` · ${g.update_version}`:'');
}

/**
 * Installed game on Steam's own app-details page.
 *
 * Steam keeps its native Jouer button; GameDeck adds exactly ONE linear action
 * row right below it (same placement as the adoption row):
 * ↓ from Jouer lands on the update action (or on Gérer), ← / → moves inside the row.
 * Formerly this strip was text only, so an available update — notably for an adopted
 * library game — had no reachable button anywhere on the Steam page.
 *
 * The row keeps the same keyed buttons while an action runs or a transfer starts, so the
 * focused node is never unmounted under the controller (no focus jump).
 */
export function NativeManagedCompact({g,source,releaseChoices,installState,installUnavailable,appId,busy,msg,launchError,launcherPlays = [],nativeLauncher,transfer,progress,actions}:any){
  const releaseCount=Math.max(Number(g.source_count||0),Array.isArray(g.sources)?g.sources.length:0,releaseChoices.length);
  const nativeState=installUnavailable?(installState==='offline'?tr('Stockage hors ligne','Storage offline'):actions?.movedProgram?tr('Le programme du jeu a changé de dossier','The game’s program is in another folder'):tr('Installation à vérifier','Install to check')):g.installed?tr('Installé','Installed'):tr('Non installé','Not installed');
  // Metadata belongs near Play and in Information. Keep this strip only for
  // installation actions, unavailable storage or an operation in progress.
  const shownVersion=versionWords(g.installed_version);   // « From 16.8 GB » in a version's place is not one
  const several=(g as any).installed_splitdeck_many?tr('à plusieurs','more than two'):tr('à deux','two');
  const nativeMeta=[(g.installed&&g.installed_account==='epic'?((g as any).installed_splitdeck_eos?tr(`multijoueur en ligne par Epic · ${several} sur cette console : possible avec SplitDeck`,`online multiplayer through Epic · ${several} on this console: possible with SplitDeck`):tr('multijoueur par une connexion Epic','multiplayer through an Epic sign-in')):g.installed&&g.installed_account==='steam'?tr('édition sans correctif : le jeu demande Steam','edition without its fix: the game asks for Steam'):g.installed&&g.installed_account==='xbox'?tr('édition Microsoft Store : multijoueur par le réseau Xbox officiel, compte Microsoft requis','Microsoft Store edition: multiplayer through the official Xbox network, a Microsoft account needed'):''),(g.installed&&(g as any).installed_edition==='gog'?((g as any).installed_edition_solo?tr('édition GOG','GOG edition'):tr('édition GOG : multijoueur par GOG Galaxy, pas par Steam','GOG edition: multiplayer through GOG Galaxy, not Steam')):''),(g.installed&&(g as any).installed_edition==='microsoft-store'&&g.installed_account!=='xbox'?tr('édition Microsoft Store : ne démarre que par le Microsoft Store','Microsoft Store edition: starts only through the Microsoft Store'):''),(g.installed&&(g as any).installed_splitdeck_photon?tr(`peut se jouer ${several} avec SplitDeck (serveur Photon local)`,`can be played by ${several} on this console with SplitDeck (local Photon server)`):''),(g.installed&&!(g as any).installed_splitdeck_photon&&(g as any).installed_splitdeck_two?tr(`peut se jouer ${several} avec SplitDeck`,`can be played by ${several} on this console with SplitDeck`):''),(!shownVersion&&(g.adopted_shortcut||g.steam_native_link)&&g.installed?tr('version locale inconnue','unknown local version'):''),releaseCount?`${releaseCount} version${releaseCount>1?'s':''}`:'',source&&(g.installed||sourceTransport(source)!=='unknown')?sourceMethodTitle(source):''].filter(Boolean).join(' · ');  // No « Unknown method » for a game with nothing installed
  const updateLabel=installUnavailable?'':nativeUpdateLabel(g,releaseChoices);
  const status=String(transfer?.status||'');
  const transferHasError=!!String(transfer?.error||'').trim();
  const pct=Math.max(0,Math.min(100,Number(progress||0))),heldBy=transferHeld(transfer);
  const transferText=transfer?`${steamPhase(transfer).label}${['ready','awaiting-finalize','installer-launched','paused'].includes(status)?'':` · ${installationPercent(transfer,pct)}`}`:'';
  const a=actions||{};
  const launcherOffers=useLauncherOffers(g,launcherPlays);
  const [launcherSaid,setLauncherSaid]=useState('');  // why a press started nothing — said in the row's own message line, never a toast
  const launcherActions=transfer || installUnavailable ? [] : [
    ...(launcherPlays as LauncherPlay[]).filter((play) => play.appId !== nativeLauncher?.appId).map((play) => ({
      label: tr(`Jouer via ${play.name}`, `Play via ${play.name}`),
      onSelected: () => setLauncherSaid(playViaLauncher(play)),
    })),
    ...launcherOffers.map((offer) => ({
      label: tr(`Préparer les parties en ligne · ${offer.name}`, `Prepare online play · ${offer.name}`),   // A guided window, once, with the user
      onSelected: () => setLauncherSaid(openOnlinePrepare(offer, g)),
    })),
  ];
  const openManage = (event: any) => a.openManage?.(event, launcherActions);
  const keyboardSaid=useKeyboardProfile(g,appId,!transfer&&!busy);  // A game that does not read a gamepad gets Steam's keyboard-and-mouse layout, once
  // ↑/↓ across the GameDeck row follow what is drawn (video); Steam's own
  // navigation runs whenever no drawn neighbour accepts the focus.
  const rootRef=useRef<HTMLDivElement|null>(null);
  useGameDeckPageNav(rootRef);
  const transferRootClass=transfer?' gd-managed-native-transfer-live':'';
  const cancellable=!!transfer&&['queued','downloading','paused','installing'].includes(status);
  // Once uninstall_catalog cleared the managed installation, Steam keeps its
  // native Installer action but the companion must stop advertising stale management
  // controls. A transfer remains manageable while active, and degraded installed games
  // keep the repair/options path.
  const showManage=!!a.openManage && (!!g.installed || !!transfer || installUnavailable);
  const legend:any={...(showManage?{onMenuButton:(e:any)=>{if(!busy)openManage(e);},onMenuActionDescription:tr('Options du Catalogue','Catalog options')}:{}),
    ...(cancellable?{onSecondaryButton:async()=>{if(!busy&&await confirmDestructive(tr('Arrêter le transfert','Stop the transfer'),TRANSFER_CANCEL_CONFIRM,STOP_TRANSFER, KEEP_TRANSFER))a.cancelTransfer?.();},onSecondaryActionDescription:STOP_TRANSFER}:{})};

  // The primary GameDeck action is visually part of Steam's Play row.  It keeps
  // one stable keyed node for the complete update lifecycle so pressing A never destroys
  // the controller focus node: Update → Pause/Reprendre → Appliquer → Installation → Finaliser.
  let primarySpec:any=null;
  if(transfer){
    const failed=['error','failed','torrent-error'].includes(status);
    if(failed)primarySpec={label:<><FaDownload/> {tr('Réessayer','Retry')}</>,run:g.installed?a.updateGame:a.install};
    else if(status==='paused')primarySpec={label:<><FaPlay/> {tr('Reprendre','Resume')}</>,run:a.resumeTransfer};  // Direct downloads too
    else if(['queued','downloading'].includes(status))primarySpec={label:<><FaPause/> Pause</>,run:a.pauseTransfer};
    else if(['ready','needs-selection'].includes(status))primarySpec={label:<><FaWrench/> {transferHasError||Number(transfer?.room_need)>0?tr('Réessayer l’installation','Retry the install'):(g.installed?tr('Appliquer la mise à jour','Apply the update'):tr('Continuer l’installation','Continue the install'))}</>,run:a.continueInstall};
    else if(status==='awaiting-finalize')primarySpec={label:<><FaWrench/> {tr('Finaliser','Finalize')}</>,run:a.finalizeInstall};
    else if(status==='installing')primarySpec={label:<><FaWrench/> {tr('Installation…','Installing…')}</>,run:null};
    else if(status==='installer-launched')primarySpec={label:<><FaWrench/> {tr('Installateur lancé','Installer started')}</>,run:null};
    else primarySpec={label:<><FaDownload/> {steamPhase(transfer).label}</>,run:null};
  }else if(installUnavailable&&a.movedProgram)primarySpec={label:<><FaPlay/> {newProgramWords()}</>,run:a.takeNewProgram};
  else if(installUnavailable)primarySpec={label:<><FaWrench/> {repairWords(installState)}</>,run:a.openManage};
  else if(updateLabel)primarySpec={label:<><FaDownload/> {updateLabel}</>,run:a.updateGame};
  else if(g.installed_account==='steam'&&releaseCount>1&&a.updateGame)primarySpec={label:<><FaDownload/> {tr('Choisir une autre source','Choose another source')}</>,run:a.updateGame};  // The version chooser, with this edition's fix missing

  // Never place two GameDeck buttons in Steam's native Play row. On a console
  // SteamUI compressed the two portal children into overlapping geometry (diagnostic:
  // Reprendre @372..540 and Options @434..603). Uninstalled games already own Steam's
  // native primary button through useNativeInstallDomBridge, so only Options may appear
  // beside it. Installed games use one primary companion; Options stays on the Menu key.
  // If the recorded installation is missing/offline, GameDeck owns Steam's native
  // primary button as Repair/Reconnect. Do not render a second repair action beside it.
  const companionPrimarySpec=g.installed&&!installUnavailable?primarySpec:null;
  const showVisibleOptions=showManage&&!companionPrimarySpec&&!transfer&&!installUnavailable;

  const speed=Number(transfer?.dlspeed||0);
  const ETA=Number(transfer?.eta||0);
  const {done:downloaded,total:size}=transferPayloadBytes(transfer);
  const installProgress=status==='installing';
  const installEta=transfer?(String(transfer.install_eta||'').trim()||formatTransferEta(transfer.install_eta_seconds)):'';
  const transferFailed=['error','failed','torrent-error'].includes(status)||transferHasError;
  const directTransfer=!!transfer&&(transfer?.type==='direct'||transfer?.kind==='direct'||transfer?.kind==='http');
  const transportLabel=installProgress?'GameDeck':directTransfer?(transfer?.transport_fallback==='urllib'?tr('Téléchargement direct','Direct download'):'Direct · aria2'):'Torrent · qBittorrent';
  const errorText=transferFailed?actionableTransferError(transfer?.error||transfer?.install_message||tr('Échec du transfert','Transfer failed')):'';
  const diagnosticText=transferFailed?transferDiagnosticSummary(transfer):'';
  const stalledMinutes=!transferFailed&&!installProgress&&speed===0&&!queuedByClient(transfer?.state)&&Number(transfer?.last_progress_at||0)>0?(Date.now()/1000-Number(transfer.last_progress_at))/60:0;
  return <>
    <style>{GAMEDECK_RESPONSIVE_CSS}</style>
    <div ref={rootRef} className={`gd-managed-details-root gd-managed-native-compact${transferRootClass}`}>
      {(g.installed||companionPrimarySpec||showVisibleOptions)&&<NativePlayCompanionPortal appId={appId}>
        <div className="gd-native-play-companion-row" data-gamedeck-native-companion-row="1"><NativeGameHeading title={g.title} installed={!!g.installed} version={g.installed_version} account={g.installed_account}/>
          {companionPrimarySpec&&<div className="gd-native-play-companion-stack" data-gamedeck-native-companion-stack="1">
          <BusyButton {...legend} key="primary" data-gamedeck-native-companion-action="1" className="gd-primary-action gd-native-update-action gd-native-play-companion-action" style={primaryActionStyle} busy={!!busy||!companionPrimarySpec.run} onClick={companionPrimarySpec.run||undefined}>
            {companionPrimarySpec.label}{transfer&&['queued','downloading','paused','installing'].includes(status)?<span className="gd-native-companion-percent">{installationPercent(transfer,pct,0)}</span>:null}
          </BusyButton>
          {transfer&&['queued','downloading','paused','installing'].includes(status)?<div className="gd-native-companion-progress" aria-hidden="true"><InstallationProgress row={transfer} value={pct}/></div>:null}
        </div>}
          {showVisibleOptions&&<BusyButton {...legend} key="options" data-gamedeck-native-companion-action="1" data-gamedeck-native-options-action="1" className="gd-secondary-action gd-native-options-action gd-native-options-icon-action gd-native-play-companion-action" style={secondaryActionStyle} aria-label={tr('Options du Catalogue','Catalog options')} busy={!!busy} onClick={openManage}><GdMark/></BusyButton>}
        </div>
      </NativePlayCompanionPortal>}
      {showManage&&companionPrimarySpec&&!transfer&&<div className="gd-native-transfer-actions" data-gamedeck-linear-actions="1">
        <BusyButton {...legend} className="gd-secondary-action gd-native-transfer-mini-action" style={secondaryActionStyle} busy={!!busy} onClick={openManage}><GdMark/> {tr('Options du Catalogue','Catalog options')}</BusyButton>
      </div>}
      {transfer&&<div className={`gd-native-transfer-card${transferFailed?' gd-native-transfer-error':''}`} data-gamedeck-native-transfer-progress="1" data-transfer-kind={directTransfer?'direct':'torrent'} data-transfer-state={status}>
        <div className="gd-native-transfer-head">
          <div className="gd-native-transfer-heading">
            <span className="gd-native-transfer-kicker">{installProgress?tr('Installation','Install'):(g.installed?tr('MISE À JOUR','UPDATE'):tr('Téléchargement','Download'))} · {transportLabel}</span>
            <b>{transferFailed?tr('Transfert interrompu','Transfer interrupted'):steamPhase(transfer).label}</b>
          </div>
          <span className="gd-native-transfer-percent">{installationPercent(transfer,pct)}</span>
        </div>
        <div className="gd-native-transfer-bar"><InstallationProgress row={transfer} value={pct}/></div>
        {transferFailed?<><div className="gd-native-transfer-error-text"><FaExclamationTriangle/> <span>{errorText}</span></div>{diagnosticText?<div className="gd-native-transfer-diagnostic">{diagnosticText}</div>:null}</>:null}
        <div className="gd-native-transfer-metrics">
          {installProgress?<>
            <span className="gd-native-transfer-chip"><FaWrench/> {installationMessage(transfer)||(String(transfer.install_stage||'')==='overlay'?tr('Application de la mise à jour','Applying the update'):String(transfer.install_stage||'')==='extract'?tr('Extraction en cours','Extracting'):tr('Installation en cours','Installing'))}</span>
            {extractionWorkLabel(transfer)&&<span className="gd-native-transfer-chip">{extractionWorkLabel(transfer)}</span>}
            {installerActivityLabel(transfer)&&<span className="gd-native-transfer-chip">{installerActivityLabel(transfer)}</span>}
            {Number(transfer.install_elapsed||0)>0&&<span className="gd-native-transfer-chip">{tr('Écoulé','Elapsed')} {formatTransferEta(transfer.install_elapsed)}</span>}
            {String(transfer.install_stage||'')==='extract'&&formatTransferSpeed(transfer.install_speed)?<span className="gd-native-transfer-chip gd-native-transfer-speed">Extraction {formatTransferSpeed(transfer.install_speed)}</span>:null}
            {installEta?<span className="gd-native-transfer-chip"><FaClock/> ~{installEta} {tr('restantes','left')}</span>:null}
            {Number(transfer.install_total||0)>0?<span className="gd-native-transfer-chip"><FaHdd/> {gib(transfer.install_total)}</span>:null}
          </>:<>
            {speed>0?<span className="gd-native-transfer-chip gd-native-transfer-speed">↓ {speed>=1024**2?`${num(speed/1024**2,1)} ${U[2]}/s`:`${Math.max(1,Math.round(speed/1024))} ${U[1]}/s`}</span>:!transferFailed&&!heldBy?<span className="gd-native-transfer-chip">{directTransfer?tr('Connexion au serveur…','Connecting to the server…'):steamPhase(transfer).label}</span>:null}
            {ETA>0&&ETA<8640000?<span className="gd-native-transfer-chip"><FaClock/> {Math.ceil(ETA/60)} min</span>:null}
            {size>0?<span className="gd-native-transfer-chip"><FaHdd/> {gib(downloaded)} / {gib(size)}</span>:null}
            {!directTransfer&&Number.isFinite(Number(transfer.num_seeds))?<span className="gd-native-transfer-chip"><FaUsers/> {Number(transfer.num_seeds)} seeds · {Number(transfer.num_leechs||0)} peers</span>:null}
            {directTransfer&&transfer?.state?<span className="gd-native-transfer-chip gd-native-transfer-volume">{String(transfer.state).replace(/^volume /,'Volume ')}</span>:null}
          </>}
          {!transferFailed&&!installProgress&&!directTransfer&&speed===0&&queuedByClient(transfer.state)?<span className="gd-native-transfer-chip" data-gd-client-queue>{QUEUED_CHIP}</span>:null}
          {!transferFailed&&!installProgress&&!directTransfer&&speed===0&&['stalledDL','metaDL'].includes(String(transfer.state||''))?<span className="gd-native-transfer-chip gd-native-transfer-warning">{tr('Métadonnées / pairs en attente','Metadata / peers pending')}</span>:null}
          {stalledMinutes>2?<span className="gd-native-transfer-chip gd-native-transfer-warning">{tr('Aucune progression','No progress')} · ~{Math.ceil(stalledMinutes)} min</span>:null}{heldBy?<span data-gd-transfer-held={heldBy} className="gd-native-transfer-chip" style={{flexBasis:'100%',whiteSpace:'normal'}}>{heldNote(heldBy)}</span>:null}{!transferFailed&&transfer?.method_note?<span data-gd-method-note className="gd-native-transfer-chip" style={{flexBasis:'100%',whiteSpace:'normal'}}>{String(transfer.method_note)}</span>:null}
        </div>
        {msg&&!installProgress?<div className={`gd-native-transfer-feedback${toneOf(msg).tone==='error'?' gd-native-transfer-feedback-error':''}`}><CxMessage text={msg} style={{marginTop:0}}/></div>:null}
        <div className="gd-native-transfer-actions" data-gamedeck-linear-actions="1">
          {showManage?<BusyButton {...legend} className="gd-secondary-action gd-native-transfer-mini-action" style={secondaryActionStyle} busy={!!busy} onClick={a.openManage}><GdMark/> {tr('Options du Catalogue','Catalog options')}</BusyButton>:null}
          {cancellable?<BusyButton {...legend} className="gd-secondary-action gd-native-transfer-mini-action gd-danger-action" style={secondaryActionStyle} busy={!!busy} onClick={a.confirmCancelTransfer||a.cancelTransfer}>{installProgress?tr('Annuler l’installation','Cancel the install'):STOP_TRANSFER}</BusyButton>:null}
        </div>
      </div>}
      {!transfer&&(!g.installed||installUnavailable||busy)&&<div className="gd-native-managed-strip" data-gamedeck-native-managed-strip="1" data-gamedeck-native-state={g.installed?'installed':'uninstalled'}>
        <span><b>{g.installed&&g.adopted_shortcut?tr('Dans la bibliothèque','In your library'):tr('Catalogue','Catalog')}</b> · {nativeState}{nativeMeta?` · ${nativeMeta}`:''}</span>
        {g.installed&&<span className="gd-native-installed-version" data-gamedeck-installed-version="1" aria-label={tr(`Version installée ${shownVersion||'inconnue'}`,`Installed version ${shownVersion||'unknown'}`)}>{shownVersion?(/^\d/.test(shownVersion)?`v${shownVersion}`:`Version ${shownVersion}`):installedOnText((g as any).installed_at)||tr('version inconnue','unknown version')}</span>}
        {!g.installed&&busy&&<span className="gd-native-primary-status" data-gamedeck-appid={appId}>{busy}</span>}
        {g.installed&&(busy||transferText)&&<span className="gd-native-primary-status">{busy||transferText}</span>}
        {g.installed&&!busy&&!transferText&&updateLabel&&<span className="gd-native-managed-update">{tr('Mise à jour disponible','Update available')}</span>}
      </div>}
      {(launchError||launcherSaid||msg||keyboardSaid)&&!transfer&&<div className="gd-message gd-native-managed-message" data-gd-keyboard-profile={!launchError&&!msg&&!launcherSaid&&keyboardSaid?'1':undefined}
        role={launchError || launcherSaid ? 'status' : undefined}>{launchError||launcherSaid||msg||keyboardSaid}</div>}
      <CatalogSteamContextPanel g={g}/>
    </div>
  </>;
}
