import {useEffect,useRef,useState} from 'react';
import { GdButton } from '../ui/gd';
import {joinCommunityServer} from './communityJoin';
import {sanitizeFrontendError} from './frontendError';
import {readFilters,saveFilters,view,type Filters} from './serverFilters';
import {SERVER_LIST_CSS,ServerFilterBar,ServerRow,askPictures,lockedOf,noteOf,shownOf} from './serverList';
import { tr } from './i18n';

/** Public servers of one association, joined with one press. Opens inline: no pointer, no keyboard, no native menu. */
export function CommunityServers({pair,passiveRpc,actionRpc,disabled,onBusy}:any){
 const [open,setOpen]=useState(false),[listing,setListing]=useState<any>(null),[message,setMessage]=useState(''),[busy,setBusy]=useState('');
 const [filters,setFilters]=useState<Filters>(readFilters(pair)),[pings,setPings]=useState<Record<string,number>>({}),[pictures,setPictures]=useState<Record<string,string>>({});
 const alive=useRef(true),read=useRef(passiveRpc);read.current=passiveRpc;
 const measure=(rows:any[])=>{void Promise.resolve(read.current('get_community_server_pings',[pair],30000)).then((reply:any)=>{if(alive.current&&reply?.ok&&reply.pings&&typeof reply.pings==='object')setPings(reply.pings);}).catch(()=>{});
  void askPictures((method,args)=>Promise.resolve(read.current(method,args,30000)),pair,rows,()=>alive.current,setPictures,pictures);};
 const change=(chosen:Filters)=>{setFilters(chosen);saveFilters(pair,chosen);};
 useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);
 const load=async(force=false)=>{
  setBusy('list');setMessage('');
  try{const reply=await read.current('get_community_servers',[pair,force],30000);if(alive.current){setListing(reply?.ok?reply:{ok:false,error:sanitizeFrontendError(reply?.error||tr('Liste des serveurs indisponible.','Server list unavailable.'))});if(reply?.ok)measure(reply.items);}}
  catch(e){if(alive.current)setListing({ok:false,error:sanitizeFrontendError(e)});}
  finally{if(alive.current)setBusy('');}
 };
 const toggle=()=>{if(disabled||busy)return;const next=!open;setOpen(next);setMessage('');if(next)void load();};
 const join=async(row:any)=>{
  if(disabled||busy||!row?.compatible)return;
  setBusy(row.address);setMessage('');onBusy?.(pair);
  try{const result=await joinCommunityServer(pair,String(row.address),actionRpc,()=>alive.current);
   if(alive.current)setMessage(result.ok?tr(`Lancement du jeu vers « ${result.name||row.name} ». S’il revient au menu, le serveur a refusé la connexion.`,`Launching the game to “${result.name||row.name}”. If it goes back to the menu, the server refused the connection.`):result.error||tr('Jonction refusée.','Join refused.'));}
  catch(e){if(alive.current)setMessage(sanitizeFrontendError(e));}
  finally{if(alive.current)setBusy('');onBusy?.('');}
 };
 const items=listing?.ok&&listing.supported?(listing.items||[]):[],shown=view(items,filters,pings);
 return <div data-gd-launcher-servers>
  <GdButton data-gd-launcher-servers-toggle aria-disabled={!!disabled||!!busy||undefined} onClick={toggle}>{open?tr('Fermer la liste des serveurs','Close the server list'):tr('Rejoindre un serveur','Join a server')}</GdButton>
  {open&&<>
   {message&&<p role="status" data-gd-launcher-notice>{message}</p>}
   {busy==='list'&&<p role="status">{tr('Lecture de la liste publique…','Reading the public list…')}</p>}
   {listing&&!listing.ok&&<p role="status" data-gd-launcher-notice>{listing.error}</p>}
   {listing?.ok&&!listing.supported&&<p role="status" data-gd-launcher-notice>{listing.reason}</p>}
   {listing?.ok&&listing.supported&&busy!=='list'&&<>
    <style>{SERVER_LIST_CSS}</style>
    <p>{shownOf(shown.rows.length,shown.total,shown.joinable)} {typeof listing.source==='string'&&listing.source?listing.source:tr('Liste publique du client','Client’s public list')}{shown.joinable<listing.total?lockedOf(items,listing.total,shown.joinable):''}.{noteOf(listing)}</p>
    <GdButton data-gd-launcher-servers-refresh aria-disabled={!!disabled||!!busy||undefined} onClick={()=>{if(!disabled&&!busy)void load(true);}}>{tr('Actualiser la liste','Refresh the list')}</GdButton>
    <ServerFilterBar filters={filters} rows={items} disabled={!!disabled||!!busy} onChange={change}/>
    {shown.rows.map((row:any)=><GdButton data-gd-launcher-server={row.address} data-gd-server-locked={row.compatible?undefined:row.reason||'locked'} key={row.address} aria-disabled={!!disabled||!!busy||!row.compatible||undefined} onClick={()=>void join(row)}>
     <ServerRow row={row} busy={busy===row.address} picture={pictures[row.map]}/>
    </GdButton>)}
   </>}
  </>}
 </div>;
}
