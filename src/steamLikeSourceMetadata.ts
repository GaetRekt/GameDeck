import {declaredVersionLabel} from './core/releasePresentationEvidence';
import {sourceNeedsResolution} from './core/sourceHostingFacts';
import { sameVersionLabel } from './steamLikeVersion';
import { sourceHosts, sourceTransport, transportLabel } from './steamLikeSourceTransport'; import { gib } from './core/sizeUnits';
import { CONTENT_UNSPECIFIED, sourceContentLabel, sourceDateKindLabel, sourceDateLabel, sourceDlcLabel, sourceFeatureLabels, sourceLanguageLabel, sourceSeeders } from './steamLikeSourceTraits';
import { tr } from './core/i18n';
import { readableProviderName, readableSourceName } from './steamLikeSourceIdentity';
import { releaseVariant } from './steamLikeHypervisor';

export * from './steamLikeSourceTransport'; export { gib };   // Gib lives in core/sizeUnits (the console's language)
export * from './steamLikeSourceTraits';
export * from './steamLikeSourceIdentity';

export function sourceVersionLabel(value:any,source?:any):string {
  const original=String(value||'').trim(),raw=declaredVersionLabel(source,original)||original;return raw?(/^\d/.test(raw)?'v'+raw:raw):tr('Inconnue','Unknown');
}

export function editionLabel(s:any,steamVersion=''):string{
  const parts=[String(s?.method_label||transportLabel(s)||tr('À déterminer','To determine')),readableSourceName(s)];
  if(s?.release_store&&String(s.release_store).toLowerCase()!==String(s?.origin_source||'').toLowerCase())parts.push(String(s.release_store));
  if(s?.release_group)parts.push(String(s.release_group));if(s?.version)parts.push(`v${s.version}`);else parts.push(tr('Version inconnue','Unknown version'));
  const size=gib(s?.size_bytes);if(size)parts.push(size);const date=sourceDateLabel(s);if(date)parts.push(date);
  const seeders=sourceTransport(s)==='torrent'?sourceSeeders(s):null;if(seeders!==null)parts.push(`${seeders} seeder${seeders===1?'':'s'}`);
  const same=sameVersionLabel(s?.version,steamVersion);if(same)parts.push(same);parts.push(...sourceFeatureLabels(s));return parts.join(' · ');
}

export type SourceFact = { key:string; label:string; value:string };
export function sourceMethodTitle(s:any):string{
  const t=sourceTransport(s);
  if(t==='torrent')return 'Torrent · qBittorrent';
  if(t==='direct')return `Direct · ${sourceHosts(s).slice(0,1).join('') || 'aria2c'}${sourceNeedsResolution(s)?tr(' · lien obtenu au lancement',' · link fetched at start'):''}`;
  if(t==='local')return 'Local';
  return tr('Méthode inconnue','Unknown method');
}
/** What a release declares of playing online: a declaration of the release, never a verified session. */
export function onlinePlayLabel(s:any):string{
  const p=s?.online_play;if(!p||typeof p.declared!=='boolean')return '';
  const v=p.online_version,late=v&&v.behind===true?tr(` · en retard : le jeu en ligne attend ${v.expected}`,` · behind: online play expects ${v.expected}`):'';  // e.g. Witch It
  return (p.declared?tr('Déclaré · ','Declared · ')+(p.network_fix==='online_fix'?tr('correctif pour jouer en ligne','patch to play online'):p.network_fix==='lan_fix'?tr('correctif LAN','LAN patch'):tr('annoncé par la version','announced by the version')):tr('Non déclaré par cette version','Not declared by this version'))+late;
}
export function sourceFactRows(s:any,steamVersion=''):SourceFact[]{
  const rows:SourceFact[]=[];const add=(key:string,label:string,value:any)=>{const v=String(value||'').trim();if(v)rows.push({key,label,value:v});};
  const version=sourceVersionLabel(s?.version,s);
  const dlc=sourceDlcLabel(s).replace(/^DLC\s*:\s*/i,'');const yes=tr('Oui','Yes'),no=tr('Non','No');
  add('source','Source',readableProviderName(s));add('variant',tr('Variante','Variant'),releaseVariant(s)==='hypervisor'?'Hypervisor':releaseVariant(s)==='standard'?'Standard':'');add('version','Version',version);add('date',sourceDateKindLabel(s),sourceDateLabel(s));
  if(s?.version_display?.label&&s.version_display.label!==s.version)add('version_raw',tr('Libellé brut de la source','Raw label of the source'),s.version);
  add('content',tr('Contenu','Content'),sourceContentLabel(s)!==CONTENT_UNSPECIFIED?sourceContentLabel(s):'');add('languages',tr('Langues','Languages'),sourceLanguageLabel(s));
  add('size',tr('Taille','Size'),s?.size_meaning==='minimum_selective_repack_size'&&s?.size_bytes?tr('à partir de ','from ')+gib(s.size_bytes):gib(s?.size_bytes||s?.size_full_bytes));
  const obs=Array.isArray(s?.client_observations)?s.client_observations:[];  // players' reports (GSH 0.1.434–438), not verified
  add('reported',tr('Signalé par des joueurs','Reported by players'),[obs.includes('payload_incomplete')&&tr('version incomplète','incomplete version'),obs.includes('online_version_mismatch')&&tr('version en ligne différente','different online version'),obs.includes('declared_version_contradicted')&&tr('version annoncée contredite','announced version contradicted')].filter(Boolean).join(', '));add('release','Release',s?.release_store);
  // coop/multi are the game's modes, copied on all its
  // releases; whether this release is declared playable online is its own line.
  if(typeof s?.coop==='boolean')add('coop',tr('Coop (jeu)','Co-op (game)'),s.coop?yes:no);
  if(typeof s?.multiplayer==='boolean')add('multiplayer',tr('Multi (jeu)','Multi (game)'),s.multiplayer?yes:no);
  add('online',tr('En ligne (cette version)','Online (this version)'),onlinePlayLabel(s));
  if(s?.online_fix_available===true&&s?.online_play?.network_fix!=='online_fix')add('onlinefix',tr('Correctif pour jouer en ligne','Patch to play online'),tr('Disponible','Available'));
  add('dlc','DLC',dlc);
  const same=sameVersionLabel(s?.version,steamVersion);if(same)add('steam','Steam',same);
  return rows;
}
