import {KBM_RECIPES,prepareCommunityController} from './communityController';
import {dressCommunityShortcut} from './communityArtwork';
import {dressStandaloneShortcut} from './standaloneArtwork';
import {hideLauncherShortcut} from './communityHidden';
import {shortcutId,generatedCommunityName,ownsCommunityExecutable} from './communityShortcutIdentity';
import {currentSteamAccountId} from './steamArtworkPolicy';
import {readSteamShortcut} from './steamShortcut';
import {tr} from './i18n';
import {normalizeSteamPath,quoteSteamExe,isCommunityLauncherPath,shortcutInfo} from '../steamCatalogState';

type Rpc=(method:string,args:any[],label?:string)=>Promise<any>;
const pending=new Map<string,Promise<any>>();
/** One operation per pair/account. An uncertain prior creation never creates another shortcut. */
export async function configureCommunityShortcut(pairId:string,rpc:Rpc,isActive:()=>boolean=()=>true,options:{configureInput?:boolean}={}):Promise<any>{
 const account=currentSteamAccountId();
 if(!account)return {ok:false,error:tr('Connecter le compte Steam avant de créer le raccourci.','Sign in to the Steam account before creating the shortcut.')};
 const key=account+':'+pairId;
 if(pending.has(key))return pending.get(key);
 const cancelled=()=>({ok:false,error:tr('La page du client a été fermée ; aucune action Steam supplémentaire.','The client page was closed; no further Steam action.')});
 const run=async()=>{
  if(!isActive())return cancelled();
  const p=await rpc('get_community_launcher_payload',[pairId,account],'Préparation du launcher');
  if(!isActive())return cancelled();
  if(!p?.ok)return p;
  if(!isCommunityLauncherPath(p.launcher)||!String(p.launcher).endsWith('/'+pairId+'.sh'))return {ok:false,error:tr('Identité du client non vérifiée.','Client identity not verified.')};
  const apps=(window as any).SteamClient?.Apps,map=(window as any).appStore?.m_mapApps;
  if(!apps?.AddShortcut||!apps?.SetShortcutStartDir||!apps?.SetShortcutExe||!apps?.SetShortcutName||!apps?.RegisterForAppDetails||!map?.forEach)return {ok:false,error:tr('Steam ne permet pas de vérifier les raccourcis.','Steam does not allow checking the shortcuts.')};
  const ids:number[]=[];
  map.forEach((overview:any,k:any)=>{const id=shortcutId(overview?.appid??k);if(id&&(String(overview?.display_name||overview?.name||'')===p.title||generatedCommunityName(overview?.display_name||overview?.name,p.launcher)))ids.push(id);});
  if(p.steam_appid&&!ids.includes(p.steam_appid))ids.unshift(p.steam_appid);
  if(ids.length>8)return {ok:false,error:tr('Trop de raccourcis homonymes : vérifier la bibliothèque Steam.','Too many shortcuts with the same name: check the Steam library.')};
  const matches:number[]=[];
  const readings=await Promise.all(ids.map(async id=>({id,detail:await readSteamShortcut(id)})));
  for(const {id,detail} of readings)if(ownsCommunityExecutable(detail,p.launcher))matches.push(id);
  if(!isActive())return cancelled();
  if(p.steam_appid&&!matches.includes(p.steam_appid))return {ok:false,error:tr('Le raccourci enregistré a changé ou Steam ne le confirme pas ; aucun autre raccourci créé.','The recorded shortcut changed or Steam does not confirm it; no other shortcut created.')};
  if(matches.length>1)return {ok:false,error:tr('Plusieurs raccourcis de cette association existent ; aucune modification automatique.','Several shortcuts of this pairing exist; no automatic change.')};
  let id=matches[0]||0,fresh=false;
  if(!id){
   const intent=await rpc('claim_community_launcher_shortcut',[pairId,account],'Réservation du raccourci');
   if(!isActive()||currentSteamAccountId()!==account){
    if(intent?.ok&&intent.create&&intent.claim_id)await rpc('release_community_launcher_shortcut',[pairId,account,intent.claim_id],'Abandon de la réservation sans création');
    return cancelled();
   }
   if(!intent?.ok)return intent;
   if(!intent.create)return {ok:false,error:tr('Une création précédente reste à confirmer dans Steam. Actualiser avant de réessayer ; aucun doublon créé.','A previous creation is still to be confirmed in Steam. Refresh before trying again; no duplicate created.')};
   if(currentSteamAccountId()!==account)return {ok:false,error:tr('Le compte Steam a changé.','The Steam account changed.')};
   id=shortcutId(await apps.AddShortcut(p.title,quoteSteamExe(p.launcher),'',''));fresh=true;
   if(!Number.isInteger(id)||id<0x80000000||id>0xffffffff)return {ok:false,error:tr('Steam n’a pas confirmé la création du raccourci.','Steam did not confirm the shortcut creation.')};
  }
  if(!isActive())return cancelled();
  if(currentSteamAccountId()!==account)return {ok:false,error:tr('Le compte Steam a changé.','The Steam account changed.')};
  const check=await readSteamShortcut(id);
  if(!ownsCommunityExecutable(check,p.launcher))return {ok:false,error:tr('Steam n’a pas confirmé le client attendu ; réessayer après actualisation.','Steam did not confirm the expected client; try again after a refresh.')};
  if(!isActive())return cancelled();
  // Repair only an exact owned wrapper; keep user options, artwork and custom names.
  if(normalizeSteamPath(check?.strShortcutExe)!==p.launcher){
   await Promise.resolve(apps.SetShortcutExe(id,quoteSteamExe(p.launcher)));
   if(!isActive()||currentSteamAccountId()!==account)return cancelled();
  }
  const name=String(map.get?.(id)?.display_name||map.get?.(id)?.name||check?.strDisplayName||'');
  if(fresh||generatedCommunityName(name,p.launcher)){
   await Promise.resolve(apps.SetShortcutName(id,p.title));
   if(!isActive()||currentSteamAccountId()!==account)return cancelled();
  }
  await Promise.resolve(apps.SetShortcutStartDir(id,p.start_dir));
  const exact=(info:any)=>normalizeSteamPath(info?.executable)===normalizeSteamPath(p.launcher)&&normalizeSteamPath(info?.start_dir)===normalizeSteamPath(p.start_dir);
  const confirmed=await shortcutInfo(id,true,exact);
  if(!isActive())return cancelled();
  if(currentSteamAccountId()!==account||!exact(confirmed))return {ok:false,error:tr('Steam n’a pas confirmé le raccourci ; aucune association validée.','Steam did not confirm the shortcut; no pairing confirmed.')};
  const saved=await rpc('set_community_launcher_shortcut',[pairId,account,id],'Enregistrement du raccourci');
  if(!saved?.ok)return saved;
  // Its pictures arrive in the background: the association is usable at once, and nothing waits on them.
  void dressCommunityShortcut(id,p.artwork_from).catch(()=>undefined);if(!p.standalone)hideLauncherShortcut(id);else if(fresh&&p.card){const steam=Number(p.card.steam_appid||0);void dressStandaloneShortcut(id,String(p.card.title||''),String(p.card.client||''),undefined,undefined,steam>0?(kind:string)=>rpc('steam_app_artwork',[steam,kind]):undefined);}   // No page of its own in the library — but a standalone client is the game itself
  const input=KBM_RECIPES.includes(p.input_recipe)&&(fresh||!p.steam_appid||options.configureInput)?await prepareCommunityController(pairId,id,rpc,isActive):undefined;
  return {ok:true,app_id:id,...(input?{input}:{})};
 };
 const work=run();pending.set(key,work);
 try{return await work;}finally{pending.delete(key);}
}
