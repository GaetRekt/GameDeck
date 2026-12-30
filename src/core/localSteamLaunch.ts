import {resolveInstalledStoreRoute} from './installedStoreRoute';
import {sanitizeFrontendError} from './frontendError';
import { tr } from './i18n';

type Result={handled:boolean;ok:boolean;error?:string};
const pending=new Map<string,Promise<Result>>();
/** A linked local game must use its exact Steam shortcut, not a hidden direct spawn. */
export async function launchLinkedLocalGame(game:any,ctx:any):Promise<Result>{
 if(!game?.catalog_id&&!game?.launch_modes)return {handled:false,ok:false};
 const key=JSON.stringify([game.id,game.catalog_id]),previous=pending.get(key);
 if(previous)return previous;
 if(pending.size>=8)return {handled:true,ok:false,error:tr('Un lancement Steam est déjà en préparation. Réessayer dans un instant.','A Steam launch is already being prepared. Try again in a moment.')};
 const task=(async():Promise<Result>=>{
  try{
   if(!game.catalog_id){
    const shortcut=await ctx.syncSteamShortcut?.(game);
    const id=Number(shortcut?.app_id||0);
    if(!shortcut?.ok||!Number.isInteger(id)||id<=0||!ctx.runSteamShortcut(id))
     return {handled:true,ok:false,error:tr('Steam n’a pas confirmé le raccourci de ce jeu. Aucun mode lancé.','Steam did not confirm this game’s shortcut. No mode launched.')};
    try{ctx.Navigation?.CloseSideMenus?.();}catch{}
    return {handled:true,ok:true};
   }
   const entry=await ctx.actionRpc('get_catalog_entry',[game.catalog_id],tr('Lancement par Steam','Starting through Steam'),20000);
   if(!entry||entry.rpc_error||entry.id!==game.catalog_id||String(entry.installed_game_id||'')!==String(game.id))
    return {handled:true,ok:false,error:tr('L’association Steam de cette installation n’est pas confirmée. Rouvrir sa fiche.','This install’s Steam link is not confirmed. Reopen its page.')};
   const destination=await resolveInstalledStoreRoute(game,entry,ctx.syncCatalogShortcut);
   if(!destination.ok)return {handled:true,ok:false,error:destination.error};
   const id=Number(destination.route?.split('/').pop());
   if(!ctx.runSteamShortcut(id))return {handled:true,ok:false,error:tr('Steam n’a pas accepté le lancement : le lancer depuis la page du jeu.','Steam did not accept the launch: start it from the game page.')};
   try{ctx.Navigation?.CloseSideMenus?.();}catch{/* Launch already accepted; no fallback spawn. */}
   return {handled:true,ok:true};
  }catch(error){return {handled:true,ok:false,error:sanitizeFrontendError(error)};}
 })();
 pending.set(key,task);void task.then(()=>{if(pending.get(key)===task)pending.delete(key);});
 return task;
}
