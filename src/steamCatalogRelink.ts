import type { CatalogGame } from './steamCatalogState';
import { catalogCacheState, getCatalogRows, isCommunityLauncherPath, normalizeSteamPath, patchCatalogSteamAppId, safeRpc, shortcutInfo } from './steamCatalogState';

/** A catalogue entry can lose its Steam identifier while its shortcut stays in Steam: a
 * source switched off and on again recreates the entry without it. The launcher of the
 * shortcut names the catalogue entry, so the link is rebuilt from it — the shortcut is
 * neither taken for an orphan and removed, nor left as a tile whose page does nothing. */
const LAUNCHER=/\/gamedeck\/launchers\/catalog-([A-Za-z0-9_.-]+)\.sh$/;
export function launcherCatalogId(exe:any){const m=LAUNCHER.exec(normalizeSteamPath(exe));return m?m[1]:'';}

/** Entries that may take a shortcut back: without a Steam identifier, or with one Steam no
 * longer has. An installed game qualifies — its launcher is the game's own — unless its
 * shortcut is someone else's (adopted, native Steam) or the library already records one. */
function unlinked(rows:CatalogGame[],present?:Set<number>,served?:Set<string>){
  const free=new Map<string,any>();
  for(const g of (rows||[]) as any[]){
    const app=Number(g?.steam_appid||0)>>>0;
    if(!g?.id||app&&(!present||present.has(app))||served?.has(String(g.id)))continue;
    if(g.adopted_shortcut||g.adopted_external||g.steam_native_link)continue;
    if(!g.installed&&(g.stale||g.identity_unreliable))continue;
    free.set(String(g.id),g);
  }
  return free;
}

export function catalogRelinker(rows:CatalogGame[],present?:Set<number>,served?:Set<string>){
  const free=unlinked(rows,present,served),found:{catalog_id:string,steam_appid:number}[]=[];
  return {
    pending:()=>free.size,
    /** The entry this shortcut belongs to, when that entry is waiting for one; null otherwise. */
    claim(appId:number,exe:any){
      const id=launcherCatalogId(exe),row=id?free.get(id):null;
      if(!row)return null;
      free.delete(id);found.push({catalog_id:id,steam_appid:appId>>>0});return row;
    },
    /** Records the links. A failure loses nothing: the shortcut stays, the next pass retries. */
    async save(){
      let linked=0;
      for(let at=0;at<found.length;at+=4000){
        const part=found.slice(at,at+4000),r:any=await safeRpc('set_catalog_steam_appids_batch',part);
        if(!r||r.rpc_error||r.ok===false&&!Array.isArray(r.ids))continue;
        const gone=new Set<string>((r.missing_ids||[]).map((x:any)=>String(x)));
        for(const m of part)if(!(Number(r.missing||0)>0&&gone.has(m.catalog_id))&&patchCatalogSteamAppId(m.catalog_id,m.steam_appid))linked++;
      }
      return linked;
    },
  };
}

async function launcherOf(appId:number){
  const known=(window as any).appDetailsStore?.GetAppDetails?.(appId)?.strShortcutExe;
  if(typeof known==='string'&&known)return known;
  try{return String((await shortcutInfo(appId,true))?.executable||'');}catch{return '';}
}

/** Shortcuts already seen not to be catalogue ones: a person's own are not re-read each pass. */
const notOurs=new Set<number>();

/** Link back, without removing anything, the catalogue shortcuts Steam still has. */
export async function relinkCatalogShortcuts(rows?:CatalogGame[]){
  if(!rows){if(catalogCacheState()!=='loaded')return {ok:false,linked:0};rows=getCatalogRows();}
  const map=(window as any).appStore?.m_mapApps;
  if(!map?.forEach)return {ok:true,linked:0};
  const present=new Set<number>(),taken=new Set<number>(),served=new Set<string>();
  try{map.forEach((overview:any,key:any)=>{const id=Number(overview?.appid??overview?.app_id??key??0)>>>0;if(id>=0x80000000)present.add(id);});}catch{}
  for(const g of rows as any[]){const id=Number(g?.steam_appid||0)>>>0;if(id)taken.add(id);}
  const library:any=await safeRpc('get_library');
  if(!Array.isArray(library))return {ok:false,linked:0};
  for(const g of library){const id=Number(g?.steam_appid||0)>>>0;if(id>=0x80000000){taken.add(id);if(g?.catalog_id)served.add(String(g.catalog_id));}}
  const relink=catalogRelinker(rows,present,served);
  let n=0;
  for(const id of present){
    if(!relink.pending())break;
    if(taken.has(id)||notOurs.has(id))continue;
    const exe=await launcherOf(id);
    if(!exe)continue;
    if(isCommunityLauncherPath(exe)||!launcherCatalogId(exe)){notOurs.add(id);continue;}
    relink.claim(id,exe);
    if(++n%200===0)await new Promise<void>((resolve)=>setTimeout(resolve,0));
  }
  return {ok:true,linked:await relink.save(),seen:n};
}
