import { quoteSteamExe, waitSteamApp } from './steamCatalogState'; import { tr } from './core/i18n';

export function isFastBulkPlaceholder(g:any,p:any,deferCatalogPersist:boolean){
  return Boolean(deferCatalogPersist && !g?.installed && !g?.installed_game_id && !g?.adopted_shortcut && !p?.direct_shortcut);
}

export async function addCatalogShortcut(apps:any,g:any,p:any,deferCatalogPersist:boolean){
  const fast=isFastBulkPlaceholder(g,p,deferCatalogPersist);
  // AddShortcut accepts the final working directory, so ordinary catalogue
  // placeholders do not need a 0–5 s appStore registration wait one by one.
  const appId=Number(await apps.AddShortcut(p.title, quoteSteamExe(p.launcher), '', ''));
  if(!appId)return {ok:false,appId:0,fast,error:tr('Steam n’a pas créé le raccourci','Steam did not create the shortcut')};
  if(!fast)await waitSteamApp(appId);
  return {ok:true,appId,fast};
}

const recipeNorm=(v:any)=>String(v||'').toLowerCase().replace(/[^a-z0-9]+/g,'');
/** Internal names Steam may know a Proton tool by, from the name a recipe shows: a custom tool is usually named as
 * it is shown; Valve's are `proton_experimental`, `proton_hotfix`, `proton_11`, `proton_63`. */
export function compatToolCandidates(wanted:string,exact=''):string[]{
  const w=String(wanted||'').trim(),out:string[]=exact?[String(exact)]:[];  // The recipe's own internal name first, when it gives one.
  if(w&&!/\s/.test(w))out.push(w);
  if(/experimental/i.test(w))out.push('proton_experimental');else if(/hotfix/i.test(w))out.push('proton_hotfix');
  const m=w.match(/^proton[\s_-]*(\d+)(?:[.\s_-]+(\d+))?/i);
  if(m){if(m[2]&&m[2]!=='0')out.push(`proton_${m[1]}${m[2]}`);out.push(`proton_${m[1]}`);}
  return Array.from(new Set(w?[...out,w]:out)).slice(0,5);
}
/** The tool Steam kept for this shortcut — an unknown name leaves none — or null when Steam does not say. */
async function keptCompatTool(apps:any,appId:number):Promise<{name:string;shown:string}|null>{
  let seen:any=null,handle:any=null;
  try{handle=apps.RegisterForAppDetails?.(appId,(d:any)=>{seen=d;});}catch{return null;}
  for(let i=0;i<12&&!seen;i++)await new Promise(r=>setTimeout(r,125));try{handle?.unregister?.();}catch{}
  return seen?{name:String(seen.strCompatToolName||''),shown:String(seen.strCompatToolDisplayName||'')}:null;
}
export async function applyDirectShortcutRecipe(apps:any,appId:number,p:any){
  if(!p?.direct_shortcut)return {ok:true};
  apps.SetShortcutLaunchOptions?.(appId,String(p.launch_options||''));
  const wanted=String(p.compat_display_name||'').trim();
  if(!wanted)return {ok:true};
  if(typeof apps.SpecifyCompatTool!=='function')return {ok:false,error:tr('Steam ne permet pas de forcer l’outil Proton requis sur ce build','Steam does not allow forcing the required Proton tool on this build')};
  const wn=recipeNorm(wanted);
  if(typeof apps.GetAvailableCompatTools==='function'){
    const tools=await Promise.resolve(apps.GetAvailableCompatTools(appId))||[];
    const hit=tools.find((x:any)=>recipeNorm(x?.strDisplayName)===wn||recipeNorm(x?.strToolName)===wn)
      || tools.find((x:any)=>recipeNorm(x?.strDisplayName).includes(wn)||wn.includes(recipeNorm(x?.strDisplayName)));
    if(!hit?.strToolName)return {ok:false,error:tr(`Outil de compatibilité requis introuvable : ${wanted}`,`Required compatibility tool not found: ${wanted}`)};
    apps.SpecifyCompatTool(appId,String(hit.strToolName));
    return {ok:true};
  }
  // Steam no longer lists its tools: each likely name is tried, and kept only when Steam
  // reports that very tool under the name the recipe asks for. When none is, the tool the shortcut had is put back.
  const before=await keptCompatTool(apps,appId);
  for(const name of compatToolCandidates(wanted,p.compat_tool_name)){
    apps.SpecifyCompatTool(appId,name);
    const kept=await keptCompatTool(apps,appId),shown=recipeNorm(kept?.shown);
    if(kept?.name===name&&(recipeNorm(name)===wn||(shown&&(shown.includes(wn)||wn.includes(shown)))))return {ok:true};
  }
  if(before)apps.SpecifyCompatTool(appId,before.name);
  return {ok:false,error:tr(`Outil de compatibilité requis introuvable : ${wanted}`,`Required compatibility tool not found: ${wanted}`)};
}
