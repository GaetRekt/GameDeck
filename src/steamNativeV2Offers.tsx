import { withReleaseContext, releaseListError, emptyReleaseList } from './core/releaseListContext';
import { openDiscoverySuggestion } from './core/storeDiscoveryEntry';
import { SearchArtworkImage } from './core/searchArtworkImage';
import { useEffect, useState } from 'react';
import { SteamSearchCard } from './core/steamSearchPresentation';
export { SteamSearchPanel as SearchPanel } from './core/steamSearchPresentation';
import { Focusable, Navigation } from '@decky/ui';
import { FaDownload, FaSteam } from 'react-icons/fa';
import { refreshCatalogCache, syncCatalogShortcut, type CatalogGame } from './steamCatalog';
import { rpc } from './steamCatalogState';
import { openInstallDialog, sourceFactRows, sourceMethodTitle, takeInstallDialogError } from './steamLike';
import { patchSnapshotGame } from './steamNativeV2State';
import { tr, said } from './core/i18n';
import { sanitizeFrontendError } from './core/frontendError';
import { BusyButton } from './controllerBusyButton';

import { linearRowButton } from './controllerLinearNav'; import { cx } from './ui/gd';
import { gx } from './core/gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
async function rpcWithTimeout(name:string,args:any[]=[],timeoutMs=15000){
  let timer:any=null;
  try{
    const call=Promise.resolve(rpc(name)(...args));
    const timeout=new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error(tr('Le Catalogue n’a pas répondu : délai dépassé', 'The Catalog did not answer: timed out'))),timeoutMs)});
    return await Promise.race([call,timeout]);
  }finally{if(timer)clearTimeout(timer)}
}

export async function installFromCatalog(g:CatalogGame){
  let full:any=g;
  if((g as any)?.light){
    try{
      const r=await rpcWithTimeout('get_catalog_entry',[g.id],15000);
      if(r&&r.id)full=r;
    }catch(e){console.warn('[GameDeck] détails source indisponibles, repli sur le cache compact',sanitizeFrontendError(e))}
  }
  let sources=full.sources||g.sources||[],none=tr('Aucune version installable','No installable version');
  try{const live:any=await rpcWithTimeout('get_catalog_release_choices',[g.id],45000);if(releaseListError(live))return {ok:false,error:releaseListError(live)};if(live?.ok&&Array.isArray(live.items)){sources=live.items;none=emptyReleaseList(live,none);}}catch(e){console.warn('[GameDeck] releases live indisponibles, repli sur le catalogue',sanitizeFrontendError(e))}
  if(!sources.length)return {ok:false,error:none};
  const choice=await openInstallDialog(String(g.title||''),sources,0,Number((full as any)?.store_appid || (g as any)?.store_appid || 0),String((full as any)?.installed_version || (g as any)?.installed_version || ''),full);
  if(!choice){
    const err=takeInstallDialogError();
    return err?{ok:false,error:tr('Fenêtre d’installation indisponible : ','Install window unavailable: ')+err}:{ok:false,cancelled:true,error:''};
  }
  const src=(choice.source||sources[Math.min(Number(choice.sourceIndex||0),Math.max(0,sources.length-1))]);
  const options:any=withReleaseContext(choice.installRoot&&!choice.isDefault?{install_root:choice.installRoot}:{},src,choice.downloadOnly);
  if(choice.variantId)options.variant_id=String(choice.variantId);
  const r=await rpc('install_catalog')(g.id,src?.provider||'',src?.id||'',options);
  if(r?.ok&&r?.queued){try{Navigation.Navigate('/library/downloads')}catch{};return {ok:true,queued:true};}
  if(!r?.ok)return r;
  const fresh=await rpc('get_catalog_entry')(g.id);
  if(fresh){await syncCatalogShortcut(fresh,true);await refreshCatalogCache();}
  return {ok:true,fresh};
}

export function SearchResult({row,tile=false}:{row:any;tile?:boolean}){
  const [game,setGame]=useState<any>(row),[busy,setBusy]=useState(false),[msg,setMsg]=useState('');
  useEffect(()=>setGame(row),[row]);
  const managed=Number(game.steam_appid||0),queued=!!game.gamedeck_queued;
  const act=async()=>{
    if(game.discovery_only){if(!openDiscoverySuggestion(game))setMsg(tr('Fiche du jeu indisponible','Game page unavailable'));return;}
    if(managed){try{Navigation.Navigate(`/library/app/${managed}`)}catch{};return;}
    if(queued){try{Navigation.Navigate('/library/downloads')}catch{};return;}
    setBusy(true);setMsg('');try{
      const full=await rpc('get_catalog_entry')(game.id);const r=await installFromCatalog(full||game);
      if(r?.queued){const q={...game,gamedeck_queued:true};setGame(q);patchSnapshotGame(q);}
      else if(r?.fresh){setGame(r.fresh);patchSnapshotGame(r.fresh);}
      if(!r?.cancelled)setMsg(r?.ok?(r?.queued?tr('Ajouté aux téléchargements','Added to downloads'):tr('Installé','Installed')):(r?.error||tr('Échec','Failed')));
    }catch(e:any){setMsg(sanitizeFrontendError(e));}finally{setBusy(false)}
  };
  const action=game.discovery_only?tr('Voir la fiche','See the details'):managed?<><FaSteam/> {tr('Ouvrir','Open')}</>:queued?<><FaDownload/> {tr('Téléchargements','Downloads')}</>:<><FaDownload/> {busy?tr('Ajout…','Adding…'):tr('Installer','Install')}</>;
  if(tile)return <SteamSearchCard game={game} busy={busy} message={msg} action={action} activate={act}/>;
  // In the Quick Access panel the button took the whole width and five « Dead Island » results
  // read « De… ». The title is whole (it wraps), the button goes below it.
  return <Focusable flow-children="column" data-gd-steam-search-row style={{display:'flex',flexDirection:'column',gap:6,padding:8,margin:'4px 0',borderRadius:6,background:`color-mix(in srgb,${gx.text} 5.5%,transparent)`}} onButtonDown={linearRowButton}>
    <div style={{display:'flex',alignItems:'center',gap:10,minWidth:0}}><SearchArtworkImage game={game}/>
    <div style={{flex:1,minWidth:0}}><div style={{fontWeight:700,lineHeight:1.25,whiteSpace:'normal',overflowWrap:'break-word'}}>{game.title||'Game'}</div>
      <div style={{fontSize:FS_META,opacity:.63}}>{game.discovery_only?tr(`Catalogue en ligne · ${Number(game.source_count||0)} ${(Number(game.source_count||0))>1?'versions':'version'}`,`Online catalog · ${Number(game.source_count||0)} ${(Number(game.source_count||0))>1?'versions':'version'}`):tr('Dans le Catalogue','In the Catalog')}{game.installed?tr(' · installé',' · installed'):''}{queued?tr(' · en file',' · queued'):''}{msg?` · ${msg}`:''}</div></div></div>
    <BusyButton style={{width:'100%',height:34,padding:'0 12px',fontSize:FS_META}} busy={busy} onClick={act}>{action}</BusyButton>
  </Focusable>;
}
export function StoreOffer({initial,appId,overlay}:{initial:CatalogGame;appId:number;overlay?:boolean}){
  const [g,setG]=useState<any>(initial),[busy,setBusy]=useState(false),[msg,setMsg]=useState('');
  useEffect(()=>setG(initial),[initial]);
  const queued=!!g.gamedeck_queued;
  const [addShown]=useState(()=>!initial.installed&&!(initial as any).gamedeck_queued&&!Number(initial.steam_appid||0));
  const act=async()=>{
    if(g.installed&&g.steam_appid){try{Navigation.Navigate(`/library/app/${g.steam_appid}`)}catch{};return;}
    if(queued){try{Navigation.Navigate('/library/downloads')}catch{};return;}
    setBusy(true);setMsg('');try{
      try{await rpc('set_catalog_store_appid')(g.id,appId);await rpc('enrich_catalog_store')(g.id,appId);}catch{}
      const r=await installFromCatalog((await rpc('get_catalog_entry')(g.id))||g);
      if(r?.queued){const q={...g,gamedeck_queued:true};setG(q);patchSnapshotGame(q);}
      else if(r?.fresh){setG(r.fresh);patchSnapshotGame(r.fresh);}
      if(!r?.cancelled)setMsg(r?.ok?(r?.queued?tr('Ajouté aux téléchargements','Added to downloads'):tr('Installé','Installed')):(r?.error||tr('Échec','Failed')));
    }catch(e:any){setMsg(sanitizeFrontendError(e));}finally{setBusy(false)}
  };
  const addToLibrary=async()=>{
    setBusy(true);setMsg('');try{
      try{await rpc('set_catalog_store_appid')(g.id,appId);}catch{}
      const full=(await rpc('get_catalog_entry')(g.id))||g;
      const r=await syncCatalogShortcut(full,true);
      if(r?.ok){await refreshCatalogCache();const fresh=(await rpc('get_catalog_entry')(g.id))||{...full,steam_appid:r.app_id};setG(fresh);patchSnapshotGame(fresh);setMsg(tr('Ajouté à la bibliothèque','Added to the library'));}
      else setMsg(r?.error||tr('Ajout impossible','Could not add'));
    }catch(e:any){setMsg(sanitizeFrontendError(e));}finally{setBusy(false)}
  };
  const versions=Number(g.source_count||g.sources?.length||0);   // a light row holds one release per provider and says how many there are
  const best=(g.sources||[])[0]||{}; const facts=sourceFactRows(best).filter((x:any)=>['version','size','date','content'].includes(x.key)).map((x:any)=>x.value).slice(0,4);
  return <Focusable flow-children="row" style={{display:'flex',alignItems:'center',gap:10,padding:'10px 12px',color:gx.text}} onButtonDown={linearRowButton}>
    <div style={{minWidth:0,flex:1}}><div style={{fontSize:FS_META,fontWeight:650}}>{g.installed?tr('Dans la bibliothèque','In your library'):queued?tr('Téléchargement en cours','Downloading'):tr('Disponible dans le Catalogue','Available in the Catalog')}</div>
      <div style={{display:'flex',gap:5,flexWrap:'wrap',marginTop:4}}>{!g.installed&&<span data-gd-pill style={{fontSize:FS_META,padding:'2px 6px',borderRadius:999,background:`color-mix(in srgb,${gx.accent} 16%,transparent)`}}>{sourceMethodTitle(best)}</span>}{versions>1&&<span data-gd-pill style={{fontSize:FS_META,padding:'2px 6px',borderRadius:999,background:`color-mix(in srgb,${gx.text} 7%,transparent)`}}>{versions} versions</span>}{facts.map((x:string)=><span key={x} data-gd-pill style={{fontSize:FS_META,padding:'2px 6px',borderRadius:999,background:`color-mix(in srgb,${gx.text} 7%,transparent)`}}>{x}</span>)}{msg&&<span style={{fontSize:FS_META,opacity:.7}}>{msg}</span>}</div>
      {/* Steam's store is a separate browser view, so its D-pad focus never reaches this overlay.
          The same offer is mirrored in the Quick Access panel (GameDeck › « Depuis la page Steam »). */}
      {overlay&&<div style={{fontSize:FS_META,opacity:.6,marginTop:4}}>{tr('Manette : ••• › Options du Catalogue','Controller: ••• › Catalog options')}</div>}</div>
    {/* Once shown, the button stays mounted (inert « ✓ Dans la bibliothèque ») so a
        successful add never removes the node the controller is on. */}
    {(addShown||(!g.installed&&!queued&&!Number(g.steam_appid||0)))&&<BusyButton style={{minWidth:0,width:'auto',height:38,padding:'0 12px',fontSize:FS_META}} busy={busy||!!Number(g.steam_appid||0)} onClick={addToLibrary}>{Number(g.steam_appid||0)?said.ok(tr('Dans la bibliothèque','In the library')):tr('Ajouter à la bibliothèque','Add to the library')}</BusyButton>}
    <BusyButton style={{minWidth:120,width:'auto',height:38,padding:'0 12px',fontSize:FS_META,background:g.installed?undefined:cx.accent,color:g.installed?cx.text:cx.onAccent}} busy={busy} onClick={act}>{g.installed&&g.steam_appid?<><FaSteam/> {tr('Jouer','Play')}</>:queued?<><FaDownload/> {tr('Téléchargements','Downloads')}</>:<><FaDownload/> {busy?tr('Ajout…','Adding…'):tr('Télécharger','Download')}</>}</BusyButton>
  </Focusable>;
}
