/**
 * « Préparer les parties en ligne ». Plutonium's first sign-in and
 * CB's association happen once, with the user, from the game's page: one window, numbered steps, what the person
 * does and what GameDeck does, then back here by itself. Afterwards ConsoleDeck's launch curtain hides the
 * launcher's windows. GameDeck never reads nor types an account: the sign-in happens in Plutonium's own window.
 */
import {useEffect,useRef,useState} from 'react';
import {DialogHeader,Focusable,ModalRoot} from '@decky/ui';
import {GdButton} from '../ui/gd';   // the console's one button
import {configureCommunityShortcut} from './communityShortcut';
import {openLauncherService} from './communityService';
import {communityInputMessage} from './communityController';
import {shortcutId} from './communityShortcutIdentity';
import {currentSteamAccountId} from './steamArtworkPolicy';
import {onAppLifetime} from './gameActivity';
import {showModalWithFocusReturn} from './focusReturn';
import {sanitizeFrontendError} from './frontendError';
import {runSteamShortcut,safeRpc} from '../steamCatalogState';
import {tr} from './i18n';

type Offer={id:string;name:string};
type Rpc=(method:string,args:any[],label?:string)=>Promise<any>;
const rpc:Rpc=(method,args)=>Promise.resolve(safeRpc(method,...args));
const CSS=`.gd-online-prepare{max-width:960px;font-size:18px;line-height:1.45}.gd-online-prepare ol{padding-left:1.4em}.gd-online-prepare li{margin:10px 0;opacity:.62}
.gd-online-prepare li[data-now]{opacity:1}.gd-online-prepare li[data-done]{opacity:.8}.gd-online-prepare li b{display:block}.gd-online-prepare [role=status]{margin:12px 0}
.gd-online-prepare .gd-online-actions{display:flex;flex-direction:column;gap:10px;margin-top:14px}`;

/** Where the preparation stands: 0 associate, 1 Plutonium's sign-in, 2 check, 3 done. CB has no sign-in. */
export function onlineStep(launcher:string,row:any):number{
 if(!row)return 0;
 if(launcher!=='plutonium')return row.associated?3:0;
 if(row.associated&&row.client_ready)return 3;
 if(row.associated)return 1;
 return row.client_ready?2:0;   // signed in already, association to record again (its modes grow)
}
export function onlineSteps(launcher:string,name:string):{title:string;body:string}[]{
 return [
  {title:tr(`Associer le jeu à ${name}`,`Link the game to ${name}`),body:tr('Le Catalogue crée le raccourci du client et prépare son espace privé ; le jeu n’est pas modifié.','The Catalog creates the client’s shortcut and prepares its private space; the game is not changed.')},
  ...(launcher==='plutonium'?[{title:tr('Connexion Plutonium, une seule fois, avec vous','Plutonium sign-in, once, with you'),body:tr('La fenêtre Plutonium s’ouvre : laisser la mise à jour finir, choisir « Login » et saisir votre compte (Steam + X ouvre le clavier, le stick droit déplace le pointeur). Quand la liste des jeux s’affiche, fermer la fenêtre. Le Catalogue ne lit ni ne saisit votre compte ; il revient ici tout seul.','The Plutonium window opens: let the update finish, choose “Login” and type your account (Steam + X opens the keyboard, the right stick moves the pointer). When the list of games shows, close the window. The Catalog neither reads nor types your account; it comes back here by itself.')}]:[]),
  {title:tr('Vérifier','Check'),body:tr('Le Catalogue relit le client et active les modes du jeu dans « Jouer ».','The Catalog reads the client again and enables the game’s modes in “Play”.')},
 ];
}
function OnlinePrepare({offer,gameId,title,closeModal}:{offer:Offer;gameId:string;title:string;closeModal?:()=>void}){
 const [row,setRow]=useState<any>(null),[busy,setBusy]=useState(''),[said,setSaid]=useState(''),[waiting,setWaiting]=useState(0);
 const alive=useRef(true),active=()=>alive.current;
 const load=async()=>{
  const r=await rpc('get_community_launchers',[]);if(!alive.current)return;
  const profile=(r?.items||[]).find((p:any)=>p.id===offer.id);setRow((profile?.games||[]).find((g:any)=>g.game_id===gameId)||null);
  if(!r?.ok)setSaid(sanitizeFrontendError(r?.error||tr('Clients tiers illisibles pour le moment.','Third-party clients unreadable for now.')));
 };
 useEffect(()=>{alive.current=true;void load();return()=>{alive.current=false;};},[]);
 useEffect(()=>{if(!waiting)return;   // back by itself once the launcher's window is closed
  return onAppLifetime((appid:number,running:boolean)=>{if(appid===waiting&&!running){setWaiting(0);setSaid(tr('Fenêtre fermée : il reste à vérifier.','Window closed: check now.'));void load();}});},[waiting]);
 const step=onlineStep(offer.id,row),steps=onlineSteps(offer.id,offer.name),current=step>=3?steps.length:offer.id==='plutonium'?step:Math.min(step,1);
 const act=async(label:string,work:()=>Promise<string>)=>{if(busy)return;setBusy(label);setSaid('');try{const text=await work();if(alive.current)setSaid(text);}catch(e){if(alive.current)setSaid(sanitizeFrontendError(e));}finally{if(alive.current)setBusy('');await load();}};
 const associate=()=>act('associate',async()=>{
  const made=await rpc('configure_community_launcher',[offer.id,gameId],'Configuration du launcher');
  if(!made?.ok)throw Error(made?.error||tr('Association refusée','Association refused'));
  const shortcut=await configureCommunityShortcut(made.pair_id,rpc,active);
  if(!shortcut?.ok)throw Error(shortcut?.error||tr('Raccourci non confirmé','Shortcut not confirmed'));
  return communityInputMessage(shortcut.input);
 });
 const connect=()=>act('connect',async()=>{
  const account=currentSteamAccountId(),payload=await rpc('get_community_launcher_payload',[row.pair_id,account]),id=shortcutId(payload?.ok?payload.steam_appid:0);
  if(!id)throw Error(payload?.error||tr('Raccourci Steam absent : refaire l’étape 1.','No Steam shortcut: do step 1 again.'));
  const opened=row.service_mode?await openLauncherService(row.pair_id,row.service_mode,rpc,active):{ok:runSteamShortcut(id)};
  if(!opened.ok)throw Error((opened as any).error||tr('Steam n’a pas accepté le lancement.','Steam did not accept the launch.'));
  setWaiting(id);setTimeout(()=>{try{window.dispatchEvent(new CustomEvent('consoledeck:question',{detail:{title}}));}catch{}},1500);   // the curtain goes: this window is for the person
  return tr('Fenêtre Plutonium ouverte : suivre l’étape 2, puis la fermer.','Plutonium window open: follow step 2, then close it.');
 });
 const action=current>=steps.length?null:current===0?associate:offer.id==='plutonium'&&current===1?connect:associate;
 return <ModalRoot closeModal={closeModal} onCancel={closeModal}>
  <style>{CSS}</style>
  <div className="gd-online-prepare" data-gd-online-prepare={offer.id}>
   <DialogHeader>{tr(`Préparer les parties en ligne · ${title}`,`Prepare online play · ${title}`)}</DialogHeader>
   <p>{tr(`Une seule fois, avec vous. Ensuite, « Jouer » propose les modes de ${offer.name} et le rideau de lancement cache ses fenêtres.`,`Once, with you. Afterwards “Play” offers ${offer.name}’s modes and the launch curtain hides its windows.`)}</p>
   <ol>{steps.map((s,i)=><li key={i} data-now={i===current||undefined} data-done={i<current||undefined}><b>{(i<current?'✓ ':'')+s.title}</b>{s.body}</li>)}</ol>
   {!row&&<p role="status">{tr('Lecture de l’état du client…','Reading the client’s state…')}</p>}
   {said&&<p role="status" data-gd-online-said>{said}</p>}
   {current>=steps.length&&<p role="status" data-gd-online-done>{tr('Prêt : « Jouer » propose maintenant les modes en ligne.','Ready: “Play” now offers the online modes.')}</p>}
   <Focusable className="gd-online-actions" flow-children="column">
    {action&&row&&<GdButton preferredFocus aria-disabled={!!busy||!!waiting||undefined} onClick={()=>{if(!waiting)void action();}}>{busy?tr('En cours…','Working…'):waiting?tr('En attente de la fermeture de la fenêtre…','Waiting for the window to close…'):current===1&&offer.id==='plutonium'?tr('Ouvrir la connexion Plutonium','Open the Plutonium sign-in'):current===0?tr('Associer','Link'):tr('Vérifier','Check')}</GdButton>}
    {waiting>0&&<GdButton onClick={()=>{setWaiting(0);void load();}}>{tr('Fenêtre fermée','Window closed')}</GdButton>}
    <GdButton preferredFocus={!action||undefined} onClick={()=>closeModal?.()}>{current>=steps.length?tr('Terminé','Done'):tr('Plus tard','Later')}</GdButton>
   </Focusable>
  </div>
 </ModalRoot>;
}
/** From the game's page: '' when the window opened, else what to say. */
export function openOnlinePrepare(offer:Offer,game:any):string{
 const gameId=String(game?.installed_game_id||'');
 if(!gameId)return tr('Jeu non installé par le Catalogue.','Game not installed by the Catalog.');
 try{showModalWithFocusReturn(<OnlinePrepare offer={offer} gameId={gameId} title={String(game?.title||'').slice(0,80)}/>);return '';}
 catch{return tr('Ouverture indisponible : ouvrir le Catalogue, rubrique « Clients tiers ».','Opening unavailable: open the Catalog, “Third-party clients” section.');}
}
