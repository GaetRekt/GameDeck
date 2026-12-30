import {useEffect,useRef,useState} from 'react';
import { GdButton } from '../ui/gd';
import {CommunityInputFacts} from './communityInputFacts';
import {Focusable} from '@decky/ui';
import {ControllerGrid} from '../controllerGrid';
import {installCommunityBase} from './communityBaseInstall';
import {sanitizeFrontendError} from './frontendError';
import { tr } from './i18n';

/** Exact registry identities, explicit multi-selection, never install every base by default. */
export function CommunityBaseGames({profile,actionRpc,onBusy,disabled}:any){
 const [selected,setSelected]=useState<string[]>([]),[message,setMessage]=useState('');
 const current=useRef(true),inFlight=useRef(false);
 useEffect(()=>{current.current=true;return()=>{current.current=false;};},[]);
 const bases=Array.isArray(profile.base_games)?profile.base_games:[];
 const toggle=(key:string)=>{if(inFlight.current)return;setSelected(old=>old.includes(key)?old.filter(x=>x!==key):[...old,key]);};
 const install=async(base:any)=>{
  if(disabled||inFlight.current)return;inFlight.current=true;onBusy('base:'+base.key);setMessage('');
  try{const dialogs=await import('../steamLike');if(!current.current)return;
   const result=await installCommunityBase(base,actionRpc,dialogs,()=>current.current,profile.id);
   if(current.current)setMessage(result.cancelled?tr('Choix annulé.','Choice cancelled.'):result.alreadyInstalled?tr('Jeu de base déjà installé. Vérifier sa compatibilité avant de configurer le client.','Base game already installed. Check its compatibility before setting up the client.'):result.queued?tr('Téléchargement du jeu de base ajouté. Le client sera à configurer après installation.','Base game download added. The client will need setting up after the install.'):tr('Jeu de base installé. Le client reste à configurer et à tester.','Base game installed. The client still needs setting up and testing.'));
  }catch(e){if(current.current)setMessage(sanitizeFrontendError((e as any)?.message||e));}
  finally{inFlight.current=false;if(current.current)onBusy('');}
 };
 if(!bases.length)return null;
 return <section data-gd-launcher-bases><h2>{tr('Jeux pris en charge','Supported games')}</h2>
  <p>{tr('Choisir les jeux voulus, puis leur version et leur source. Leur présence au catalogue ne certifie pas la compatibilité du repack avec le client.','Choose the games you are interested in, then their version and source. Being in the catalog does not certify that the repack works with the client.')}</p>
  {profile.client_version&&<p>{tr('Version du client publiée :','Published client version:')} {profile.client_version}</p>}
  {profile.account_required===true&&<p>{tr('Un compte du client est nécessaire ; sa connexion peut rester interactive.','An account for the client is needed; signing in may stay interactive.')}</p>}
  {message&&<p role="status">{message}</p>}
  <ControllerGrid items={bases} minItemWidth={264} maxColumns={2} gap={14} fallbackColumns={1} renderItem={(base:any)=><Focusable flow-children="column" data-gd-launcher-base key={base.key}>
   <GdButton data-gd-launcher-base-select={base.key} aria-pressed={selected.includes(base.key)} aria-disabled={!!disabled||undefined} onClick={()=>{if(!disabled)toggle(base.key);}}>
    {selected.includes(base.key)?'✓ ':''}{base.name}{base.game_code?' · '+base.game_code.toUpperCase():''}
   </GdButton>
   {base.edition&&<p>{base.edition}</p>}
   {selected.includes(base.key)&&<><CommunityInputFacts metadata={base.input_metadata}/><GdButton data-gd-launcher-base-install={base.key} aria-disabled={!!disabled||undefined} onClick={()=>void install(base)}>{tr('Choisir la version et la source','Choose the version and the source')}</GdButton>{!base.canonical_game_id&&<p>{tr('La correspondance dans les sources sera vérifiée avant le choix de la version.','The match in the sources will be checked before the version is chosen.')}</p>}</>}
  </Focusable>}/>
 </section>;
}
