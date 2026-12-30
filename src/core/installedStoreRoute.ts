import { installedStoreRoute } from './storeViewPolicy';
import { sanitizeFrontendError } from './frontendError';
import { tr } from './i18n';

type Destination={ok:boolean;route?:string;error?:string};
const pending=new Map<string,Promise<Destination>>();
/** Explicit Open action: keep the Store in place until its exact Steam sheet exists. */
export async function resolveInstalledStoreRoute(row:any,entry:any,sync:any):Promise<Destination>{
  if(!row?.id||String(entry?.installed_game_id||'')!==String(row.id))
    return {ok:false,error:tr('L’association au jeu installé a changé. Rouvrir sa fiche.','The link to the installed game changed. Reopen its page.')};
  if(row.catalog_id&&row.catalog_id!==entry?.id)
    return {ok:false,error:tr('Le jeu installé appartient à une autre fiche.','The installed game belongs to another page.')};
  const existing=installedStoreRoute(row,entry);
  if(existing!=='/gamedeck')return {ok:true,route:existing};
  if(!entry?.id||typeof sync!=='function')
    return {ok:false,error:tr('Le raccourci Steam de ce jeu est indisponible. Réessayer depuis sa fiche.','This game’s Steam shortcut is unavailable. Try again from its page.')};
  const key=JSON.stringify([entry.id,row.id]);
  const current=pending.get(key);if(current)return current;
  if(pending.size>=8)return {ok:false,error:tr('Une ouverture Steam est déjà en cours. Réessayer dans un instant.','A Steam opening is already under way. Try again in a moment.')};
  const task=(async():Promise<Destination>=>{
    try{
      const result=await sync(entry,true);
      if(!result?.ok)return {ok:false,error:sanitizeFrontendError(result?.error||tr('Création du raccourci Steam impossible','Could not create the Steam shortcut'))};
      const id=result.app_id||(result.native_store&&entry.steam_native_link?result.store_appid:0);
      const route=installedStoreRoute(row,{...entry,steam_appid:id});
      return route!=='/gamedeck'?{ok:true,route}:{ok:false,error:tr('Steam n’a pas confirmé le raccourci de ce jeu.','Steam did not confirm this game’s shortcut.')};
    }catch(error){return {ok:false,error:sanitizeFrontendError(error)};}
  })();
  pending.set(key,task);void task.then(()=>{if(pending.get(key)===task)pending.delete(key);});
  return task;
}
