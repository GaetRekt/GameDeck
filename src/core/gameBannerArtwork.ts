import {gameShot} from './storeGameModel';
import {steamHero} from './storeHeroArtwork';
export type BannerArtwork={url:string;kind:'hero'|'header'|'cover'};
/** Explicit landscape media first; a cover is only a soft backdrop of last resort. */
export function gameBannerArtwork(art:any,appid:unknown):BannerArtwork[]{
  const out:BannerArtwork[]=[];
  const add=(raw:unknown,kind:BannerArtwork['kind'])=>{const url=gameShot(raw);if(url&&!out.some(x=>x.url===url))out.push({url,kind});};
  add(art?.hero,'hero');add(art?.background,'hero');add(steamHero(appid),'hero');add(art?.steam_hero,'hero');   // Steam's old fixed address, then the one its store gives: a recent game has this one only
  add(art?.header,'header');add(art?.cover||art?.igdb_cover,'cover');
  return out;
}
