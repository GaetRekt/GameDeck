import { SettingSwitch } from '../core/settingsControl';
import type { ScreenCtx } from '../app';
import {PluginUpdateSchedule} from '../core/pluginUpdateSchedule';
import {renderPluginUpdateNotes} from '../core/pluginUpdateNotes';
import { updateVerdict } from '../core/pluginUpdateVerdict';
import { tr } from '../core/i18n';
import { CxMessage, said } from '../ui/gd';
import { gx } from '../core/gdLook';
export function renderPluginUpdate(ctx: ScreenCtx): any {
  if(ctx.view==='plugin-update-notes')return renderPluginUpdateNotes(ctx);
  const { ButtonItem, ControllerScreen, PanelSection, PanelSectionRow, TextField, actionRpc, confirmAction, deliverToast, fullscreen, goBack, header, msg, openPairing, passiveRpc, pluginUpdate, setMsg, setPluginUpdate, setUpdBase, setUpdKey, setUpdRepo, setUpdateProgress, setView, updBase, updKey, updRepo, updateProgress } = ctx;

    const u = pluginUpdate || {};
    const cfg = u.config || {};
    const latest = u.latest || null;
    const st = updateProgress || u.state || {};
    const loadUpdate = async (check = false, resetDraft = true) => {
      const r = check ? await actionRpc('check_plugin_update', [true], tr('Recherche de mises à jour','Looking for updates'), 45000) : null;
      const s2 = await actionRpc('get_plugin_update_status', [], tr('Mises à jour du plugin','Plugin updates'), 20000);
      if (s2 && !s2.rpc_error) {
        setPluginUpdate(s2); if(resetDraft){setUpdRepo(s2?.config?.repo || ''); setUpdBase(s2?.config?.base_url || ''); setUpdKey(s2?.config?.public_key || '');}
      }
      if (r && r.ok === false && !r.rpc_error) setMsg(said.error(r.error || tr('Vérification impossible','Check failed')));
      else if (r?.ok) setMsg(updateVerdict(r));
    };
    const saveUpdateConfig = async (patch: any, ok = said.ok(tr('Source des mises à jour enregistrée','Update source saved'))) => {
      const r = await actionRpc('configure_plugin_update', [{ ...cfg, ...patch }], tr('Source des mises à jour','Updates source'), 20000);
      if (r?.ok) { setMsg(ok); await loadUpdate(false, Object.prototype.hasOwnProperty.call(patch,'repo')); } else if (!r?.rpc_error) setMsg(said.error(r?.error || tr('Configuration refusée','Configuration refused')));
    };
    const installUpdate = async () => {
      if (!latest) return;
      if (!await confirmAction(tr('Mettre à jour le plugin','Update the plugin'), tr(`Installer la version ${latest.version} ? Elle sera vérifiée (${latest.integrity === 'signature' ? 'signature du dépôt' : 'empreinte du fichier'}) puis les plugins seront rechargés (pas le système). La version actuelle est conservée pour revenir en arrière.`,`Install version ${latest.version}? It will be verified (${latest.integrity === 'signature' ? 'the repository’s signature' : 'the file’s fingerprint'}), then the plugins are reloaded (not the system). The current version is kept so you can go back.`), tr('Installer','Install'))) return;
      let alive = true;
      const poll = async () => { while (alive) { try { setUpdateProgress(await passiveRpc('get_plugin_update_progress',[],5000)); } catch {} await new Promise((res) => setTimeout(res, 1000)); } };
      void poll();
      try {
      const r = await actionRpc('install_plugin_update', [latest.tag], tr('Mise à jour du plugin','Updating the plugin'), 15 * 60 * 1000);
      alive = false; setUpdateProgress(null);
      if (r?.ok) { const scheduled=!!r?.decky_reload?.scheduled; setMsg(said.ok(tr(`Version ${r.installed} installée${scheduled?' · les plugins vont se recharger':' · recharger les plugins pour l’activer'}`,`Version ${r.installed} installed${scheduled?' · the plugins will reload':' · reload the plugins to turn it on'}`))); deliverToast(tr('Catalogue','Catalog'), scheduled?tr(`Version ${r.installed} installée · rechargement des plugins…`,`Version ${r.installed} installed · reloading the plugins…`):tr(`Version ${r.installed} prête · recharger les plugins`,`Version ${r.installed} ready · reload the plugins`)); }
      else if (r?.deferred) { const text=r?.error || tr('Mise à jour différée : le Catalogue est occupé','Update postponed: the Catalog is busy'); setMsg(said.busy(text)); deliverToast(tr('Catalogue','Catalog'), text); }
      else if (!r?.rpc_error) { const text=r?.error || tr('Mise à jour impossible','Update failed'); setMsg(said.error(text)); deliverToast(tr('Catalogue','Catalog'), text); }
      await loadUpdate(false);
      } finally {alive=false;setUpdateProgress(null);}
    };
    const reloadDecky = async () => {
      if (!await confirmAction(tr('Recharger les plugins','Reload the plugins'), tr('Recharger les plugins pour activer la nouvelle version ? Steam, les jeux et le système ne redémarrent pas.','Reload the plugins to turn on the new version? Steam, games and the system don’t restart.'), tr('Recharger les plugins','Reload the plugins'))) return;
      const r = await actionRpc('reload_decky_loader', [], tr('Rechargement des plugins','Reloading the plugins'), 15000);
      if (r?.ok) setMsg(said.ok(tr('Rechargement des plugins programmé…','Plugin reload scheduled…')));
      else if (!r?.rpc_error) setMsg(said.error(r?.error || tr('Rechargement impossible','Reload failed')));
    };
    const pendingActive = !!(u.pending && u.pending.version);
    const versionSummary=tr(`Installée : ${u.current||'—'}${pendingActive?` · ${u.pending.version} en attente de rechargement`:''}\nDernière publiée : ${latest?.version||(u.last_check?'aucune':'à vérifier')}${latest?.prerelease?' (pré-version)':''}${latest?.published_at?' · '+String(latest.published_at).slice(0,10):''} · vérification : ${latest?.integrity==='signature'?'signature du dépôt':latest?.integrity==='sha256'?'empreinte du fichier':'non disponible'}`,`Installed: ${u.current||'—'}${pendingActive?` · ${u.pending.version} waiting for a reload`:''}\nLatest published: ${latest?.version||(u.last_check?'none':'to check')}${latest?.prerelease?' (pre-version)':''}${latest?.published_at?' · '+String(latest.published_at).slice(0,10):''} · verification: ${latest?.integrity==='signature'?'Ed25519 signature':latest?.integrity==='sha256'?'SHA-256':'not available'}`);

    return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header(tr('Mises à jour du plugin','Plugin updates'))}
        <PanelSection title={tr('Version','Version')}>
          {/* Keep version facts inside the first focus rectangle: QAM's pinned title otherwise covers them. */}
          <PanelSectionRow><ButtonItem data-gd-update-notes-open layout="below" description={versionSummary+tr(' · Détails et notes de version',' · Details and version notes')}
            onClick={()=>setView('plugin-update-notes')}><span data-gd-update-current data-gd-about>GameDeck {u.current||'—'}</span></ButtonItem></PanelSectionRow>
          {latest && Object.keys(u.rejected || {}).some((v) => String(v).replace(/^v/, '') === String(latest.version)) && <PanelSectionRow><div style={{ fontSize:'var(--gd-fs-meta,13px)', color: gx.warn }}>{tr('Cette version a déjà échoué au démarrage et a été annulée automatiquement : elle ne sera plus installée automatiquement (installation manuelle possible).','This version already failed at startup and was rolled back automatically: it won’t be installed automatically again (manual install still possible).')}</div></PanelSectionRow>}
          {st?.phase && !['idle', 'installed', 'error'].includes(st.phase) && <PanelSectionRow><div style={{ fontSize:'var(--gd-fs-meta,13px)' }}>{st.message || st.phase}{st.phase === 'downloading' ? ` · ${st.progress || 0} %` : ''}</div></PanelSectionRow>}
          {u.writable === false && <PanelSectionRow><div style={{ fontSize:'var(--gd-fs-meta,13px)', color: gx.warn }}>{u.writable_reason || tr('Le service du Catalogue ne peut pas écrire dans le dossier du plugin. Le bouton Installer dit maintenant pourquoi au lieu de ne rien faire.','The Catalog’s service cannot write to the plugin folder. The Install button now says why instead of doing nothing.')}</div></PanelSectionRow>}
          <PanelSectionRow><ButtonItem disabled={!u.configured} onClick={() => loadUpdate(true, false)}>{tr('Vérifier maintenant','Check now')}</ButtonItem></PanelSectionRow>
          {/* Installer → Recharger Decky share one slot, so the focused row survives the install. */}
          {pendingActive ? <PanelSectionRow key="update-action"><ButtonItem layout="below" description={tr('Active la version installée en rechargeant les plugins. Steam et le système restent ouverts.','Turns on the installed version by reloading the plugins. Steam and the system stay open.')} onClick={reloadDecky}>{tr('Recharger les plugins maintenant','Reload the plugins now')}</ButtonItem></PanelSectionRow>
            : (u.update_available && latest) ? <PanelSectionRow key="update-action"><ButtonItem layout="below" description={latest.integrity === 'none' ? tr('Version sans vérification d’intégrité : installation refusée','Version without an integrity check: install refused') : u.writable === false ? tr('Dossier du plugin non modifiable','Plugin folder not writable') : tr('Vérifiée puis installée ; seuls les plugins sont rechargés','Verified then installed; only the plugins reload')} onClick={installUpdate}>{tr(`Installer la version ${latest.version}`,`Install version ${latest.version}`)}</ButtonItem></PanelSectionRow> : null}
          {(u.backups || []).length > 0 && <PanelSectionRow><ButtonItem layout="below" description={tr('Restaure la version précédente gardée ; elle s’active selon le réglage de rechargement des plugins.','Restores the kept previous version; it turns on according to the plugin reload setting.')} onClick={async () => {
            const prev = u.backups[u.backups.length - 1]?.version;
            if (!await confirmAction(tr('Version précédente','Previous version'), tr(`Revenir à la version ${prev} ?`,`Go back to version ${prev}?`), tr('Revenir','Go back'))) return;
            const r = await actionRpc('rollback_plugin_update', [], tr('Retour à la version précédente','Going back to the previous version'), 60000);
            if (r?.ok) setMsg(said.ok(tr(`${r.restored} restaurée${r?.decky_reload?.scheduled?' · les plugins vont se recharger':' · recharger les plugins pour l’activer'}`,`${r.restored} restored${r?.decky_reload?.scheduled?' · the plugins will reload':' · reload the plugins to turn it on'}`))); else if (r?.deferred) setMsg(said.busy(r?.error || tr('Retour à la version précédente différé : le Catalogue est occupé','Going back to the previous version postponed: the Catalog is busy'))); else if (!r?.rpc_error) setMsg(said.error(r?.error || tr('Retour impossible','Going back failed')));
            await loadUpdate(false);
          }}>{tr('Revenir à la version ','Go back to version ')}{u.backups[u.backups.length - 1]?.version}</ButtonItem></PanelSectionRow>}

        </PanelSection>
        <PanelSection title={tr('Source des mises à jour','Update source')}>
          <PanelSectionRow><ButtonItem layout="below" description={tr('QR code : coller l’adresse du dépôt (ou ses réglages complets) depuis le téléphone','QR code: paste the repository address (or its full settings) from the phone')} onClick={async () => { const r = await openPairing('plugin_update', tr('Dépôt des mises à jour','Update repository')); if (r?.ok) { setMsg(said.ok(tr('Dépôt configuré','Repository set up'))); await loadUpdate(true); } }}>{tr('Configurer depuis mon téléphone…','Set up from my phone…')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem onClick={() => saveUpdateConfig({ provider: cfg.provider === 'github' ? 'gitea' : 'github' })}>{tr('Hébergeur : ','Host: ')}{cfg.provider === 'github' || !cfg.provider ? 'GitHub' : 'Gitea'}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><TextField label={tr('Dépôt (propriétaire/nom ou URL)','Repository (owner/name or URL)')} value={updRepo} onChange={(e: any) => setUpdRepo(e?.target?.value ?? '')} /></PanelSectionRow>
          {cfg.provider !== 'github' && <PanelSectionRow><TextField label="Instance (https://…)" value={updBase} onChange={(e: any) => setUpdBase(e?.target?.value ?? '')} /></PanelSectionRow>}
          <PanelSectionRow><TextField label={tr('Clé publique de signature (facultative)','Public signing key (optional)')} value={updKey} onChange={(e: any) => setUpdKey(e?.target?.value ?? '')} /></PanelSectionRow>
          <PanelSectionRow><ButtonItem onClick={() => saveUpdateConfig({repo:updRepo,base_url:updBase,public_key:updKey})}>{tr('Enregistrer la source','Save the source')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem onClick={() => saveUpdateConfig({ channel: cfg.channel === 'prerelease' ? 'stable' : 'prerelease' })}>{tr('Canal : ','Channel: ')}{cfg.channel === 'prerelease' ? tr('pré-versions incluses (rc)','pre-versions included (rc)') : tr('versions stables','stable versions')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><SettingSwitch on={cfg.auto_check !== false} onClick={() => saveUpdateConfig({ auto_check: cfg.auto_check === false })}>{tr('Vérification automatique','Automatic check')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><SettingSwitch on={cfg.auto_install} layout="below" description={tr('Installe de lui-même, au repos, les versions signées par le dépôt.','Installs the repository-signed versions by itself, at rest.')} onClick={async()=>{if(!cfg.auto_install && !String(cfg.public_key||'').trim()){setMsg(said.warn(tr('Pour l’installation automatique, enregistrer d’abord la clé publique de signature du dépôt.','For automatic installs, first save the repository’s public signing key.')));return;}await saveUpdateConfig({ auto_install: !cfg.auto_install }, said.ok(tr(`Installation automatique du plugin : ${!cfg.auto_install?'activé':'désactivé'}`,`Automatic plugin install: ${!cfg.auto_install?'on':'off'}`)));}}>{tr('Installation automatique du plugin','Automatic plugin install')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><SettingSwitch on={cfg.auto_restart !== false} layout="below" description={tr('Après une installation ou un retour arrière, recharge seulement les plugins ; ni Steam ni le système ne redémarrent','After an install or going back, reloads only the plugins; neither Steam nor the system restarts')} onClick={() => saveUpdateConfig({ auto_restart: cfg.auto_restart === false }, said.ok(tr(`Rechargement automatique des plugins : ${cfg.auto_restart===false?'activé':'désactivé'}`,`Automatic plugin reload: ${cfg.auto_restart===false?'on':'off'}`)))}>{tr('Rechargement automatique des plugins','Automatic plugin reload')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><PluginUpdateSchedule status={u} /></PanelSectionRow>
        </PanelSection>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen>
    );
  
}
