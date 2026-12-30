import { watchRailIn } from '../core/railWords';
import {PlaySettings} from '../core/playSettings';
import { SettingSwitch } from '../core/settingsControl';
import type { ScreenCtx } from '../app';
import { SettingsReturnFocus, settingsReturnSelector } from '../core/settingsReturnFocus';
import { GAME_LANGUAGES, gameLanguageName } from '../core/gameLanguagePreference';
import { SettingChoice } from '../core/settingChoice';
import { openFullscreenSettings, openFullscreenStore } from '../core/storeNavigation';
import { DiscoveryServiceSettings } from '../core/discoveryServiceSettings';
import { PlayerNameSettings } from '../core/playerNameSettings';
import { pollTargetSmoke, targetSmokeLabel, targetSmokeEpoch } from '../core/targetSmokeClient';
import { requestStoreContentFocus } from '../core/storeEntryFocus';
import { SettingsControl as ButtonItem } from '../core/settingsControl';
import { Fragment, useEffect, useRef, type ReactNode } from 'react';
import { ControllerGrid } from '../controllerGrid';
import { sanitizeFrontendError } from '../core/frontendError';
import { collectFrontendTelemetry, readTelemetrySource } from '../core/frontendTelemetry';
import { backgroundWorkersLine } from '../core/backgroundWorkersLine';
import { tr, locale } from '../core/i18n';
// ConsoleDeck's host of the console's one queue (core/novaNotify.ts, NOVA_NOTIFY), read here without importing it.
const novaHost = () => !!(globalThis as any)[Symbol.for('nova.notify')];
import { CxAppearanceSection, CxIcon, CxMessage, CxRailPage, CxStatus, cxPageWidth, cxTakeFocus, gdFont, said, useLook } from '../ui/gd';
import { GD_LOOK_PLUGIN, GD_PLACE, GD_SETTINGS_PLACE } from '../core/gdLook';


/** Seven pages (« Apparence » since the palettes of 23/12), side by side with their list in full screen. They replace the
 * seven categories and the fold « Entretien » of an earlier version; every setting kept its control, only its page changed.
 * The pages of an earlier version that are gone (`settings:updates`, `settings:tools`, `settings:diagnostics`) open the one that now
 * holds their settings: a place saved by an older version still opens. */
export const SETTINGS_PAGES = ['general', 'downloads', 'games', 'saves', 'catalog', 'appearance', 'advanced'] as const;
const FORMER: Record<string, string> = { updates: 'games', tools: 'advanced', diagnostics: 'advanced' };
/** The page a view of the settings shows: '' for the list of pages (the Quick Access panel), 'all' for the full view. */
export function settingsPageOf(view: string, fullscreen: boolean): string {
  if (view === 'settings:all') return 'all';
  if (!view.startsWith('settings:')) return fullscreen ? 'general' : '';
  const id = view.slice(9);
  return FORMER[id] || ((SETTINGS_PAGES as readonly string[]).includes(id) ? id : 'general');
}
// The Appearance section is drawn for a page; in the narrow Quick Access panel its rows put their words above their choices
// and its palettes go two by two (only inside our own box, only in the panel).
const APPEARANCE_PANEL_CSS = `[data-gd-qam-screen] [data-gd-appearance] [data-cx-row]{flex-wrap:wrap!important;gap:8px!important}[data-gd-qam-screen] [data-gd-appearance] [data-cx-row]>span{flex:1 1 100%!important}
[data-gd-qam-screen] [data-gd-appearance] [data-cx-row]>span>[data-cx-choice],[data-gd-qam-screen] [data-gd-appearance] [data-cx-row]>span>div{justify-content:flex-start!important}[data-gd-qam-screen] [data-gd-appearance] [data-cx-palette]{width:calc(50% - 6px)!important}`;
/** What the automatic updates do, and when the Catalogue was last checked (its synchronisation date). */
export function updatesCheckedLine(syncedAt: unknown): string {
  const seconds=Number(syncedAt||0),date=new Date(seconds*1000);   // No import here: the settings benches load this page with a fixed list
  const when=seconds>0&&Number.isFinite(date.getTime())?date.toLocaleString(locale,{day:'numeric',month:'long',hour:'2-digit',minute:'2-digit'}):tr('jamais','never');
  return tr(`Une fois par jour, au repos et dans la plage choisie, les jeux installés passent à leur version plus récente. L’ancienne est gardée 14 jours (Gérer › Restaurer la version précédente) ; sans la place pour elle, votre accord est demandé. Dernière vérification : ${when}.`,`Once a day, at rest and within the chosen window, installed games move to their newer version. The old one is kept 14 days (Manage › Restore the previous version); without room for it, you are asked first. Last check: ${when}.`);
}

/** The full-screen settings: the console's own page with a rail (the kit's CxRailPage), as ConsoleDeck's settings — the rail
 * on the left with « Paramètres » at its head, the open page on the right, as wide as a page of settings (cxPageWidth). The
 * line that keeps the focus opens its page; ▶ or A on the open line goes into it; B in the page brings the focus back to
 * its line, B on the rail leaves. Coming back from a sub-screen (« Disques et espace »…), the focus is given back to the
 * line that opened it (cxTakeFocus: the page's own focus, which the rail page keeps). */
// The page's lines apart from each other, as the rows of the kit's pages
const ROWS_CSS = '[data-gd-settings-content] :is([data-gd-settings-control][data-cx-row],[data-gd-setting-choice]){margin-bottom:var(--cx-space-s,8px)}'
  // « Apparence » is no section of Steam's: its lines begin where the others' do (PanelSection's own inset)
  + '[data-gd-settings-content] [data-gd-appearance]{padding:0 16px;box-sizing:border-box}';
function SettingsPageContent({ back, children }: { back: string; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!back) return undefined;
    let given = false;
    const timers = [60, 250].map((ms) => window.setTimeout(() => {
      const row = given ? null : box.current?.querySelector(back) as HTMLElement | null;
      if (row && cxTakeFocus(row, '')) given = true;
    }, ms));
    return () => timers.forEach((t) => window.clearTimeout(t));
  }, [back]);
  // Steam's section titles (PanelSection) are in capitals on a page: in sentence case, as the charter writes every title
  useEffect(() => { box.current?.querySelectorAll('div').forEach((d) => { if (d.childElementCount === 0 && getComputedStyle(d).textTransform === 'uppercase') { d.style.textTransform = 'none'; d.style.letterSpacing = '0'; } }); });
  return <div ref={box} data-gd-settings-content style={{ width: '100%', maxWidth: cxPageWidth('settings'), minWidth: 0 }}><style>{ROWS_CSS}</style>{children}</div>;
}

/** The settings wear the look of the console's place of settings (GD_SETTINGS_PLACE): the custom properties go on a box that
 * draws nothing, around the page, so that the page, its rail, its switches and its choices in place read them before the
 * Catalogue's own (the screen's root, or the Catalogue's frame around it in full screen). */
function SettingsLook({ children }: { children: ReactNode }) {
  const vars = useLook(GD_LOOK_PLUGIN, GD_SETTINGS_PLACE).vars;
  return <div data-gd-settings-look={GD_SETTINGS_PLACE} style={{ ...vars, display: 'contents' }}>{children}</div>;
}

export function renderSettings(ctx: ScreenCtx): any {
  const { ControllerScreen, FaDownload, FaWrench, PanelSection, PanelSectionRow, ProgressBar, Tool, actionRpc, am, ariaNotice, cleanupGameDeckShortcutIds, cleanupLegacyGameDeckShortcuts, compat, confirmAction, diag, fullscreen, getSteamDownloadsBridgeStatus, getSteamNativeV2BridgeStatus, getTileBadgeStatus, goBack, header, installAria2, maintenanceJob, msg, openDiagnosticShare, passiveRpc, persistSetting, pickFile, pickFolder, pluginUpdate, qm, refresh, setDiag, setMaintenanceJob, setMsg, setPluginUpdate, setSmoke, setUpdBase, setUpdKey, setUpdRepo, setView, setWizardStep, settings, smoke, status, uninstallAria2, view } = ctx;
  const page=String(view||'settings');
  const current=settingsPageOf(page,!!fullscreen),all=current==='all';
  const show=(id:string)=>all||current===id;
  const enter=(target:string,categoryAction:()=>void)=>()=>{if(ctx.storeMode)requestStoreContentFocus(target,'[data-gd-settings-control]');categoryAction();};
  const back=()=>{if(ctx.storeMode&&page.startsWith('settings:'))requestStoreContentFocus('settings','[data-gd-settings-category="'+current+'"]');goBack();};
  const pages=[
    {id:'general',label:tr('Général','General'),description:tr('Stockage, Steam, Catalogue, notifications et mises à jour du plugin','Storage, Steam, Catalog, notifications and plugin updates')},
    {id:'downloads',label:tr('Téléchargements','Downloads'),description:tr('Installation, file d’attente et vitesse pendant une partie','Installs, queue and speed while a game runs')},
    {id:'games',label:tr('Jeux et lancement','Games and launch'),description:tr('Compatibilité Windows, aide au lancement et mises à jour des jeux','Windows compatibility, launch help and game updates')},
    {id:'saves',label:tr('Sauvegardes','Saves'),description:tr('Copies des parties et sauvegarde du Catalogue','Copies of game saves and a backup of the Catalog')},
    {id:'catalog',label:tr('Catalogue et sources','Catalog and sources'),description:tr('Synchronisation, nettoyage et catalogue en ligne','Sync, cleanup and the online catalog')},
    {id:'appearance',label:tr('Apparence','Appearance'),description:tr('Palette, teintes, encre, taille du texte et animations','Palette, hues, ink, text size and motion')},
    {id:'advanced',label:tr('Avancé','Advanced'),description:tr('Outils, diagnostics, journal et vue complète','Tools, diagnostics, log and the full view')},
  ];
  const label=(id:string)=>pages.find(p=>p.id===id)?.label||'';
  // Full screen: another page replaces this one (B leaves the settings, as Steam's own); the focus stays on the list.
  const switchTo=(id:string)=>{const next=id==='general'?'settings':'settings:'+id;if(next===page)return;(ctx.replaceView||setView)(next);};
  const rail=fullscreen&&!all&&!ctx.storeMode;   // the Catalogue's own route never shows the settings (storeView): its rubrics stay its own
  const titles:any=tr({'settings':'Paramètres','settings:all':'Paramètres · Tous les réglages'},{'settings':'Settings','settings:all':'Settings · All settings'});
  const title=all?titles['settings:all']:current&&!rail?`${titles.settings} · ${label(current)}`:titles.settings;
  const runnerNames:Record<string,string>={auto:tr('Automatique','Automatic'),proton:'Proton',umu:'UMU',wine:'Wine',native:tr('Natif (ancien réglage)','Native (old setting)')};
  const tools=Array.isArray(compat)?compat.filter(Boolean):[];
  const preferredTool=tools.find((x:any)=>x.path===settings.preferred_compat);
  const sleep=(ms:number)=>new Promise((resolve)=>setTimeout(resolve,ms));
  const runMaintenance=async(name:string,args:any[],label:string,timeout:number,kind:string)=>{
    let alive=true;
    setMaintenanceJob((prev:any)=>({...prev,kind,phase:'starting',current:label,progress:0,done:0,total:0,detail:'',error:''}));
    const poll=(async()=>{while(alive){try{const st=await passiveRpc('get_maintenance_status',[],5000);if(st?.ok&&(!st.kind||st.kind===kind))setMaintenanceJob(st);}catch{}await sleep(250);}})();
    try{return await actionRpc(name,args,label,timeout);}
    finally{alive=false;try{const st=await passiveRpc('get_maintenance_status',[],5000);if(st?.ok)setMaintenanceJob(st);}catch{}await poll;}
  };
  const maintenanceVisible=maintenanceJob&&String(maintenanceJob.phase||'idle')!=='idle'&&(page==='settings'||all||(current==='saves'&&['state-backup','state-restore'].includes(String(maintenanceJob.kind||'')))||(current==='catalog'&&maintenanceJob.kind==='catalog-cleanup')||(current==='advanced'&&maintenanceJob.kind==='runtime-reconcile'));
  const maintenanceCard=maintenanceVisible?<PanelSection title={tr('Progression','Progress')}><PanelSectionRow><div style={{width:'100%',fontSize:gdFont.meta,lineHeight:1.45}}><b>{maintenanceJob.current||tr('Opération en cours…','Operation in progress…')}</b>{maintenanceJob.detail&&<><br/><span style={{opacity:.7}}>{maintenanceJob.detail}</span></>}<ProgressBar nProgress={Number(maintenanceJob.progress||0)} indeterminate={!Number.isFinite(Number(maintenanceJob.progress))}/>{Number(maintenanceJob.total||0)>0&&<div style={{opacity:.65,marginTop:4}}>{Number(maintenanceJob.done||0)}/{Number(maintenanceJob.total||0)} · {Number(maintenanceJob.progress||0).toFixed(0)} %</div>}{maintenanceJob.error&&<CxStatus tone="error" label={maintenanceJob.error} style={{marginTop:4}}/>}</div></PanelSectionRow></PanelSection>:null;
  const content=<>
        {maintenanceCard}
        {show('general')&&<>
        <PanelSection title={tr('Stockage','Storage')}>
<PanelSectionRow>
            <ButtonItem preferredFocus={ctx.lastBackView==='storage'||undefined} data-gd-settings-open="storage" onClick={() => setView('storage')}>{tr('Disques et espace','Drives and space')}</ButtonItem>
          </PanelSectionRow>
        </PanelSection>
        <PanelSection title="Steam">
          <PanelSectionRow><SettingSwitch on={settings.steam_integrations !== false} layout="below" description={tr('Coupe d’un geste tout ce que le Catalogue ajoute aux pages de Steam, en cas de conflit avec un autre plugin. Le réglage de chaque ajout est gardé.','Turns off at once everything the Catalog adds to Steam’s pages, if another plugin clashes with it. Each addition keeps its own setting.')} onClick={async () => { const nv = settings.steam_integrations === false; await persistSetting({ steam_integrations: nv }, nv ? said.ok(tr('Intégrations dans Steam rétablies · appliqué immédiatement','Steam integrations restored · applied right away')) : said.ok(tr('Intégrations dans Steam coupées · appliqué immédiatement','Steam integrations turned off · applied right away'))); }}>{tr('Intégrations dans Steam','Steam integrations')}</SettingSwitch></PanelSectionRow>
        </PanelSection>
        <PanelSection title={tr('Catalogue plein écran','Full-screen Catalog')}>
          <PanelSectionRow><SettingSwitch on={settings.quick_access_tab !== false} layout="below" description={tr('Ajoute le Catalogue comme onglet du menu d’accès rapide (…) de Steam. S’il ne peut pas y être ajouté, le panneau habituel reste là.','Adds the Catalog as a tab of Steam’s Quick Access menu (…). If it can’t be added there, the usual panel stays.')} onClick={async()=>{const nv=settings.quick_access_tab===false;await persistSetting({quick_access_tab:nv},said.ok(tr(`Onglet accès rapide : ${nv?'activé':'désactivé'}`,`Quick Access tab: ${nv?'on':'off'}`)));}}>{tr('Onglet du Catalogue dans l’accès rapide','Catalog tab in Quick Access')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" description={tr('Ouvre le Catalogue en plein écran. Son entrée dans le menu Steam et son onglet d’accès rapide se règlent séparément ci-dessus et ci-dessous.','Opens the Catalog full screen. Its Steam menu entry and its Quick Access tab are set separately above and below.')} onClick={() => openFullscreenStore(() => setView('catalog-discovery'))}>{tr('Ouvrir le Catalogue en plein écran','Open the Catalog full screen')}</ButtonItem></PanelSectionRow>
          {!fullscreen&&<PanelSectionRow><ButtonItem layout="below" data-gd-settings-fullscreen description={tr('Les mêmes réglages sur une page entière, leurs rubriques à gauche.','The same settings on a whole page, their sections on the left.')} onClick={() => { if (!openFullscreenSettings()) setMsg(said.error(tr('Page plein écran indisponible sur cette version de Steam','The full-screen page is not available on this Steam version'))); }}>{tr('Ouvrir les Paramètres en plein écran','Open the Settings full screen')}</ButtonItem></PanelSectionRow>}
          <PanelSectionRow><SettingSwitch on={settings.experimental_steam_store_menu} layout="below" description={tr('Ajoute « Catalogue » sous Bibliothèque dans le menu du bouton Steam ; il s’ouvre en plein écran.','Adds “Catalog” under Library in the Steam button menu; it opens full screen.')} onClick={async()=>{const nv=!settings.experimental_steam_store_menu;await persistSetting({experimental_steam_store_menu:nv},nv?said.ok(tr('Catalogue ajouté au menu Steam','Catalog added to the Steam menu')):said.ok(tr('Catalogue retiré du menu Steam','Catalog removed from the Steam menu')));}}>{tr('Catalogue dans le menu Steam','Catalog in the Steam menu')}</SettingSwitch></PanelSectionRow>
          {settings.experimental_steam_store_menu && <PanelSectionRow><ButtonItem layout="below" description={tr('Relance tout de suite la recherche du menu Steam (normalement automatique).','Looks for the Steam menu again right now (normally automatic).')} onClick={()=>{const ok=ctx.requestSteamMenuProbe?.();setMsg(ok?tr('Recherche du menu Steam relancée','Steam menu search restarted'):tr('Entrée du menu Steam non chargée : voir le diagnostic','Steam menu entry not loaded: check the diagnostics'));}}>{tr('Rechercher le menu Steam maintenant','Find the Steam menu now')}</ButtonItem></PanelSectionRow>}
        </PanelSection>
        <PanelSection title={tr('Notifications','Notifications')}>
          <PanelSectionRow><SettingSwitch on={settings.toast_notifications !== false} layout="below" description={tr('Notifications utiles en arrière-plan : fin/échec de transfert, installation, mises à jour et disponibilité. Les actions immédiates restent dans l’interface.','Useful background notifications: transfer done or failed, installs, updates and availability. Immediate actions stay in the interface.')} onClick={async()=>{const nv=settings.toast_notifications===false;await persistSetting({toast_notifications:nv},said.ok(tr(`Notifications : ${nv?'activé':'désactivé'}`,`Notifications: ${nv?'on':'off'}`)));}}>{tr('Notifications','Notifications')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><SettingSwitch on={settings.dnd_while_playing!==false} layout="below" description={novaHost()?tr('ConsoleDeck est là : son « Ne pas déranger pendant un jeu » vaut pour toute la console et ses notifications passent par sa file. Ce réglage sert sans lui.','ConsoleDeck is here: its “Do not disturb during a game” applies to the whole console and notifications go through its queue. This setting is used without it.'):tr('Regroupe les notifications non urgentes jusqu’à la fin d’une partie','Holds non-urgent notifications until the game session ends')} onClick={async()=>{const nv=settings.dnd_while_playing===false;await persistSetting({dnd_while_playing:nv},said.ok(tr(`Ne pas déranger : ${nv?'activé':'désactivé'}`,`Do not disturb: ${nv?'on':'off'}`)));}}>{tr('Ne pas déranger en jeu','Do not disturb while playing')}</SettingSwitch></PanelSectionRow>
        </PanelSection>
        <PanelSection title={tr('Mises à jour du plugin','Plugin updates')}>
<PanelSectionRow><ButtonItem layout="below" preferredFocus={ctx.lastBackView==='plugin-update'||undefined} data-gd-settings-open="plugin-update" description={tr('Nouvelles versions du Catalogue, vérifiées puis installées ; la version précédente est gardée','New versions of the Catalog, checked then installed; the previous version is kept')} onClick={async()=>{setView('plugin-update');try{const s2=await passiveRpc('get_plugin_update_status',[],20000);setPluginUpdate(s2||{});setUpdRepo(s2?.config?.repo||'');setUpdBase(s2?.config?.base_url||'');setUpdKey(s2?.config?.public_key||'');}catch{}}}>{tr('Mises à jour du plugin','Plugin updates')}{pluginUpdate?.update_available?tr(' · nouvelle version',' · new version'):''}</ButtonItem></PanelSectionRow>
        </PanelSection>
</>}
        {show('downloads')&&<>
        <PanelSection title={tr('Installation des jeux','Game installs')}>
          <PanelSectionRow><SettingSwitch on={settings.games_auto_install!==false} layout="below" description={tr('Installe le jeu et ce qu’il lui faut dès la fin du téléchargement. Désactivé : « Continuer l’installation » dans Téléchargements ; certaines sources demandent qu’il soit activé.','Installs the game and what it needs as soon as the download ends. Off: Continue install in Downloads; some sources need it on.')} onClick={async()=>{const nv=settings.games_auto_install===false;await persistSetting({games_auto_install:nv},said.ok(tr(`Installation automatique des jeux : ${nv?'activé':'désactivé'}`,`Automatic game installs: ${nv?'on':'off'}`)));}}>{tr('Installation automatique des jeux','Automatic game installs')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><SettingChoice name="games_language" label={tr('Langue des jeux','Game language')} value={String(settings.games_language||'')} options={GAME_LANGUAGES.map(([data,label])=>({data,label:data?label:tr(label,'No preference')}))} description={tr('Seule cette langue est téléchargée quand la source les sépare (FitGirl « Selective Download »), et le jeu installé est réglé dessus quand c’est possible.','Only this language is downloaded when the source splits them (FitGirl “Selective Download”), and the installed game is set to it when possible.')} persist={nv=>persistSetting({games_language:nv},said.ok(tr(`Langue des jeux : ${gameLanguageName(nv)}`,`Game language: ${nv?gameLanguageName(nv):'No preference'}`)))}/></PanelSectionRow>
        </PanelSection>
        <PanelSection title={tr('Pendant une partie','While a game runs')}><PlaySettings settings={settings} persistSetting={persistSetting} Row={PanelSectionRow}/></PanelSection>
        <PanelSection title={tr('File de téléchargement','Download queue')}>
          <PanelSectionRow><SettingSwitch on={settings.one_download_at_a_time!==false} layout="below" description={tr('Limite tous les torrents du téléchargeur relié à un transfert actif. Les téléchargements directs ne sont pas concernés.','Limits every torrent of the connected downloader to one active transfer. Direct downloads are not affected.')} onClick={async()=>{const nv=!(settings.one_download_at_a_time!==false);await persistSetting({one_download_at_a_time:nv},said.ok(tr(`Un torrent à la fois : ${nv?'activé':'désactivé'}`,`One torrent at a time: ${nv?'on':'off'}`)));}}>{tr('Un torrent à la fois','One torrent at a time')}</SettingSwitch></PanelSectionRow>
        </PanelSection>
        <PanelSection title={tr('Téléchargements HTTP','HTTP downloads')}>
          <PanelSectionRow>
            <div style={{ fontSize:gdFont.meta, width: '100%' }}>
              <CxStatus tone="ok" label={<b>{am?.available ? `aria2c ${am.version || ''}` : tr('Moteur HTTP intégré','Built-in HTTP engine')}</b>}/>
              <div style={{ opacity: 0.6 }}>
                {am?.available ? `${am.source === 'system' ? tr('Paquet système','System package') : tr('Binaire du Catalogue','Catalog binary')} · ${am.binary}` : tr('aria2c est optionnel : téléchargements HTTPS et vérification checksum restent fonctionnels.','aria2c is optional: HTTPS downloads and checksum checks keep working.')}
              </div>
            </div>
          </PanelSectionRow>
          {/* Installer ⇄ Désinstaller share one slot so the focused row survives the switch. */}
          {am?.source === 'managed'
            ? <PanelSectionRow key="aria2-action"><ButtonItem onClick={uninstallAria2}>{tr('Désinstaller aria2c géré','Uninstall managed aria2c')}</ButtonItem></PanelSectionRow>
            : (!am?.available && am?.static_available) ? <PanelSectionRow key="aria2-action"><ButtonItem onClick={installAria2}><FaDownload /> {tr('Installer aria2c','Install aria2c')}</ButtonItem></PanelSectionRow> : null}
          {!am?.available && am?.static_available && (
            <>
              {(ariaNotice || am?.job?.phase === 'error') && <PanelSectionRow><CxMessage text={ariaNotice || said.error(am?.job?.error || tr('Échec','Failed'))}/></PanelSectionRow>}
              <PanelSectionRow><div style={{fontSize:gdFont.meta,opacity:.55}}>TLS CA: {am?.tls?.ca_bundle || tr('non détecté','not found')} · fallback curl: {am?.tls?.curl ? tr('disponible','available') : tr('absent','missing')}</div></PanelSectionRow>
            </>
          )}
        </PanelSection>
        <PanelSection title={tr('Téléchargements torrent','Torrent downloads')}>
          <PanelSectionRow>
            <ButtonItem layout="below" preferredFocus={ctx.lastBackView==='qbit'||undefined} data-gd-settings-open="qbit" description={qm?.managed ? `qBittorrent ${qm.version || ''} · ${qm.running ? tr('en marche','running') : tr('arrêté','stopped')}` : tr('Installer ou relier le téléchargeur','Install or connect the downloader')} onClick={() => setView('qbit')}>
              <FaDownload /> {qm?.managed ? tr('Gérer le téléchargeur','Manage the downloader') : tr('Installer / régler le téléchargeur','Install / set up the downloader')}
            </ButtonItem>
          </PanelSectionRow>
        </PanelSection>
</>}
        {show('games')&&<>
        <PanelSection title={tr('Jeux Windows','Windows games')}>
          <PanelSectionRow><SettingChoice name="preferred_runner" label={tr('Moteur Windows par défaut','Default Windows engine')} value={String(settings.preferred_runner||'auto')} options={['auto','proton','umu','wine',...(runnerNames[settings.preferred_runner]&&!['auto','proton','umu','wine'].includes(settings.preferred_runner)?[String(settings.preferred_runner)]:[])].map(data=>({data,label:runnerNames[data]}))} description={tr('Préférence pour les nouvelles installations Windows ; les jeux Linux et les choix propres aux jeux existants sont conservés.','Preference for new Windows installs; Linux games and the choices of existing games are kept.')} persist={nv=>persistSetting({preferred_runner:nv},said.ok(tr(`Moteur Windows par défaut : ${runnerNames[nv]||nv}`,`Default Windows engine: ${runnerNames[nv]||nv}`)))}/></PanelSectionRow>
          <PanelSectionRow><SettingChoice name="preferred_compat" label={tr('Version Proton préférée','Preferred Proton version')} value={String(settings.preferred_compat||'auto')} options={[{data:'auto',label:tr('Automatique','Automatic')},...tools.map((x:any)=>({data:String(x.path||''),label:String(x.name||x.path||'')})).filter((x:any)=>x.data),...(settings.preferred_compat&&settings.preferred_compat!=='auto'&&!preferredTool?[{data:String(settings.preferred_compat),label:tr('Personnalisé · outil non détecté','Custom · tool not found')}]:[])]} description={tools.length?tr('Utilisée avec Proton et UMU ; les choix propres à chaque jeu sont conservés.','Used with Proton and UMU; each game’s own choices are kept.'):tr('Aucune version Proton détectée. En installer une dans « Outils de compatibilité », plus bas sur cette page ; le choix Automatique reste disponible.','No Proton version found. Install one in “Compatibility tools”, further down this page; the Automatic choice stays available.')} persist={nv=>persistSetting({preferred_compat:nv},said.ok(tr(`Version Proton préférée : ${nv==='auto'?'Automatique':(tools.find((x:any)=>x.path===nv)?.name||nv)}`,`Preferred Proton version: ${nv==='auto'?'Automatic':(tools.find((x:any)=>x.path===nv)?.name||nv)}`)))}/></PanelSectionRow>
          <PanelSectionRow><SettingSwitch on={settings.crash_assist_managed !== false} layout="below" description={tr('Quand un jeu se ferme presque aussitôt, propose une autre façon de le lancer.','When a game closes almost at once, offers another way to start it.')} onClick={async()=>{const nv=settings.crash_assist_managed===false;await persistSetting({crash_assist_managed:nv},said.ok(tr(`Aide après un plantage des jeux du Catalogue : ${nv?'activée':'désactivée'}`,`Help after a Catalog game crashes: ${nv?'on':'off'}`)));}}>{tr('Aide après un plantage des jeux du Catalogue','Help after a Catalog game crashes')}</SettingSwitch></PanelSectionRow>
          {/* A game that closes within 15 s — the causes its own logs tell, with GameDeck's action when there is one (core/launch_causes.py). */}
          <PanelSectionRow><SettingSwitch on={settings.launch_diagnostic !== false} layout="below" description={tr('Quand un jeu se ferme en moins de 15 s ou n’ouvre aucune fenêtre, dit la cause probable et propose quoi faire.','When a game closes within 15 s or opens no window, tells the probable cause and offers what to do.')} onClick={async()=>{const nv=settings.launch_diagnostic===false;await persistSetting({launch_diagnostic:nv},said.ok(tr(`Diagnostic de lancement : ${nv?'activé':'désactivé'}`,`Launch diagnostic: ${nv?'on':'off'}`)));}}>{tr('Diagnostic de lancement','Launch diagnostic')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><SettingSwitch on={settings.crash_assist_external} layout="below" description={tr('Optionnel : signale aussi les arrêts très rapides des jeux Steam non gérés. Le Catalogue ne change pas leur Proton automatiquement.','Optional: also reports very quick stops of unmanaged Steam games. The Catalog doesn’t change their Proton automatically.')} onClick={async()=>{const nv=!settings.crash_assist_external;await persistSetting({crash_assist_external:nv},said.ok(tr(`Aide après un plantage des autres jeux : ${nv?'activée':'désactivée'}`,`Help after another game crashes: ${nv?'on':'off'}`)));}}>{tr('Aide après un plantage des autres jeux','Help after another game crashes')}</SettingSwitch></PanelSectionRow>
        </PanelSection>
        <PanelSection title={tr('Premier lancement des jeux Windows','First launch of Windows games')}><PanelSectionRow><SettingSwitch on={settings.windows_deps_auto!==false} layout="below" description={tr('Comme Steam au premier lancement : installe en silence les composants Windows fournis avec le jeu (DirectX, VC++, .NET…)','Like Steam on first launch: silently installs the Windows components shipped with the game (DirectX, VC++, .NET…)')} onClick={async()=>{const nv=!(settings.windows_deps_auto!==false);await persistSetting({windows_deps_auto:nv},said.ok(tr(`Composants Windows au 1er lancement : ${nv?'activé':'désactivé'}`,`Windows components on first launch: ${nv?'on':'off'}`)));}}>{tr('Composants Windows au 1er lancement','Windows components on first launch')}</SettingSwitch></PanelSectionRow></PanelSection>
        <PanelSection title={tr('Compatibilité','Compatibility')}>
          <PanelSectionRow><ButtonItem preferredFocus={ctx.lastBackView==='dependencies'||undefined} data-gd-settings-open="dependencies" layout="below" description={tr('Installe ou répare Proton et les autres outils de compatibilité, sans clavier','Installs or repairs Proton and the other compatibility tools, without a keyboard')} onClick={()=>setView('dependencies')}>{tr('Outils de compatibilité','Compatibility tools')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><div style={{fontSize:gdFont.meta,opacity:.7,lineHeight:1.45}}>{tr('Les correctifs pour jouer en ligne viennent des fichiers de chaque source : les trouver ne garantit pas une partie.','Patches to play online come from the files of each source: finding them does not guarantee a game.')}</div></PanelSectionRow>
        </PanelSection>
        {/* After the page's own switches, as the other text field of the settings (A opens the keyboard). */}
        <PanelSection title={tr('Pseudo dans les jeux','In-game name')}><PanelSectionRow><PlayerNameSettings value={settings.player_name || ''} persist={persistSetting}/></PanelSectionRow></PanelSection>
        <PanelSection title={tr('Mises à jour des jeux','Game updates')}>
<PanelSectionRow>
            <SettingSwitch on={settings.auto_updates} layout="below" description={updatesCheckedLine(ctx.catalogInfo?.synced_at)} onClick={async()=>{const nv=!settings.auto_updates;await persistSetting({auto_updates:nv},said.ok(tr(`Mises à jour automatiques des jeux : ${nv?'activé':'désactivé'}`,`Automatic game updates: ${nv?'on':'off'}`)))}}>
              {tr('Mises à jour automatiques des jeux','Automatic game updates')}
            </SettingSwitch>
          </PanelSectionRow>
<PanelSectionRow><SettingChoice name="update_window" label={tr('Plage horaire des mises à jour','Update time window')} value={String(settings.update_window||'')} options={['','2-6','0-8','1-7','22-6'].map(data=>({data,label:data?tr(data.replace('-',' h – ')+' h',data.replace('-',':00 – ')+':00'):tr('À toute heure','Any time')}))} description={tr('Heure locale de la machine. Cette plage limite le démarrage des mises à jour automatiques des jeux ; elle ne coupe pas une opération déjà lancée.','The machine’s local time. This window limits when automatic game updates start; it doesn’t stop an operation already running.')} persist={nv=>persistSetting({update_window:nv},said.ok(tr(`Plage de mise à jour : ${nv?nv.replace('-',' h – ')+' h':'à toute heure'}`,`Update window: ${nv?nv.replace('-',':00 – ')+':00':'any time'}`)))}/></PanelSectionRow>
<PanelSectionRow>
            <SettingSwitch on={settings.update_overwrite !== false} layout="below" description={tr('Les mises à jour gérées peuvent remplacer les fichiers existants du jeu.','Managed updates may replace the game’s existing files.')} onClick={async()=>{const nv=settings.update_overwrite===false;await persistSetting({update_overwrite:nv},said.ok(tr(`Écrasement pendant les mises à jour : ${nv?'activé':'désactivé'}`,`Overwrite during updates: ${nv?'on':'off'}`)))}}>
              {tr('Écraser les fichiers lors des mises à jour','Overwrite files during updates')}
            </SettingSwitch>
          </PanelSectionRow>
<PanelSectionRow><SettingSwitch on={settings.update_remove_old_files !== false} layout="below" description={tr('Retire les fichiers qu’une nouvelle version complète ne contient plus, sauf ceux qui ont changé. Sauvegardes et mods restent toujours.','Removes the files a new full version no longer holds, except those that changed. Saves and mods always stay.')} onClick={async()=>{const nv=settings.update_remove_old_files===false;await persistSetting({update_remove_old_files:nv},said.ok(tr(`Retrait des fichiers de l’ancienne version : ${nv?'activé':'désactivé'}`,`Remove the old version’s files: ${nv?'on':'off'}`)))}}>{tr('Retirer les fichiers de l’ancienne version','Remove the old version’s files')}</SettingSwitch></PanelSectionRow>
<PanelSectionRow>
            <SettingSwitch on={settings.update_backup} layout="below" description={tr('Pour revenir à la version d’avant après une mise à jour lancée à la main. Peut prendre beaucoup de place ; une mise à jour automatique garde toujours sa copie 14 jours.','To go back to the version before after an update started by hand. May take a lot of space; an automatic update always keeps its copy 14 days.')} onClick={async()=>{const nv=!settings.update_backup;await persistSetting({update_backup:nv},said.ok(tr(`Copie avant mise à jour : ${nv?'activée':'désactivée'}`,`Copy before an update: ${nv?'on':'off'}`)))}}>
              {tr('Copie avant mise à jour','Copy before an update')}
            </SettingSwitch>
          </PanelSectionRow>
<PanelSectionRow>
            <ButtonItem layout="below" description={tr('Les mises à jour reprises après un arrêt brutal, les copies de sécurité gardées, les mises à jour restées inachevées et l’historique.','The updates taken up again after a sudden stop, the safety copies kept, the updates left unfinished and the history.')} onClick={async()=>{const r=await actionRpc('get_update_safety_status', [], tr('Sécurité des mises à jour','Update safety'));if(r?.rpc_error)return;setMsg(tr(`Sécurité des mises à jour · reprises : ${r?.recovered_on_start||0} · copies gardées : ${r?.snapshots||0} · inachevées : ${r?.orphaned_transactions||0} · historique : ${r?.history_entries||0}`,`Update safety · taken up again: ${r?.recovered_on_start||0} · copies kept: ${r?.snapshots||0} · unfinished: ${r?.orphaned_transactions||0} · history: ${r?.history_entries||0}`))}}>
              {tr('Vérification des mises à jour','Update safety check')}
            </ButtonItem>
          </PanelSectionRow>
        </PanelSection>
</>}
        {show('saves')&&<>
        <PanelSection title={tr('Sauvegardes des parties','Game saves')}>
          <PanelSectionRow><SettingSwitch on={settings.saves_auto_backup!==false} layout="below" description={tr('Comme Steam Cloud, pour un jeu dont le dossier des sauvegardes est choisi dans Gérer › Sauvegardes.','Like Steam Cloud, for a game whose saves folder is set in Manage › Saves.')} onClick={async()=>{const nv=!(settings.saves_auto_backup!==false);await persistSetting({saves_auto_backup:nv},said.ok(tr(`Copie à la fin de chaque partie : ${nv?'activée':'désactivée'}`,`Copy at the end of each session: ${nv?'on':'off'}`)));}}>{tr('Copier à la fin de chaque partie','Copy at the end of each session')}</SettingSwitch></PanelSectionRow>
          {/* A copy just before a game starts and just after it ends, the N latest kept (core/session_saves.py). */}
          <PanelSectionRow><SettingSwitch on={settings.saves_session_backup===true} layout="below" description={tr('Une copie au lancement et une à la fermeture, à part des autres, pour annuler une partie ratée. Le jeu ne les attend pas.','One copy at launch and one at close, kept apart from the others, to undo a session gone wrong. The game does not wait for them.')} onClick={async()=>{const nv=settings.saves_session_backup!==true;await persistSetting({saves_session_backup:nv},said.ok(tr(`Retour à l’état d’avant une partie : ${nv?'activé':'désactivé'}`,`Going back to before a session: ${nv?'on':'off'}`)));}}>{tr('Pouvoir revenir à l’état d’avant une partie','Allow going back to before a session')}</SettingSwitch></PanelSectionRow>
          {settings.saves_session_backup===true&&<PanelSectionRow><SettingChoice name="saves_session_keep" label={tr('Copies de partie gardées','Session copies kept')} value={String(settings.saves_session_keep||3)} options={[1,3,5,10].map(n=>({data:String(n),label:String(n)}))} description={tr('Au-delà, les plus anciennes copies avant et après partie sont retirées ; les copies manuelles et celles de fin de session restent.','Past this number, the oldest before and after copies are removed; manual and end-of-session copies stay.')} persist={nv=>persistSetting({saves_session_keep:Number(nv)||3},said.ok(tr(`Copies de partie gardées : ${Number(nv)||3}`,`Session copies kept: ${Number(nv)||3}`)))}/></PanelSectionRow>}
          <PanelSectionRow><SettingSwitch on={settings.saves_ludusavi!==false} layout="below" description={tr('Ludusavi, s’il est installé, copie les parties des jeux du Catalogue avec celles des autres jeux. Désactivé : le Catalogue retire ce qu’il y avait ajouté.','Ludusavi, when it is installed, copies the saves of the Catalog’s games with the other games’. Off: the Catalog takes out what it had added.')} onClick={async()=>{const nv=!(settings.saves_ludusavi!==false);await persistSetting({saves_ludusavi:nv},said.ok(tr(`Jeux du Catalogue dans Ludusavi : ${nv?'oui':'non'}`,`The Catalog’s games in Ludusavi: ${nv?'yes':'no'}`)));}}>{tr('Ajouter les jeux du Catalogue à Ludusavi','Add the Catalog’s games to Ludusavi')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" description={tr(`Destination des copies : ${settings.saves_sync_dir||'~/Games/GameDeck/Saves'} · choisir un dossier Syncthing/Nextcloud pour synchroniser entre appareils`,`Copies go to: ${settings.saves_sync_dir||'~/Games/GameDeck/Saves'} · pick a Syncthing/Nextcloud folder to sync between devices`)} onClick={async()=>{const v=await pickFolder(settings.saves_sync_dir||status.home||'/');if(v)await persistSetting({saves_sync_dir:v},said.ok(tr('Dossier des sauvegardes enregistré','Saves folder saved')));}}>{tr('Dossier de synchronisation des sauvegardes…','Saves sync folder…')}</ButtonItem></PanelSectionRow>
          {/* Stays mounted after the reset (inert) so the controller focus is not dropped. */}
          <PanelSectionRow><ButtonItem aria-disabled={!settings.saves_sync_dir||undefined} onClick={()=>{if(!settings.saves_sync_dir)return;return persistSetting({saves_sync_dir:''},said.ok(tr('Dossier par défaut rétabli','Default folder restored')));}}>{settings.saves_sync_dir?tr('Revenir au dossier par défaut','Go back to the default folder'):<><CxIcon tone="ok"/> {tr('Dossier par défaut utilisé','Default folder in use')}</>}</ButtonItem></PanelSectionRow>

          </PanelSection>
        <PanelSection title={tr('Configuration du Catalogue','Catalog configuration')}>
          <PanelSectionRow><ButtonItem layout="below" description={tr('Copie configuration, catalogue, bibliothèque, clés API et choix d’images. Jeux, transferts et caches d’images régénérables exclus ; ce ZIP est à garder privé.','Copies the configuration, catalog, library, API keys and artwork choices. Games, transfers and rebuildable image caches are left out; keep this ZIP private.')} onClick={async()=>{const r=await runMaintenance('state_backup_create',[],tr('Sauvegarde du Catalogue','Backing up the Catalog'),120000,'state-backup');if(r?.ok)setMsg(said.ok(tr(`Sauvegarde complète créée : ${r.path}`,`Full backup created: ${r.path}`)));else if(!r?.rpc_error)setMsg(said.error(r?.error||tr('Sauvegarde impossible','Backup failed')));}}>{tr('Sauvegarder tout le Catalogue en un fichier…','Back up all of the Catalog to one file…')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" description={tr('Restaure une sauvegarde du Catalogue. Une copie de l’état actuel est faite avant ; les plugins sont ensuite rechargés.','Restores a Catalog backup. A copy of the current state is made first; the plugins are then reloaded.')} onClick={async()=>{const home=String(status?.home||'').replace(/\/$/,'');const root=home?`${home}/Games/GameDeck/Backups`:'/';const path=await pickFile(root,['zip']);if(!path)return;if(!await confirmAction(tr('Restaurer le Catalogue','Restore the Catalog'),tr('Cette opération remplace la configuration et l’état du Catalogue par le contenu du ZIP. Une sauvegarde de sécurité sera créée avant toute modification.','This replaces the Catalog’s configuration and state with the ZIP’s content. A safety backup is created before anything changes.'),tr('Restaurer','Restore')))return;const r=await runMaintenance('state_backup_restore',[path],tr('Restauration du Catalogue','Restoring the Catalog'),120000,'state-restore');if(r?.ok){const extra=r?.warning?` · ${r.warning}`:'';setMsg((r?.warning?said.warn:said.ok)(tr(`Catalogue restauré · ${r.restored} ${r.restored>1?'fichiers':'fichier'} · recharger les plugins${extra}`,`Catalog restored · ${r.restored} ${r.restored>1?'files':'file'} · reload the plugins${extra}`)));}else if(!r?.rpc_error)setMsg(said.error(r?.error||tr('Restauration impossible','Restore failed')));}}>{tr('Restaurer une sauvegarde du Catalogue…','Restore a Catalog backup…')}</ButtonItem></PanelSectionRow>
        </PanelSection>
</>}
        {show('catalog')&&<>
        <PanelSection title={tr('Catalogue','Catalog')}>
<PanelSectionRow><SettingSwitch on={settings.catalog_auto_sync} layout="below" description={tr('Met à jour les sources au démarrage du Catalogue, en arrière-plan','Updates the sources in the background when the Catalog starts')} onClick={async()=>{const nv=!settings.catalog_auto_sync;await persistSetting({catalog_auto_sync:nv},said.ok(tr(`Synchronisation catalogue au démarrage : ${nv?'activé':'désactivé'}`,`Catalog sync at startup: ${nv?'on':'off'}`)));}}>{tr('Synchronisation catalogue au démarrage','Catalog sync at startup')}</SettingSwitch></PanelSectionRow>
<PanelSectionRow><ButtonItem layout="below" description={tr('Retire les jeux que plus aucune source ne propose depuis 30 jours, et leurs raccourcis. Aucun jeu installé n’est supprimé.','Removes the games no source has offered for 30 days, and their shortcuts. No installed game is deleted.')} onClick={async()=>{if(!await confirmAction(tr('Nettoyer les anciennes entrées','Clean up old entries'), tr('Supprimer les entrées de sources disparues depuis plus de 30 jours ? Les jeux installés/adoptés et leurs fichiers sont toujours conservés.','Remove entries from sources gone for more than 30 days? Installed or adopted games and their files are always kept.'), tr('Nettoyer','Clean up')))return;setMsg(tr('Nettoyage du catalogue… progression détaillée ci-dessous.','Cleaning up the catalog… detailed progress below.'));const r=await runMaintenance('cleanup_catalog_stale',[30,false],tr('Nettoyage du catalogue','Cleaning up the catalog'),180000,'catalog-cleanup');if(!r?.ok){if(!r?.rpc_error)setMsg(said.error(r?.error||tr('Nettoyage impossible','Cleanup failed')));return;}setMaintenanceJob((prev:any)=>({...prev,kind:'catalog-cleanup',phase:'steam-shortcuts',current:tr('Nettoyage des raccourcis Steam','Cleaning up Steam shortcuts'),progress:100,detail:tr('Vérification de propriété du Catalogue','Checking Catalog ownership')}));const s=await cleanupGameDeckShortcutIds(r.steam_appids||[]);setMaintenanceJob((prev:any)=>({...prev,phase:'refresh',current:tr('Reconstruction des index et de l’interface','Rebuilding the indexes and the interface'),progress:100,detail:tr('Actualisation du catalogue','Refreshing the catalog')}));await refresh();const legacy=await cleanupLegacyGameDeckShortcuts();setMaintenanceJob((prev:any)=>({...prev,phase:'done',current:tr('Nettoyage terminé','Cleanup complete'),progress:100,detail:tr('Aucun fichier de jeu supprimé','No game file deleted')}));setMsg(said.ok(tr(`Nettoyage : ${r.removed||0} ${(r.removed||0)>1?'entrées obsolètes':'entrée obsolète'} · ${(s?.removed||0)+(legacy?.removed||0)} ${((s?.removed||0)+(legacy?.removed||0))>1?'raccourcis':'raccourci'} Steam (${legacy?.removed||0} hérités/orphelins) · ${r.artifacts_deleted||0} ${(r.artifacts_deleted||0)>1?'caches ou lanceurs':'cache ou lanceur'}${legacy?.relinked?` · ${legacy.relinked} ${legacy.relinked>1?'raccourcis rattachés':'raccourci rattaché'} à leur fiche`:''} · aucun fichier de jeu supprimé`,`Cleanup: ${r.removed||0} out-of-date ${(r.removed||0)>1?'entries':'entry'} · ${(s?.removed||0)+(legacy?.removed||0)} Steam ${((s?.removed||0)+(legacy?.removed||0))>1?'shortcuts':'shortcut'} (${legacy?.removed||0} legacy/orphaned) · ${r.artifacts_deleted||0} ${(r.artifacts_deleted||0)>1?'caches or launchers':'cache or launcher'}${legacy?.relinked?` · ${legacy.relinked} ${legacy.relinked>1?'shortcuts':'shortcut'} linked back to their game page`:''} · no game file deleted`)));}}>{tr('Nettoyer les anciennes entrées du catalogue…','Clean up old catalog entries…')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem preferredFocus={ctx.lastBackView==='catalog'||undefined} data-gd-settings-open="catalog" layout="below" description={tr('Ouvre l’écran Catalogue : synchronisation détaillée, association Steam, SteamGridDB, IGDB/PCGamingWiki et enrichissement des fiches.','Opens the Catalog screen: detailed sync, Steam matching, SteamGridDB, IGDB/PCGamingWiki and richer game pages.')} onClick={()=>setView('catalog')}>{tr('Ouvrir Catalogue & métadonnées','Open Catalog & metadata')}</ButtonItem></PanelSectionRow>
        </PanelSection>
        {/* After the page's own switches — the page opened on this text field, where A opens the keyboard. */}
        <PanelSection title={tr('Catalogue en ligne','Online catalog')}><PanelSectionRow><DiscoveryServiceSettings value={settings.gsh_discovery_url || ''} persist={persistSetting}/></PanelSectionRow></PanelSection>
</>}
        {/* Palettes (23/12): the console's Appearance section, the same in every console application, here even when GameDeck
            is alone — « Suivre la console » or GameDeck's own setting, the palette, the hues, the ink, text size and motion. */}
        {show('appearance')&&<div data-gd-appearance><style>{APPEARANCE_PANEL_CSS}</style><CxAppearanceSection plugin={GD_LOOK_PLUGIN} place={GD_PLACE}/></div>}
        {show('advanced')&&<>
        <PanelSection title={tr('Outils et dépendances','Tools and dependencies')}>
{!all&&<PanelSectionRow><ButtonItem preferredFocus={ctx.lastBackView==='dependencies'||undefined} data-gd-settings-open="dependencies" layout="below" description={tr('Proton, outils de téléchargement et de lancement','Proton, download and launch tools')} onClick={()=>setView('dependencies')}>{tr('Outils de compatibilité','Compatibility tools')}</ButtonItem></PanelSectionRow>}
<PanelSectionRow><ButtonItem preferredFocus={ctx.lastBackView==='provider-registry'||undefined} data-gd-settings-open="provider-registry" layout="below" description={tr('Registre facultatif : une liste de sources signée, des paquets vérifiés','Optional registry: a signed list of sources, checked packages')} onClick={()=>setView('provider-registry')}>{tr('Registre de sources signé','Signed source registry')}</ButtonItem></PanelSectionRow>
        </PanelSection>
        <PanelSection title={`${tr('Outils Proton détectés','Detected Proton tools')}${tools.length?` (${tools.length})`:''}`}>
          {tools.slice(0,8).map((x: any, i: number) => (
            <PanelSectionRow key={x.path || i}>
              <div data-gd-proton-tool style={{width:'100%',minWidth:0,padding:'3px 0'}}>
                <b style={{display:'block',overflowWrap:'break-word',lineHeight:1.25}}>{x.name || String(x)}</b>
                <div style={{ fontSize:gdFont.meta, opacity: 0.6, width:'100%', overflowWrap:'break-word', lineHeight:1.3, marginTop:2 }}>{x.path}</div>
              </div>
            </PanelSectionRow>
          ))}
          {tools.length>8&&<PanelSectionRow><div style={{fontSize:gdFont.meta,opacity:.6}}>+{((tools.length-8)+' '+((tools.length-8)>1?tr('autres','more'):tr('autre','more')))}{tr(' · liste complète dans « Outils de compatibilité »',' · full list in “Compatibility tools”')}</div></PanelSectionRow>}
          {!tools.length&&<PanelSectionRow><div style={{fontSize:gdFont.meta,opacity:.6}}>{tr('Aucun Proton détecté · installer GE-Proton depuis « Outils de compatibilité »','No Proton found · install GE-Proton from “Compatibility tools”')}</div></PanelSectionRow>}
        </PanelSection>
        <PanelSection title={tr('Manette et assistance','Controller and support')}>
          <PanelSectionRow><SettingSwitch on={settings.controller_advanced_manual} layout="below" description={tr('Affiche les champs de chemin/ID pour dépannage. Le flux normal utilise des sélecteurs.','Shows path/ID fields for troubleshooting. The normal flow uses pickers.')} onClick={async()=>{const nv=!settings.controller_advanced_manual;await persistSetting({controller_advanced_manual:nv},said.ok(tr(`Saisie manuelle avancée : ${nv?'activé':'désactivé'}`,`Advanced manual entry: ${nv?'on':'off'}`)));}}>{tr('Saisie manuelle avancée','Advanced manual entry')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><ButtonItem preferredFocus={ctx.lastBackView==='onboarding'||undefined} data-gd-settings-open="onboarding" onClick={()=>{setWizardStep(0);setView('onboarding');}}>{tr('Relancer l’assistant initial','Run the setup assistant again')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" description={tr('Prépare un rapport à joindre en cas de problème, sans donnée personnelle.','Prepares a report to attach when something goes wrong, without personal data.')} onClick={async()=>{const r=await actionRpc('export_controller_diagnostic', [collectFrontendTelemetry()], tr('Export de la vérification','Exporting the check'));setMsg(r?.ok?said.ok(tr('Rapport prêt. « Envoyer le diagnostic sur mon téléphone » le récupère.','Report ready. “Send the diagnostic to my phone” gets it.')):said.error(r?.error||tr('Le rapport n’a pas pu être préparé. Réessayer.','The report could not be prepared. Try again.')));}}>{tr('Exporter un diagnostic partageable','Export a shareable diagnostic')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" description={tr('Un QR code à scanner : le téléphone reçoit le rapport et les journaux, sans donnée personnelle.','A QR code to scan: the phone gets the report and the logs, without personal data.')} onClick={async()=>{const r=await openDiagnosticShare();if(r?.ok&&!r?.closed)setMsg(said.ok(tr('Partage diagnostic ouvert sur le réseau local','Diagnostic sharing open on the local network')));else if(r?.error)setMsg(said.error(r.error));}}>{tr('Envoyer le diagnostic sur mon téléphone…','Send the diagnostic to my phone…')}</ButtonItem></PanelSectionRow>
        </PanelSection>
        <PanelSection title={tr('Diagnostics','Diagnostics')}>
          <PanelSectionRow>
            <ButtonItem onClick={async () => setDiag(await actionRpc('first_run', [], tr('Vérification du système','System check')))}>{tr('Diagnostic système','System check')}</ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow><div data-gd-background-workers style={{fontSize:gdFont.meta,opacity:.85,lineHeight:1.35}}>{backgroundWorkersLine(readTelemetrySource('background_workers'))}</div></PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below" description={tr('Remet en ordre sans rien supprimer : jeux installés, lanceurs du Catalogue et images manquantes déjà connues.','Puts things in order without deleting anything: installed games, the Catalog launchers and missing images already known.')} onClick={async()=>{const r=await runMaintenance('reconcile_runtime_state',[80],tr('Réparation sur place','Repair on the spot'),120000,'runtime-reconcile');if(r?.rpc_error)return;await refresh();setMsg(r?.ok?said.ok(tr(`Réconciliation : ${r.presence_changed||0} ${(r.presence_changed||0)>1?'états':'état'} · ${r.launchers_repaired||0} ${(r.launchers_repaired||0)>1?'lanceurs':'lanceur'} · ${r.artwork_repaired||0} ${(r.artwork_repaired||0)>1?'images':'image'}`,`Reconciled: ${r.presence_changed||0} ${(r.presence_changed||0)>1?'states':'state'} · ${r.launchers_repaired||0} ${(r.launchers_repaired||0)>1?'launchers':'launcher'} · ${r.artwork_repaired||0} artwork`)):`${said.warn(tr('Réconciliation partielle','Partial reconciliation'))} · ${r?.presence_error||r?.catalog_error||tr('voir les journaux','see the logs')}`);}}>{tr('Réconcilier l’état local du Catalogue','Reconcile the Catalog’s local state')}</ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below"
              description={tr('Vérifications sans effet sur le système : Steam, Téléchargements, outils de compatibilité, sources et installations.','Checks with no effect on the system: Steam, Downloads, compatibility tools, sources and installs.')}
              onClick={async()=>{
                if(smoke?.polling)return;
                const resume=!!smoke?.running,owner=targetSmokeEpoch();
                setSmoke({...smoke,running:true,polling:true});
                setMsg(resume?tr('Consultation du diagnostic…','Reading the diagnostic…'):tr('Tests Gaming Mode en cours…','Gaming Mode tests running…'));
                try{
                  const initial=resume?await passiveRpc('run_target_smoke',['status'],10000):await actionRpc('run_target_smoke',['start'],tr('Essais du mode Jeu','Game Mode trials'),15000);
                  if(owner!==targetSmokeEpoch())return;
                  if(initial?.rpc_error){setSmoke({...smoke,running:false,polling:false});return;}
                  const status=await pollTargetSmoke(passiveRpc,initial,(progress:any)=>{
                    setSmoke((previous:any)=>({...previous,running:true,polling:true,progress}));
                    setMsg(targetSmokeLabel(progress));
                  },{ownerEpoch:owner});
                  if(status?.disposed)return;
                  if(status?.pending){setSmoke((previous:any)=>({...previous,running:true,polling:false,progress:status}));setMsg(targetSmokeLabel(status)+tr(' · Le diagnostic continue. Consulter à nouveau ses résultats.',' · The diagnostic is still running. Check its results again.'));return;}
                  if(status?.phase==='idle'||status?.phase==='cancelled'||status?.ok===false){setSmoke({running:false,polling:false});setMsg(status?.error?sanitizeFrontendError(status.error):tr('Diagnostic terminé ou nouvelle session : relancer le test.','Diagnostic finished or new session: run the test again.'));return;}
                  const r=status?.result || status;
                  if(!Array.isArray(r?.checks)){setSmoke({running:false,polling:false});setMsg(tr('Réponse du diagnostic incomplète : consulter les journaux.','Incomplete diagnostic response: check the logs.'));return;}
                  const off=(key:string)=>settings.steam_integrations===false||settings[key]===false;
                  const bridge=getSteamDownloadsBridgeStatus();
                  const nativeV2=getSteamNativeV2BridgeStatus();
                  const tileBadges=getTileBadgeStatus();
                  const frontend=[
                    {id:'steamclient-api',label:'SteamClient.Apps',ok:!!(window as any).SteamClient?.Apps?.AddShortcut,severity:'fail',detail:(window as any).SteamClient?.Apps?.AddShortcut?tr('API raccourcis disponible','Shortcut API available'):tr('SteamClient.Apps.AddShortcut indisponible','SteamClient.Apps.AddShortcut unavailable')},
                    {id:'downloads-bridge',label:tr('Intégration Téléchargements de Steam','Steam Downloads integration'),ok:off('steam_downloads_integration')||!!bridge.mounted,severity:off('steam_downloads_integration')?'warn':'fail',detail:off('steam_downloads_integration')?tr('désactivé dans les paramètres','turned off in settings'):tr(`Intégration ${bridge.mounted?'en place':'absente'} · page Téléchargements ${bridge.steamDocument?'reconnue':'pas encore reconnue'}${bridge.lastError?` · dernière erreur : ${bridge.lastError}`:''}`,`Integration ${bridge.mounted?'in place':'missing'} · Downloads page ${bridge.steamDocument?'recognised':'not recognised yet'}${bridge.lastError?` · last error: ${bridge.lastError}`:''}`)},
                    {id:'steam-native-v2',label:'Steam Native V2',ok:off('steam_native_v2')||!!(nativeV2.mounted&&nativeV2.steamDocument),severity:off('steam_native_v2')?'warn':'fail',detail:off('steam_native_v2')?tr('désactivé dans les paramètres','turned off in settings'):`mounted=${nativeV2.mounted} · steamDocument=${nativeV2.steamDocument} · search=${nativeV2.searchHost} · store=${nativeV2.storeHost}${nativeV2.lastError?` · ${nativeV2.lastError}`:''}`},
                    {id:'tile-badges',label:tr('Badges bibliothèque','Library badges'),ok:off('steam_tile_badges')||!!(tileBadges.mounted&&tileBadges.steamDocument),severity:off('steam_tile_badges')?'warn':'fail',detail:off('steam_tile_badges')?tr('désactivés dans les paramètres','turned off in settings'):`mounted=${tileBadges.mounted} · steamDocument=${tileBadges.steamDocument} · badges=${tileBadges.badges}${tileBadges.lastError?` · ${tileBadges.lastError}`:''}`}
                  ];
                  const checks=[...(r?.checks||[]),...frontend];
                  const passed=checks.filter((x:any)=>x.ok).length;
                  const warnings=checks.filter((x:any)=>!x.ok&&x.severity==='warn').length;
                  const failed=checks.filter((x:any)=>!x.ok&&x.severity!=='warn').length;
                  const full={...r,running:false,polling:false,checks,bridge,summary:{total:checks.length,passed,warnings,failed,ok:failed===0}};
                  setSmoke(full);
                  setMsg(tr(`Tests Gaming Mode · ${passed}/${checks.length} OK · ${warnings} ${warnings>1?'avertissements':'avertissement'} · ${failed} ${failed>1?'échecs':'échec'}`,`Gaming Mode tests · ${passed}/${checks.length} OK · ${warnings} ${warnings>1?'warnings':'warning'} · ${failed} ${failed>1?'failures':'failure'}`));
                }catch(e:any){if(owner!==targetSmokeEpoch())return;setSmoke((previous:any)=>({...previous,running:true,polling:false}));setMsg(tr('Diagnostic temporairement injoignable : ','Diagnostic temporarily unreachable: ')+sanitizeFrontendError(e));}
              }}
            >
              <FaWrench /> {smoke?.running?(smoke?.polling?tr('Diagnostic en cours…','Diagnostic running…'):tr('Consulter le diagnostic en cours','View the running diagnostic')):tr('Tester Gaming Mode','Test Gaming Mode')}
            </ButtonItem>
          </PanelSectionRow>
          {smoke?.summary && (
            <PanelSectionRow>
              <div style={{width:'100%',fontSize:gdFont.meta,lineHeight:1.45}}>
                <b><CxIcon tone={smoke.summary.failed===0?'ok':'error'}/> {smoke.summary.passed}/{smoke.summary.total} {tr('tests OK','tests passed')}</b>
                {smoke.summary.warnings>0&&<span> · {(smoke.summary.warnings+' '+(smoke.summary.warnings>1?tr('avertissements','warnings'):tr('avertissement','warning')))}</span>}
                {smoke.summary.failed>0&&<span> · {(smoke.summary.failed+' '+(smoke.summary.failed>1?tr('échecs','failures'):tr('échec','failure')))}</span>}
                <div style={{marginTop:6}}>
                  {(smoke.checks||[]).map((x:any)=><div key={x.id} style={{padding:'3px 0',opacity:x.ok?0.9:1}}>
                    <b><CxIcon tone={x.ok?'ok':x.severity==='warn'?'warn':'error'}/> {x.label}</b>{x.detail?` · ${x.detail}`:''}
                  </div>)}
                </div>
              </div>
            </PanelSectionRow>
          )}
          {diag?.tools?.map((x: any) => (
            <Fragment key={x.id}>
              <PanelSectionRow><Tool x={x} /></PanelSectionRow>
            </Fragment>
          ))}
        </PanelSection>
        <PanelSection title={tr('Logs','Logs')}>
          <PanelSectionRow>
            <ButtonItem preferredFocus={ctx.lastBackView==='logs'||undefined} data-gd-settings-open="logs" description={tr('Erreurs récentes de l’interface, du service du Catalogue et de Steam, puis le journal','Recent errors from the interface, the Catalog’s service and Steam, then the log')} onClick={() => setView('logs')}>{tr('Ouvrir le journal','Open the log')}</ButtonItem>
          </PanelSectionRow>
        </PanelSection>
        {!all&&<PanelSection title={tr('Vue complète','Full view')}><PanelSectionRow><ButtonItem layout="below" preferredFocus={ctx.lastBackView==='settings:all'||undefined} data-gd-settings-category="all" description={tr('Tous les réglages des sept pages, les uns sous les autres.','Every setting of the seven pages, one under the other.')} onClick={()=>setView('settings:all')}>{tr('Tous les réglages sur une page','All settings on one page')}</ButtonItem></PanelSectionRow></PanelSection>}
</>}
        {/* charter § 9 (3.5.1): « À propos » is the one place that names the product, with its version */}
        {page==='settings'&&<PanelSection title={tr('À propos','About')}><PanelSectionRow><div data-gd-about style={{fontSize:gdFont.meta,opacity:.75}}>GameDeck {ctx.frontendVersion || tr('version inconnue','unknown version')}{status.version&&status.version!==ctx.frontendVersion?tr(` · service ${status.version}`,` · service ${status.version}`):''}</div></PanelSectionRow></PanelSection>}
  </>;
  if(rail){
    const icons:Record<string,any>={general:ctx.FaCog,downloads:FaDownload,games:ctx.FaPlay,saves:ctx.FaDatabase,catalog:ctx.FaBook,appearance:ctx.FaImage,advanced:FaWrench};
    return <ControllerScreen onBack={back} fullscreen={fullscreen}><SettingsLook>
      <SettingsReturnFocus view={page} from={ctx.lastBackView} enabled={false}>
        {/* « Téléchargements », « Jeux et lancement »: whole at the largest text, as in the Catalogue's own column */}
        <div ref={watchRailIn} style={{ display: 'contents' }}><CxRailPage title={titles.settings} sub={tr('Catalogue','Catalog')} rubrics={pages.map(({ id, label }) => ({ id, label, icon: icons[id] }))} open={current} onPick={switchTo} onBack={back}>
          <SettingsPageContent back={settingsReturnSelector(page,ctx.lastBackView)}>{content}{msg && <CxMessage text={msg}/>}</SettingsPageContent>
        </CxRailPage></div>
      </SettingsReturnFocus>
    </SettingsLook></ControllerScreen>;
  }
  return (
      <ControllerScreen onBack={back} fullscreen={fullscreen}><SettingsLook>
        <SettingsReturnFocus view={page} from={ctx.lastBackView} enabled={!ctx.storeMode}>
        {header(title)}
        {!current&&(()=>{
          // The Quick Access panel: the seven pages in a list; B from one of them comes back to it, on that page.
          const from=String(ctx.lastBackView||'').replace(/^settings:/,'');
          const rows=pages.map(p=>({...p,open:enter('settings:'+p.id,()=>setView('settings:'+p.id))}));
          return <PanelSection title={tr('Catégories','Categories')}>
          <div data-gd-settings-categories><ControllerGrid items={rows} preferredIndex={rows.map(row=>row.id).indexOf(FORMER[from]||from)} minItemWidth={270} maxColumns={2} fallbackColumns={1} gap={12}
            renderItem={item=><ButtonItem key={item.id} preferredFocus={ctx.lastBackView==='settings:'+item.id||undefined} data-gd-settings-category={item.id} description={item.description} onClick={item.open}>{item.label}</ButtonItem>}/></div>
        </PanelSection>;})()}
        {content}
        {msg && <CxMessage text={msg}/>}
        </SettingsReturnFocus>
      </SettingsLook></ControllerScreen>
    );
}
