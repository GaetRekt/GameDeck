import { sourceReadinessRank } from '../steamLikeHypervisor';
import { sourceTransport } from '../steamLikeMetadata'; import { sourceSeeders } from '../steamLikeSourceTraits';
import { tr } from './i18n';

/** With several methods, GameDeck picks the one most likely to
 * finish by itself, so one A installs. Known causes first: no human step or dead link (CAPTCHA, broken: never picked),
 * then automatic before JIT before resolver, a torrent nobody seeds after the rest, fewer links GameSourceHub removed;
 * then the order GameDeck's backend already gives (hosters measured on the console, the source's own advice).
 * Nothing usable: no pick, and « Installer » asks for a method as an earlier version did. */
export function recommendedMethod(rows:any[]):any{
  const scored=(Array.isArray(rows)?rows:[]).map((row:any,i:number)=>{
    const seeders=sourceTransport(row)==='torrent'?sourceSeeders(row):null,removed=Number(row?.link_quality?.suppressedUriCount||0);
    return {row,i,rank:sourceReadinessRank(row),dry:seeders===0?1:0,removed:Number.isFinite(removed)?removed:0};
  }).filter((x:any)=>x.rank<90&&String(x.row?.id||''));
  scored.sort((a:any,b:any)=>a.rank-b.rank||a.dry-b.dry||a.removed-b.removed||a.i-b.i);
  return scored[0]?.row;
}
/** What the summary says of the method GameDeck chose; '' for a method the person chose. */
export function recommendedNote(selected:any,rows:any[]):string{
  if(!selected||(rows||[]).length<2||recommendedMethod(rows)?.id!==selected.id)return '';
  return tr('conseillée par le Catalogue','advised by the Catalog');   // on the chosen method's own line: no line more
}
