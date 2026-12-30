import { Focusable } from '@decky/ui';
import { ControllerGrid } from './controllerGrid';
import { SteamPageAction } from './core/storeAction';
import { openSteamShotViewer } from './core/steamShotViewer';
import { NativeContextReader } from './steamCatalogContextSurface';
import { tr } from './core/i18n';
export function NativeGameContent({data:d,open}:{data:any;open:(url:string,hint?:Element|null)=>void}){
  return <><Focusable flow-children="row" className="gd-steam-context-grid">
    <NativeContextReader kind="dlc" title={tr('DLC et contenu additionnel','DLC and add-on content')}><p>{d.hasDlc?(d.allDlcs?tr('Certaines versions annoncent tous les DLC.','Some versions announce all the DLC.'):tr(`${d.dlcCount||'Des'} DLC annoncés selon les sources.`,`${d.dlcCount||'Some'} DLC announced by the sources.`)):tr('Aucun contenu additionnel renseigné.','No add-on content listed.')}</p>
      {d.dlcs.slice(0,16).map((item:string)=><p key={item}>{item}</p>)}{d.hasDlc&&!d.dlcs.length&&<p className="gd-steam-muted">{tr('La liste précise n’a pas été fournie ; vérifier la source choisie avant installation.','The exact list was not given; check the chosen source before installing.')}</p>}
    </NativeContextReader>
    <Focusable flow-children="column">
      <NativeContextReader kind="bonus" title={tr('Bonus et éditions','Bonuses and editions')}><p>{d.hasBonus?tr(`${d.bonusCount||'Des'} bonus annoncés.`,`${d.bonusCount||'Some'} bonuses announced.`):tr('Aucun bonus renseigné.','No bonus listed.')}</p>{d.bonuses.slice(0,16).map((item:string)=><p key={item}>{item}</p>)}</NativeContextReader>
      {d.videos.slice(0,4).map((video:any)=><SteamPageAction key={video.video_id} data-gd-native-stop={'video-'+video.video_id} onClick={(event:any)=>open(`https://www.youtube.com/watch?v=${encodeURIComponent(String(video.video_id))}`,event?.currentTarget)}>{video.name||tr('Vidéo du jeu','Game video')} ↗</SteamPageAction>)}
    </Focusable>
  </Focusable>
  {!!d.shots.length&&<div><h3 className="gd-steam-context-title">{tr('Captures du jeu','Game screenshots')}</h3><ControllerGrid items={d.shots.slice(0,9)} minItemWidth={260} maxColumns={3} fallbackColumns={3} gap={12}
    renderItem={(url:string,index:number)=><SteamPageAction key={url} data-gd-native-stop={'screenshot-'+index} className="gd-native-screenshot-action" aria-label={tr(`Ouvrir la capture ${index+1}`,`Open screenshot ${index+1}`)} onClick={(event:any)=>openSteamShotViewer(d.shots,index,event?.currentTarget)}><img src={url} alt={tr(`Capture ${index+1}`,`Screenshot ${index+1}`)} loading="lazy" decoding="async"/></SteamPageAction>}/></div>}
  </>;
}
