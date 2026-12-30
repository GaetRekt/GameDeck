import {useEffect} from 'react';
import {legacyShortcutRepairPlan} from './legacyShortcutIdentity';
import {currentSteamAccountId} from './steamArtworkPolicy';
import {gameRunning} from './gameActivity';
import {quoteSteamExe,shortcutInfo} from '../steamCatalogShortcut';
import {safeRpc} from '../steamCatalogState';
const pending=new Map<string,symbol>();
/** No writes for external/user names: only proven malformed generated launchers. */
export function useLegacyShortcutRepair(game:any,appId:number){
 useEffect(()=>{
  const win=window as any,account=currentSteamAccountId(),apps=win.SteamClient?.Apps;
  const currentName=()=>String(win.appStore?.GetAppOverviewByAppID?.(appId)?.display_name||'');
  if(!Number.isSafeInteger(appId)||appId<0x80000000||appId>0xffffffff||!account||!game?.installed||!game?.adopted_shortcut||game?.steam_native_link||Number(game.steam_appid)!==appId||currentName().replace(/^"+|"+$/g,'')!=='catalog-'+game.id+'.sh')return;
  if(!apps?.SetShortcutName||!apps?.SetShortcutExe||!apps?.SetShortcutStartDir)return;
  const key=account+':'+appId;if(pending.size>=8&&!pending.has(key))return;
  let alive=true;const owner=Symbol();pending.set(key,owner);
  void(async()=>{try{
   const payload=await safeRpc('get_catalog_shortcut_payload',game.id),info=await shortcutInfo(appId,true);
   const plan=legacyShortcutRepairPlan(game,payload,info);
   if(!plan||!alive||pending.get(key)!==owner||gameRunning()||currentSteamAccountId()!==account||currentName()!==info.title)return;
   apps.SetShortcutExe(appId,quoteSteamExe(plan.launcher));apps.SetShortcutStartDir(appId,plan.start_dir);apps.SetShortcutName(appId,plan.title);
  }catch(error){console.warn('[GameDeck] legacy shortcut repair unavailable');}
  finally{if(pending.get(key)===owner)pending.delete(key);}})();
  return()=>{alive=false;};
 },[game.id,game.title,game.installed,game.adopted_shortcut,game.steam_native_link,game.steam_appid,appId]);
}
