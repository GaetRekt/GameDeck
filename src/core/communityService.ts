import {currentSteamAccountId} from './steamArtworkPolicy';
import {shortcutId} from './communityShortcutIdentity';
import {steamRunningAppIds} from './gameActivity';
import {runSteamShortcut} from '../steamCatalogShortcut';
import { tr } from './i18n';

type Rpc=(method:string,args:any[],label?:string)=>Promise<any>;

/** Open the launcher's own sign-in/update entry through the association's Steam shortcut.
 * GameDeck only names the mode for the next start; the account is entered in the launcher's window, never here. */
export async function openLauncherService(pair:string,mode:string,rpc:Rpc,isActive:()=>boolean):Promise<{ok:boolean;error?:string}>{
 const account=currentSteamAccountId();
 if(!account||!/^community-[0-9a-f]{24}$/.test(pair)||!/^[a-z][a-z0-9_-]{0,31}$/.test(mode))return {ok:false,error:tr('Association non confirmée ; rien n’a été lancé.','Association not confirmed; nothing was launched.')};
 const payload=await rpc('get_community_launcher_payload',[pair,account],'Vérification du raccourci');
 if(!isActive()||currentSteamAccountId()!==account)return {ok:false,error:tr('Ouverture annulée.','Opening cancelled.')};
 const id=shortcutId(payload?.ok?payload.steam_appid:0);
 if(!id)return {ok:false,error:payload?.error||tr('Raccourci Steam absent : passer d’abord par « Vérifier le raccourci ».','No Steam shortcut: first use “Check the shortcut”.')};
 if((steamRunningAppIds()||[]).includes(id))return {ok:false,error:tr('Ce raccourci est déjà en cours : le fermer avant d’ouvrir la connexion.','This shortcut is already running: close it before opening the sign-in.')};
 const armed=await rpc('arm_launch_mode',[pair,mode],'Préparation du lancement');
 if(!armed?.ok)return {ok:false,error:tr('Choix du mode indisponible ; réessayer dans un instant.','Mode choice unavailable; try again in a moment.')};
 if(!isActive()||currentSteamAccountId()!==account)return {ok:false,error:tr('Ouverture annulée.','Opening cancelled.')};
 return runSteamShortcut(id)?{ok:true}:{ok:false,error:tr('Steam n’a pas accepté le lancement.','Steam did not accept the launch.')};
}
