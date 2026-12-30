import type { ScreenCtx } from '../app';
import { GdButton } from '../ui/gd';
import {communityInputMessage} from '../core/communityController';
import {CommunityBaseGames} from '../core/communityBaseGames';import {CommunityStandaloneGames} from '../core/communityStandalone';
import {useCallback,useEffect,useRef,useState} from 'react';
import {Focusable} from '@decky/ui';
import {ControllerGrid} from '../controllerGrid';
import {COMMUNITY_LAUNCHER_CSS} from '../core/communityLauncherStyles';
import {configureCommunityShortcut} from '../core/communityShortcut';
import {communityRemovalMessage,removeCommunityAssociation} from '../core/communityRemove';
import {CommunityClientList} from '../core/communityClientList';
import {openLauncherService} from '../core/communityService';
import {CommunitySpaces} from '../core/communitySpaces';
import {CommunityServers} from '../core/communityServers';
import {firstControl,useFocusHandoff} from '../core/focusHandoff';
import {tr} from '../core/i18n';
import {confirmAction} from '../controllerModals';
import {sanitizeFrontendError} from '../core/frontendError'; import { consumeRequestedLauncher, launcherState, orderLaunchers } from '../core/communityLauncherOrder';

// A preparation status is already rendered once; it is not a Linux support fact.
function platformHint(value: unknown): string {
 if(typeof value!=='string')return '';const label=value.trim();
 return /^(?:profil(?:\s+gamedeck)?\s+en\s+préparation|(?:gamedeck\s+)?profile\s+in\s+preparation)$/i.test(label)?'':label;
}

/** Separate Store collection. Incomplete profiles have information, never a fake install action. */
export function CommunityLaunchersScreen({ControllerScreen,passiveRpc,actionRpc,goBack,header,fullscreen=false}:any){
 const [items,setItems]=useState<any[]>([]),[selected,setSelected]=useState(consumeRequestedLauncher),[busy,setBusy]=useState(''),[message,setMessage]=useState(''),[loaded,setLoaded]=useState(false),[registryStatus,setRegistryStatus]=useState('');
 const [technical,setTechnical]=useState(false);   // the client's technical words, folded (its own state, after the others)
 const alive=useRef(true),inFlight=useRef(false),loading=useRef(false),epoch=useRef(0),root=useRef<HTMLDivElement>(null),handoff=useFocusHandoff();
 const select=(id:string)=>{epoch.current++;const previous=selected;handoff(()=>firstControl(root.current?.querySelector(id?'[data-gd-launcher-detail]':'[data-gd-launcher-id="'+previous+'"]')));setSelected(id);setMessage('');if(!inFlight.current)setBusy('');};
 const transport=useRef(passiveRpc);transport.current=passiveRpc;
 const load=useCallback(async(force=false)=>{
  if(loading.current)return;loading.current=true;
  try{const [r,registry]=await Promise.all([transport.current('get_community_launchers',[],15000),transport.current('get_community_launcher_catalog',[force],15000).catch(()=>null)]);if(!alive.current)return;
   setRegistryStatus(registry?.ok||(!force&&r?.items?.length)?''   /* the list is whole without it: told when the player asks for it */:sanitizeFrontendError(registry?.error||tr('Catalogue des jeux de base indisponible. Les associations locales restent consultables.','Base games catalog unavailable. Local associations can still be viewed.')));
   if(!r?.ok)throw Error(r?.error||tr('Liste des clients indisponible','Client list unavailable'));setItems((r.items||[]).map((p:any)=>({...p,...(registry?.ok?registry.items?.find((b:any)=>b.id===p.id):{})})));setLoaded(true);
  }catch(e){if(alive.current){setLoaded(true);setMessage(sanitizeFrontendError(e));}}
  finally{loading.current=false;}
 },[]);
 useEffect(()=>{alive.current=true;void load();return()=>{alive.current=false;epoch.current++;};},[load]);
 const configure=async(profile:any,game:any,inputOnly=false)=>{
  if(inFlight.current||busy||!game.ready)return;const generation=epoch.current,isCurrent=()=>alive.current&&epoch.current===generation;inFlight.current=true;setBusy(game.game_id);setMessage('');
  try{
   const association=inputOnly?{ok:!!game.associated,pair_id:game.pair_id}:await actionRpc('configure_community_launcher',[profile.id,game.game_id],tr('Réglage du client','Setting up the client'));
   if(!isCurrent())return;
   if(!association?.ok)throw Error(association?.error||tr('Configuration refusée','Configuration refused'));
   const result=await configureCommunityShortcut(association.pair_id,actionRpc,isCurrent,{configureInput:inputOnly});
   if(!result?.ok)throw Error(result?.error||tr('Raccourci non confirmé','Shortcut not confirmed'));
   if(isCurrent())setMessage((inputOnly?'':tr('Association configurée et raccourci Steam enregistré. Le lancement du jeu reste à vérifier. ','Association set up and Steam shortcut saved. Launching the game still needs checking. '))+communityInputMessage(result.input));
   if(isCurrent())await load();
  }catch(e){if(isCurrent())setMessage(sanitizeFrontendError(e));}
  finally{inFlight.current=false;if(alive.current)setBusy('');}
 };
 // One question in a dialog: what stays, what goes (the charter's dialog, never a second press on the same button).
 const remove=async(game:any)=>{
  if(inFlight.current||busy||!game.pair_id)return;
  if(!await confirmAction(tr('Retirer cette association ?','Remove this association?'),tr('Le jeu et ses sauvegardes restent ; l’association et son raccourci Steam partent, avec le temps de jeu que Steam y a compté.','The game and its saves stay; the association and its Steam shortcut go, with the play time Steam counted on it.'),tr('Retirer','Remove'))||!alive.current)return;
  const generation=epoch.current,isCurrent=()=>alive.current&&epoch.current===generation;inFlight.current=true;setBusy(game.game_id);setMessage('');
  try{const result=await removeCommunityAssociation(game.pair_id,actionRpc,isCurrent);if(isCurrent()){setMessage(communityRemovalMessage(result));await load();}}
  catch(e){if(isCurrent())setMessage(sanitizeFrontendError(e));}
  finally{inFlight.current=false;if(alive.current)setBusy('');}
 };
 const service=async(game:any)=>{
  if(inFlight.current||busy)return;const generation=epoch.current,isCurrent=()=>alive.current&&epoch.current===generation;inFlight.current=true;setBusy(game.game_id);setMessage('');
  try{const result=await openLauncherService(game.pair_id,game.service_mode,actionRpc,isCurrent);if(isCurrent())setMessage(result.ok?tr('Ouverture du client : se connecter ou laisser la mise à jour se faire dans sa fenêtre, puis la fermer.','Opening the client: sign in or let the update run in its window, then close it.'):result.error||tr('Ouverture refusée.','Opening refused.'));}
  catch(e){if(isCurrent())setMessage(sanitizeFrontendError(e));}
  finally{inFlight.current=false;if(alive.current)setBusy('');}
 };
 const profile=items.find(p=>p.id===selected);
 return <ControllerScreen fullscreen={fullscreen} railBack={!profile} onBack={()=>profile?select(''):goBack()}><style>{COMMUNITY_LAUNCHER_CSS}</style>
  {fullscreen&&!profile?<div ref={root} data-gd-launchers><CommunityClientList items={items} loaded={loaded} said={message||registryStatus} refresh={()=>{setMessage('');void load(true);}} open={select}/></div>:<div ref={root} data-gd-launchers>{header(tr('Clients tiers','Third-party clients'))}{profile&&<h1>{profile.name}</h1>}
   {message&&<div role="status" data-gd-launcher-notice>{message}</div>}
   {busy&&<div role="status" data-gd-launcher-busy>{tr('Préparation d’une association en cours…','Preparing an association…')}</div>}
   {!profile?<><GdButton data-gd-launcher-refresh onClick={()=>void load(true)}>{tr('Actualiser les clients','Refresh the clients')}</GdButton>{registryStatus&&<p role="status">{registryStatus}</p>}<p>{tr('Associer un client à un jeu déjà installé, ou installer un client qui apporte son jeu. Le jeu et ses sauvegardes n’y perdent rien.','Link a client to an installed game, or install a client that brings its game. The game and its saves lose nothing.')}</p>
    {!loaded?<p role="status">{tr('Recherche des jeux compatibles…','Looking for compatible games…')}</p>:<ControllerGrid items={orderLaunchers(items)} minItemWidth={230} maxColumns={3} gap={16} fallbackColumns={1}
     renderItem={(p:any)=><GdButton data-gd-launcher-card data-gd-launcher-id={p.id} key={p.id} onOKActionDescription={tr("Ouvrir","Open")} onClick={()=>select(p.id)}>
      <b>{p.name}</b><span>{p.base_games?.length?`${p.base_games.length} ${p.base_games.length===1?tr("jeu pris en charge","supported game"):tr("jeux pris en charge","supported games")}` :p.game}</span><span>{launcherState(p)}</span>
     </GdButton>}/>}</>:<>
    {/* No « Tous les clients » — it doubled B (charter § 4, § 14); the client's first control takes the focus */}
    <div data-gd-launcher-detail style={{display:'contents'}}><p>{profile.summary||profile.requirements}</p>{platformHint(profile.linux)&&<><GdButton data-gd-launcher-technical-toggle aria-expanded={technical} onClick={()=>setTechnical(!technical)}>{tr('Détails techniques','Technical details')}</GdButton>{technical&&<>{profile.summary?<p data-gd-launcher-technical>{profile.requirements}</p>:null}<p data-gd-launcher-technical>{platformHint(profile.linux)}</p></>}</>}   {/* A standalone client's plain summary first; its version, patches and servers folded */}
    {profile.configurable&&!profile.standalone&&profile.games.length>0&&<h2>{tr('Jeux installés compatibles','Compatible installed games')}</h2>}
    {profile.standalone?<CommunityStandaloneGames profile={profile} passiveRpc={passiveRpc} actionRpc={actionRpc} busy={busy} setBusy={setBusy} onChanged={()=>load()}/>:!profile.configurable?<div data-gd-launcher-notice>{tr('La recette automatique de ce client reste à préparer et à valider.','This client’s automatic recipe still needs preparing and validating.')}</div>:!profile.games.length?<div data-gd-launcher-notice>{tr('Aucun jeu du Catalogue compatible détecté. Le rapprochement utilise l’identité vérifiée du jeu, jamais son titre seul.','No compatible Catalog game found. The matching uses the game’s checked identity, never its title alone.')}</div>:<Focusable flow-children="column">
     {profile.games.map((game:any)=><div data-gd-launcher-pair key={game.game_id}>
      <b>{game.title}</b><p>{tr('Version du jeu :','Game version:')} {game.game_version||tr('non connue','unknown')} {tr('· Client :','· Client:')} {game.client_version|| (game.target_client_version?tr(`${game.target_client_version} à préparer`,`${game.target_client_version} to prepare`):tr('version non vérifiée','version not checked'))}</p>
      <p>{game.ready?(game.ready_reason||(game.associated?tr('Association existante, prête à reconfigurer.','Existing association, ready to reconfigure.'):tr('Jeu et fichiers du client détectés.','Game and client files found.'))) : game.reason}</p>
      {game.ready&&<div data-gd-launcher-actions><ControllerGrid items={[false,...(game.associated&&game.input_recipe==='cb-cod2-kbm-v1'&&game.pair_id?[true]:[]),...(game.associated&&game.service_mode&&game.pair_id?['service']:[]),...(game.associated&&game.pair_id?['remove']:[])]} minItemWidth={180} maxColumns={3} gap={12} fallbackColumns={1}
       renderItem={(input:boolean|string)=>input==='remove'?<GdButton data-gd-launcher-remove aria-disabled={!!busy||undefined} onClick={()=>void remove(game)}>{tr('Retirer l’association','Remove the association')}</GdButton>
        :input==='service'?<GdButton data-gd-launcher-service aria-disabled={!!busy||undefined} onClick={()=>service(game)}>{tr('Connexion et mise à jour','Sign-in and update')}</GdButton>
        :<GdButton aria-disabled={!!busy||undefined} onClick={()=>{return configure(profile,game,input===true);}}>{input?tr('Configurer la manette','Set up the controller'):busy===game.game_id?tr('Configuration…','Setting up…'):game.associated?tr('Vérifier le raccourci','Check the shortcut'):tr('Configurer avec ce jeu','Set up with this game')}</GdButton>}/></div>}
      {game.associated&&game.join&&game.pair_id&&<CommunityServers key={'servers-'+game.pair_id} pair={game.pair_id} passiveRpc={passiveRpc} actionRpc={actionRpc} disabled={!!busy} onBusy={setBusy}/>}
     </div>)}
    </Focusable>}
    <CommunitySpaces key={'spaces-'+profile.id} launcher={profile.name} passiveRpc={passiveRpc} actionRpc={actionRpc} disabled={!!busy} refreshKey={items}/>
    <CommunityBaseGames key={profile.id} profile={profile} actionRpc={actionRpc} disabled={!!busy} onBusy={setBusy}/></div>
   </>}
   {!profile&&loaded&&!items.length&&<GdButton onClick={()=>{setMessage('');void load(true);}}>{tr('Réessayer','Try again')}</GdButton>}
  </div>}
 </ControllerScreen>;
}

/** Follow the existing screen contract; hooks execute only in the mounted React component. */
export function renderCommunityLaunchers(ctx: ScreenCtx){return <CommunityLaunchersScreen {...ctx}/>;}
