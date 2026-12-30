import React from 'react';
import {useSteamDownloadsRuntime} from './steamDownloadsRuntime';
export type Runtime=ReturnType<typeof useSteamDownloadsRuntime>;
export type DownloadPanelProps={placement:'embedded'|'fallback'|'route'};
/** The route layout and panel share the feed and action locks. */
export const SteamDownloadsRuntimeContext=React.createContext<Runtime|null>(null);
export function connectSteamDownloadsRuntime<Props extends object>(Body:React.ComponentType<Props&{runtime:Runtime}>){
  function Standalone(props:Props){return <Body {...props} runtime={useSteamDownloadsRuntime()}/>;}
  return function SharedDownloadsPanel(props:Props){
    const shared=React.useContext(SteamDownloadsRuntimeContext);
    return shared?<Body {...props} runtime={shared}/>:<Standalone {...props}/>;
  };
}
