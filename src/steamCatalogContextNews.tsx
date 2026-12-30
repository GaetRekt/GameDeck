import { openSteamNewsReader } from './core/steamNewsReader';
import { openSteamShotViewer } from './core/steamShotViewer';
import { newsFeedLabel, newsLanguageLabel } from './steamCatalogContextNewsLabels';
import { Focusable } from '@decky/ui';
import { SteamPageAction } from './core/storeAction';
import { formatNewsDate } from './steamCatalogContextData';
import { nativeWebUrl, NativeContextReader } from './steamCatalogContextSurface';
import { tr } from './core/i18n';

export function NativeNews({data:d,open}:{data:any;open:(url:string)=>void}){
  return <Focusable flow-children="column" className="gd-steam-context-block">
    <h3 className="gd-steam-context-title">{tr('Actualités et annonces','News and announcements')}</h3>
    {!!d.shots.length&&<Focusable data-gd-native-stop="shots" className="gd-native-feature-media" tabIndex={0} role="button" aria-label={tr(`Captures du jeu (${d.shots.length}) : A pour les voir`,`Game screenshots (${d.shots.length}): A to view them`)}
      onActivate={(event:any)=>openSteamShotViewer(d.shots,0,event?.currentTarget)}
      onGamepadFocus={(event:any)=>{try{event?.currentTarget?.scrollIntoView?.({block:'nearest'});}catch{}}}>{d.shots.slice(0,3).map((url:string)=><img key={url} src={url} alt={tr('Capture du jeu','Game screenshot')} loading="lazy" decoding="async"/>)}</Focusable>}
    {d.loading&&!d.news.length&&<p className="gd-steam-muted">{tr('Chargement des actualités Steam…','Loading Steam news…')}</p>}
    {!d.loading&&!d.news.length&&!d.newsError&&<p className="gd-steam-muted">{d.aid?tr('Aucune actualité Steam disponible.','No Steam news available.'):tr('Ce jeu n’a pas de page Steam officielle.','This game has no official Steam page.')}</p>}
    {d.newsError&&<><p role="status">{d.newsError}</p><SteamPageAction data-gd-native-stop="news-retry" onClick={d.reloadNews}>{tr('Réessayer les annonces Steam','Retry the Steam news')}</SteamPageAction></>}
    {d.news.slice(0,4).map((item:any)=>{
      const url=nativeWebUrl(item.url),key=String(item.id||url||item.title);
      const content=<><b>{item.title||tr('Actualité Steam','Steam news')}</b><span>{formatNewsDate(Number(item.date||0),d.steamLanguage)}{item.feed?' · '+newsFeedLabel(item.feed):''}</span>{newsLanguageLabel(item,d.steamLanguage)&&<small>{newsLanguageLabel(item,d.steamLanguage)}</small>}{item.blurb&&<p>{item.blurb}</p>}</>;
      return url?<SteamPageAction key={key} data-gd-native-stop={'news-'+key} className="gd-steam-news gd-native-news-action" onClick={(event:any)=>openSteamNewsReader({...item,url},d.steamLanguage,open,event?.currentTarget)}
        onGamepadFocus={(event:any)=>{try{event?.currentTarget?.scrollIntoView?.({block:'nearest'});}catch{}}}>{content}<small>{tr('Lire l’annonce','Read the announcement')}</small></SteamPageAction>
        :<NativeContextReader key={key} kind={'news-'+key} title={item.title||tr('Actualité Steam','Steam news')}>{content}</NativeContextReader>;
    })}
  </Focusable>;
}
