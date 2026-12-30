const KEY='gamedeck-live-replay-v1';
// Keep a small, secret-free visual snapshot long enough to survive a console reboot.
// The first live RPC refresh remains authoritative and replaces stale values immediately.
const MAX_AGE=12*60*60*1000;
const PROGRESS_FLUSH_MS=15000, HEARTBEAT_MS=60000;
let lastWriteAt=0,lastStates='',lastData='';

export type LiveReplay={savedAt:number;downloads:any[];torrentJobs:any[]};

function compact(x:any){
  const keys=['id','title','status','type','progress','progress_indeterminate','install_progress','catalog_id','game_id','state','current_download_id','dlspeed','eta','size','downloaded','last_progress_at','update_mode','install_progress_indeterminate','install_stage','install_elapsed'];
  const out:any={};for(const k of keys)if(x?.[k]!==undefined)out[k]=x[k];return out;
}

export function loadLiveReplay(forDisplay=false):LiveReplay{
  try{
    const raw=localStorage.getItem(KEY),doc=raw?JSON.parse(raw):null;
    if(!doc||Date.now()-Number(doc.savedAt||0)>MAX_AGE)return {savedAt:0,downloads:[],torrentJobs:[]};
    const clean={savedAt:Number(doc.savedAt||0),downloads:Array.isArray(doc.downloads)?doc.downloads.map(compact):[],torrentJobs:Array.isArray(doc.torrentJobs)?doc.torrentJobs.map(compact):[]};
    // Match the live UI projection; keep raw terminal states for notification baselines.
    if(forDisplay)clean.downloads=clean.downloads.filter((x:any)=>!['complete','cancelled','error'].includes(x.status));
    return clean;
  }catch{return {savedAt:0,downloads:[],torrentJobs:[]};}
}

export function saveLiveReplay(downloads:any[],torrentJobs:any[]){
  const d=(downloads||[]).slice(-80),t=(torrentJobs||[]).slice(-80),now=Date.now();
  const states=[...d.map(x=>`d:${x?.id}:${x?.status}`),...t.map(x=>`t:${x?.id}:${x?.status}`)].join('|');
  // Status transitions are flushed immediately for accurate post-restart notifications;
  // progress-only changes are sampled (Steam's localStorage writes are synchronous).
  if(lastWriteAt&&states===lastStates&&now-lastWriteAt<PROGRESS_FLUSH_MS)return;
  const compactData={downloads:d.map(compact),torrentJobs:t.map(compact)};
  const data=JSON.stringify(compactData);
  if(lastWriteAt&&states===lastStates&&data===lastData&&now-lastWriteAt<HEARTBEAT_MS)return;
  const doc={savedAt:now,...compactData};
  try{localStorage.setItem(KEY,JSON.stringify(doc));lastWriteAt=now;lastStates=states;lastData=data;}catch{}
  return doc;
}

export function replayTransferStates(){
  const doc=loadLiveReplay(),states:Record<string,string>={};
  for(const x of doc.downloads||[])if(x?.id)states['d:'+x.id]=String(x.status||'');
  for(const x of doc.torrentJobs||[])if(x?.id)states['t:'+x.id]=String(x.status||'');
  return states;
}
