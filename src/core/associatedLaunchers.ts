/** Launchers currently associated with this library game, for the uninstall confirmation. Empty when unknown: never blocks. */
export async function associatedLaunchers(gameId:unknown,read:(method:string,args:any[],timeout?:number)=>Promise<any>):Promise<string[]>{
 try{
  const reply=await read('get_community_launchers',[],8000);
  if(!reply?.ok||!Array.isArray(reply.items))return [];
  return reply.items.filter((p:any)=>Array.isArray(p?.games)&&p.games.some((g:any)=>g?.game_id===gameId&&g.associated)).map((p:any)=>String(p.name||'')).filter(Boolean).slice(0,4);
 }catch{return [];}
}
