import {useEffect,useRef,useState} from 'react';
import { GdButton } from '../ui/gd';
import {Focusable} from '@decky/ui';
import {configureCommunityShortcut} from './communityShortcut';
import {communityRemovalMessage,removeCommunityAssociation} from './communityRemove';
import {communityInputMessage} from './communityController';
import {CommunityServers} from './communityServers';
import {sanitizeFrontendError} from './frontendError';
import {firstControl,useFocusHandoff} from './focusHandoff';
import {tr} from './i18n';
import {followStandalone,followedAmong,patientRead,watchStandalone,type Followed} from './standaloneFollow';import {announce} from './backgroundNotifier';import {notificationEvent} from './notificationPolicy';
import {confirmAction} from '../controllerModals';
import {U,gib} from './sizeUnits';

type Rpc=(method:string,args:any[],label?:any)=>Promise<any>;
const mb=(n:any)=>Math.max(0,Math.round(Number(n||0)/1048576));   // whole MB, the unit in the console's language (sizeUnits)
/** One line for an acquisition that runs: what it does, how far. */
export function standaloneProgress(job:any):string{
 if(job?.stage==='prepare')return tr('Préparation du client…','Preparing the client…');
 return tr('Téléchargement du client · ','Downloading the client · ')+`${mb(job?.done)} / ${mb(job?.total)} ${U[2]}`;
}
/** Follows the acquisition « Installer » started until it ends: one reading a second, three hours at most. */
export async function awaitStandalone(pair:string,rpc:Rpc,isActive:()=>boolean,onProgress:(text:string)=>void,wait=(ms:number)=>new Promise(r=>setTimeout(r,ms))):Promise<{ok:boolean;error?:string;cancelled?:boolean}>{
 for(let i=0;i<10800;i++){   // three hours: UT2004’s image is 3 GB
  if(!isActive())return {ok:false,error:tr('La page a été fermée ; l’installation continue en arrière-plan.','The page was closed; the install goes on in the background.')};
  const job=await rpc('get_community_standalone_job',[pair],10000);
  if(!job?.ok)return {ok:false,error:job?.error||tr('État de l’installation illisible.','Install state unreadable.')};
  if(job.state==='done')return {ok:true};
  if(job.state==='cancelled')return {ok:false,cancelled:true,error:tr('Installation annulée ; rien n’a été posé.','Install cancelled; nothing was placed.')};
  if(job.state!=='running')return {ok:false,error:job.error||tr('Installation du client impossible.','Client install impossible.')};
  onProgress(standaloneProgress(job));await wait(1000);
 }
 return {ok:false,error:tr('Installation trop longue : réessayer plus tard.','Install took too long: try again later.')};
}

/** The contents of a client without a base game (OpenRA…): « Installer », its progress and « Annuler », then the
 * shortcut in Steam's library, the controller, the public servers and « Retirer ». */
export function CommunityStandaloneGames({profile,passiveRpc,actionRpc,busy,setBusy,onChanged}:any){
 const [message,setMessage]=useState(''),[installing,setInstalling]=useState('');
 const alive=useRef(true),active=()=>alive.current,say=(text:string)=>{if(alive.current)setMessage(text);},handoff=useFocusHandoff();
 // The pressed button goes away (« Installer » once installed, « Retirer » once removed): the row's first button takes the focus.
 const section=useRef<HTMLElement>(null),refocus=(game:any)=>handoff(()=>firstControl(section.current?.querySelector(`[data-gd-standalone-row="${game.game_id}"] [data-gd-launcher-actions]`)));   // the Store's own window, not the plugin's document
 const unwatch=useRef(()=>{});useEffect(()=>{alive.current=true;const going=followedAmong((profile.games||[]).map((x:any)=>x.game_id)),game=going&&profile.games.find((x:any)=>x.game_id===going.gameId);if(going&&game)void run(game,()=>shown(going));return()=>{alive.current=false;unwatch.current();};},[]);
 /** The installation goes on wherever the player is (standaloneFollow); this page only shows it while it is open. */
 const shown=async(going:Followed)=>{unwatch.current();if(alive.current){unwatch.current=watchStandalone(going.pair,say);setInstalling(going.gameId);}try{return await going.end;}finally{if(alive.current)await onChanged();}};
 const run=async(game:any,work:()=>Promise<string>)=>{
  if(busy)return;setBusy(game.game_id);setMessage('');
  try{say(await work());}catch(e){say(sanitizeFrontendError(e));}
  finally{if(alive.current){setInstalling('');refocus(game);}setBusy('');}
 };
 const named=(title:string)=>title===profile.name?title:`${title} · ${profile.name}`;   // The shortcut's own name (Toontown Rewritten once)
 const shortcut=async(pair:string,title:string,inputOnly=false,still=active)=>{
  const made=await configureCommunityShortcut(pair,actionRpc,still,{configureInput:inputOnly});
  if(!made?.ok)throw Error(made?.error||tr('Raccourci non confirmé','Shortcut not confirmed'));
  if(alive.current)await onChanged();return (inputOnly?'':tr(`« ${named(title)} » est dans la bibliothèque Steam. `,`“${named(title)}” is in your Steam library. `))+communityInputMessage(made.input);
 };
 const install=(game:any)=>run(game,async()=>{
  setInstalling(game.game_id);
  const started=await actionRpc('configure_community_launcher',[profile.id,game.game_id],tr('Installation du client','Installing the client'));
  if(!started?.ok)throw Error(started?.error||tr('Installation refusée','Install refused'));
  const pair=started.pair_id;return shown(followStandalone(pair,game.game_id,{words:sanitizeFrontendError,shortcut:still=>shortcut(pair,game.title,false,still),
   place:async(still,tell)=>{const placed=await awaitStandalone(pair,patientRead(passiveRpc),still,tell);if(!placed.ok)throw Object.assign(Error(placed.error),{cancelled:placed.cancelled});tell(tr('Client installé ; création du raccourci Steam…','Client installed; creating the Steam shortcut…'));},
   tell:(text,failed)=>announce({...notificationEvent(failed?'install-error':'install-complete',{id:pair,title:named(game.title),error:text}),persistKey:undefined})}));
 });
 const cancel=async(game:any)=>{const r=await actionRpc('cancel_community_standalone_job',[game.pair_id],tr('Annulation','Cancelling'));if(!r?.ok)say(r?.error||'');};
 const remove=async(game:any)=>{
  if(busy)return;
  if(!await confirmAction(tr('Retirer ce jeu ?','Remove this game?'),tr('Il quitte la bibliothèque Steam ; ses fichiers restent sur le disque, « Supprimer » plus bas les retire.','It leaves the Steam library; its files stay on the drive, “Delete” below removes them.'),tr('Retirer','Remove')))return;
  void run(game,async()=>{const r=await removeCommunityAssociation(game.pair_id,actionRpc,active);await onChanged();
   return r.ok&&r.shortcut==='removed'?tr('Le jeu a quitté la bibliothèque Steam. Ses fichiers restent sur le disque : « Supprimer » plus bas les retire.','The game left the Steam library. Its files stay on the drive: “Delete” below removes them.'):communityRemovalMessage(r);});
 };
 return <section ref={section} data-gd-launcher-standalone>
  <h2>{tr('Jeux du client','Games of the client')}</h2>
  {message&&<div role="status" data-gd-launcher-notice>{message}</div>}
  <Focusable flow-children="column">{(profile.games||[]).map((game:any)=><div data-gd-launcher-pair data-gd-standalone-row={game.game_id} key={game.game_id}>
   <b>{game.title}</b><p>{tr(`${gib(game.size)} sur le disque`,`${gib(game.size)} on the drive`)}</p><p>{game.ready_reason}</p>{typeof game.online==='number'&&<p data-gd-standalone-online>{tr(`${game.online} ${game.online>1?'joueurs':'joueur'} en ligne sur ${profile.name}`,`${game.online} ${game.online>1?'players':'player'} online on ${profile.name}`)}</p>}
   <Focusable flow-children="column" data-gd-launcher-actions>   {/* The buttons stand one under the other: ↓ walks them (it jumped to the list) */}
    {!game.associated&&(installing===game.game_id
     ?<GdButton data-gd-standalone-cancel onClick={()=>void cancel(game)}>{tr('Annuler l’installation','Cancel the install')}</GdButton>
     :<GdButton data-gd-standalone-install aria-disabled={!!busy||undefined} onClick={()=>void install(game)}>{tr('Installer','Install')}</GdButton>)}
    {game.associated&&<>
     <GdButton aria-disabled={!!busy||undefined} onClick={()=>void run(game,()=>shortcut(game.pair_id,game.title))}>{tr('Vérifier le raccourci','Check the shortcut')}</GdButton>
     {game.input_recipe&&<GdButton aria-disabled={!!busy||undefined} onClick={()=>void run(game,()=>shortcut(game.pair_id,game.title,true))}>{tr('Configurer la manette','Set up the controller')}</GdButton>}
     <GdButton data-gd-launcher-remove aria-disabled={!!busy||undefined} onClick={()=>void remove(game)}>{tr('Retirer','Remove')}</GdButton>
    </>}
   </Focusable>
   {game.associated&&game.join&&<CommunityServers key={'servers-'+game.pair_id} pair={game.pair_id} passiveRpc={passiveRpc} actionRpc={actionRpc} disabled={!!busy} onBusy={setBusy}/>}
  </div>)}</Focusable>
 </section>;
}
