import { aboutStart } from './core/storeFactsRule';
import { useRef } from 'react';
import { createPortal } from 'react-dom';
import { Focusable } from '@decky/ui';
import { openExternalWebWithFocusReturn } from './core/focusReturn';
import type { CatalogGame } from './steamCatalogState';
import { SteamFriendsPanel } from './core/steamFriendsPanel';
import { useSteamContextData } from './steamCatalogContextData';
import { useSteamNativeContextTabs } from './steamCatalogContextNative';
import { NativeContextReader, NativeContextSurface, nativeWebUrl } from './steamCatalogContextSurface';
import { NativeNews } from './steamCatalogContextNews';
import { SteamCapsuleControl } from './core/steamCapsuleControl';
import { NativeGameInformation } from './steamCatalogContextInfo';
import { NativeGameCommunity } from './steamCatalogContextCommunity';
import { NativeGameContent } from './steamCatalogContextContent';
import { NATIVE_INFO_CSS } from './steamCatalogContextInfoStyles';
import { NativeGameAchievements } from './steamCatalogContextAchievements';
import { LastSession } from './core/lastSession';
import { tr } from './core/i18n';

export function openExternal(raw:string,hint?:Element|null){
  const url=nativeWebUrl(raw);if(!url)return;
  try{openExternalWebWithFocusReturn(url,hint);return;}catch{}
  try{window.open(url,'_blank','noopener,noreferrer');}catch{}
}
// « Pas encore joué » sat under Steam's own « 3,7 heures » for a game adopted from Steam (How to Fish):
// GameDeck had counted nothing itself. Steam's count is shown then, and as Steam writes it, with a decimal comma.
const played=(m:number)=>m>=120?`${(m/60).toFixed(1).replace('.',tr(',','.'))} h`:`${m} min`;
export function CatalogSteamContextPanel({g}:{g:CatalogGame}){
  const bridgeRef=useRef<HTMLSpanElement|null>(null);
  const {tab,nativeHost,activeTab}=useSteamNativeContextTabs(g.id,bridgeRef),d=useSteamContextData(g,tab==='community');
  const stat=(label:string,value:any)=><div className="gd-steam-stat-row"><span>{label}</span><b>{value??'—'}</b></div>;
  const content=<NativeContextSurface tab={activeTab}><style>{NATIVE_INFO_CSS}</style>
    {tab==='activity'&&<><SteamFriendsPanel appId={d.aid} native/><Focusable flow-children="row" className="gd-steam-context-grid" data-gd-native-activity>
      <NativeContextReader kind="activity-summary" title={tr('Activité','Your activity')} scrollable={false}>
        {d.minutes>0?stat(tr('Temps suivi par le Catalogue','Time tracked by the Catalog'),played(d.minutes)):Number(d.steamMinutes)>0?stat(tr('Temps de jeu compté par Steam','Play time counted by Steam'),played(Number(d.steamMinutes))):stat(tr('Temps de jeu','Play time'),tr('Pas encore joué','Not played yet'))}
        <LastSession game={g} appId={Number(g.steam_appid||0)} row={stat}/>
        {!!aboutStart(d.description)&&<div className="gd-native-about"><h3>{tr('À propos du jeu','About the game')}</h3><p style={{whiteSpace:'pre-line'}}>{aboutStart(d.description)}</p></div>}
      </NativeContextReader><NativeNews data={d} open={openExternal}/>
    </Focusable><NativeGameAchievements appId={Number(g.steam_appid||0)}/></>}
    {tab==='custom'&&<NativeGameContent data={d} open={openExternal}/>}
    {tab==='community'&&<NativeGameCommunity game={g} data={d} open={openExternal}/>}
    {tab==='info'&&<><NativeGameInformation game={g} data={d} open={openExternal}/><SteamCapsuleControl game={g}/></>}
  </NativeContextSurface>;
  return <><span ref={bridgeRef} data-gamedeck-native-tabs-bridge="1" style={{display:'none'}}/>{nativeHost&&nativeHost.isConnected?createPortal(content,nativeHost):null}</>;
}
