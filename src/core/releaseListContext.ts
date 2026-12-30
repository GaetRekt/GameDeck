import { tr } from './i18n';
/** The player's answer when the game's folder exists — « Écraser » it or « Créer » a numbered one. The
 *  preparation sets it; the install that follows takes it once with its options. It names its folder
 *  (`replace:<name>`): the backend applies it to that folder only. Kept here: this module imports nothing. */
let folderChoice = {value: '', at: 0};
export function setFolderChoice(value: string) { folderChoice = {value: String(value || ''), at: Date.now()}; }
export function takeFolderChoice(): string {
  const now = folderChoice; folderChoice = {value: '', at: 0};
  return /^(replace|new):/.test(now.value) && Date.now() - now.at < 600_000 ? now.value : '';
}
/** Only the non-secret identity/revision travels from the explicit source choice. */
export function withReleaseContext<T extends Record<string, any>>(options:T, source:any, downloadOnly=false):T {
  if(downloadOnly===true)(options as any).download_only=true;
  if((globalThis as any).GameDeckTrial)(options as any).trial=true;   // a trial on the console leaves nothing behind (core/trialRun.ts)
  const folder=takeFolderChoice();if(folder)(options as any).folder_choice=folder;   // « Écraser » the folder shown
  const context=source?._gsh_list_context;
  if(context&&typeof context.canonical_game_id==='string'&&/^[a-f0-9]{24}$/.test(context.catalog_revision||''))
    (options as any).release_context={canonical_game_id:context.canonical_game_id,catalog_revision:context.catalog_revision,...(typeof context.source_id==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(context.source_id)?{source_id:context.source_id}:{})};
  if((options as any).release_context&&context?.client_domain==='gamedeck'&&/^[a-f0-9]{24}$/.test(context.execution_revision||''))
    Object.assign((options as any).release_context,{client_domain:'gamedeck',execution_revision:context.execution_revision});
  const pin=source?.source_identity;
  // This opaque value only constrains the server's own verified source; it never authorizes one.
  if(context?.source_id&&pin?.contract_version===1&&pin.state==='known'&&pin.published_source_id===context.source_id&&/^[a-f0-9]{64}$/.test(pin.configured_origin||''))
    (options as any).release_identity={contract_version:1,state:'known',configured_origin:pin.configured_origin,published_source_id:pin.published_source_id};
  return options;
}
const UNREACHED=()=>tr('Le catalogue en ligne ne répond pas. Réessayez dans quelques minutes.','The online catalog is not answering. Try again in a few minutes.');
/** An error as the player reads it: never a server's number, an address nor a trace — those stay in the diagnostics. What the online
 *  catalogue (or what stands before it) failed at is said in one sentence; any other keeps its own words, without its number. */
export function plainProblem(error:unknown):string {
  const raw=String((error as any)?.message||error||'').replace(/[ \t\r\n]+/g,' ').trim();
  if(!raw)return '';
  const code=Number(/\bHTTP(?: Error)?[ :]*(\d{3})\b/i.exec(raw)?.[1]||0),online=/catalogue en ligne|online catalog|GameSourceHub|Discovery|\/api\//i.test(raw);
  if(online&&(code===401||code===403||/GSH_PUBLIC_DISCOVERY/.test(raw)))return tr('Le catalogue en ligne refuse l’accès à cette console. Vérifiez son réglage dans Paramètres.','The online catalog refuses access to this console. Check its setting in Settings.');
  if(online&&(code>=500&&code!==503||code===408||/reverse proxy|\/api\/|https?:\/\//i.test(raw)))return UNREACHED();
  const said=raw.replace(/\s*\((?:[^()]*\b)?HTTP(?: Error)? ?\d{3}\b[^()]*\)/gi,'').replace(/\s*Trace ?: ?[a-f0-9]{8,64}\.?/i,'').replace(/^(?:Error: ?)?HTTP(?: Error)?[ :]*\d{3}\b[\s:.·-]*(?:[A-Za-z -]*$)?/i,'').replace(/ +([.,])/g,'$1').trim();
  if(said)return said;
  return code===401||code===403?tr('Le serveur refuse l’accès.','The server refuses access.'):code===404||code===410?tr('Ce fichier n’est plus sur le serveur.','This file is no longer on the server.'):tr('Le serveur ne répond pas. Réessayez dans quelques minutes.','The server is not answering. Try again in a few minutes.');
}
export const NOT_OFFERED='gsh-game-not-offered';
/** The refusal of a game GameSourceHub does not offer to GameDeck — mostly a console game, which is ROMDeck's —
 *  said in words; the trace stays, as a reference, for a report. */
export function notOfferedText(reply:any):string {
  const trace=/Trace ?: ([a-f0-9]{8,64})/.exec(String(reply?.error||''))?.[1];
  return tr(`Le catalogue en ligne ne propose pas ce jeu au Catalogue. S’il s’agit d’un jeu console, il s’installe avec ROMDeck.${trace?` (référence ${trace})`:''}`,`The online catalog does not offer this game to the Catalog. If it is a console game, it installs with ROMDeck.${trace?` (reference ${trace})`:''}`);
}
export function releaseListError(reply:any):string {
  if(reply?.ok===false&&reply?.code===NOT_OFFERED)return notOfferedText(reply);
  return reply?.ok===false&&!reply?.rpc_error ? plainProblem(reply.error||tr('Versions indisponibles · actualiser le choix','Versions unavailable · refresh the choice')) : '';
}
/** An empty list: says so when the card does hold releases that were set aside because they bear another title. */
export function emptyReleaseList(reply:any,fallback:string):string {
  const count=Number(reply?.set_aside||0),title=String(reply?.set_aside_titles?.[0]||'').slice(0,60);
  if(!(count>0))return fallback;
  return tr(`${count>1?`${count} versions écartées : elles portent`:'Version écartée : elle porte'} un autre titre que ce jeu${title?` (« ${title} »)`:''}`,`${count>1?`${count} versions set aside: they bear`:'Version set aside: it bears'} another title than this game${title?` (“${title}”)`:''}`);
}
export function blockedReleaseList(message:string):Error {
  return Object.assign(new Error(message),{releaseChoicesBlocked:true});
}
const SERVED=/^(?:pc:(?:steam|igdb):[1-9][0-9]{0,11}|pc:title:[a-f0-9]{16})$/;
/** A local entry that lists nothing installable does not hide what the service showing the card serves.
 *  Asks that service to join its versions to the entry; null when the card is not one of its own or it serves none. */
export async function servedReleases(card:any,call:(name:string,args:any[],label:string,timeoutMs:number)=>Promise<any>):Promise<{entry:any,choices:any}|null> {
  const id=String(card?.id||''),title=String(card?.title||'').trim();
  if(!SERVED.test(id)||!title)return null;
  const reply=await call('prepare_gsh_discovery_install',[id,title],'Préparation du jeu',45000);
  return reply?.ok&&reply.entry?.id&&reply.choices?.ok&&Array.isArray(reply.choices.items)&&reply.choices.items.length?{entry:reply.entry,choices:reply.choices}:null;
}
