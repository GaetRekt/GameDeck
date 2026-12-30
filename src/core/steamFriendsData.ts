/** Read-only Steam social data. No profile fetch, invite, chat, or persistent personal cache. */
import { parseFriendGameplayInfo, type FriendActivity } from '../steamCatalogContextFriends';
import { tr } from './i18n';
export type SteamFriend = { key:string; name:string; avatar:string; playing:boolean; online:boolean };
export type SteamFriends = { available:boolean; total:number|null; activity:FriendActivity; members:SteamFriend[] };
const empty = ():SteamFriends => ({available:false,total:null,activity:{inGame:null,recent:null,ever:null},members:[]});
type Entry = { at:number; ids:any[]|null; gameplay:any };
const caches = new WeakMap<object,Map<string,Entry>>();
const pending = new WeakMap<object,Map<string,Promise<Entry>>>();
export function officialSteamAppId(raw:any):number {
  const n=Number(raw);return Number.isInteger(n)&&n>0&&n<0x80000000?n:0;
}
function accountId(raw:any):number {
  try { const n=BigInt(String(raw));return n>0n ? Number(n&0xffffffffn) : 0; } catch { return 0; }
}
async function bounded(fn:()=>any):Promise<any> {
  let timer:ReturnType<typeof setTimeout>|undefined;
  try { return await Promise.race([Promise.resolve().then(fn),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Steam social timeout')),3000);})]); }
  catch { return null; } finally { if(timer)clearTimeout(timer); }
}
async function loadIds(aid:number,client:any,store:any):Promise<Entry> {
  const key=client.Apps||client,now=Date.now();
  const owner=store?.m_CMInterface?.m_steamid;
  const scope=String(owner?.ConvertTo64BitString?.()||owner||"unknown")+":"+aid;
  let cache=caches.get(key);if(!cache){cache=new Map();caches.set(key,cache);}
  const hit=cache.get(scope);if(hit&&now-hit.at<60000)return hit;
  let jobs=pending.get(key);if(!jobs){jobs=new Map();pending.set(key,jobs);}
  const inflight=jobs.get(scope);if(inflight)return inflight;
  const job=(async()=>{
    const [ids,gameplay]=await Promise.all([
      bounded(()=>client.Apps?.GetFriendsWhoPlay?.(aid)),
      bounded(async()=>{const fn=client.Player?.GetFriendsGameplayInfo;if(typeof fn!=='function')return null;try{return await fn.call(client.Player,{appid:aid,include_family_licenses:true});}catch{return fn.call(client.Player,aid);}}),
    ]);
    const row={at:Date.now(),ids:Array.isArray(ids)?ids.slice(0,2000):null,gameplay};
    cache!.set(scope,row);while(cache!.size>32)cache!.delete(cache!.keys().next().value!);
    return row;
  })();jobs.set(scope,job);
  try{return await job;}finally{jobs.delete(scope);}
}
async function loadFriends(rawAid:any,client:any,store:any):Promise<SteamFriends> {
  const aid=officialSteamAppId(rawAid);if(!aid||!client||typeof client!=='object')return empty();
  const entry=await loadIds(aid,client,store),activity=parseFriendGameplayInfo(entry.gameplay);
  const members:SteamFriend[]=[],seen=new Set<number>();
  let knownCurrent:number|null=null;let current:any[]=[];
  // Count only ready, current Steam personas. Never treat a missing store as zero friends.
  try { if(store?.m_FriendsUIFriendStore?.friends_list_ready===true && Array.isArray(store.allFriends)) {
    current=store.allFriends.filter((p:any)=>p.is_friend===true&&!p.is_blocked&&p.is_ready&&p.persona?.m_ePersonaState>0&&p.persona?.m_ePersonaState<=6&&Number(p.persona?.m_unGamePlayedAppID)===aid);knownCurrent=current.length;
  } } catch {}
  for(const id of [...(entry.ids||[]),...current.map(p=>p.accountid).filter(Boolean)]) {
    const account=accountId(id);if(!account||seen.has(account))continue;
    let state:any;try{state=store?.GetFriendState?.(account);}catch{}
    if(state?.is_blocked||state?.is_friend===false)continue;seen.add(account);
    const persona=state?.is_ready?state.persona:null,online=Number(persona?.m_ePersonaState)>0&&Number(persona?.m_ePersonaState)<=6;
    const playing=online&&Number(persona?.m_unGamePlayedAppID)===aid;
    const hash=String(persona?.m_strAvatarHash||'');
    members.push({key:String(account),name:String(state?.is_ready?(state.display_name||persona?.m_strPlayerName||tr('Ami Steam','Steam friend')):tr('Ami Steam','Steam friend')).slice(0,120),
      avatar:/^[a-f0-9]{40}$/i.test(hash)?'https://avatars.steamstatic.com/'+hash+'_medium.jpg':'',playing,online});
  }
  activity.inGame=knownCurrent??activity.inGame;
  members.sort((a,b)=>Number(b.playing)-Number(a.playing)||Number(b.online)-Number(a.online)||a.name.localeCompare(b.name));
  const total=entry.ids?seen.size:activity.ever;
  return {available:entry.ids!==null||Object.values(activity).some(n=>n!==null),total,activity,members:members.slice(0,12)};
}

export async function loadSteamFriends(rawAid:any,client:any,store:any):Promise<SteamFriends> {
  try{return await loadFriends(rawAid,client,store);}catch{return empty();}
}
