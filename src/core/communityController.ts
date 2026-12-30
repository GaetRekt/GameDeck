import {currentSteamAccountId} from './steamArtworkPolicy';
import {readSteamShortcut} from './steamShortcut';
import {ownsCommunityExecutable,shortcutId} from './communityShortcutIdentity';
import {steamRunningAppIds} from './gameActivity';
import {isCommunityLauncherPath} from '../steamCatalogShortcut';
import { tr } from './i18n';

type Rpc=(method:string,args:any[],label?:string)=>Promise<any>;
export type CommunityInputResult={state:'applied'|'already'|'preserved'|'manual'|'cancelled'|'not-required';reason?:string};
const pending=new Map<string,Promise<CommunityInputResult>>();
const DEFAULT=/^template:\/\/controller_(xbox360|xboxone|neptune|ps4|ps5|generic)_gamepad_joystick\.vdf$/;
const FAMILY:Record<number,string>={4:'neptune',30:'generic',31:'xbox360',32:'xboxone',34:'ps4',45:'ps5'};
/** Steam's keyboard-and-mouse template: CoD's bases through CB, and the standalone clients. */
export const KBM_RECIPES=['cb-cod2-kbm-v1','standalone-kbm-v1'];
function bounded<T>(value:Promise<T>,ms:number):Promise<T>{
 let timer:ReturnType<typeof setTimeout>;
 return Promise.race([value,new Promise<T>((_,reject)=>{timer=setTimeout(()=>reject(Error('timeout')),ms);})]).finally(()=>clearTimeout(timer));
}
/** Explicit preparation only. Personal layouts and the base game's controls stay owned by Steam. */
export async function prepareCommunityController(pair:string,appId:number,rpc:Rpc,isActive:()=>boolean):Promise<CommunityInputResult>{
 const account=currentSteamAccountId(),id=shortcutId(appId),key=account+':'+pair+':'+id;
 if(!account||!id||!/^community-[0-9a-f]{24}$/.test(pair))return {state:'manual',reason:'identity'};
 if(pending.has(key))return pending.get(key)!;
 const active=()=>isActive()&&currentSteamAccountId()===account;
 const cancelled=():CommunityInputResult=>({state:'cancelled'});
 const run=async():Promise<CommunityInputResult>=>{
  if(!active())return cancelled();
  const p=await rpc('get_community_launcher_payload',[pair,account],'Vérification du profil manette');
  if(!active())return cancelled();
  if(!p?.ok||p.pair_id!==pair||p.account_id!==account||p.steam_appid!==id||!isCommunityLauncherPath(p.launcher)||!String(p.launcher||'').endsWith('/'+pair+'.sh'))return {state:'manual',reason:'identity'};
  if(!KBM_RECIPES.includes(p.input_recipe))return {state:'not-required'};
  return keyboardMouseProfile(id,active,details=>ownsCommunityExecutable(details,p.launcher));
 };
 // Only the bounded-wait case is named; any other error text stays out of the result (it may carry private paths).
 const work=run().catch((e:any):CommunityInputResult=>active()?{state:'manual',reason:e?.message==='timeout'?'timeout':'unavailable'}:cancelled());pending.set(key,work);
 try{return await work;}finally{pending.delete(key);}
}
/** The guarded write itself: Steam's keyboard-and-mouse template in place of Steam's own default, for the shortcut `id`
 * whose program `owns` recognises. Shared with the games that do not read a gamepad (gameKeyboardProfile).
 * May reject with Error('timeout'): the caller says what that means. */
export async function keyboardMouseProfile(id:number,active:()=>boolean,owns:(details:any)=>boolean,targetOf:(family:string)=>string=f=>'template://controller_'+f+'_wasd.vdf'):Promise<CommunityInputResult>{   // Another template (arrows and Z/X/C)
  const cancelled=():CommunityInputResult=>({state:'cancelled'});
  const input=(window as any).SteamClient?.Input,store=(window as any).controllerConfiguratorStore;
  const controller=()=>{
   const rows=(window as any).ControllerStore?.GetControllers?.();
   if(!rows||rows.length!==1)return null;
   const c=rows[0];return Number.isInteger(c?.nControllerIndex)&&c.nControllerIndex>=0&&c.nControllerIndex<16&&Number.isInteger(c.eControllerType)?c:null;
  };
  const stopped=()=>{const ids=steamRunningAppIds();return ids!==null&&!ids.includes(id);};
  const c=controller();
  if(!c)return {state:'manual',reason:'controller'};
  if(!stopped())return {state:'manual',reason:'running'};
  if(typeof input?.GetConfigForAppAndController!=='function'||typeof store?.SetActiveConfigForApp!=='function')return {state:'manual',reason:'capability'};
  const sameController=()=>{const next=controller();return next?.nControllerIndex===c.nControllerIndex&&next?.eControllerType===c.eControllerType;};
  const read=(ms=500)=>bounded<any>(Promise.resolve(input.GetConfigForAppAndController(id,c.nControllerIndex)),ms);
  const identity=(v:any)=>v?.appID===id&&v?.unControllerIndex===c.nControllerIndex&&v?.nControllerType===c.eControllerType&&v?.bConfigurationEnabled===true;
  // The first read after Steam has been idle took more than the 500 ms bound and the
  // already-correct profile was reported as a failure. Later reads keep the short bound.
  const before=await read(2500);
  if(!active())return cancelled();
  if(!identity(before)||!sameController()||!stopped())return {state:'manual',reason:'changed'};
  const match=DEFAULT.exec(String(before.URL||'')),kind=FAMILY[c.eControllerType]||'';
  if(kind&&before.URL===targetOf(kind)&&before.bUsesKeyboard)return {state:'already'};
  // A shortcut Steam has never configured reports « default://<name> » (new CB shortcuts): that is
  // Steam's own default, not a personal layout. Its template family then comes from the controller type.
  const family=match?match[1]:/^default:\/\//.test(String(before.URL||''))?kind:'';
  if(!family||before.bUsesSIAPI)return {state:'preserved'};
  const target=targetOf(family);
  const details=await readSteamShortcut(id);
  if(!active())return cancelled();
  if(!owns(details)||!sameController()||!stopped())return {state:'manual',reason:'changed'};
  const latest=await read();
  if(!active())return cancelled();
  if(!identity(latest)||!sameController()||!stopped())return {state:'manual',reason:'changed'};
  if(latest.URL!==before.URL||latest.timeUpdated!==before.timeUpdated)return {state:'preserved'};
  // Steam owns selection scope/version differences; do not guess its native fifth argument.
  await bounded(Promise.resolve(store.SetActiveConfigForApp(id,c.nControllerIndex,target,false)),500);
  const deadline=Date.now()+1400;
  while(Date.now()<deadline){
   if(!active())return cancelled();
   if(!sameController())return {state:'manual',reason:'changed'};
   const after=await read(Math.max(1,Math.min(350,deadline-Date.now())));
   if(!active())return cancelled();
   if(identity(after)&&after.URL===target&&after.bUsesKeyboard)return {state:'applied'};
   const wait=Math.min(80,deadline-Date.now());if(wait>0)await new Promise(resolve=>setTimeout(resolve,wait));
  }
  return {state:'manual',reason:'unconfirmed'};
}

export function communityInputMessage(result?:CommunityInputResult):string{
 if(result?.state==='applied'||result?.state==='already')return tr('Profil Steam clavier et souris confirmé : stick droit pour le curseur, gâchette droite pour sélectionner, bouton Menu pour revenir. Le jeu reste à tester.','Steam keyboard and mouse profile confirmed: right stick for the cursor, right trigger to select, Menu button to go back. The game still needs testing.');
 if(result?.state==='preserved')return tr('Configuration Steam personnelle conservée. Au besoin, choisir un profil clavier et souris dans les paramètres de manette.','Personal Steam configuration kept. Choose a keyboard and mouse profile in the controller settings if needed.');
 if(result?.state==='manual')return (({
  controller:tr('Connecter une seule manette pour préparer son profil, ou choisir une configuration dans Steam.','Connect a single controller to prepare its profile, or choose a configuration in Steam.'),
  running:tr('Arrêter ce client avant de préparer sa configuration de manette.','Stop this client before preparing its controller configuration.'),
  capability:tr('Cette version de Steam ne permet pas cette configuration automatique. Choisir un profil clavier et souris dans Steam.','This version of Steam does not allow this automatic configuration. Choose a keyboard and mouse profile in Steam.'),
  // Said right after « Vérifier le raccourci » had created the shortcut — it read as a failure of what had just succeeded.
  changed:tr('Le profil manette n’a pas été posé cette fois (Steam enregistrait encore le raccourci, ou la manette a changé). Appuyer sur « Configurer la manette » sur cette fiche.','The controller profile was not applied this time (Steam was still saving the shortcut, or the controller changed). Press “Set up the controller” on this page.'),
  identity:tr('Association non confirmée : vérifier d’abord son raccourci Steam.','Association not confirmed: check its Steam shortcut first.'),
  unconfirmed:tr('Steam a reçu le profil clavier et souris mais ne l’affiche pas encore comme actif. Rouvrir cette fiche pour vérifier.','Steam received the keyboard and mouse profile but does not show it as active yet. Reopen this page to check.'),
  timeout:tr('Steam n’a pas répondu à temps pour sa configuration manette. Réessayer dans un instant.','Steam did not answer in time for its controller configuration. Try again in a moment.'),
  unavailable:tr('La lecture de la configuration manette de Steam a échoué. Réessayer, ou choisir un profil clavier et souris dans Steam.','Reading Steam’s controller configuration failed. Try again, or choose a keyboard and mouse profile in Steam.'),
 } as Record<string,string>)[result.reason||'']||tr('Steam n’a pas confirmé le profil manette. Vérifier sa configuration puis réessayer.','Steam did not confirm the controller profile. Check its configuration, then try again.'));
 if(result?.state==='not-required')return tr('Ce client ne propose pas de profil automatique dans cette version.','This client offers no automatic profile in this version.');
 return '';
}
