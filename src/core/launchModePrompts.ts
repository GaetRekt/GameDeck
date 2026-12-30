export type ModePrompt={token:string;game_id:string;revision:string;title:string;modes:{id:string;label:string}[]};
export type ModeReply={ok:boolean;error?:string;cancelled?:boolean};
type Handle={Close:()=>void};
type Open=(prompt:ModePrompt,choose:(mode:string|null)=>Promise<ModeReply>,gone:()=>void)=>Handle;

export function modePrompt(value:any):ModePrompt|null{
 if(!value||typeof value!=='object'||typeof value.token!=='string'||!/^[-_a-zA-Z0-9]{16,128}$/.test(value.token)
  ||typeof value.game_id!=='string'||!/^[-_a-zA-Z0-9.:-]{1,180}$/.test(value.game_id)
  ||typeof value.revision!=='string'||!(/^[0-9a-f]{64}$/).test(value.revision)
  ||typeof value.title!=='string'||value.title.length>200||!Array.isArray(value.modes)||value.modes.length<2||value.modes.length>8)return null;
 const seen=new Set<string>(),modes:{id:string;label:string}[]=[];
 for(const row of value.modes){
  if(!row||typeof row.id!=='string'||!(/^[a-z][a-z0-9_-]{0,31}$/).test(row.id)||seen.has(row.id)
   ||typeof row.label!=='string'||!row.label.trim()||row.label.length>64||/[\x00-\x1f\x7f]/.test(row.label))return null;
  seen.add(row.id);modes.push({id:row.id,label:row.label});
 }
 return {token:value.token,game_id:value.game_id,revision:value.revision,title:value.title,modes};
}

/** Bounded event queue. No polling, route mutation, default choice or global focus steal. */
export class LaunchModePrompts{
 private queue=new Map<string,ModePrompt>();
 private ended=new Set<string>();
 private current:{prompt:ModePrompt;handle?:Handle}|null=null;
 private stopped=false;
 constructor(private open:Open,private respond:(prompt:ModePrompt,mode:string|null)=>Promise<ModeReply>){}
 receive(value:unknown){
  const prompt=modePrompt(value);
  if(!prompt||this.stopped||this.ended.has(prompt.token)||this.queue.has(prompt.token)||this.current?.prompt.token===prompt.token)return;
  if(this.queue.size+(this.current?1:0)>=4){void this.cancel(prompt);return;}
  this.queue.set(prompt.token,prompt);this.pump();
 }
 private forget(token:string){this.ended.add(token);while(this.ended.size>64)this.ended.delete(this.ended.values().next().value!);}
 private async cancel(prompt:ModePrompt){try{await this.respond(prompt,null);}catch{/* No private transport error in UI/console. */}}
 private finish(token:string){
  this.forget(token);this.queue.delete(token);
  if(this.current?.prompt.token===token){const old=this.current;this.current=null;try{old.handle?.Close();}catch{}}
  this.pump();
 }
 closed(value:any){if(typeof value?.token==='string'&&value.token.length<=128)this.finish(value.token);}
 private pump(){
  if(this.stopped||this.current||!this.queue.size)return;
  const prompt=this.queue.values().next().value!;this.queue.delete(prompt.token);
  const owned:{prompt:ModePrompt;handle?:Handle}={prompt};this.current=owned;
  const gone=()=>{if(this.current!==owned)return;this.finish(prompt.token);void this.cancel(prompt);};
  const choose=async(mode:string|null)=>{
   if(this.stopped||this.current!==owned)return {ok:false,error:'launch_request_expired'};
   const result=await this.respond(prompt,mode);
   if(result?.ok||(mode===null&&result?.error==='launch_request_expired'))this.finish(prompt.token);
   return result;
  };
  try{const handle=this.open(prompt,choose,gone);owned.handle=handle;if(this.current!==owned)handle.Close();}
  catch{gone();}
 }
 remove(){
  if(this.stopped)return;this.stopped=true;
  const owned=this.current;const prompts=[...this.queue.values(),...(owned?[owned.prompt]:[])];
  this.current=null;this.queue.clear();
  try{owned?.handle?.Close();}catch{}
  for(const prompt of prompts){this.forget(prompt.token);void this.cancel(prompt);}
 }
 counts(){return {current:this.current?1:0,queued:this.queue.size,stopped:this.stopped};}
}
