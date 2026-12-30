import { catalogByAppId, catalogCacheLoaded, sessionOwnsCatalogAppId } from './steamCatalogCache';

export const GD_LAUNCHER_MARKER = '/.local/share/gamedeck/launchers/';

export function isCommunityLauncherPath(value:any):boolean {
  return /\/gamedeck\/launchers\/community-[0-9a-f]{24}\.sh(?:"|$)/.test(String(value||''));
}

/** A shortcut started by another Decky plugin or by an emulator front-end is not a game GameDeck can take over:
 * its page asks the catalogue nothing (165 such shortcuts). */
export function isOtherLauncherPath(value:any):boolean {
  return /\/homebrew\/(plugins|data)\/|\/Emulation\/tools\/|\/\.var\/app\/|\/romdeck\/|(^|[\/"])flatpak("|\s|$)|EmuDeck\.AppImage/i.test(String(value||''));
}

export function steamShortcutLooksGameDeck(appId: number): boolean | null {
  try {
    const d=(window as any).appDetailsStore?.GetAppDetails?.(appId);
    const exe=d?.strShortcutExe;
    if(typeof exe!=='string'||!exe)return null;
    // Community clients have separate ownership: catalogue cleanup/patching must leave them alone.
    if(isCommunityLauncherPath(exe))return false;
    return exe.includes(GD_LAUNCHER_MARKER) || exe.includes('/gamedeck/launchers/');
  } catch {
    return null;
  }
}

export function shouldPatchCatalogShortcut(appId:number): boolean {
  const row:any=catalogByAppId(appId);
  if (row) {
    // catalog.mark_uninstalled() intentionally keeps steam_appid so the same GameDeck
    // shortcut can become Installer. That retained id must NOT hijack an external
    // non-Steam shortcut whose durable library/adoption record has disappeared: keep
    // Steam's native Jouer and let ExistingShortcutOffer re-adopt it explicitly.
    if (row.installed || row.installed_game_id || row.adopted_shortcut || row.adopted_external) return true;
    if(sessionOwnsCatalogAppId(appId))return true;
    return steamShortcutLooksGameDeck(appId) === true;
  }
  if (catalogCacheLoaded()) return false;
  return steamShortcutLooksGameDeck(appId) === true;
}

function shortcutGameId(appId: number) {
  const u = BigInt(appId >>> 0);
  return ((u << 32n) | 0x02000000n).toString();
}

export function runSteamShortcut(appId: number): boolean {
  const run=(window as any).SteamClient?.Apps?.RunGame;
  if(typeof run!=='function')return false;
  try{run.call((window as any).SteamClient.Apps,shortcutGameId(appId),'',-1,100);return true;}catch{return false;}
}

export async function waitSteamApp(appId: number) {
  const store = (window as any).appStore;
  for (let i = 0; i < 50; i++) {
    try {
      if (store?.GetAppOverviewByAppID?.(appId) || store?.m_mapApps?.get?.(appId) || store?.m_mapApps?.get?.(appId | 0)) return true;
    } catch {}
    await new Promise((r) => setTimeout(r, 100));
  }
  return false;
}

export function quoteSteamExe(path:string){
  const raw=String(path||'').replace(/^"|"$/g,'');
  return `"${raw.replace(/"/g,'\\"')}"`;
}
export function normalizeSteamPath(value:any){
  const s=String(value||'').trim();
  return s.length>=2 && s.startsWith('"') && s.endsWith('"') ? s.slice(1,-1).replace(/\\"/g,'"') : s;
}

export function cachedShortcutInfo(appId:number){
  const overview=(window as any).appStore?.GetAppOverviewByAppID?.(appId) || (window as any).appStore?.m_mapApps?.get?.(appId) || (window as any).appStore?.m_mapApps?.get?.(appId|0) || {};
  const details=(window as any).appDetailsStore?.GetAppDetails?.(appId) || {};
  return {
    steam_appid:appId,
    title:String(overview?.display_name || overview?.sort_as || details?.strDisplayName || details?.strAppName || `Shortcut ${appId}`),
    executable:String(details?.strShortcutExe || ''),
    start_dir:String(details?.strShortcutStartDir || ''),
    launch_options:String(details?.strShortcutLaunchOptions || ''),
  };
}

export async function shortcutInfo(appId:number,force=false,matches?:(info:any)=>boolean){
  const cached=cachedShortcutInfo(appId);
  if(cached.executable && !force&&(!matches||matches(cached)))return cached;
  const apps=(window as any).SteamClient?.Apps;
  if(!apps?.RegisterForAppDetails)return cached;
  return await new Promise<any>((resolve)=>{
    let done=false,sub:any,timer:any,last:any;
    const finish=(d?:any)=>{
      if(done)return;done=true;clearTimeout(timer);
      try{sub?.unregister?.();}catch{}
      const base=cachedShortcutInfo(appId);
      resolve({
        ...base,
        title:String(d?.strDisplayName || d?.strAppName || base.title || `Shortcut ${appId}`),
        executable:String(d?.strShortcutExe || base.executable || ''),
        start_dir:String(d?.strShortcutStartDir || base.start_dir || ''),
        launch_options:String(d?.strShortcutLaunchOptions || base.launch_options || ''),
      });
    };
    try{const reg=apps.RegisterForAppDetails(appId,(d:any)=>{
      last=d;
      if(matches&&!matches({executable:String(d?.strShortcutExe||''),start_dir:String(d?.strShortcutStartDir||''),launch_options:String(d?.strShortcutLaunchOptions||'')}))return;
      finish(d);
    });sub=reg;if(done){try{sub?.unregister?.();}catch{}}}
    catch{return finish();}
    if(!done)timer=setTimeout(()=>finish(last),1500);
  });
}

export function isNonSteamShortcutAppId(appId:number){ return (appId >>> 0) >= 0x80000000; }
