import {declaredSourceDate,declaredBonusLabel} from './core/releasePresentationEvidence';
import { hypervisorBadges } from './steamLikeHypervisor';
import { releaseLanguageLabel } from './core/releaseLanguageEvidence';
import { tr } from './core/i18n';
export function sourceDateKindLabel(s:any):string{return declaredSourceDate(s)?.label||'Date';}
/** The words that name a release's content, compared where they are read: one value for each, in the language of Steam. */
export const CONTENT_FULL=tr('Jeu complet','Full game'),CONTENT_UPDATE_ONLY=tr('Mise à jour uniquement','Update only'),CONTENT_UNSPECIFIED=tr('Non précisé','Not specified');
export function sourceDateValue(s:any):string{
  const declared=declaredSourceDate(s);if(declared)return declared.value;
  const values=[s?.published_at,s?.release_date,s?.upload_date,s?.hydra_date,s?.source_added_at,s?.updated_at]
    .map(value=>String(value??'').trim()).filter(Boolean);
  return values.find(value=>Number.isFinite(Date.parse(value)))||values[0]||'';
}
export function sourceDateTimestamp(s:any):number{
  const value=Date.parse(sourceDateValue(s));
  return Number.isFinite(value)?value:Number.NEGATIVE_INFINITY;
}
export function sourceDateLabel(s:any):string{
  const raw=sourceDateValue(s);if(!raw)return '';
  const d=new Date(raw);if(!Number.isFinite(d.getTime()))return raw.slice(0,32);
  try{return d.toLocaleDateString(tr('fr-FR','en-US'));}catch{return d.toISOString().slice(0,10);}
}
export function sourceSeeders(s:any):number|null{
  for(const value of [s?.seeders,s?.seeds,s?.num_seeds,s?.source_extra?.seeders]){
    const n=Number(value);if(value!==null&&value!==undefined&&Number.isFinite(n)&&n>=0)return Math.floor(n);
  }
  return null;
}
function languageFlag(value:any):string{
  const k=String(value||'').trim().toLowerCase();
  const flags:Record<string,string>={english:'🇬🇧',en:'🇬🇧',french:'🇫🇷',français:'🇫🇷',francais:'🇫🇷',fr:'🇫🇷',german:'🇩🇪',deutsch:'🇩🇪',de:'🇩🇪','spanish (spain)':'🇪🇸',spanish:'🇪🇸',español:'🇪🇸',espanol:'🇪🇸',es:'🇪🇸',italian:'🇮🇹',italiano:'🇮🇹',it:'🇮🇹','portuguese (brazil)':'🇧🇷','português (brasil)':'🇧🇷','portuguese (portugal)':'🇵🇹',portuguese:'🇵🇹',português:'🇵🇹',portugues:'🇵🇹',pt:'🇵🇹',russian:'🇷🇺',русский:'🇷🇺',ru:'🇷🇺',japanese:'🇯🇵','日本語':'🇯🇵',ja:'🇯🇵',korean:'🇰🇷','한국어':'🇰🇷',ko:'🇰🇷','chinese (simplified)':'🇨🇳','chinese (traditional)':'🇹🇼',chinese:'🇨🇳',中文:'🇨🇳',zh:'🇨🇳',polish:'🇵🇱',polski:'🇵🇱',pl:'🇵🇱',turkish:'🇹🇷',türkçe:'🇹🇷',tr:'🇹🇷',dutch:'🇳🇱',nederlands:'🇳🇱',nl:'🇳🇱',czech:'🇨🇿',čeština:'🇨🇿',cs:'🇨🇿',ukrainian:'🇺🇦',українська:'🇺🇦',uk:'🇺🇦',thai:'🇹🇭',vietnamese:'🇻🇳',finnish:'🇫🇮',swedish:'🇸🇪',norwegian:'🇳🇴',danish:'🇩🇰',arabic:'🇸🇦',hungarian:'🇭🇺',romanian:'🇷🇴',bulgarian:'🇧🇬',greek:'🇬🇷',hebrew:'🇮🇱',indonesian:'🇮🇩'};
  return flags[k]||'🌐';
}
export function sourceLanguageLabel(s:any):string{
  const declared=releaseLanguageLabel(s,name=>`${languageFlag(name)} ${name}`);if(declared!==null)return declared;
  const langs=(Array.isArray(s?.languages)?s.languages:[]).map((x:any)=>String(x||'').trim()).filter(Boolean);
  if(langs.length){const named=langs.slice(0,6).map((x:string)=>`${languageFlag(x)} ${x}`).join(', ')+(langs.length>6?` +${langs.length-6}`:'');const announced=Number(s?.catalog_language_count||0);return announced>langs.length?tr(`Catalogue : MULTI${announced} · Renseignées : ${named}`,`Catalog: MULTI${announced} · Listed: ${named}`):named;}
  const n=Number(s?.language_count||0);if(n>1||s?.multi_language)return `🌐 MULTI${n>1?n:''}`;return '';
}
export function sourceDlcLabel(s:any):string{const count=Number(s?.dlc_count||0);if(s?.all_dlcs)return count>0?tr(`DLC : tous (${count})`,`DLC: all (${count})`):tr('DLC : tous','DLC: all');if(count>0)return tr(`DLC : ${count}`,`DLC: ${count}`);if(s?.has_dlc)return tr('DLC : inclus','DLC: included');return '';}
export function sourceBonusLabel(s:any):string{return declaredBonusLabel(s);}
export function sourceContentLabel(s:any):string{
  const pkg=String(s?.package_type||'').trim().toLowerCase().replace(/-/g,'_');
  if(['full_game','standalone','game','base_game'].includes(pkg))return CONTENT_FULL;
  if(['update','hotfix','patch','delta'].includes(pkg))return CONTENT_UPDATE_ONLY;
  if(pkg==='dlc')return tr('DLC · jeu de base requis','DLC · base game required');
  if(pkg==='language_pack')return tr('Pack langue · jeu de base requis','Language pack · base game required');
  if(pkg==='bonus_content')return tr('Bonus · jeu de base requis','Bonus · base game required');
  if(pkg==='dependency')return tr('Dépendance · jeu de base requis','Dependency · base game required');
  const role=String(s?.content_role||'').trim().toLowerCase().replace(/_/g,'-');
  if(role==='modded-full-game')return tr('Jeu moddé complet','Full modded game');
  if(role==='official-collection')return tr('Collection officielle','Official collection');
  if(role==='dlc-bundle')return s?.requires_base_game===true?tr('Pack DLC · jeu de base requis','DLC pack · base game required'):tr('Pack DLC','DLC pack');
  if(role==='full-game-bundle')return tr('Jeu complet · bundle','Full game · bundle');
  if(['community-mod','mod','mod-only'].includes(role))return s?.requires_base_game===true?tr('Mod · jeu de base requis','Mod · base game required'):tr('Mod communautaire','Community mod');
  if(role==='auxiliary')return tr('Contenu auxiliaire','Auxiliary content');
  if(role==='composite')return tr('Compilation / composite','Compilation / composite');
  const value=String(s?.content_kind||'').trim().toLowerCase().replace(/_/g,'-');
  if(['full','full-game','game','complete','base-game','bundle'].includes(value))return CONTENT_FULL;
  if(['update','update-only','patch','patch-only','delta','hotfix'].includes(value))return CONTENT_UPDATE_ONLY;
  return CONTENT_UNSPECIFIED;
}
export function sourceFeatureLabels(s:any):string[]{
  const out:string[]=[];const content=sourceContentLabel(s);if(content!==CONTENT_UNSPECIFIED)out.push(tr('Contenu : ','Content: ')+content);
  if(typeof s?.coop==='boolean')out.push(tr(`Coop : ${s.coop?'Oui':'Non'}`,`Co-op: ${s.coop?'Yes':'No'}`));if(typeof s?.multiplayer==='boolean')out.push(tr(`Multi : ${s.multiplayer?'Oui':'Non'}`,`Multi: ${s.multiplayer?'Yes':'No'}`));if(s?.online_fix_available===true)out.push(tr('Jeu en ligne : correctif fourni','Online play: fix included'));
  if(s?.includes_base_game===true)out.push(tr('Jeu de base : inclus','Base game: included'));else if(s?.requires_base_game===true)out.push(tr('Jeu de base : requis','Base game: required'));
  const lang=sourceLanguageLabel(s);if(lang)out.push(tr('Langues : ','Languages: ')+lang);if(String(s?.release_store||'').trim())out.push(tr('Boutique : ','Store: ')+String(s.release_store));if(String(s?.emulator||'').trim())out.push(tr('Émulation : ','Emulation: ')+String(s.emulator));
  const dlc=sourceDlcLabel(s);if(dlc)out.push(dlc);const bonus=sourceBonusLabel(s);if(bonus)out.push(bonus);out.push(...hypervisorBadges(s).map(x=>tr('Variante : ','Variant: ')+x));return out;
}
