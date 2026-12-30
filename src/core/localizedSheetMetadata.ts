type Reply={ok?:boolean;presentation?:Record<string,any>;localized_keys?:string[];language?:string;description_matches_english?:boolean|null;short_matches_english?:boolean|null;disabled?:boolean;retryable?:boolean};
const cache=new Map<string,{at:number;reply:Reply}>(),pending=new Map<string,Promise<Reply>>();
let epoch=0;const events=new WeakSet<object>();
export function invalidateLocalizedSheet(event:object){if(events.has(event))return;events.add(event);++epoch;cache.clear();pending.clear();}
export async function loadLocalizedSheet(aid:number,language:string,call:(...args:any[])=>Promise<any>,cc=''):Promise<Reply>{
  if(!Number.isSafeInteger(aid)||aid<=0||aid>=0x80000000)return {};
  const key=aid+':'+language+':'+cc,hit=cache.get(key);
  if(hit&&Date.now()-hit.at<(hit.reply.ok?3600000:30000))return hit.reply;
  const old=pending.get(key);if(old)return old;
  if(pending.size>=16)return {};
  const generation=epoch;
  const job=(async()=>{let timer:ReturnType<typeof setTimeout>|undefined,reply:Reply={ok:false} as Reply;   // asked and not answered: said (a sheet then takes IGDB's press), never « still loading »
    try{const result:any=await Promise.race([Promise.resolve().then(()=>call('get_steam_localized_metadata',aid,language,cc)),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Localized metadata timeout')),10000);})]);
      if(result?.app_id===aid&&result?.language===language)reply=result;
    }catch{}finally{if(timer)clearTimeout(timer);}
    if(generation===epoch&&!reply.retryable){cache.set(key,{at:Date.now(),reply});   // a wait of GameDeck's own is asked again
     while(cache.size>64)cache.delete(cache.keys().next().value!);}
    return reply;
  })();pending.set(key,job);try{return await job;}finally{if(pending.get(key)===job)pending.delete(key);}
}
/** Steam's pages read ahead, for the games the player goes through (the scene, the list). Steam is asked about one page a second: one is
 * read at a time and only the last game waits its turn, else the sheet opened next would wait behind games already passed. undefined:
 * another game took the turn. */
let reading=false,turn:{go:()=>void;drop:()=>void}|null=null;
export function readAhead(read:()=>Promise<Reply>):Promise<Reply|undefined>{
  return new Promise((done)=>{
    turn?.drop();turn=null;
    const go=()=>{reading=true;turn=null;void Promise.resolve().then(read).catch(():Reply=>({ok:false})).then((reply)=>{reading=false;done(reply);(turn as {go:()=>void}|null)?.go();});};
    if(reading)turn={go,drop:()=>done(undefined)};else go();
  });
}
/** Steam's answer when it is there already (the scene read it for the tile in focus), so that a sheet opens on its own words. */
export function localizedSheetKnown(aid:number,language:string,cc:string):Reply{const hit=cache.get(aid+':'+language+':'+cc);return hit?.reply.ok&&Date.now()-hit.at<3600000?hit.reply:{};}
const LOCALIZED=['description','genres','release_date'];
export function localizedDisplayCard(game:any,reply:Reply):any{
  if(!reply?.ok||['user','manual'].includes(String(game?.enrichment?.metadata_source||'')))return game;
  const result={...game};
  for(const key of LOCALIZED){const value=reply.presentation?.[key];if(reply.localized_keys?.includes(key)&&(Array.isArray(value)?value.length:typeof value==='string'&&value.trim()))result[key]=value;}
  return result;
}
