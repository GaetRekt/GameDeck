import type { CatalogGame } from './steamCatalogTypes';
import { safeRpcWithin } from './steamCatalogRpc';
import { catalogRank, mergeCatalogDelta, oneAtATime, readLightCatalog } from './steamCatalogCacheData'; import { onModuleReset } from './core/moduleReset';

let cache = new Map<number, CatalogGame>();
let storeCache = new Map<number, CatalogGame>(), catalogIds = new Map<string, CatalogGame>();
let catalogRows: CatalogGame[] = [];
let catalogLightVersion = '';
let catalogVersion = 0;
let fastPatchNotify:any=null;
const sessionOwnedAppIds=new Set<number>();
let cacheState:'empty'|'loaded'|'not-ready'|'error'='empty';
const LIGHT_RPC_TIMEOUT_MS=60000; // cold light projection = full catalog.json parse
onModuleReset(()=>{cache=new Map();storeCache=new Map();catalogIds=new Map();catalogRows=[];catalogLightVersion='';fastPatchNotify=null;sessionOwnedAppIds.clear();cacheState='empty';});   // The catalogue of an unloaded instance
const variants = (id: number) => {
  const u = id >>> 0;
  const s = u > 0x7fffffff ? u - 0x100000000 : u;
  return [u, s];
};

const readOnce = oneAtATime(() => readCatalog()); export function refreshCatalogCache(prefetched?: CatalogGame[]): Promise<CatalogGame[]> { return Array.isArray(prefetched) ? readCatalog(prefetched) : readOnce(); }
async function readCatalog(prefetched?: CatalogGame[]): Promise<CatalogGame[]> {
  let rows: CatalogGame[];
  if (Array.isArray(prefetched)) {
    rows = prefetched;
    catalogLightVersion = '';
  } else {
    const r = await readLightCatalog((known,version,offset)=>safeRpcWithin(LIGHT_RPC_TIMEOUT_MS,'get_catalog_light_page',known,version,offset),catalogLightVersion);
    if (!r) return catalogRows;   // it changed three times while it was read: asked again later
    if (r?.rpc_error || !r?.ok) {
      if (cacheState !== 'loaded') cacheState = 'error';
      console.warn('[GameDeck] refreshCatalogCache:', r?.error || 'catalogue invalide');
      return catalogRows;
    }
    // {unchanged, backend_ready:false} during bootstrap is NOT an unchanged catalogue.
    if (r.backend_ready === false) {
      if (cacheState !== 'loaded') cacheState = 'not-ready';
      return catalogRows;
    }
    if (r.unchanged) return catalogRows;
    if (Array.isArray(r.delta)) rows=mergeCatalogDelta(catalogRows,r.delta);
    else if (Array.isArray(r.rows)) rows=r.rows;
    else return catalogRows;
    catalogLightVersion = String(r.version || '');
  }

  catalogRows = rows;
  cacheState = 'loaded';
  cache.clear();
  storeCache.clear(); catalogIds.clear(); const liveAppIds=new Set<number>();
  for (const g of rows) { if(!catalogIds.has(String(g.id)))catalogIds.set(String(g.id),g);
    const id = Number(g.steam_appid || 0);
    if (id) for (const v of variants(id)) {
      liveAppIds.add(v); const prev = cache.get(v);
      if (!prev || catalogRank(g)>catalogRank(prev)) cache.set(v, g);
    }
    const sid = Number(g.store_appid || 0);
    if (sid && (!g.stale || g.installed)) {
      const prev = storeCache.get(sid);
      if (!prev || catalogRank(g)>catalogRank(prev)) storeCache.set(sid, g);
    }
  }

  for(const id of Array.from(sessionOwnedAppIds))if(!liveAppIds.has(id))sessionOwnedAppIds.delete(id);
  catalogVersion++;
  window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed'));
  return rows;
}

export function catalogCacheState() { return cacheState; } // 'loaded' only after a real projection
export function catalogSize() { return cache.size; }
export function catalogByAppId(id: number) { return cache.get(id) ?? cache.get(id >>> 0) ?? null; }
export function catalogByStoreAppId(id: number) { return storeCache.get(Number(id)) ?? null; }
export function sessionOwnsCatalogAppId(id:number){return sessionOwnedAppIds.has(id)||sessionOwnedAppIds.has(id>>>0);}

export function patchCatalogSteamAppId(catalogId: string, appId: number) {
  const row=catalogIds.get(String(catalogId));
  const id=Number(appId||0);
  if(!row||!id)return false;
  const old=Number(row.steam_appid||0);
  if(old)for(const v of variants(old)){if(cache.get(v)===row)cache.delete(v);sessionOwnedAppIds.delete(v);}
  row.steam_appid=id;
  for(const v of variants(id)){cache.set(v,row);sessionOwnedAppIds.add(v);}
  catalogVersion++;
  if(!fastPatchNotify)fastPatchNotify=setTimeout(()=>{fastPatchNotify=null;try{window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed',{detail:{reason:'steam-appid-fast-path'}}));}catch{}},40);
  return true;
}
export function getCatalogRows() { return catalogRows; }
export function getCatalogVersion() { return catalogVersion; }
export function catalogCacheLoaded() { return cacheState === 'loaded'; }
