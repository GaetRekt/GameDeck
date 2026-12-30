import {useEffect,useRef,useState} from 'react';
import {DialogButton,DialogHeader,Focusable,ModalRoot,showModal} from '@decky/ui';
import {FaServer} from 'react-icons/fa'; import {GD_SURFACE,GdSurface} from '../ui/gd';   // the launch's dialogs keep Steam's own buttons, its server filters too
import {rpcWithTimeout} from './rpc';
import {joinCommunityServer} from './communityJoin';
import {sanitizeFrontendError} from './frontendError';
import {LAUNCH_MODE_CSS} from './launchModeStyles';
import {takeSteamFocus} from './steamFocus';
import {readFilters,saveFilters,view,type Filters} from './serverFilters';
import {SERVER_LIST_CSS,ServerFilterBar,ServerRow,askPictures,noteOf,shownOf} from './serverList'; import { tr } from './i18n';

/**
 * The public servers of a game, offered before the game starts.
 *
 * Some clients only show their server browser to a pointer (Modern Warfare 3 and World at War through Plutonium) while the match itself plays with the controller. The list already existed in the
 * Launchers screen; a player pressing « Jouer » never met it. It is now one press away in the mode dialog.
 */
const PAIR=/^community-[0-9a-f]{24}$/,rpc=(method:string,args:any[])=>rpcWithTimeout(method,args,30000),wait=(ms:number)=>new Promise(done=>setTimeout(done,ms));
export const SERVERS_CSS=`
.gd-launch-mode-dialog button.gd-launch-servers-entry[role=button]{width:100%;min-height:64px;margin:0 0 12px}
.gd-launch-servers-entry span{opacity:.75;font-size:16px}
.gd-launch-servers{display:flex;flex-direction:column;gap:8px;margin:16px 0}
.gd-launch-mode-dialog button.gd-launch-server[role=button]{display:flex!important;flex-direction:column;align-items:flex-start!important;gap:6px!important;width:100%;min-height:0;padding:10px 16px;text-align:left}
.gd-launch-servers-refresh{width:100%;margin:8px 0 0}
.gd-launch-server strong{font-size:16px}
`;
export const joinable=(listing:any):any[]=>listing?.ok&&listing.supported?(listing.items||[]).filter((row:any)=>row?.compatible):[];

type EntryProps={pair:string;busy:boolean;leave:()=>Promise<boolean>};
/** Shown in the mode dialog once the list is known to hold a server; the focus stays on the first mode. */
export function LaunchServersEntry({pair,busy,leave}:EntryProps){
 const [listing,setListing]=useState<any>(null),alive=useRef(true),leaving=useRef(false);
 useEffect(()=>{alive.current=true;
  if(PAIR.test(pair))void rpc('get_community_servers',[pair,false]).then(reply=>{if(alive.current)setListing(reply);}).catch(()=>{});
  return()=>{alive.current=false;};},[pair]);
 const rows=joinable(listing);
 if(!rows.length)return null;
 const open=async()=>{
  if(busy||leaving.current)return;leaving.current=true;
  try{if(await leave())showModal(<LaunchServersDialog pair={pair} first={listing}/>,undefined,{strTitle:tr('Catalogue · Rejoindre un serveur','Catalog · Join a server'),bHideMainWindowForPopouts:false,bNeverPopOut:true});}
  finally{leaving.current=false;}
 };
 return <DialogButton className="gd-launch-mode-choice gd-launch-servers-entry" data-gd-launch-servers={rows.length} aria-disabled={busy||undefined} onClick={()=>void open()}>
  <style>{SERVERS_CSS}</style><FaServer aria-hidden="true"/><strong>{tr('Rejoindre un serveur','Join a server')}</strong><span>{rows.length} {rows.length>1?tr('serveurs ouverts','open servers'):tr('serveur ouvert','open server')}</span>
 </DialogButton>;
}

type DialogProps={pair:string;first?:any;closeModal?:()=>void};
/** One press on a server starts the game straight into it. B or « Fermer » starts nothing. The distances are asked once the list is there. */
export function LaunchServersDialog({pair,first,closeModal}:DialogProps){
 const [listing,setListing]=useState<any>(first||null),[busy,setBusy]=useState(''),[message,setMessage]=useState('');
 const [filters,setFilters]=useState<Filters>(readFilters(pair)),[pings,setPings]=useState<Record<string,number>>({}),[pictures,setPictures]=useState<Record<string,string>>({});
 const alive=useRef(true),box=useRef<HTMLDivElement|null>(null),lock=useRef(false),taken=useRef(false);
 const measure=(rows:any[])=>{void rpc('get_community_server_pings',[pair]).then(reply=>{if(alive.current&&reply?.ok&&reply.pings&&typeof reply.pings==='object')setPings(reply.pings);}).catch(()=>{});void askPictures(rpc,pair,rows,()=>alive.current,setPictures,pictures);};
 const change=(chosen:Filters)=>{setFilters(chosen);saveFilters(pair,chosen);};
 useEffect(()=>{alive.current=true;if(first)measure(first.items);else void load(false);return()=>{alive.current=false;};},[]);
 // Steam gives its focus to the first button, « Actualiser » : the player came for a server.
 // Taken once, so going back up to « Actualiser » stays possible.
 useEffect(()=>{const timers=[120,450,1400].map(ms=>setTimeout(()=>{const el=box.current,on=el?.ownerDocument.activeElement as HTMLElement|null;
  if(!el||!alive.current||taken.current||on?.closest?.('.gd-launch-server'))return;
  taken.current=takeSteamFocus(el.querySelector<HTMLElement>('.gd-launch-server'),true);},ms));
  return()=>timers.forEach(clearTimeout);},[]);
 const load=async(force:boolean)=>{
  if(lock.current)return;lock.current=true;setBusy('list');setMessage('');
  try{const reply=await rpc('get_community_servers',[pair,force]);if(alive.current){setListing(reply?.ok?reply:{ok:false,error:sanitizeFrontendError(reply?.error||tr('Liste des serveurs indisponible.','Server list unavailable.'))});if(reply?.ok)measure(reply.items);}}
  catch(e){if(alive.current)setListing({ok:false,error:sanitizeFrontendError(e)});}
  finally{lock.current=false;if(alive.current)setBusy('');}
 };
 const join=async(row:any)=>{
  if(lock.current)return;lock.current=true;setBusy(row.address);setMessage('');
  try{
   let result=await joinCommunityServer(pair,String(row.address),rpc,()=>alive.current);
   // The launch just given up may still be closing: Steam says « running » for a moment.
   for(let i=0;i<10&&!result.ok&&result.running&&alive.current;i++){await wait(600);result=await joinCommunityServer(pair,String(row.address),rpc,()=>alive.current);}
   if(!alive.current)return;
   if(result.ok){closeModal?.();return;}
   setMessage(result.error||tr('Jonction refusée ; rien n’a été lancé.','Join refused; nothing was launched.'));
  }catch{if(alive.current)setMessage(tr('Le Catalogue ne répond pas ; rien n’a été lancé. Réessayer ou fermer.','The Catalog is not answering; nothing was launched. Try again or close.'));}
  finally{lock.current=false;if(alive.current)setBusy('');}
 };
 const all=listing?.ok&&listing.supported?(listing.items||[]):[],shown=view(all,filters,pings);
 return <ModalRoot modalClassName="gd-launch-mode-modal" closeModal={closeModal} onCancel={closeModal} onEscKeypress={closeModal} bDisableBackgroundDismiss><GdSurface.Provider value={GD_SURFACE.panel}>
  <style>{LAUNCH_MODE_CSS+SERVERS_CSS+SERVER_LIST_CSS}</style>
  <div ref={box} className="gd-launch-mode-dialog" data-gd-launch-server-list={pair}>
   <DialogHeader>{tr('Rejoindre un serveur','Join a server')}</DialogHeader>
   {busy==='list'&&<p role="status">{tr('Lecture de la liste publique…','Reading the public list…')}</p>}
   {listing&&!listing.ok&&<p role="alert">{listing.error}</p>}
   {listing?.ok&&!listing.supported&&<p role="status">{listing.reason}</p>}
   {listing?.ok&&listing.supported&&busy!=='list'&&<p>{shown.rows.some((row:any)=>row.compatible)?tr('Choisir un serveur : le jeu démarre et le rejoint. ','Choose a server: the game starts and joins it. '):''}{shownOf(shown.rows.length,shown.total,shown.joinable)}{noteOf(listing)}</p>}
   {message&&<p role="alert">{message}</p>}
   <DialogButton className="gd-launch-servers-refresh" data-gd-launch-servers-refresh aria-disabled={!!busy||undefined} onClick={()=>void load(true)}>{tr('Actualiser la liste','Refresh the list')}</DialogButton>
   {listing?.ok&&listing.supported&&<ServerFilterBar filters={filters} rows={all} disabled={!!busy} onChange={change}/>}
   <Focusable className="gd-launch-servers">{shown.rows.map((row:any,i:number)=><DialogButton key={row.address} className="gd-launch-mode-choice gd-launch-server" data-gd-launch-server={row.address}
    data-gd-server-locked={row.compatible?undefined:row.reason||'locked'} preferredFocus={i===0} aria-disabled={!!busy||!row.compatible||undefined} onClick={()=>{if(row.compatible)void join(row);}}>
    <ServerRow row={row} busy={busy===row.address} picture={pictures[row.map]}/></DialogButton>)}</Focusable>
   <DialogButton className="gd-launch-mode-cancel" data-gd-launch-servers-close onClick={()=>closeModal?.()}>{tr('Fermer','Close')}</DialogButton>
  </div>
 </GdSurface.Provider></ModalRoot>;
}
