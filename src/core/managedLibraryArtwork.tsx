import { platformNames } from './tileWords';
import { useState } from 'react';
import { FaGamepad } from 'react-icons/fa';
import { projectArtwork } from './artworkRoles';
import { searchArtworkCandidates, type SearchImage } from './searchArtwork';

// ControllerGrid can remount a tile when list/grid changes its row. Keep only a
// short, bounded negative URL cache across those mounts; no timers or persistence.
const failedUrls=new Map<string,number>();
export function rememberLibraryArtworkFailure(url:string,at=Date.now()):number{
  failedUrls.delete(url);failedUrls.set(url,at+60000);
  while(failedUrls.size>256)failedUrls.delete(failedUrls.keys().next().value!);
  return failedUrls.size;
}
export function libraryArtworkFailedRecently(url:string,at=Date.now()):boolean{
  const expiry=failedUrls.get(url);if(expiry===undefined)return false;
  if(expiry<=at){failedUrls.delete(url);return false;}return true;
}

/** Finite presentation fallback; never resolve an identity or alter stored artwork. */
export function libraryArtworkCandidates(game:any, portrait:boolean):SearchImage[] {
  const candidates=searchArtworkCandidates(game), art=projectArtwork(game).artwork;
  const appid=Number(game?.store_appid||game?.external_ids?.steam_appid||0);
  if(portrait&&!game?.identity_unreliable&&Number.isSafeInteger(appid)&&appid>0&&appid<0x80000000){
    const url=`https://steamcdn-a.akamaihd.net/steam/apps/${appid}/library_600x900_2x.jpg`;
    if(!candidates.some(x=>x.url===url))candidates.push({url,role:'cover',fit:'contain'});
  }
  const manual=new Set((Array.isArray(game?.artwork_manual)?game.artwork_manual:[]).map((role:string)=>art[role]).filter(Boolean));
  const rank=(image:SearchImage)=>manual.has(image.url)?-1:image.role===(portrait?'cover':'header')?0:image.role==='icon'?3:1;
  return candidates.sort((a,b)=>rank(a)-rank(b)).slice(0,8);
}

/** The short name of a game's system on the common fallback card (the fallback card, NovaHome's
 * fallback.ts): « PC » for a PC game, the console's short name for a console game packed to run here (tileWords, one table). */
export const systemName=(game:any)=>platformNames(game?.platform).short;
/** The common fallback card (ink and accent, the system's short name at the top, the title at the foot): never a pictogram
 * with « Sans illustration ». The title is left to the card's own line in the list, where the picture is small. */
export function FallbackCard({game,portrait}:{game:any;portrait:boolean}){
  const title=String(game?.display_title||game?.title||'').trim();
  return <span data-gd-fallback-card data-portrait={portrait||undefined}>
    <b data-gd-fallback-system>{systemName(game)}</b>{portrait&&!!title&&<span data-gd-fallback-title>{title}</span>}
  </span>;
}

export function ManagedLibraryArtwork({game,portrait}:{game:any;portrait:boolean}){
  const [failed,setFailed]=useState<string[]>([]),[loaded,setLoaded]=useState('');
  const candidates=libraryArtworkCandidates(game,portrait), image=candidates.find(x=>!failed.includes(x.url)&&!libraryArtworkFailedRecently(x.url));
  return <div data-gd-managed-art data-portrait={portrait||undefined} data-state={image?(loaded===image.url?'loaded':'loading'):'fallback'} aria-hidden="true">
    {image?<FaGamepad />:<FallbackCard game={game} portrait={portrait}/>}
    {image&&<img key={image.url} src={image.url} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer"
      onLoad={()=>setLoaded(image.url)} onError={()=>{rememberLibraryArtworkFailure(image.url);setFailed(previous=>previous.includes(image.url)?previous:[...previous.filter(url=>candidates.some(x=>x.url===url)),image.url]);}}
      style={{objectFit:image.role==='cover'||image.role==='icon'?'contain':'cover',opacity:loaded===image.url?1:0}}/>}
  </div>;
}
