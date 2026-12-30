import { tr, said } from './core/i18n';
import { U } from './core/sizeUnits';
import { confirmDestructive } from './core/destructiveConfirm';
import { gx } from './core/gdLook';
export function renderQbitManagedPanel(ctx: any): any {
  const { ButtonItem, FaDownload, Focusable, PanelSection, PanelSectionRow, ProgressBar, actionRpc, installManaged, qm, qmError, qmPhase, setMsg, setMsgRaw, setQm, setSettings, status } = ctx;
  const job = qm?.job || {};
  const busy = ['starting', 'download', 'configure', 'start'].includes(job.phase);
  const mb = Math.round(Number(qm?.download_size || 0) / 1024 / 1024);
  return (
    <PanelSection title={tr('Téléchargeur de torrents','Torrent downloader')}>
      <PanelSectionRow>
        <Focusable data-gd-subview-entry data-gd-qbit-status="true" tabIndex={0} role="group" aria-label={tr('État du téléchargeur','Downloader status')} onActivate={()=>{}} style={{ fontSize:'var(--gd-fs-meta,13px)', width: '100%' }}>
          {!status?.version&&<div style={{color:gx.warn,marginBottom:6}}>{tr('Le Catalogue ne reçoit pas de réponse de son service : son interface est chargée mais Decky ne répond pas. Un démarrage réduit du service reste joignable pour montrer l’erreur exacte.','The Catalog gets no answer from its service: its interface is loaded but Decky does not answer. A reduced start of the service stays reachable to show the exact error.')}</div>}
          {qmError&&<div style={{color:gx.error,marginBottom:6}}>{tr('État du téléchargeur : ','Downloader status: ')}{qmError}</div>}
          {qm?.managed ? (
            <>
              <b>{qm.repair_required ? said.warn(tr('À réparer','Needs repair')) : (qm.running ? tr('● En marche','● Running') : tr('○ Arrêté','○ Stopped'))}</b> · qBittorrent {qm.version} ({qm.binary_source === 'system' ? tr('paquet système','system package') : tr('binaire du Catalogue','Catalog binary')})
              <div style={{ opacity: 0.6 }}>
                {qm.url} · {qm.service === 'systemd' || qm.service === 'active' || qm.service === 'inactive' ? tr('service utilisateur systemd','systemd user service') : tr('processus du Catalogue','The Catalog process')}
                {qm.verified_by ? tr(` · vérifié ${qm.verified_by}`,` · verified ${qm.verified_by}`) : ''}
                {qm.repair_required ? <div style={{color:gx.warn}}>⚠ {qm.repair_reason || tr('Installation gérée incomplète','Managed install incomplete')}{tr(' · utiliser Réinitialiser la configuration.',' · use Reset configuration.')}</div> : null}
              </div>
            </>
          ) : <span style={{ opacity: 0.75 }}>{tr('Installe et règle le téléchargeur sans clavier ni mot de passe administrateur : son interface web reste sur cette console, ses identifiants sont créés automatiquement.','Installs and sets up the downloader with no keyboard or admin password: its web interface stays on this console, its credentials are made automatically.')}</span>}
          {busy && <><div style={{ marginTop: 6 }}>{qmPhase[job.phase] || job.phase} {job.phase === 'download' ? `${job.progress || 0}%` : ''}</div><ProgressBar nProgress={Number(job.progress || 0)} indeterminate={job.phase !== 'download'} /></>}
          {job.phase === 'error' && <><div style={{ color: gx.error, marginTop: 4 }}>{job.error}</div>{job.rolled_back&&<div style={{color:gx.accent,marginTop:3}}>{tr('Anciens réglages du téléchargeur remis','Previous downloader settings put back')}</div>}{job.rollback_error&&<div style={{color:gx.error,marginTop:3}}>Rollback : {job.rollback_error}</div>}<div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.6}}>CA: {qm?.tls?.ca_bundle || tr('non détecté','not found')} · curl: {qm?.tls?.curl ? tr('oui','yes') : tr('non','no')}</div></>}
        </Focusable>
      </PanelSectionRow>
      {!qm?.managed && <PanelSectionRow><ButtonItem layout="below" aria-disabled={busy||undefined} description={qm?.system_binary ? tr(`Détecte et configure automatiquement ${qm.system_binary}`,`Finds and sets up ${qm.system_binary} automatically`) : tr(`Détecte qbittorrent-nox ou télécharge le build du Catalogue vérifié${qm?.static_version?` ${qm.static_version}`:''}`,`Finds qbittorrent-nox or downloads the verified Catalog build${qm?.static_version?` ${qm.static_version}`:''}`)} onClick={() => { if (!busy) return installManaged('auto'); }}><FaDownload /> {tr('Installer / réparer le téléchargeur','Install / repair the downloader')}</ButtonItem></PanelSectionRow>}
      {!qm?.managed && qm?.system_binary && <PanelSectionRow><ButtonItem layout="below" aria-disabled={busy||undefined} description={tr(`Utilise ${qm.system_binary} (mis à jour par le gestionnaire de paquets du système)`,`Uses ${qm.system_binary} (updated by the system package manager)`)} onClick={() => { if (!busy) return installManaged('system'); }}><FaDownload /> {tr('Régler le téléchargeur (paquet du système)','Set up the downloader (system package)')}</ButtonItem></PanelSectionRow>}
      {!qm?.managed && qm?.static_available && <PanelSectionRow><ButtonItem layout="below" aria-disabled={busy||undefined} description={tr(`qBittorrent ${qm.static_version} statique · ${mb} ${U[2]} · fichier vérifié · ${qm.static_repo || 'source tierce'}`,`qBittorrent ${qm.static_version} static · ${mb} ${U[2]} · checked file · ${qm.static_repo || 'third-party source'}`)} onClick={() => { if (!busy) return installManaged('static'); }}><FaDownload /> {tr('Installer le téléchargeur','Install the downloader')}</ButtonItem></PanelSectionRow>}
      {/* Actions stay mounted (inert) while a job runs; hiding them dropped the controller focus. */}
      {qm?.managed && <>
        <PanelSectionRow><ButtonItem aria-disabled={busy||undefined} onClick={async () => { if (busy) return; setMsgRaw(qm.running ? tr('Arrêt…','Stopping…') : tr('Démarrage…','Starting…')); const r = await actionRpc(qm.running ? 'qbit_manager_stop' : 'qbit_manager_start',[],qm.running?tr('Arrêt du téléchargeur','Stopping the downloader'):tr('Démarrage du téléchargeur','Starting the downloader')); if(!r?.rpc_error)setMsg(r?.ok ? '✓ ' + (qm.running ? tr('Arrêté','Stopped') : tr('Démarré','Started')) : said.error(r?.error || tr('Échec','Failed'))); const st=await actionRpc('qbit_manager_status',[],tr('État du téléchargeur','Downloader status'));if(!st?.rpc_error)setQm(st); }}>{qm.running ? tr('Arrêter le téléchargeur','Stop the downloader') : tr('Démarrer le téléchargeur','Start the downloader')}</ButtonItem></PanelSectionRow>
        <PanelSectionRow><ButtonItem layout="below" aria-disabled={busy||undefined} description={tr('Nouveau mot de passe et nouveau port, réparation de la configuration','New password and new port, configuration repair')} onClick={() => { if (!busy) return installManaged(qm.binary_source === 'system' ? 'system' : 'static'); }}>{tr('Réinitialiser la configuration','Reset configuration')}</ButtonItem></PanelSectionRow>
        <PanelSectionRow><ButtonItem layout="below" aria-disabled={busy||undefined} description={tr('Les téléchargements en cours et les jeux installés sont conservés','Ongoing downloads and installed games are kept')} onClick={async () => { if (busy) return; if (!await confirmDestructive(tr('Désinstaller le téléchargeur','Uninstall the downloader'),tr('Désinstaller le téléchargeur installé par le Catalogue ? Les jeux installés et les téléchargements terminés sont gardés.','Uninstall the downloader the Catalog installed? Installed games and finished downloads are kept.'),tr('Désinstaller','Uninstall'))) return; const r = await actionRpc('qbit_manager_uninstall',[false],tr('Désinstallation du téléchargeur','Removing the downloader')); if(!r?.rpc_error)setMsg(r?.ok ? said.ok(tr('Téléchargeur désinstallé','Downloader uninstalled')) : said.error(r?.error || tr('Échec','Failed'))); const st=await actionRpc('qbit_manager_status',[],tr('État du téléchargeur','Downloader status'));if(!st?.rpc_error)setQm(st); const cfg=await actionRpc('get_settings',[],tr('Lecture des paramètres','Reading the settings'));if(!cfg?.rpc_error)setSettings(cfg||{}); }}>{tr('Désinstaller le téléchargeur','Uninstall the downloader')}</ButtonItem></PanelSectionRow>
      </>}
    </PanelSection>
  );
}
