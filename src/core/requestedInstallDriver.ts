type InstalledSync=(catalogId:string,gameId?:string)=>Promise<any>;
let installedSync:InstalledSync|null=null;
/** The Steam entry sync registers itself here: this module stays free of Steam and Decky imports. */
export function registerInstalledSync(fn:InstalledSync|null){installedSync=fn;}
/** A transfer started on this screen counts as seen unfinished, however fast it ends (a small archive). */
const started=new Set<string>();export function expectInstall(id:string){if(id&&started.size<64)started.add(id);}
// A screen that confirmed the installation syncs the entry itself, at once: the background pass comes after it.
const SYNC_DELAY_MS=6000;
/** Runs `work` later; returns how to cancel it. */
type Later=(work:()=>void)=>()=>void;
const afterScreens:Later=work=>{const timer=setTimeout(work,SYNC_DELAY_MS);return()=>clearTimeout(timer);};

/** Existing notifier owns scheduling; backend persists the claim across remounts. */
export function requestedInstallDriver(rpc:(name:string,args:any[],timeoutMs:number)=>Promise<any>,later:Later=afterScreens){
  let alive=true,flight=false,asked=0;const roomy=new Map<string,number>();   // lines said to wait for room, in the order said
  const states=new Map<string,string>(),pending=new Set<()=>void>();
  return {
    offer(rows:any[]){
      if(!alive)return;
      for(const x of rows){
        const id=String(x?.id||''),state=String(x?.status||''),before=states.get(id);
        if(!id)continue;
        states.set(id,state);
        // A game whose installation ended in the background gets its Steam entry without waiting for a screen to be opened.
        // Only a transfer seen unfinished in this session: an old installed row is not a new installation.
        // A game installed from a local file has no catalogue entry — its own game id is given instead.
        const catalogId=String(x.catalog_id||''),gameId=x.type==='local'?String(x.installed_game_id||''):'';
        // A trial run (`trial`) never touches Steam's library
        if((before&&before!=='installed'||started.has(id))&&state==='installed'&&(catalogId||gameId)&&installedSync&&x.trial!==true){
          started.delete(id);
          const cancel=later(()=>{pending.delete(cancel);if(alive)void Promise.resolve().then(()=>installedSync?.(catalogId,gameId)).catch(()=>{});});
          pending.add(cancel);
        }
      }
      if(flight)return;
      // A line waiting for room on its disk stays ready: the lines after it are tried first, then the one that waited longest
      const ready=rows.filter(x=>x?.auto_install_requested===true&&x.status==='ready'&&!x.auto_install_attempted_at);
      const job=ready.find(x=>!roomy.has(String(x.id)))||ready.sort((a,b)=>(roomy.get(String(a.id))||0)-(roomy.get(String(b.id))||0))[0];
      if(!job)return;
      flight=true;const id=String(job.id);
      void rpc('continue_requested_install',[id],30000).then(r=>{roomy.delete(id);if(r&&typeof r==='object'&&r.room_free!=null){roomy.set(id,++asked);}},()=>{}).finally(()=>{flight=false;});
    },
    remove(){alive=false;for(const cancel of pending)cancel();pending.clear();},
  };
}
