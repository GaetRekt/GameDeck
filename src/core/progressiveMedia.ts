import { safeRpcWithin } from '../steamCatalogState';
import { registerWorker } from './backgroundWorkers';

const DETAIL_KINDS=['hero','header','logo'];
const WARM_TTL_MS=6*60*60*1000;
const warmed=new Map<string,number>();
const inFlight=new Map<string,Promise<any>>();
let focusTimer:any=null,focusKey='';
let mediaPrefetchStopped=false;

function trim(){if(warmed.size<=512)return;const rows=[...warmed.entries()].sort((a,b)=>a[1]-b[1]);for(const [k] of rows.slice(0,warmed.size-384))warmed.delete(k);}

const worker=registerWorker('media-prefetch','pause','fetches the images of the game being looked at');
export function startProgressiveMediaPrefetch(){mediaPrefetchStopped=false;worker.start();}

export function prefetchCatalogMedia(catalogId:any,kinds:string[]=DETAIL_KINDS,reason='detail'){
  const id=String(catalogId||'').trim();if(mediaPrefetchStopped||!id||worker.held())return Promise.resolve({ok:false,skipped:true});
  const normalized=[...new Set(kinds.map(k=>String(k||'').toLowerCase()).filter(k=>['cover','hero','header','logo','icon'].includes(k)))];
  const key=`${id}:${normalized.sort().join(',')}`;const now=Date.now();
  if(now-Number(warmed.get(key)||0)<WARM_TTL_MS)return Promise.resolve({ok:true,cached:true});
  const existing=inFlight.get(key);if(existing)return existing;
  worker.ran();
  const p=Promise.resolve(safeRpcWithin(reason==='detail'?18000:12000,'prefetch_catalog_media',id,normalized))
    .then((r:any)=>{if(r?.ok&&!mediaPrefetchStopped){warmed.set(key,Date.now());trim();}return r;})
    .finally(()=>inFlight.delete(key));
  inFlight.set(key,p);return p;
}

export function scheduleCatalogMediaPrefetch(catalogId:any,kinds:string[]=DETAIL_KINDS,delay=400){
  const id=String(catalogId||'').trim();if(mediaPrefetchStopped||!id||worker.held())return;
  const key=`${id}:${kinds.join(',')}`;if(focusKey===key&&focusTimer)return;
  if(focusTimer)clearTimeout(focusTimer);focusKey=key;
  focusTimer=setTimeout(()=>{focusTimer=null;focusKey='';void prefetchCatalogMedia(id,kinds,'focus');},Math.max(250,delay));
}

export function cancelScheduledCatalogMediaPrefetch(){if(focusTimer){clearTimeout(focusTimer);focusTimer=null;}focusKey='';}

/** No focus timer / stale warm-state survives a Decky plugin reload. */
export function stopProgressiveMediaPrefetch(){mediaPrefetchStopped=true;worker.stop();cancelScheduledCatalogMediaPrefetch();warmed.clear();inFlight.clear();}
