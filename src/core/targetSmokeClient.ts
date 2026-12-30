/** A short, bounded observation window; the backend keeps one diagnostic job. */
import { tr } from './i18n';
let active:Promise<any>|null=null, epoch=0;
let wake:(()=>void)|null=null;
const pause=(ms:number)=>new Promise<void>(resolve=>{
  const finish=()=>{clearTimeout(timer);if(wake===finish)wake=null;resolve();};
  const timer=setTimeout(finish,ms);wake=finish;
});
export function targetSmokeEpoch(){return epoch;}
export function stopTargetSmokePolling(){epoch++;wake?.();wake=null;active=null;}
export function pollTargetSmoke(rpc:any, initial:any, progress:(status:any)=>void, options:{ownerEpoch?:number;budgetMs?:number;intervalMs?:number;now?:()=>number;wait?:(ms:number)=>Promise<void>}={}) {
  if(options.ownerEpoch!==undefined&&options.ownerEpoch!==epoch)return Promise.resolve({disposed:true});
  if(active)return active;
  const own=epoch,now=options.now||Date.now,wait=options.wait||pause,started=now();
  const run=async()=>{
    let status=initial;
    while(status?.pending){
      if(own!==epoch)return {disposed:true};
      progress(status);
      if(now()-started>=(options.budgetMs??60000))return status;
      await wait(options.intervalMs??2000);
      if(own!==epoch)return {disposed:true};
      status=await rpc('run_target_smoke',['status'],10000);
    }
    return own===epoch?status:{disposed:true};
  };
  const task=run();active=task;
  const clear=()=>{if(active===task)active=null;};
  void task.then(clear,clear);return task;
}
export function targetSmokeLabel(status:any){
  const names:Record<string,string>=tr({scheduled:'Préparation',system:'Vérification du système',catalog:'Lecture du catalogue',installed:'Vérification des installations',dependencies:'Vérification des dépendances',providers:'Vérification des sources'},
    {scheduled:'Preparing',system:'Checking the system',catalog:'Reading the catalog',installed:'Checking installs',dependencies:'Checking dependencies',providers:'Checking sources'});
  const stage=names[String(status?.stage)]||tr('Diagnostic en cours','Diagnostic running');
  return stage+(status?.total>0?' ('+Number(status.done||0)+'/'+Number(status.total)+')':'')+' · '+Math.round(Number(status?.elapsed_ms||0)/1000)+' s';
}
