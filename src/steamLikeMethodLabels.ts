import { sourceHosts } from './steamLikeSourceTransport';
import { tr } from './core/i18n';
const safeLabel=(value:any)=>String(value||'').replace(/[\x00-\x1f\x7f]/g,' ').replace(/https?:\/\/\S+/gi,tr('[lien]','[link]')).replace(/\bfull_game\b/gi,tr('Jeu complet','Full game')).replace(/\bresolver\b/gi,tr('Lien obtenu au lancement','Link fetched at start')).replace(/^game$/i,tr('Jeu','Game')).replace(/^update$/i,tr('Mise à jour','Update')).trim().slice(0,140);
function transportName(value:string):string{
  const text=value.toLowerCase();
  if(/^(direct|téléchargement direct|direct download|https?(?: \/ direct)?|aria2c?)$/.test(text))return 'direct';
  if(/^(torrent|magnet|qbittorrent)$/.test(text))return 'torrent';
  return text==='local'?'local':'';
}
/** Preserve choice ordinals, public hosts and pending resolution without duplicating them. */
export function methodCardTitle(v:any,base:string):string{
  const pending=v?.requires_resolved_file_listing===true;
  const heading=pending?(v?.gsh_method_id==='torrent'?tr('Torrent obtenu au lancement','Torrent fetched at start'):tr('Lien obtenu au lancement','Link fetched at start')):base;
  const hosts=sourceHosts(v).slice(0,3),fallback=String(v?.method_label||'').split(' · ')[1];
  const parts=[...hosts,...(!hosts.length&&fallback?[fallback]:[]),...safeLabel(v?.displayLabel).split(/\s*·\s*/)];
  const seen=new Set<string>([heading.toLowerCase()]),details:string[]=[];
  for(const raw of parts){
    const part=safeLabel(raw);if(!part)continue;
    const transport=transportName(part);
    if(transport&&(pending||transport===transportName(base)))continue;
    if(pending&&/^(destination (?:obtenue au lancement|à résoudre)|destination (?:fetched at start|to resolve))$/i.test(part))continue;
    const key=(sourceHosts({method_hosts:[part]})[0]||part).toLowerCase();
    if(seen.has(key))continue;seen.add(key);details.push(part);
  }
  return details.length?`${heading} · ${details.join(' · ').slice(0,140)}`:heading;
}
export function methodFilesLabel(v:any):string{if(v?.requires_resolved_file_listing===true)return tr('Fichiers à déterminer','Files to determine');const n=Number(v?.method_file_count||1);return n>1?`${n} volumes`:tr('1 fichier','1 file');}
/** The two failures of a method lookup, said in the install window (steamLikeInstallVariants.ts). */
export const METHOD_LOOKUP_TEXT={none:tr('Aucune méthode automatisable n’a pu être chargée pour cette version.','No automatable method could be loaded for this version.'),failed:tr('Chargement des méthodes impossible · vérifier la source puis réessayer.','Could not load the methods · check the source, then try again.')};
