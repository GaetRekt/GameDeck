import {currentSteamAccountId} from './steamArtworkPolicy'; import {removeOwnedShortcut} from './ownedShortcutRemoval';
import {presenceChanged} from './presenceEvents';
import {readSteamShortcut} from './steamShortcut';
import {ownsCommunityExecutable,shortcutId} from './communityShortcutIdentity';
import {steamRunningAppIds} from './gameActivity';
import { tr } from './i18n';

type Rpc=(method:string,args:any[],label?:string)=>Promise<any>;
export type CommunityRemoval={ok:boolean;error?:string;shortcut?:'removed'|'kept'|'none'};

/** Undo one association. The base game, its saves and the launcher's private space are never touched.
 * The Steam shortcut is removed only when Steam still reports this association's exact wrapper. */
export async function removeCommunityAssociation(pair:string,rpc:Rpc,isActive:()=>boolean):Promise<CommunityRemoval>{
 const account=currentSteamAccountId();
 if(!account||!/^community-[0-9a-f]{24}$/.test(pair))return {ok:false,error:tr('Association non confirmée ; rien n’a été retiré.','Association not confirmed; nothing was removed.')};
 const running=()=>steamRunningAppIds()||[];
 // Best effort before any change: a stale association has no payload, and then nothing can be running through it.
 const known=await rpc('get_community_launcher_payload',[pair,account],'Vérification avant retrait').catch(()=>null);
 if(!isActive()||currentSteamAccountId()!==account)return {ok:false,error:tr('Retrait annulé.','Removal cancelled.')};
 const before=shortcutId(known?.ok?known.steam_appid:0);
 if(before&&running().includes(before))return {ok:false,error:tr('Fermer ce jeu avant de retirer son association.','Close this game before removing its association.')};
 const removed=await rpc('remove_community_launcher',[pair,account],'Retrait de l’association');
 if(!removed?.ok)return {ok:false,error:removed?.error||tr('Retrait refusé ; rien n’a été retiré.','Removal refused; nothing was removed.')};
 presenceChanged();
 const id=shortcutId(removed.app_id);
 if(!id)return {ok:true,shortcut:'none'};
 const apps=(window as any).SteamClient?.Apps;
 const details=await readSteamShortcut(id).catch(()=>null);
 // Someone else's shortcut, an edited one or a running one stays where it is.
 if(!ownsCommunityExecutable(details,String(removed.launcher||''))||typeof apps?.RemoveShortcut!=='function'||running().includes(id)||currentSteamAccountId()!==account)return {ok:true,shortcut:'kept'};
 try{await removeOwnedShortcut(apps,id);}catch{return {ok:true,shortcut:'kept'};}
 return {ok:true,shortcut:'removed'};
}

export function communityRemovalMessage(result:CommunityRemoval):string{
 if(!result.ok)return result.error||tr('Retrait refusé.','Removal refused.');
 const kept=tr(' Le jeu de base, ses sauvegardes et l’espace privé du client (compte, profils) sont conservés.',' The base game, its saves and the client’s private space (account, profiles) are kept.');
 if(result.shortcut==='removed')return tr('Association et raccourci Steam retirés.','Association and Steam shortcut removed.')+kept;
 if(result.shortcut==='kept')return tr('Association retirée. Son raccourci Steam n’a pas été reconnu avec certitude : le retirer depuis Steam s’il ne sert plus.','Association removed. Its Steam shortcut was not recognised for certain: remove it from Steam if you no longer want it.')+kept;
 return tr('Association retirée.','Association removed.')+kept;
}
