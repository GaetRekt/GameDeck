import {useEffect} from 'react';
import {addEventListener,removeEventListener} from '@decky/api';
import {showModal} from '@decky/ui';
import {rpcWithTimeout} from './rpc';
import {onAppLifetime} from './gameActivity';
import {LaunchModeDialog} from './launchModeDialog';
import {LaunchModePrompts,ModePrompt,ModeReply} from './launchModePrompts'; import { tr } from './i18n';
export {startCommunityOrphanSweep} from './communityOrphans';
export {startPresenceEvents} from './presenceEvents';

type HostProps={prompt:ModePrompt;choose:(mode:string|null)=>Promise<ModeReply>;gone:()=>void;closeModal?:()=>void};
function PromptHost({prompt,choose,gone,closeModal}:HostProps){
 useEffect(()=>()=>gone(),[gone]);
 return <LaunchModeDialog prompt={prompt} onChoose={choose} closeModal={closeModal}/>;
}

/** Permanent Decky frontend: no dependency on the QAM App's mount lifecycle. */
export function startLaunchModeListener(later:(fn:()=>void,ms:number)=>any=setTimeout){
 const prompts=new LaunchModePrompts((prompt,choose,gone)=>showModal(<PromptHost prompt={prompt} choose={choose} gone={gone}/>,undefined,
  {strTitle:tr('Catalogue · Choisir un mode','Catalog · Choose a mode'),bHideMainWindowForPopouts:false,bNeverPopOut:true}),
  (prompt,mode)=>rpcWithTimeout('respond_launch_mode',[prompt.token,prompt.game_id,prompt.revision,mode],6000));
 const listeners:{name:string;handle:any}[]=[];
 let stopped=false,lifetime:any=null;
 const snapshot=()=>{void rpcWithTimeout('get_launch_mode_requests',[],6000).then(reply=>{
  if(!stopped&&Array.isArray(reply?.requests))for(const prompt of reply.requests.slice(0,4))prompts.receive(prompt);
 }).catch(()=>{});};
 try{
  for(const [name,callback] of [['gamedeck_launch_mode_requested',(data:any)=>prompts.receive(data)],
   ['gamedeck_launch_mode_closed',(data:any)=>prompts.closed(data)]] as const){
   listeners.push({name,handle:addEventListener(name,callback)});
  }
  // Recover a request emitted while this frontend was binding. Events win over late snapshots.
  snapshot();
  // Backend events can be lost for good: Decky Loader gives a plugin a new table of listeners each time anything
  // connects to it, and another plugin asking GameDeck a question did just that (a console: no
  // dialog, the launch waited 45 s and gave up). Steam's own word that an app started does not depend on it.
  lifetime=onAppLifetime((_appid,running)=>{if(running&&!stopped)for(const ms of [700,2500,6000])later(snapshot,ms);});
 }catch{prompts.remove();for(const {name,handle} of listeners){try{removeEventListener(name,handle);}catch{}}}
 return {remove:()=>{
  if(stopped)return;stopped=true;
  try{lifetime?.();}catch{}
  for(const {name,handle} of listeners){try{removeEventListener(name,handle);}catch{}}
  prompts.remove();
 }};
}
