import { gameRunning } from './core/gameActivity'; import { GD_PICTURE } from './core/gdLook';
import { uiRecentlyActive } from './core/uiActivity';
import { artSigs, forgetArtSig, rememberArtSig, startArtSigPrune, stopArtSigs } from './core/artworkSignatures';
import { currentSteamAccountId, steamCapsuleNeedsTitle } from './core/steamArtworkPolicy';
import { steamArtworkFrame } from './core/steamArtworkFrame';
import { refuseDarkLogo, settleKnownLogo } from './core/logoContrast';
import { sanitizeFrontendError } from './core/frontendError';
import type { CatalogGame } from './steamCatalogState';
import { safeRpcWithin } from './steamCatalogState'; import { tr } from './core/i18n';

const assetType: Record<string, number> = { cover: 0, hero: 1, logo: 2, header: 3, icon: 4 };
const sleep = (ms:number) => new Promise((resolve)=>setTimeout(resolve,ms));
const MAX_STEAM_ART_BASE64=8*1024*1024;
const MAX_CANVAS_PIXELS=4_000_000;

let artworkStopped=false;
export function startSteamArtworkWrites(){artworkStopped=false;startArtSigPrune(()=>gameRunning()||uiRecentlyActive(3000));}
/** Flush synchronously before Decky unload so an old bundle cannot write stale signatures later. */
export function stopSteamArtworkSignaturePersistence(){artworkStopped=true;stopArtSigs();}
async function steamArtworkPayload(a:any,kind=''){   // an opaque picture as JPEG; a logo keeps its transparency as PNG
  const type=String(a?.image_type||'').toLowerCase();
  const b64=String(a?.base64||'');
  if(!b64 || b64.length>MAX_STEAM_ART_BASE64)throw new Error(tr('Image trop lourde pour Steam','Image too large for Steam'));
  if(type==='png' || type==='jpg' || type==='jpeg')return {...a,image_type:type==='jpeg'?'jpg':type};
  if(type!=='webp')throw new Error(tr(`Format d’image non pris en charge : ${type||'inconnu'}`,`Image format not supported: ${type||'unknown'}`));
  // Convert one WebP at a time and cap the canvas. A single provider image must never
  // be able to allocate an unbounded RGBA canvas and kill steamwebhelper/QAM.
  return await new Promise<any>((resolve,reject)=>{
    try{
      const img=new Image();
      img.onload=()=>{
        try{
          let w=img.naturalWidth||img.width,h=img.naturalHeight||img.height;
          const pixels=Math.max(1,w*h);
          if(pixels>MAX_CANVAS_PIXELS){const scale=Math.sqrt(MAX_CANVAS_PIXELS/pixels);w=Math.max(1,Math.round(w*scale));h=Math.max(1,Math.round(h*scale));}
          const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
          const ctx=canvas.getContext('2d');if(!ctx)throw new Error(tr('Canvas indisponible','Canvas unavailable'));
          const opaque=kind==='cover'||kind==='hero'||kind==='header';if(opaque){ctx.fillStyle=GD_PICTURE.ink;ctx.fillRect(0,0,w,h);}ctx.drawImage(img,0,0,w,h);const data=opaque?canvas.toDataURL('image/jpeg',0.9):canvas.toDataURL('image/png');
          const out=data.slice(data.indexOf(',')+1);if(out.length>MAX_STEAM_ART_BASE64)throw new Error(tr('Image convertie en PNG trop lourde','Image converted to PNG too large'));
          resolve({...a,image_type:opaque?'jpg':'png',base64:out});
        }catch(e){reject(e);}
      };
      img.onerror=()=>reject(new Error(tr('Décodage WebP impossible','Could not decode the WebP')));
      img.src=`data:image/webp;base64,${b64}`;
    }catch(e){reject(e);}
  });
}
/** `onTarget`: pictures for another shortcut than the entry's own (a launcher association wearing its base game's
 * pictures). Only those that shortcut is missing are set, at once, even while the player is browsing. */
export async function applyArtwork(appId: number, g: CatalogGame, replaceExisting = false, kinds: string[] = ['cover','hero','logo','header'], isCurrent:()=>boolean = ()=>true, onTarget = false) {
  if(artworkStopped||!isCurrent())return {ok:false,applied:0,skipped:0,failed:0,deferred:true};
  const apps = (window as any).SteamClient?.Apps;
  if (!apps?.SetCustomArtworkForApp) return {ok:false,failed:0,applied:0,unsupported:true};
  const later=()=>!replaceExisting&&!onTarget&&uiRecentlyActive(1800);
  if(gameRunning()||later())return {ok:false,applied:0,skipped:0,failed:0,deferred:true};
  let applied=0,failed=0,skipped=0;
  // Never retain four multi-megabyte base64 assets at once. Fetch -> validate/convert
  // -> clear/set -> release, then continue with the next asset.
  for (const kind of kinds) {
    if (!g.artwork?.[kind] && !(['cover','header'].includes(kind)&&(g.artwork?.hero||g.artwork?.cover||g.artwork?.header)) && !(kind==='hero'&&g.artwork?.cover) && !(kind==='logo'&&Number((g as any).store_appid||0)>0)) continue;   // a hero falls back on the framed cover, a logo on Steam's own
    try {
      // The backend answers `unchanged` without the image when Steam already has it.
      const known=replaceExisting?'':String(artSigs()[`${appId}:${kind}`]||'');
      const account=currentSteamAccountId();
      const a = onTarget?await safeRpcWithin(25000,'get_catalog_artwork',g.id,kind,known,true,account,appId):await safeRpcWithin(25000,'get_catalog_artwork',g.id,kind,known,!replaceExisting,account);
      if(a?.deferred)return {ok:false,applied,skipped,failed,deferred:true};
      if(a?.rpc_error)return {ok:false,applied,failed:failed+1,backend_unavailable:true,error:a?.error||tr('Le Catalogue ne répond pas encore','The Catalog is not answering yet')};
      if(!a?.ok){failed++;console.warn('[GameDeck] artwork fetch',kind,a?.error||'indisponible');continue;}
      const sig=String(a?.asset_key||'');
      if(a?.unchanged){skipped++;if(kind==='logo'&&await settleKnownLogo(apps,appId,sig||known))forgetArtSig(appId,'logo');continue;}
      const needsTitle=steamCapsuleNeedsTitle(a,g,kind);
      const ready=await steamArtworkPayload((a.source_kind&&['cover','header','hero'].includes(kind))||needsTitle?await steamArtworkFrame({...a,title:needsTitle?g.title:''},kind):a,kind);
      if(artworkStopped||!isCurrent()||account!==currentSteamAccountId()||gameRunning()||later())return {ok:false,applied,skipped,failed,deferred:true}; if(kind==='logo'&&await refuseDarkLogo(apps,appId,ready,sig)){skipped++;rememberArtSig(appId,kind,sig);continue;}   // Black logo, unreadable
      const type=assetType[kind];
      if(replaceExisting && apps.ClearCustomArtworkForApp){
        try{await Promise.resolve(apps.ClearCustomArtworkForApp(appId,type));}catch{}
        try{apps.ReportLibraryAssetCacheMiss?.(appId,type);}catch{}
      }
      let set=false;
      for(let attempt=0;attempt<2 && !set;attempt++){
        try { await Promise.resolve(apps.SetCustomArtworkForApp(appId,ready.base64,ready.image_type,type)); set=true; }
        catch(e){ if(attempt===0)await sleep(250); else throw e; }
      }
      try { await Promise.resolve(apps.ReportLibraryAssetCacheMiss?.(appId,type)); } catch {}
      applied++;rememberArtSig(appId,kind,sig);
    } catch (e) {
      failed++;
      console.warn('[GameDeck] artwork', kind, sanitizeFrontendError(e));
    }
  }
  return {ok:failed===0,applied,skipped,failed};
}
