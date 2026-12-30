import {currentSteamAccountId} from './steamArtworkPolicy';
import {redrawStandaloneCards} from './standaloneArtwork';

/** « plutôt que de créer une fiche par launcher on laisse juste l'idée du bouton sur la
 * fiche du jeu une fois installé ». A launcher still needs its Steam shortcut to start under Proton; that shortcut is
 * hidden from the library, and the « Jouer via … » button of the game's page runs it as before. */
export function hideLauncherShortcut(appId:number):boolean{
 const store=(window as any).collectionStore;
 if(!Number.isInteger(appId)||appId<0x80000000||appId>0xffffffff||typeof store?.SetAppsAsHidden!=='function')return false;
 try{if(store.BIsHidden?.(appId))return false;store.SetAppsAsHidden([appId],true);return true;}catch{return false;}
}

/** Every launcher shortcut of the signed-in account, hidden once; returns how many were hidden now. The same
 * reading gives the standalone clients' shortcuts, whose cards are drawn again once when an older design drew them. */
export async function hideLauncherShortcuts(call:(method:string,args:any[])=>Promise<any>):Promise<number>{
 const account=currentSteamAccountId();if(!account)return 0;
 let reply:any=null;try{reply=await call('get_community_launcher_shortcuts',[account]);}catch{return 0;}
 if(!reply?.ok||!Array.isArray(reply.app_ids)||currentSteamAccountId()!==account)return 0;
 let hidden=0;for(const id of reply.app_ids.slice(0,64))if(hideLauncherShortcut(Number(id)))hidden++;
 if(Array.isArray(reply.standalone)&&reply.standalone.length)void redrawStandaloneCards(reply.standalone,undefined,undefined,call).catch(()=>undefined);
 return hidden;
}
