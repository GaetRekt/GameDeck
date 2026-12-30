import {useState, type ReactNode} from 'react';
import {gameBannerArtwork} from './gameBannerArtwork';
import {gameShot} from './storeGameModel';
import {steamHero} from './storeHeroArtwork';
import { tr } from './i18n';
import {GameTrailer} from './gameTrailer';
import { gx } from './gdLook';
const CSS=`
[data-gd-media-banner]{position:relative;isolation:isolate;overflow:hidden;background:var(--gamedeck-surface,color-mix(in srgb,${gx.text} 14%,${gx.ink}));border-radius:14px}
[data-gd-media-banner]>[data-gd-game-backdrop]{position:absolute;z-index:-2;inset:0;width:100%;height:100%;object-fit:cover;opacity:.72}
[data-gd-media-banner]::after{content:'';position:absolute;z-index:-1;inset:0;background:linear-gradient(90deg,color-mix(in srgb,color-mix(in srgb,${gx.text} 6%,${gx.ink}) 86%,transparent),color-mix(in srgb,color-mix(in srgb,${gx.text} 6%,${gx.ink}) 13%,transparent) 80%),linear-gradient(0deg,color-mix(in srgb,color-mix(in srgb,${gx.text} 6%,${gx.ink}) 55%,transparent),transparent 65%);pointer-events:none}
[data-gd-media-banner]>[data-gd-banner-soft]{filter:blur(18px);transform:scale(1.12);opacity:.5}
[data-gd-banner-layout=local]{height:clamp(150px,22vw,240px);margin:10px 16px 18px;color:${gx.text}}
[data-gd-banner-poster],[data-gd-banner-poster-fallback]{position:absolute;left:18px;bottom:14px;width:clamp(72px,11vw,110px);aspect-ratio:2/3;object-fit:cover;border-radius:6px;box-shadow:0 6px 24px color-mix(in srgb,${gx.shade} 53%,transparent)}
[data-gd-banner-poster-fallback]{display:grid;place-items:center;box-sizing:border-box;text-align:center;padding:8px;background:var(--gamedeck-surface,color-mix(in srgb,${gx.text} 19%,${gx.ink}));font-size:var(--gd-fs-meta,13px);overflow-wrap:break-word}
[data-gd-media-banner]>[data-gd-trailer]{position:absolute;z-index:-2;inset:0;width:100%;height:100%;object-fit:cover;opacity:0;pointer-events:none;transition:opacity .6s cubic-bezier(.2,0,0,1)}
[data-gd-media-banner]::after,[data-gd-banner-poster],[data-gd-banner-poster-fallback],[data-gd-media-banner] [data-gd-game-heading]{transition:opacity .6s cubic-bezier(.2,0,0,1),transform .6s cubic-bezier(.2,0,0,1);transform-origin:left bottom}
[data-gd-trailer-on]>[data-gd-trailer]{opacity:1}
[data-gd-trailer-on]::after{opacity:.6}
[data-gd-trailer-on]>[data-gd-banner-poster],[data-gd-trailer-on]>[data-gd-banner-poster-fallback]{transform:translate(-8px,8px) scale(.64)}
[data-gd-trailer-on] [data-gd-game-heading]{transform:translate(-12px,12px) scale(.72)}
@media(prefers-reduced-motion:reduce){[data-gd-media-banner] *,[data-gd-media-banner]::after{transition:none}}
@media(max-width:600px){[data-gd-banner-layout=local]{margin:8px 12px 16px;height:150px}[data-gd-banner-poster],[data-gd-banner-poster-fallback]{left:14px;bottom:12px}}
`;
/** `trailer` (setting « Bande-annonce sur les fiches »): Steam's trailer of the game over the art after 3 s, see gameTrailer. */
export function GameMediaBanner({title,artwork,appid=0,local=false,trailer=false,children}:{title:string;artwork:any;appid?:unknown;local?:boolean;trailer?:boolean;children?:ReactNode}){
  const [failed,setFailed]=useState<Record<string,boolean>>({});
  const [playing,setPlaying]=useState(false);
  const [soft,setSoft]=useState('');
  const candidates=gameBannerArtwork(artwork,appid),chosen=candidates.find(x=>!failed[x.url]);
  const cover=gameShot(artwork?.cover)||gameShot(artwork?.igdb_cover),steam=steamHero(appid);
  const broken=(url:string)=>setFailed(old=>Object.fromEntries([...Object.entries(old).filter(([key])=>key!==url),[url,true]].slice(-16)));
  return <div data-gd-game-banner data-gd-media-banner data-gd-banner-layout={local?'local':'store'} data-gd-trailer-on={trailer&&playing||undefined} aria-label={tr(`Illustration de ${title}`,`Artwork of ${title}`)}>
    <style>{CSS}</style>
    {chosen&&<img key={chosen.url} data-gd-game-backdrop data-gd-banner-soft={chosen.kind==='cover'||soft===chosen.url||undefined} src={chosen.url} alt="" decoding="async"
      onError={()=>broken(chosen.url)} onLoad={event=>{
        const image=event.currentTarget,narrow=image.naturalWidth>0&&image.naturalWidth/image.naturalHeight<1.4;
        if(narrow&&chosen.kind!=='cover')setSoft(chosen.url);
        if(chosen.kind!=='cover'&&steam&&chosen.url!==steam&&image.naturalWidth>0&&(image.naturalWidth<900||narrow))broken(chosen.url);
      }}/>}
    {trailer&&<GameTrailer appid={appid} onShown={setPlaying}/>}
    {local&&(cover&&!failed[cover]?<img data-gd-banner-poster src={cover} alt="" decoding="async" onError={()=>broken(cover)}/>:<div data-gd-banner-poster-fallback>{title}</div>)}
    {children}
  </div>;
}
