import { tr } from './core/i18n';
export function sourceCapabilityBadges(sources:any[]):string[]{
  const rows=(sources||[]).filter(Boolean);if(!rows.length)return [];
  const consensus=(key:string):boolean|null=>{if(!rows.every((x:any)=>typeof x?.[key]==='boolean'))return null;const first=!!rows[0]?.[key];return rows.every((x:any)=>!!x?.[key]===first)?first:null;};
  const coop=consensus('coop'),multi=consensus('multiplayer');const out:string[]=[];if(rows.some((x:any)=>String(x?.release_variant||'').toLowerCase()==='hypervisor'||x?.hypervisor_required===true))out.push('HYPERVISOR');if(coop===true&&multi===true)out.push('COOP + MULTI');else{if(coop===true)out.push('COOP');if(multi===true)out.push('MULTI');if(coop===false&&multi===false)out.push('SOLO');}
  if(!out.length&&rows.some((x:any)=>typeof x?.coop==='boolean'||typeof x?.multiplayer==='boolean'))out.push('MODE ?');return out;
}
export function triStateLabel(v:any):string{return typeof v==='boolean'?(v?tr('Oui','Yes'):tr('Non','No')):tr('Inconnu','Unknown');}
function normalizeSourceName(raw:any):string{
  const v=String(raw||'').trim();if(!v||/^\d+$/.test(v))return '';
  const low=v.toLowerCase();
  if(['source','unknown'].includes(low))return '';
  if(low==='manifest'||low==='gamesourcehub'||low==='gsh')return tr('Catalogue en ligne','Online catalog');
  if(low.startsWith('splitdeck'))return 'SplitDeck';   // « splitdeck-free-network », the free games SplitDeck's catalogue adds
  if(low.includes('steamrip'))return 'SteamRIP';
  if(low.includes('linuxrulez'))return 'LinuxRuleZ';
  if(low.includes('fitgirl'))return 'FitGirl';
  if(low.includes('dodi'))return 'DODI';
  if(low.includes('online')&&low.includes('fix'))return 'Online-Fix';
  if(low.includes('gog')&&(low.includes('reviv')||low.includes('games')))return 'GOG Revived';
  if(low==='gog'||low.startsWith('gog '))return 'GOG';
  return v;
}
export function readableProviderName(s:any):string{
  for(const raw of [s?.origin_source,s?.provider,s?.release_store]){const name=normalizeSourceName(raw);if(name)return name;}
  return tr('Catalogue','Catalog');
}
export function readableSourceName(s:any):string{
  for(const raw of [s?.origin_source,s?.release_store,s?.provider]){const name=normalizeSourceName(raw);if(name)return name;}
  return tr('Catalogue','Catalog');
}
export function sourceMetadataState(s:any):string{
  if(String(s?.kind||'').toLowerCase()==='gsh-index')return tr('Index GameSource · méthode chargée à la demande','GameSource index · method loaded on demand');
  if(String(s?.kind||'').toLowerCase()==='metadata')return tr('Lien incomplet / manuel','Incomplete / manual link');const missing:string[]=[];
  if(!String(s?.version||'').trim())missing.push('version');if(!(Number(s?.size_bytes||0)>0))missing.push(tr('taille','size'));if(typeof s?.coop!=='boolean')missing.push('coop');if(typeof s?.multiplayer!=='boolean')missing.push('multi');
  return missing.length?tr(`Métadonnées partielles (${missing.join(', ')})`,`Partial metadata (${missing.join(', ')})`):tr('Informations principales renseignées','Main information filled in');
}
