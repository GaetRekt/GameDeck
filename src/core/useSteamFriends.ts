import { useEffect, useState } from 'react';
import { loadSteamFriends, officialSteamAppId, type SteamFriends } from './steamFriendsData';

/** Only mounted game sheets subscribe; persona changes reuse the bounded Steam ID cache. */
export function useSteamFriends(rawAid:any) {
  const aid=officialSteamAppId(rawAid);
  const [value,setValue]=useState<{aid:number;data:SteamFriends|null}>({aid:0,data:null});
  useEffect(()=>{
    if(!aid)return;
    let alive=true,timer:ReturnType<typeof setTimeout>|undefined,sequence=0;
    const w=globalThis as any,store=w.friendStore,client=w.SteamClient;
    const refresh=()=>{const token=++sequence;void loadSteamFriends(aid,client,store).then(data=>{if(alive&&token===sequence)setValue({aid,data});});};
    refresh();
    const changed=()=>{if(timer)clearTimeout(timer);timer=setTimeout(refresh,200);};
    let subscription:any;
    try{subscription=store?.m_FriendsUIFriendStore?.AddPersonaStateChangedCallback?.(changed);}catch{}
    return ()=>{alive=false;++sequence;if(timer)clearTimeout(timer);try{if(typeof subscription==='function')subscription();else subscription?.Unregister?.();}catch{}};
  },[aid]);
  return {aid,data:value.aid===aid?value.data:null};
}
