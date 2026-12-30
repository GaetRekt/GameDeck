import { Focusable } from '@decky/ui';
import { SteamPageAction } from './core/storeAction';
import { SteamFriendsPanel } from './core/steamFriendsPanel';
import { ControllerGrid } from './controllerGrid';
import { NativeContextReader, nativeWebUrl } from './steamCatalogContextSurface';
import { useState } from 'react';
import { chooseAndLink } from './core/steamGameLinkOpen';
import { CxMessage, gdFont } from './ui/gd';
import { tr } from './core/i18n';

export function NativeGameCommunity({game,data:d,open}:{game?:any;data:any;open:(url:string,hint?:Element|null)=>void}){
  const [choosing,setChoosing]=useState(false),[said,setSaid]=useState('');
  const choose=async(hint?:Element|null)=>{if(choosing)return;setChoosing(true);setSaid('');try{setSaid((await chooseAndLink(game,undefined,hint)).message);}finally{setChoosing(false);}};
  const base=d.aid?`https://steamcommunity.com/app/${d.aid}`:'';
  const links=base?[[tr('Hub de la communauté','Community hub'),base],['Discussions',base+'/discussions/'],['Guides',base+'/guides/'],[tr('Captures de la communauté','Community screenshots'),base+'/screenshots/']]:[];
  const websites=d.websites.filter((item:any)=>!!nativeWebUrl(item.url)).slice(0,4);
  return <div data-gd-native-community>
    <SteamFriendsPanel appId={d.aid} native/>
    <Focusable flow-children="row" className="gd-game-info-columns">
      <Focusable flow-children="column" className="gd-steam-context-block">
        <h3 className="gd-steam-context-title">{tr('Autour de ce jeu','Around this game')}</h3>
        <p>{tr('Actualités, créations et échanges de la communauté Steam.','News, creations and talk from the Steam community.')}</p>
        {!!links.length&&<ControllerGrid items={links} minItemWidth={220} maxColumns={2} fallbackColumns={2} gap={12}
          renderItem={([label,url])=><SteamPageAction key={url} data-gd-native-stop={label} onClick={(event:any)=>open(url,event?.currentTarget)}>{label} ↗</SteamPageAction>}/>}
        {!base&&<p className="gd-steam-muted">{tr('Ce jeu n’est associé à aucun jeu de Steam. Le choisir ouvre sa communauté, ses guides et ses actualités.','This game is linked to no Steam game. Choosing it opens its community, its guides and its news.')}</p>}
        {!base&&!!game?.id&&<SteamPageAction data-gd-native-stop="choose-steam-game" aria-disabled={choosing||undefined} onClick={(event:any)=>void choose(event?.currentTarget)}>{tr('Choisir le jeu sur Steam…','Choose the game on Steam…')}</SteamPageAction>}
        {said?<CxMessage text={said} style={{fontSize:gdFont.full}}/>:null}
      </Focusable>
      <Focusable flow-children="column">
        <NativeContextReader kind="community-play" title={tr('Jouer à plusieurs','Multiplayer')}>
          <div className="gd-game-info-tags">{d.multi&&<span>{tr('Multijoueur annoncé','Multiplayer announced')}</span>}{d.coop&&<span>{tr('Coopération annoncée','Co-op announced')}</span>}{d.splitscreen&&<span>{tr('Écran partagé annoncé','Split screen announced')}</span>}</div>
          {d.maxPlayers>0&&<p>{tr(`Jusqu’à ${d.maxPlayers} joueurs selon les métadonnées.`,`Up to ${d.maxPlayers} players according to the metadata.`)}</p>}
          <p className="gd-steam-muted">{tr('La configuration de la version installée et un essai réel restent nécessaires pour confirmer le jeu en ligne.','Online play still needs the installed version set up and a real try to be confirmed.')}</p>
        </NativeContextReader>
        {d.workshop.supported&&<NativeContextReader kind="workshop" title="Workshop Steam"><p>{(d.workshop.subscribed+' '+(d.workshop.subscribed>1?tr('abonnements','subscriptions'):tr('abonnement','subscription')))} · {(d.workshop.downloaded+' '+(d.workshop.downloaded>1?tr('éléments téléchargés','items downloaded'):tr('élément téléchargé','item downloaded')))}.</p><p>{tr('Les éléments existants restent gérés par Steam.','Existing items stay managed by Steam.')}</p></NativeContextReader>}
        {websites.length>0&&<Focusable flow-children="column" className="gd-steam-context-block"><h3 className="gd-steam-context-title">{tr('Liens du jeu','Game links')}</h3>{websites.map((item:any)=><SteamPageAction key={item.url} data-gd-native-stop={item.url} onClick={(event:any)=>open(nativeWebUrl(item.url),event?.currentTarget)}>{item.type||tr('Site du jeu','Game website')} ↗</SteamPageAction>)}</Focusable>}
      </Focusable>
    </Focusable>
  </div>;
}
