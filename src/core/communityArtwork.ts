import {applyArtwork} from '../steamCatalogArtwork';

const PICTURES=['cover','hero','logo','header'];

/** A launcher association's Steam shortcut wears its base game's pictures. Every association showed a grey tile with
 * only its name. The backend names the base game's catalogue entry; only the pictures this
 * shortcut does not have are set, so one chosen in Steam stays. */
export async function dressCommunityShortcut(appId:number,from:any){
 const id=String(from?.catalog_id||''),kinds=Array.isArray(from?.kinds)?from.kinds.filter((k:any)=>PICTURES.includes(k)):[];
 if(!id||!kinds.length)return {ok:true,applied:0,skipped:0,failed:0};
 const artwork=Object.fromEntries(kinds.map((k:string)=>[k,'base-game']));
 return applyArtwork(appId,{id,title:String(from?.title||''),artwork} as any,false,PICTURES,()=>true,true);
}
