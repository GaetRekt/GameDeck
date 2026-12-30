/** Display-only GSH enrichment. Local identities, sources and installation decisions stay authoritative. */
const FIELDS=['description','genres','platforms','developers','publishers','themes','game_modes','screenshots','release_date','rating','franchises','collections','player_perspectives','coop','multiplayer','languages','language_supports','required_age'];
export function sheetMetadataAlias(game:any):string {
  const aid=Number(game?.store_appid||0);
  if(Number.isSafeInteger(aid)&&aid>0&&aid<0x80000000)return `pc:steam:${aid}`;
  const igdb=String(game?.external_ids?.igdb_id||'');
  return /^[1-9][0-9]{0,9}$/.test(igdb)?`pc:igdb:${igdb}`:'';
}
export function sheetPresentation(reply:any,alias:string,aid:number):Record<string,any> {
  const item=reply?.ok&&Array.isArray(reply.items)?reply.items.find((row:any)=>row?.requested_id===alias):null;
  if(!item||!item.presentation||typeof item.presentation!=='object')return {};
  if(aid&&Number(item.store_appid||item.presentation.store_appid)!==aid)return {};
  const out:Record<string,any>={};
  for(const key of FIELDS){const value=item.presentation[key];
    if(typeof value==='string'&&value.trim())out[key]=value.trim().slice(0,20000);
    else if(Array.isArray(value)&&value.length)out[key]=value.slice(0,40);
    else if(typeof value==='boolean'||typeof value==='number'&&Number.isFinite(value))out[key]=value;
  }
  return out;
}
export function fillSheetMetadata(local:any,remote:any,localized?:any):Record<string,any> {
  const out={...(local||{})};
  for(const key of FIELDS){const value=out[key];
    if((value==null||value===''||Array.isArray(value)&&!value.length)&&remote?.[key]!=null)out[key]=remote[key];
  }
  if(localized?.ok&&!['user','manual'].includes(String(local?.metadata_source||''))){
    const data=localized.presentation||{};
    for(const key of ['description','genres','release_date'])if(localized.localized_keys?.includes(key)&&(Array.isArray(data[key])?data[key].length:typeof data[key]==='string'&&data[key].trim()))out[key]=data[key];
    for(const key of ['developers','publishers'])if(!out[key]?.length&&Array.isArray(data[key]))out[key]=data[key];
    if(Array.isArray(data.steam_supported_languages))out.steam_supported_languages=data.steam_supported_languages;
    if(typeof data.steam_workshop==='boolean')out.steam_workshop=data.steam_workshop;
    // Steam's own facts of the game (its price, press, controller, age, systems, screenshots): the sheet's table and offer
    for(const key of ['steam_languages_audio','steam_platforms','steam_price','steam_metacritic','steam_controller','steam_age','steam_screenshots','steam_deck'])if(data[key]!=null)out[key]=data[key];
  }
  return out;
}
type Result={presentation:Record<string,any>;state:'available'|'unavailable'};
const cache=new Map<string,{at:number;value:Result}>(),pending=new Map<string,Promise<Result>>();
let epoch=0;
const events=new WeakSet<object>();
export function invalidateSheetMetadata(event:object){
  if(events.has(event))return;events.add(event);++epoch;cache.clear();pending.clear();
}
export async function loadSheetMetadata(alias:string,aid:number,call:(name:string,...args:any[])=>Promise<any>):Promise<Result>{
  const none:Result={presentation:{},state:'unavailable'};if(!alias)return none;
  const hit=cache.get(alias);if(hit&&Date.now()-hit.at<(hit.value.state==='available'?900000:15000))return hit.value;
  const old=pending.get(alias);if(old)return old;
  if(pending.size>=16)return none;
  const generation=epoch;
  const job=(async()=>{let timer:ReturnType<typeof setTimeout>|undefined;let value=none;
    try{const reply=await Promise.race([Promise.resolve().then(()=>call('get_gsh_discovery','metadata',{ids:[alias]})),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Metadata timeout')),8000);})]);
      const presentation=sheetPresentation(reply,alias,aid);value={presentation,state:Object.keys(presentation).length?'available':'unavailable'};
    }catch{}finally{if(timer)clearTimeout(timer);}
    if(generation===epoch){cache.set(alias,{at:Date.now(),value});while(cache.size>32)cache.delete(cache.keys().next().value!);}return value;
  })();pending.set(alias,job);
  try{return await job;}finally{if(pending.get(alias)===job)pending.delete(alias);}
}
