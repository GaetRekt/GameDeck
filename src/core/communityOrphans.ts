import {rpcWithTimeout} from './rpc';
import {removeCommunityAssociation} from './communityRemove';
import {removalReason} from './storeGridInstallState';
import {hideLauncherShortcuts} from './communityHidden';

const rpc=(method:string,args:any[])=>rpcWithTimeout(method,args,20000);
let running:Promise<number>|null=null;

/** Retire the associations the backend marked when GameDeck removed their game.
 * Same path as the « Retirer l’association » button: exact wrapper only, private launcher space kept.
 * Returns how many associations were retired; a refusal leaves the mark for the next pass. */
export function sweepCommunityOrphans(call:(method:string,args:any[])=>Promise<any>=rpc):Promise<number>{
 if(running)return running;
 const pass=(async()=>{
  let done=0;
  try{
   const reply=await call('get_community_orphans',[]);
   const pairs:unknown[]=reply?.ok&&Array.isArray(reply.pairs)?reply.pairs.slice(0,64):[];
   for(const pair of pairs){
    if(typeof pair!=='string')continue;
    const result=await removeCommunityAssociation(pair,call,()=>true).catch(()=>null);
    if(result?.ok)done++;
   }
  }catch{}
  return done;
 })();
 running=pass;void pass.finally(()=>{if(running===pass)running=null;});
 return pass;
}

/** Permanent frontend: one pass shortly after start (a removal interrupted by a reload), then one per removed game. */
export function startCommunityOrphanSweep():{remove:()=>void}{
 let stopped=false,timer:any=null,hide:any=null;   // Launcher shortcuts hidden from the library, once per start
 const later=(delay:number)=>{if(stopped)return;clearTimeout(timer);timer=setTimeout(()=>{if(!stopped)void sweepCommunityOrphans();},delay);};
 const onChange=(event:any)=>{if(removalReason(event?.detail?.reason))later(1500);};
 try{window.addEventListener('gamedeck-catalog-changed',onChange);later(20000);hide=setTimeout(()=>{if(!stopped)void hideLauncherShortcuts(rpc);},25000);}catch{}
 return {remove:()=>{stopped=true;clearTimeout(timer);clearTimeout(hide);try{window.removeEventListener('gamedeck-catalog-changed',onChange);}catch{}}};
}
