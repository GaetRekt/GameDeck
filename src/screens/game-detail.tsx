import type { ScreenCtx } from '../app';
import { focusTransferRow } from '../core/storeEntryFocus';
import {GameLanguage} from '../core/gameLanguage';
import {ProtonChoice} from '../core/protonChoice';
import {associatedLaunchers} from '../core/associatedLaunchers';
import {GameMediaBanner} from '../core/gameMediaBanner';
import {PlayersOnline} from '../core/playersOnline';
import {launchLinkedLocalGame} from '../core/localSteamLaunch';
import {updateByHand} from '../core/updateByHand';
import { sanitizeFrontendError } from '../core/frontendError';
import {beginGameRemovalReturn} from '../core/settingsModalReturn';
import {removeLibraryShortcut} from '../core/libraryShortcutRemoval';
import {followForgotten,forgetGone} from '../core/forgetGone';
import {LocalGameModalFocus} from '../core/settingsReturnFocus';
import {tr} from '../core/i18n';
import {CxIcon,CxMessage,gdFont,said} from '../ui/gd';
import { uninstallConfirm } from '../core/uninstallConfirm';   // The saves line here too

/** How an installed game starts changes after a confirmation dialog: one accidental press used to do it. The dialog keeps
 * the panel's page (confirmAction), so the page is still there once it is answered. */
function RunnerControl({ ButtonItem, FaWrench, runners, current, apply, confirm, title }: any) {
  const next = runners[(runners.indexOf(current) + 1) % runners.length];
  // The way a game is started, in words (« Runner » and the list of four engines were developer's words).
  const named = (id: string) => id === 'native' ? tr('Linux natif','Native Linux') : id === 'wine' ? 'Wine' : id === 'umu' ? 'UMU' : id === 'proton' ? 'Proton' : String(id || '');
  if (runners.length < 2 || next === current) return <ButtonItem layout="below" disabled description={tr('Aucune autre compatibilité disponible pour ce jeu','No other compatibility available for this game')}><FaWrench /> {tr(`Compatibilité : ${named(current)}`,`Compatibility: ${named(current)}`)}</ButtonItem>;
  return (
    <ButtonItem layout="below" onOKActionDescription={tr('Changer','Change')}
      description={tr(`Passer à ${named(next)} demande une confirmation.`,`Switching to ${named(next)} asks for a confirmation.`)}
      onClick={async () => {
        if (!await confirm(tr('Changer la compatibilité','Change the compatibility'),
          tr(`« ${title} » démarrera avec ${named(next)} au lieu de ${named(current)}.`,`“${title}” will start with ${named(next)} instead of ${named(current)}.`),
          tr(`Passer à ${named(next)}`,`Switch to ${named(next)}`))) return;
        await apply(next);
      }}>
      <FaWrench /> {tr(`Compatibilité : ${named(current)}`,`Compatibility: ${named(current)}`)}
    </ButtonItem>
  );
}
/** Store grids opened elsewhere (fullscreen Store) keep rows until told the library changed. */
const notifyCatalogChanged=(id:unknown,reason:string)=>{try{window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed',{detail:{id:String(id||''),reason}}));}catch{}};

/** The games whose main action (play, repair, update) is under way. */
const primaryRunning=new Set<string>();

export function renderGameDetail(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, FaPlay, FaSteam, FaWrench, Navigation, PanelSection, PanelSectionRow, TextField, actionRpc, bytes, compat, confirmAction, fullscreen, goBack, header, library, moveTarget, msg, pickFolder, refresh, refreshCatalogCache, replaceView, runSteamShortcut, selectedGame, setMoveTarget, setMsg, setView, settings, status, storage, syncCatalogShortcut, view } = ctx;

    const id = view.slice(5),
      x = library.find((g: any) => g.id === id) || (selectedGame?.id === id ? selectedGame : null);
    if (!x) return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header(tr('Jeu','Game'))}
        <PanelSection><PanelSectionRow><div style={{fontSize:gdFont.meta}}>{tr('Jeu introuvable ou bibliothèque actualisée. Revenir à la bibliothèque.','Game not found or library refreshed. Go back to the library.')}</div></PanelSectionRow></PanelSection>
      </ControllerScreen>
    );
    const installState=String(x.installation_state||'');
    const offline=installState==='offline';
    const broken=x.install_present===false||['missing','degraded'].includes(installState),gone=installState==='missing';
    const updateReady=!!(x.update_available||x.update_unknown_version);
    const openSteamPage=()=>{try{Navigation.Navigate(`/library/app/${Number(x.steam_appid) >>> 0}`);(Navigation as any).CloseSideMenus?.();return true;}catch{setMsg(said.error(tr('Page du jeu indisponible','Game page unavailable')));return false;}};
    const primaryLabel=offline?tr('Reconnecter le stockage','Reconnect storage'):gone?tr('Réinstaller','Reinstall'):broken?tr('Réparer l’installation','Repair the install'):updateReady?tr('Mettre à jour','Update'):tr('Jouer','Play');
    const updateNonSteam=async()=>{
      if(!x.catalog_id){setMsg(said.error(tr('Entrée catalogue introuvable','Catalog entry not found')));return;}
      setMsg(tr('Actualisation des versions…','Refreshing versions…'));
      const fresh=await actionRpc('get_catalog_entry',[x.catalog_id],tr('Catalogue','Catalog'),20000);
      if(!fresh||fresh?.rpc_error){if(fresh?.error)setMsg(said.error(fresh.error));return;}
      const r=await updateByHand({title:x.title,...fresh},actionRpc,confirmAction,()=>setMsg(tr('Mise à jour…','Updating…')));
      if(!r){setMsg('');return;}
      if(r.queued){setMsg(said.ok(tr('Mise à jour ajoutée · suivi dans Téléchargements','Update added · track it in Downloads')));await refresh();focusTransferRow(r.job_id);setView('downloads');return;}
      if(!r.ok){setMsg(said.error(r.error));return;}
      const updated=await actionRpc('get_catalog_entry',[x.catalog_id],tr('Catalogue','Catalog'),15000);
      if(updated&&syncCatalogShortcut)await syncCatalogShortcut(updated,true);
      if(refreshCatalogCache)await refreshCatalogCache();
      await refresh();setMsg(said.ok(tr('Mise à jour terminée','Update complete')));
    };
    const runPrimaryOnce=async()=>{
      if(offline){setView('storage');return;}
      if(broken){
        if(x.catalog_id){setMsg(tr('Réparation de l’installation…','Repairing the install…'));const r=await actionRpc('repair_catalog',[x.catalog_id],tr('Réparation','Repairing'),1800000);if(r?.ok&&r.queued){setMsg(said.ok(tr('Téléchargement ajouté · suivi dans Téléchargements','Download added · follow it in Downloads')));await refresh();focusTransferRow(r.torrent_job?.id);setView('downloads');return;}setMsg(r?.ok?said.ok(tr('Installation réparée','Install repaired')):said.error(r?.error||tr('Réparation impossible','Repair failed')));await refresh();return;}
        if(Number(x.steam_appid||0)>0){openSteamPage();return;}
        setMsg(said.error(tr('Installation introuvable · vérifier le stockage ou réinstaller le jeu','Install not found · check the storage or reinstall the game')));return;
      }
      if(updateReady){if(Number(x.steam_appid||0)>0)openSteamPage();else await updateNonSteam();return;}
      setMsg(tr(`Lancement de ${x.title}…`,`Launching ${x.title}…`));
      if(x.adopted_shortcut){
        const sid=Number(x.steam_appid||0);
        if(sid>0&&runSteamShortcut(sid)){setMsg(said.ok(tr('Lancement via Steam','Launching through Steam')));return;}
        setMsg(said.error(tr('Ce jeu se lance depuis sa page du jeu dans Steam.','This game starts from its game page in Steam.')));return;
      }
      const steam=await launchLinkedLocalGame(x,{actionRpc,syncCatalogShortcut,syncSteamShortcut:ctx.syncSteamShortcut,runSteamShortcut,Navigation});
      if(steam.handled){setMsg(steam.ok?said.ok(tr('Lancement via Steam','Launching through Steam')):said.error(steam.error));return;}
      const r=await actionRpc('launch_game',[x.id],tr('Lancement','Starting'),60000);
      setMsg(r?.ok?said.ok(r?.preparing&&r?.message?String(r.message):tr('Lancé','Launched')):said.error(r?.error||tr('Échec','Failed')));
    };
    // One press at a time per game: a second A during a slow repair or launch started a second one.
    const runPrimary=async()=>{if(primaryRunning.has(x.id))return;primaryRunning.add(x.id);try{await runPrimaryOnce();}finally{primaryRunning.delete(x.id);}};
    return (
      <LocalGameModalFocus view={view}><ControllerScreen onBack={view !== 'home' ? goBack : undefined} fullscreen={fullscreen}>
        {header(x.display_title||x.title)}
        <GameMediaBanner key={x.id} local title={x.display_title||x.title} artwork={x.artwork} appid={x.store_appid} trailer={settings?.game_trailer===true&&!x.identity_unreliable} />
        <PlayersOnline key={'players-'+x.id} appid={x.identity_unreliable?0:x.store_appid||x.external_ids?.steam_appid} style={{margin:'-8px 16px 12px',fontSize:gdFont.meta,opacity:.8}}/>
        <PanelSection title={tr('Jouer','Play')}>
          <PanelSectionRow>
            <ButtonItem layout="below" description={offline?tr('Le disque du jeu n’est pas monté','The game’s drive is not mounted'):gone?tr('Les fichiers ne sont plus sur la console : télécharge de nouveau la même version','The files are no longer on the console: downloads the same version again'):broken?tr('Le Catalogue va vérifier/réparer les fichiers','The Catalog will check and repair the files'):updateReady?(Number(x.steam_appid||0)>0?tr('Ouvre l’action de mise à jour du Catalogue sur la fiche Steam','Opens the Catalog update action on the Steam page'):tr('Choisir la version à appliquer puis suivre le transfert dans le Catalogue','Pick the version to apply, then follow the transfer in the Catalog')):tr('Lance le jeu installé','Launches the installed game')} onClick={()=>void runPrimary()}>
              <FaPlay /> {primaryLabel}
            </ButtonItem>
          </PanelSectionRow>
          {Number(x.steam_appid || 0) > 0 && <PanelSectionRow>
            <ButtonItem layout="below" description={tr('Mises à jour, réparation, sauvegardes et options du Catalogue sous le bouton Jouer de Steam','Updates, repair, saves and Catalog options under Steam’s Play button')}
              onClick={openSteamPage}
            >
              <FaSteam /> {tr('Ouvrir la page du jeu','Open the game page')}
            </ButtonItem>
          </PanelSectionRow>}
          {gone ? <PanelSectionRow>
            <ButtonItem layout="below" description={tr('Rien n’est supprimé de la console','Nothing is deleted from the console')} onClick={async()=>{
              const finishReturn=fullscreen?()=>false:beginGameRemovalReturn(view,tr('Retirer de la liste','Remove from the list'),x);
              try{
                const r=await forgetGone(x.id,x.display_title||x.title,actionRpc,confirmAction);
                if(!r)return;setMsg(r.ok?said.ok(r.text):said.error(r.text));if(!r.ok)return;
                await removeLibraryShortcut(x);await followForgotten(x.catalog_id,actionRpc,{syncCatalogShortcut,refreshCatalogCache,refresh});
                if(!finishReturn(true))replaceView('library',view);
              }finally{finishReturn(false);}
            }}>{tr('Retirer de la liste','Remove from the list')}</ButtonItem>
          </PanelSectionRow> : x.adopted_shortcut ? <PanelSectionRow>
            <ButtonItem layout="below" description={tr('Le raccourci Steam et les fichiers du jeu sont conservés','The Steam shortcut and the game files are kept')}
              onClick={async () => {
                if (!x.catalog_id) { setMsg(said.error(tr('Entrée catalogue introuvable','Catalog entry not found'))); return; }
                const finishReturn=fullscreen ? () => false : beginGameRemovalReturn(view,tr('Ne plus gérer ce jeu','Stop managing this game'),x);
                try {
                if (!await confirmAction(tr('Ne plus gérer ce jeu','Stop managing this game'), tr('Le raccourci et les fichiers sont conservés ; seules les mises à jour du Catalogue s’arrêtent.','The shortcut and the files are kept; only Catalog updates stop.'), tr('Confirmer','Confirm'))) return;
                const r = await actionRpc('detach_catalog', [x.catalog_id], tr('Détachement','Unlinking'), 30000);
                setMsg(r?.ok ? said.ok(tr('Jeu détaché · fichiers conservés','Game detached · files kept')) : said.error(r?.error || tr('Échec','Failed')));
                if (r?.ok) notifyCatalogChanged(x.catalog_id, 'detached');
                await refresh();
                if (r?.ok && !finishReturn(true)) replaceView('library', view);
                } finally { finishReturn(false); }
              }}
            >
              {tr('Ne plus gérer ce jeu','Stop managing this game')}
            </ButtonItem>
          </PanelSectionRow> : <PanelSectionRow>
            <ButtonItem layout="below"
              onClick={async () => {
                const finishReturn=fullscreen ? () => false : beginGameRemovalReturn(view,tr('Désinstaller','Uninstall'),x);
                try {
                const launchers = await associatedLaunchers(x.id, ctx.passiveRpc);
                if (!await uninstallConfirm(String(x.catalog_id||''),(name:string)=>(...args:any[])=>ctx.passiveRpc(name,args,name==='copy_catalog_saves'?900000:10000))(tr('Désinstaller le jeu','Uninstall the game'), tr('Supprimer les fichiers de « ' + x.title + ' » ?' + (launchers.length ? ` Son association ${launchers.join(', ')} et le raccourci Steam correspondant seront aussi retirés ; l’espace privé du launcher est conservé.` : ''),'Delete the files of “' + x.title + '”?' + (launchers.length ? ` Its ${launchers.join(', ')} link and the matching Steam shortcut will be removed too; the launcher’s private space is kept.` : '')),tr('Désinstaller','Uninstall'))) return;
                setMsg(tr(`Désinstallation de ${x.title}…`,`Uninstalling ${x.title}…`));
                const r = await actionRpc('uninstall_game', [x.id], tr('Désinstallation','Uninstalling'), 600000);
                setMsg(r?.ok ? (r.warning ? said.warn(r.warning) : said.ok(tr('Désinstallé','Uninstalled'))) : said.error(r?.error || tr('Échec','Failed')));
                if (r?.ok) notifyCatalogChanged(x.catalog_id, 'uninstalled');
                if (r?.ok) await removeLibraryShortcut(x);  // A game with no catalogue entry (a file's import) takes its shortcut away
                await refresh();
                if (r?.ok && !finishReturn(true)) replaceView('library', view);
                } finally { finishReturn(false); }
              }}
            >
              {tr('Désinstaller','Uninstall')}
            </ButtonItem>
          </PanelSectionRow>}
        </PanelSection>
        {!gone&&!x.adopted_shortcut&&x.install_dir&&<PanelSection title={tr('Déplacer l’installation','Move the install')}>
          <PanelSectionRow><div style={{fontSize:gdFont.meta,opacity:.65,wordBreak:'break-word'}}>{tr('Actuel : ','Current: ')}{x.install_dir}</div></PanelSectionRow>
          {storage.filter((r:any)=>!r.error).map((r:any)=><PanelSectionRow key={r.path}><ButtonItem layout="below" description={`${bytes(r.free)} ${tr('libres','free')}${r.recommended?tr(' · recommandé',' · recommended'):''}${r.warning?' · '+r.warning:''}`} onClick={()=>setMoveTarget(r.path)}>{moveTarget===r.path?<><CxIcon tone="ok"/> </>:r.recommended?'★ ':''}{r.label||r.path}</ButtonItem></PanelSectionRow>)}
          <PanelSectionRow><ButtonItem layout="below" onClick={async()=>{const v=await pickFolder(moveTarget||settings.install_root||status.home||'/');if(v)setMoveTarget(v);}}>{tr('Choisir un autre dossier…','Choose another folder…')}</ButtonItem></PanelSectionRow>
          {settings.controller_advanced_manual&&<PanelSectionRow><TextField label={tr('Chemin manuel (avancé)','Manual path (advanced)')} value={moveTarget} onChange={(e:any)=>setMoveTarget(e.target.value)}/></PanelSectionRow>}
          <PanelSectionRow><ButtonItem layout="below" description={tr('Copie + vérification + mise à jour Steam. Le Centre d’opérations affiche la progression ; l’ancien dossier reste intact jusqu’à validation.','Copy + check + Steam update. The Operations center shows the progress; the old folder stays untouched until it’s confirmed.')} onClick={async()=>{if(!moveTarget.trim())return setMsg(tr('Choisir une nouvelle racine','Choose a new root folder'));if(!await confirmAction(tr('Déplacer le jeu','Move the game'),tr(`Déplacer « ${x.title} » vers ${moveTarget} ? L’ancien dossier restera intact jusqu’à validation.`,`Move “${x.title}” to ${moveTarget}? The old folder stays untouched until it’s confirmed.`),tr('Déplacer','Move')))return;setMsg(tr('Déplacement lancé…','Move started…'));setView('operations');void actionRpc('move_game',[x.id,moveTarget],tr('Déplacement du jeu','Moving the game'),43200000).then(async(r:any)=>{setMsg(r?.ok?(r.warning?said.warn(r.warning):said.ok(tr('Jeu déplacé vers ','Game moved to '))+r.path):said.error(r?.error||tr('Échec','Failed')));await refresh();}).catch((e:any)=>setMsg(said.error(sanitizeFrontendError(e))));}}>{tr('Déplacer le jeu','Move the game')}</ButtonItem></PanelSectionRow>
        </PanelSection>}
        {x.install_dir&&!x.steam_native_link&&<GameLanguage key={'language-'+x.id} gameId={x.id} passiveRpc={ctx.passiveRpc} actionRpc={actionRpc} PanelSection={PanelSection} PanelSectionRow={PanelSectionRow} ButtonItem={ButtonItem}/>}
        <PanelSection title={tr('Compatibilité','Compatibility')}>
          <PanelSectionRow>
            <RunnerControl ButtonItem={ButtonItem} FaWrench={FaWrench} runners={ctx.runners} current={x.runner || 'native'} confirm={confirmAction} title={x.title} apply={async (nr: string) => {
              const r = await actionRpc('set_game_options', [x.id, nr, ['proton','umu'].includes(nr) ? compat[0]?.path || '' : ''], tr('Lanceur','Runner'), 30000);
              if (r && r.ok === false && !r.rpc_error) setMsg(said.error(r.error || tr('Compatibilité inchangée','Compatibility unchanged')));
              await refresh();
            }}/>
          </PanelSectionRow>
          {x.runner==='proton'&&<ProtonChoice key={'proton-'+x.id+'-'+String(x.compat_tool||'')} gameId={x.id} passiveRpc={ctx.passiveRpc} actionRpc={actionRpc} confirm={confirmAction} PanelSectionRow={PanelSectionRow} ButtonItem={ButtonItem}/>}
        </PanelSection>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen></LocalGameModalFocus>
    );
  
}
