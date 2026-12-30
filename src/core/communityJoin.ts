import {currentSteamAccountId} from './steamArtworkPolicy';
import {shortcutId} from './communityShortcutIdentity';
import {steamRunningAppIds} from './gameActivity';
import {runSteamShortcut} from '../steamCatalogShortcut';
import {localPlayerName} from './steamLobby';
import {tr} from './i18n';

type Rpc=(method:string,args:any[],label?:string)=>Promise<any>;

/** Start the association's shortcut already bound for one listed server.
 * The backend only accepts an address it has just read from the public directory; nothing is typed or passed through here. */
export async function joinCommunityServer(pair:string,address:string,rpc:Rpc,isActive:()=>boolean):Promise<{ok:boolean;error?:string;name?:string;running?:boolean}>{
 const account=currentSteamAccountId();
 if(!account||!/^community-[0-9a-f]{24}$/.test(pair)||!/^\d{1,3}(\.\d{1,3}){3}:\d{2,5}$/.test(address))return {ok:false,error:tr('Serveur non confirmé ; rien n’a été lancé.','Server not confirmed; nothing was started.')};
 const payload=await rpc('get_community_launcher_payload',[pair,account],'Vérification du raccourci');
 if(!isActive()||currentSteamAccountId()!==account)return {ok:false,error:tr('Jonction annulée.','Join cancelled.')};
 const id=shortcutId(payload?.ok?payload.steam_appid:0);
 if(!id)return {ok:false,error:payload?.error||tr('Raccourci Steam absent : passer d’abord par « Vérifier le raccourci ».','No Steam shortcut: first use “Check the shortcut”.')};
 if((steamRunningAppIds()||[]).includes(id))return {ok:false,running:true,error:tr('Ce jeu est déjà en cours : le quitter avant de rejoindre un autre serveur.','This game is already running: quit it before joining another server.')};
 const joined=await rpc('join_community_server',[pair,account,address,localPlayerName()],'Préparation de la jonction');
 if(!joined?.ok||shortcutId(joined.app_id)!==id)return {ok:false,error:joined?.error||tr('Jonction refusée ; rien n’a été lancé.','Join refused; nothing was started.')};
 // Closed while the server was being prepared: no mode is armed for a launch nobody asked for.
 if(!isActive()||currentSteamAccountId()!==account)return {ok:false,error:tr('Jonction annulée.','Join cancelled.')};
 const armed=joined.mode?await rpc('arm_launch_mode',[pair,String(joined.mode)],'Préparation du lancement'):{ok:true};   // a standalone client has one way to start: its ticket waits beside it
 if(!armed?.ok)return {ok:false,error:tr('Choix du mode indisponible ; réessayer dans un instant.','Mode choice unavailable; try again in a moment.')};
 if(!isActive()||currentSteamAccountId()!==account)return {ok:false,error:tr('Jonction annulée.','Join cancelled.')};
 return runSteamShortcut(id)?{ok:true,name:String(joined.name||'')}:{ok:false,error:tr('Steam n’a pas accepté le lancement.','Steam did not accept the launch.')};
}
