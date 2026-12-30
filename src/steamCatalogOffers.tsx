import {withReleaseContext,releaseListError,emptyReleaseList} from './core/releaseListContext';
import { useEffect, useRef, useState } from 'react';
import { DialogButton, Navigation } from '@decky/ui';
import { FaDownload, FaWrench } from 'react-icons/fa';
import { openInstallDialog, takeInstallDialogError } from './steamLike';
import type { CatalogGame } from './steamCatalogState';
import { catalogByAppId, catalogCacheState, refreshCatalogCache, rpc, safeRpc, shortcutInfo, GD_LAUNCHER_MARKER, normalizeSteamPath, isCommunityLauncherPath, isOtherLauncherPath } from './steamCatalogState';
import { useStoreOfferResolution } from './steamCatalogStoreResolve';
import { syncCatalogShortcut } from './steamCatalogSync';
import { enrichAdoptedGame } from './core/adoptionEnrichment';
import { primaryActionStyle, secondaryActionStyle } from './steamCatalogStyles';
import { sanitizeFrontendError } from './core/frontendError';
import { CatalogPlayResolved } from './steamCatalogManagedPlay';
import { GameDeckPlayShell } from './steamCatalogShell';
import { BusyButton } from './controllerBusyButton';
import { takeSteamFocus } from './core/steamFocus';
import { tr, said } from './core/i18n';
import { CxMessage } from './ui/gd';
export function CatalogPlay({ appId, initial, nativePlayPreserved = false }: { appId: number; initial?: CatalogGame | null; nativePlayPreserved?: boolean }) {
  const appIdMatches=(row:any)=>{
    const sid=Number(row?.steam_appid||0);
    if(!sid)return false;
    const a=appId>>>0,s=sid>>>0;return a===s;
  };
  const snapshot=()=>{const row=(initial&&appIdMatches(initial)?initial:catalogByAppId(appId));return row&&appIdMatches(row)?row:null;};
  const [g,setG]=useState<CatalogGame|null>(()=>snapshot());
  useEffect(()=>{
    let alive=true;let timer:any;let attempts=0;
    // Clear the previous game's state synchronously before the backend lookup.
    // Otherwise a fast A-button press can open the previous game's release dialog.
    setG(snapshot());
    const load=async()=>{
      // A 'gamedeck-catalog-changed' event arriving while a retry is pending used to
      // start a second, independent polling chain (one more per event).
      clearTimeout(timer);
      let row:any=null;
      try{
        row=await rpc('get_catalog_by_appid')(appId);
        if(alive && row){
          setG(row);
          return;
        }
      }catch{}
      // Do not test the captured React state here: when the effect starts with
      // g=null that closure stays null after setG(), which previously caused an
      // endless 750 ms RPC loop even after the game had loaded successfully.
      // Unknown/removed entry: back off (0.75 s → 10 s) instead of 80 RPC/min forever.
      if(alive && !row)timer=setTimeout(load,Math.min(10000,750*2**Math.min(attempts++,4)));
    };
    const changed=()=>{attempts=0;void load();};
    window.addEventListener('gamedeck-catalog-changed',changed);
    void load();
    return()=>{alive=false;clearTimeout(timer);window.removeEventListener('gamedeck-catalog-changed',changed);};
  },[appId,initial?.id]);
  if(!g){
    return <GameDeckPlayShell>
      <div style={{fontWeight:700}}>{tr('Catalogue','Catalog')}</div>
      <div style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',opacity:.7}}>{tr('Chargement de l’état du jeu…','Loading the game state…')}</div>
    </GameDeckPlayShell>;
  }
  return <CatalogPlayResolved key={`${appId}-${g.id}`} initial={g} appId={appId} nativePlayPreserved={nativePlayPreserved}/>;
}
export function ExistingShortcutOffer({appId}:{appId:number}){
  const [match,setMatch]=useState<any>(null),[busy,setBusy]=useState(false),[msg,setMsg]=useState(''),[adopted,setAdopted]=useState<CatalogGame|null>(null),[managed,setManaged]=useState<CatalogGame|null>(null);
  const adopting=useRef(false);
  const adoptedAnchor=useRef<HTMLSpanElement|null>(null);
  useEffect(()=>{let alive=true;setManaged(null);(async()=>{try{
    const info=await shortcutInfo(appId);
    if(isCommunityLauncherPath(info?.executable)||isOtherLauncherPath(info?.executable)){if(alive)setMatch({matched:false});return;}
    const exe=normalizeSteamPath(info?.executable);
    // Cold Steam starts do not always expose strShortcutExe synchronously. The router
    // therefore may conservatively classify an old uninstalled GameDeck tile as an
    // external shortcut. Once Steam confirms our launcher, immediately restore managed
    // semantics so the native Jouer node becomes Installer instead of offering adoption.
    if(exe && (exe.includes(GD_LAUNCHER_MARKER)||exe.includes('/gamedeck/launchers/'))){
      const row=catalogByAppId(appId)||await safeRpc('get_catalog_by_appid',appId);
      if(alive&&row?.id){setManaged(row);setMatch(null);return;}
    }
    const r=await rpc('match_existing_shortcut')(info);if(alive)setMatch(r);
  }catch{if(alive)setMatch({matched:false});}})();return()=>{alive=false};},[appId]);
  // The pressed « Gérer avec GameDeck » button is replaced by the managed row; hand
  // the controller to that row's first action once (user-initiated, never repeated).
  useEffect(()=>{
    if(!adopted)return;
    const timer=setTimeout(()=>{
      const host=adoptedAnchor.current?.parentElement;
      const first=host?.querySelector<HTMLElement>('.gd-native-managed-actions > *')||null;
      takeSteamFocus(first);
    },120);
    return()=>clearTimeout(timer);
  },[adopted?.id]);
  // Once adopted, render the real managed view immediately. The old static
  // "Raccourci adopté" card hid the update/Gérer actions until the page was reopened.
  if(managed)return <CatalogPlay appId={appId} initial={managed} nativePlayPreserved/>;
  if(adopted)return <><span ref={adoptedAnchor} style={{display:'none'}}/><CatalogPlay appId={appId} initial={adopted} nativePlayPreserved/></>;
  if(!match?.matched || match?.already_managed || !match?.game)return null;
  const g=match.game as CatalogGame;
  // Its details are completed in the background (core/adoptionEnrichment); a failure there leaves the game adopted
  const enrichAfterAdoption=(seed:any)=>{void enrichAdoptedGame(appId,seed,String(g.id)).catch(()=>{});};
  const adopt=async()=>{if(adopting.current)return;adopting.current=true;setBusy(true);setMsg('');try{
    const info=await shortcutInfo(appId);const r=await rpc('adopt_existing_shortcut')(g.id,info);
    if(r?.ok){
      // Association/path ownership is already durable at this point. Render the managed
      // row immediately and let all optional network enrichment continue in background.
      const immediate=r.catalog?.id?r.catalog:{...g,installed:true,installed_game_id:r?.game?.id||g.installed_game_id,installed_version:r?.game?.manual_version||r?.game?.version||g.installed_version,adopted_shortcut:true,adopted_external:true,steam_appid:appId};
      setAdopted(immediate);setMsg(r?.version_detection?.version?said.ok(tr(`Suivi par le Catalogue · version ${r.version_detection.version} trouvée · détails complétés en arrière-plan`,`Followed by the Catalog · version ${r.version_detection.version} found · details filled in the background`)):said.ok(tr('Suivi par le Catalogue · dossier du jeu gardé · détails complétés en arrière-plan','Followed by the Catalog · game folder kept · details filled in the background')));
      enrichAfterAdoption(immediate);}
    else setMsg(said.error(r?.error||tr('Adoption impossible','Could not adopt')));
  }catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}finally{adopting.current=false;setBusy(false)}};
  return <GameDeckPlayShell autoFocus={false}>
    <div className="gd-adopt-header" data-gamedeck-linear-actions="1">
      <div className="gd-header-row"><div><b>{tr('Jeu déjà présent sur la console','Game already on the console')}</b><div className="gd-subline">{tr('Correspondance','Match')} {Math.round(Number(match.score||0)*100)}% · {((g.source_count||g.sources?.length||0)+' '+((g.source_count||g.sources?.length||0)>1?'sources':'source'))}</div></div><span className="gd-state-pill">Non-Steam</span></div>
      {/* left-aligned under Steam's Play row (was the right grid column): ↓ from Play lands here. */}
      <div className="gd-action-row gd-adopt-action-row"><BusyButton className="gd-secondary-action gd-adopt-manage-action" style={secondaryActionStyle} busy={busy} onClick={adopt}><FaWrench/> {busy?tr('Adoption…','Adopting…'):tr('Gérer avec le Catalogue','Manage with the Catalog')}</BusyButton></div>
    </div>
    <div style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',opacity:.75}}>{tr('Jouer reste entièrement natif Steam. L’action du Catalogue est placée au plus près de cette rangée afin de limiter les sauts de navigation.','Play stays fully native to Steam. The Catalog action sits right next to this row to keep navigation short.')}</div>
    {msg&&<div className="gd-message"><CxMessage text={msg} style={{marginTop:0}}/></div>}
  </GameDeckPlayShell>;
}
export function UnavailableSteamOffer({appId}:{appId:number}){
  const [watching,setWatching]=useState(false),[busy,setBusy]=useState(false),[msg,setMsg]=useState('');
  const {found,checking}=useStoreOfferResolution(appId); // re-check after boot
  useEffect(()=>{let alive=true;(async()=>{try{const r=await rpc('get_catalog_availability_watch')(appId);if(alive)setWatching(!!r?.watching);}catch{}})();return()=>{alive=false};},[appId]);
  const pressing=useRef(false);
  const toggle=async()=>{if(pressing.current)return;pressing.current=true;setBusy(true);setMsg('');try{
    const r=watching?await rpc('unwatch_catalog_availability')(appId):await rpc('watch_catalog_availability')(appId,'');
    if(r?.ok){setWatching(!watching);setMsg(watching?tr('Surveillance retirée','No longer watched'):said.ok(tr('Le Catalogue préviendra dès qu’une source installable apparaîtra','The Catalog will tell you as soon as an installable source shows up')));}
    else setMsg(said.error(r?.error||tr('Action impossible','Action failed')));
  }catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}finally{pressing.current=false;setBusy(false)}};
  if(found)return <NativeSteamOffer appId={appId} initial={found}/>;
  const pending=checking&&catalogCacheState()!=='loaded';
  return <GameDeckPlayShell autoFocus={false}>
    <div className="gd-header-row"><div><b>{tr('Catalogue','Catalog')}</b><div className="gd-subline">{pending?tr('Vérification des versions du Catalogue…','Checking Catalog versions…'):tr('Aucune version du Catalogue disponible pour ce jeu.','No Catalog version available for this game.')}</div></div><span className="gd-state-pill">{pending?tr('Vérification…','Checking…'):tr('Indisponible','Unavailable')}</span></div>
    <div className="gd-action-row gd-watch-action-row" data-gamedeck-linear-actions="1"><BusyButton className="gd-secondary-action gd-watch-action" style={secondaryActionStyle} busy={busy} onClick={toggle}><FaDownload/> {busy?tr('Mise à jour…','Updating…'):watching?tr('Ne plus surveiller','Stop watching'):tr('Télécharger quand dispo','Download when available')}</BusyButton></div>
    {msg&&<div className="gd-message"><CxMessage text={msg} style={{marginTop:0}}/></div>}
  </GameDeckPlayShell>;
}
/** How long the Catalogue's offer on a Steam page waits for Steam's facts of the game before its install question. */ export const STORE_FACTS_WAIT_MS=3000;
/** Steam's own word that the player owns the game (or borrows it from their family): its page then has Steam's « Installer ». */
export function steamOwns(appId:number):boolean{try{const o=(globalThis as any).appStore?.GetAppOverviewByAppID?.(appId);return !!o&&(o.BIsOwned?.()===true||o.BIsBorrowed?.()===true);}catch{return false;}}
export function NativeSteamOffer({appId,initial,nativeStatus}:{appId:number;initial:CatalogGame;nativeStatus?:any}){
  const [g,setG]=useState<CatalogGame>(initial),[busy,setBusy]=useState(''),[msg,setMsg]=useState(''),[native,setNative]=useState<any>(nativeStatus===undefined?null:nativeStatus),[linked,setLinked]=useState<CatalogGame|null>(null);
  const opening=useRef(false);useEffect(()=>{setG(initial);setLinked(null);let alive=true;if(nativeStatus!==undefined){setNative(nativeStatus);return()=>{alive=false};}setNative(null);void safeRpc('get_native_steam_install_status',initial.id,appId).then((r:any)=>{if(alive)setNative(r)});return()=>{alive=false};},[appId,initial.id,initial.installed_game_id,initial.steam_native_link,nativeStatus]);
  if(linked||(g.installed&&g.steam_native_link))return <CatalogPlayResolved initial={linked||g} appId={appId} nativePlayPreserved/>;
  const link=async()=>{if(opening.current)return;opening.current=true;setBusy(tr('Liaison…','Linking…'));setMsg('');try{const r=await safeRpc('link_native_steam_install',g.id,appId);if(r?.ok&&r?.catalog){await refreshCatalogCache();setLinked(r.catalog);setMsg(r?.version_detection?.version?said.ok(tr(`Installation Steam liée · version ${r.version_detection.version}`,`Steam install linked · version ${r.version_detection.version}`)):said.ok(tr('Installation Steam liée · version locale à confirmer','Steam install linked · local version to confirm')));try{window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed',{detail:{id:g.id,reason:'steam-native-link'}}));}catch{}}else setMsg(said.error(r?.error||tr('Liaison impossible','Could not link')));}catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}finally{opening.current=false;setBusy('')}};
  // Keep the historical Steam-like download path intact for games that are not installed natively.
  // Nothing downloads before the question: its versions are looked for (Steam's facts of the game asked first, never longer than STORE_FACTS_WAIT_MS)
  const install=async()=>{if(opening.current)return;opening.current=true;setBusy(tr('Recherche des versions…','Looking for versions…'));setMsg('');try{
    try{await rpc('set_catalog_store_appid')(g.id,appId);let bound:any;await Promise.race([Promise.resolve(rpc('enrich_catalog_store')(g.id,appId)).catch(()=>null),new Promise(r=>{bound=setTimeout(r,STORE_FACTS_WAIT_MS);})]);clearTimeout(bound);}catch{}
    const fresh0=(await rpc('get_catalog_entry')(g.id)) || g;let sources=fresh0.sources||[],none=tr('Aucune version installable','No installable version');
    try{const live=await rpc('get_catalog_release_choices')(g.id);if(releaseListError(live)){setMsg(said.error(releaseListError(live)));return;}if(live?.ok&&Array.isArray(live.items)){sources=live.items;none=emptyReleaseList(live,none);}}catch{}
    if(!sources.length){setMsg(said.error(none));return;}
    const choice=await openInstallDialog(String(fresh0.title||g.title||''),sources,0,appId,String(fresh0.installed_version||''),fresh0);
    if(!choice){const err=takeInstallDialogError();if(err)setMsg(said.error(tr('Fenêtre d’installation indisponible : ','Install window unavailable: '))+err);return;}
    const src=(choice.source||sources[Math.min(Number(choice.sourceIndex||0),Math.max(0,sources.length-1))]);const options:any=withReleaseContext(choice.installRoot&&!choice.isDefault?{install_root:choice.installRoot}:{},src,choice.downloadOnly);if(choice.variantId)options.variant_id=String(choice.variantId);
    setBusy(tr('Ajout aux téléchargements…','Adding to the downloads…'));const r=await rpc('install_catalog')(g.id,src?.provider||'',src?.id||'',options);
    if(r?.ok&&r?.queued){setMsg(said.ok(tr('Ajouté aux téléchargements du Catalogue','Added to the Catalog downloads')));try{Navigation.Navigate('/library/downloads')}catch{}}
    else if(r?.ok){const fresh=await rpc('get_catalog_entry')(g.id);if(fresh){await syncCatalogShortcut(fresh,true);await refreshCatalogCache();setG(fresh);}setMsg(said.ok(tr('Installé · entrée Steam-like du Catalogue créée','Installed · Steam-like Catalog entry created')));}
    else setMsg(said.error(r?.error||tr('Échec','Failed')));
  }catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}finally{opening.current=false;setBusy('')}};
  if(g.installed&&!g.steam_native_link)return <GameDeckPlayShell autoFocus={false}><div className="gd-header-row"><div><b>{tr('Catalogue','Catalog')}</b><div className="gd-subline">{tr('Ce jeu est déjà géré par une autre installation du Catalogue.','This game is already managed by another Catalog install.')}</div></div><span className="gd-state-pill">{tr('Déjà lié','Already linked')}</span></div></GameDeckPlayShell>;
  const checking=native===null,installed=!!native?.ok&&!!native?.installed;
  // A game the player owns on Steam: Steam's « Installer » is the one to press; the Catalogue's offer steps aside
  const owned=!checking&&!installed&&steamOwns(appId),count=g.source_count||g.sources?.length||0;
  return <GameDeckPlayShell autoFocus={false}>
    <div className="gd-header-row"><div><b>{tr('Catalogue','Catalog')}</b><div className="gd-subline">{checking?tr('Vérification de l’installation Steam…','Checking the Steam install…'):installed?tr('Installation Steam détectée · aucun téléchargement nécessaire','Steam install found · no download needed'):owned?tr('Ce jeu est à vous sur Steam : « Installer » le télécharge depuis Steam. Le Catalogue garde d’autres éditions.','You own this game on Steam: “Install” downloads it from Steam. The Catalog keeps other editions.'):tr(`Disponible dans ${count} ${count>1?'sources':'source'} du Catalogue`,`Available in ${count} Catalog ${count>1?'sources':'source'}`)}</div></div>{installed&&<span className="gd-state-pill" style={{fontSize:'var(--gd-fs-body, calc(18px * var(--cx-text-scale, 1)))'}}>{tr('Installé par Steam','Installed by Steam')}</span>}</div>
    <div className="gd-action-row" data-gamedeck-linear-actions="1">{installed?<BusyButton className="gd-primary-action" style={primaryActionStyle} busy={!!busy} onClick={link}><FaWrench/> {busy||tr('Lier au Catalogue','Link to the Catalog')}</BusyButton>:<DialogButton className={owned?'gd-secondary-action':'gd-primary-action'} style={owned?secondaryActionStyle:primaryActionStyle} aria-disabled={!!busy||checking||native?.ok===false} onOKActionDescription={owned?tr('Autre édition','Another edition'):tr('Télécharger','Download')} onClick={checking||native?.ok===false?undefined:install}><FaDownload/> {checking?tr('Détection Steam…','Detecting Steam…'):native?.ok===false?tr('Installation Steam non vérifiable','Steam install can’t be checked'):busy||(owned?tr(`Autre édition · Catalogue (${count})`,`Another edition · Catalog (${count})`):tr('Télécharger avec le Catalogue','Download with the Catalog'))}</DialogButton>}</div>
    {installed&&<div style={{fontSize:'var(--gd-fs-body, calc(18px * var(--cx-text-scale, 1)))',opacity:.8}}>{tr('Steam garde le jeu et son bouton Jouer, son déplacement et sa désinstallation. Le Catalogue ajoute le suivi et les mises à jour.','Steam keeps the game and its Play button, moving it and uninstalling it. The Catalog adds tracking and updates.')}</div>}
    {msg&&<div className="gd-message"><CxMessage text={msg} style={{marginTop:0}}/></div>}
  </GameDeckPlayShell>;
}
