import type { CatalogGame } from './steamCatalogState';
import {
  GD_LAUNCHER_MARKER, isCommunityLauncherPath,
  catalogByAppId,
  isNonSteamShortcutAppId,
  normalizeSteamPath,
  shortcutInfo,
  steamShortcutLooksGameDeck,
} from './steamCatalogState';
import { tr } from './core/i18n'; import { removeOwnedShortcut } from './core/ownedShortcutRemoval';

export function normalizeExternalShortcutTitle(value:any){
  let s=String(value||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  s=s.replace(/[™®©]/g,'').replace(/\+\+/g,' plusplus ').replace(/\+/g,' plus ').replace(/[^a-z0-9]+/g,' ').trim();
  if(!s)return '';
  const roman:Record<string,string>={ii:'2',iii:'3',iv:'4',v:'5',vi:'6',vii:'7',viii:'8',ix:'9',x:'10',xi:'11',xii:'12',xiii:'13',xiv:'14',xv:'15',xvi:'16',xvii:'17',xviii:'18',xix:'19',xx:'20'};
  const structural=new Set(['part','parts','chapter','chapters','volume','vol','book','episode','season']);
  const t=s.split(/\s+/);
  return t.map((x,i)=>roman[x] && (i===0 || !structural.has(t[i-1])) ? roman[x] : x).join(' ');
}
export type ExternalShortcutHit={app_id:number,title:string};

export function buildExternalShortcutTitleIndex(){
  const out=new Map<string,ExternalShortcutHit>();
  const map=(window as any).appStore?.m_mapApps;
  if(!map?.forEach)return out;
  try{
    map.forEach((overview:any,key:any)=>{
      const appId=Number(overview?.appid ?? overview?.app_id ?? key ?? 0);
      if(!appId || !isNonSteamShortcutAppId(appId) || catalogByAppId(appId))return;
      if(steamShortcutLooksGameDeck(appId)===true)return;
      const title=String(overview?.display_name || overview?.sort_as || overview?.name || '');
      const k=normalizeExternalShortcutTitle(title);
      if(k && !out.has(k))out.set(k,{app_id:appId,title});
    });
  }catch{}
  return out;
}
export function exactExternalShortcutMatch(g:CatalogGame,index?:Map<string,ExternalShortcutHit>){
  // Catalogue mode must not create a blue/duplicate GameDeck tile when UnifyDeck
  // (or the user) already owns the exact same non-Steam title. Never fuzzy-match and
  // never auto-adopt/modify the external shortcut: the existing "Gérer avec GameDeck"
  // flow remains the explicit hand-off when the user wants that.
  if(g?.installed || g?.adopted_shortcut)return null;
  const wanted=new Set<string>();
  const add=(v:any)=>{const k=normalizeExternalShortcutTitle(v);if(k)wanted.add(k);};
  add(g?.title);
  for(const src of (g?.sources||[])){ add(src?.identity_title); add(src?.title); }
  if(!wanted.size)return null;
  const ix=index || buildExternalShortcutTitleIndex();
  for(const key of wanted){const hit=ix.get(key);if(hit)return hit;}
  return null;
}

export async function cleanupGameDeckShortcutIds(ids:any[]) {
  const apps=(window as any).SteamClient?.Apps;
  if(!apps?.RemoveShortcut)return {ok:false,removed:0,skipped:0,error:tr('SteamClient.Apps.RemoveShortcut indisponible','SteamClient.Apps.RemoveShortcut unavailable')};
  let removed=0,skipped=0;
  for(const raw of (Array.isArray(ids)?ids:[])){
    const appId=Number(raw||0)>>>0;
    if(!appId || appId<0x80000000){skipped++;continue;}
    let own=steamShortcutLooksGameDeck(appId);
    if(own===null){
      try{const d=await shortcutInfo(appId,true);const exe=normalizeSteamPath(d?.executable);own=!!exe && !isCommunityLauncherPath(exe) && (exe.includes(GD_LAUNCHER_MARKER)||exe.includes('/gamedeck/launchers/'));}catch{own=false;}
    }
    if(own!==true){skipped++;continue;}
    try{await removeOwnedShortcut(apps,appId);removed++;}catch{skipped++;}
  }
  return {ok:true,removed,skipped};
}
