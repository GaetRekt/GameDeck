import { tr } from './i18n';
/** Source declarations describe a release, never the contents of installed files. */
type LanguageEvidence = {
  namedLanguages:string[]; namedLanguageCount:number; declaredLanguageCount:number|null;
  declaredCountProvenance:string|null; catalogLanguageCount:number|null;
  languageLabels:string[]; systemRequirements:string[];
};
const texts=(value:any,limit=64):string[]=>Array.isArray(value)?Array.from(new Set(value.slice(0,limit).filter((x:any)=>typeof x==='string'&&x.length<=256&&!/[\x00-\x1f\x7f]/.test(x)).map((x:string)=>x.trim()).filter(Boolean))):[];
const count=(value:any):number|null=>typeof value==='number'&&Number.isInteger(value)&&value>=1&&value<=200?value:null;
export function releaseLanguageEvidence(source:any):LanguageEvidence|null {
  if(source?.language_evidence===null||source?.language_evidence===undefined)return null;
  const raw=source.language_evidence;
  const e=raw&&typeof raw==='object'&&!Array.isArray(raw)&&raw.scope==='release'&&raw.provenance==='source_metadata'&&raw.verified===false?raw:{};
  const names=texts(e.namedLanguages);
  return {namedLanguages:names,namedLanguageCount:names.length,declaredLanguageCount:count(e.declaredLanguageCount),
    declaredCountProvenance:typeof e.declaredCountProvenance==='string'?e.declaredCountProvenance:null,
    catalogLanguageCount:count(e.catalogLanguageCount),languageLabels:texts(e.languageLabels),systemRequirements:texts(e.systemRequirements,32)};
}
export function releaseLanguageLabel(source:any,format:(name:string)=>string):string|null {
  const e=releaseLanguageEvidence(source);if(!e)return null;
  const names=e.namedLanguages.slice(0,6).map(format).join(', ')+(e.namedLanguageCount>6?` +${e.namedLanguageCount-6}`:'');
  const declared=e.declaredLanguageCount===null?'':tr(`MULTI${e.declaredLanguageCount} annoncé`,`MULTI${e.declaredLanguageCount} announced`);
  // Only what the source said: an announced count without names is shown without an « Inconnues » filler.
  return names||declared?[declared,names,tr('livraison non vérifiée','delivery not checked')].filter(Boolean).join(' · '):tr('Inconnues · livraison non vérifiée','Unknown · delivery not checked');
}
export function releaseRequirementLabel(source:any):string {
  return releaseLanguageEvidence(source)?.systemRequirements.join(' · ')||'';
}
export function releaseLanguageRows(source:any):Array<[string,string]>|null {
  const e=releaseLanguageEvidence(source);if(!e)return null;
  const provenance:Record<string,string>={catalogue_field:tr('Champ catalogue','Catalog field'),source_multi_label:tr('Marqueur MULTI de la source','Source’s MULTI marker'),title_multi_tag:tr('Marqueur MULTI du titre','Title’s MULTI marker')};
  return [
    [tr('Langues nommées','Named languages'),e.namedLanguages.join(', ')||tr('Inconnues','Unknown')],
    [tr('Nombre de langues nommées','Number of named languages'),String(e.namedLanguageCount)],
    [tr('Nombre annoncé par la source','Number announced by the source'),e.declaredLanguageCount===null?tr('Inconnu','Unknown'):String(e.declaredLanguageCount)],
    [tr('Provenance du nombre annoncé','Origin of the announced number'),provenance[e.declaredCountProvenance||'']||tr('Non renseignée','Not given')],
    [tr('Compte catalogue brut (provenance)','Raw catalog count (origin)'),e.catalogLanguageCount===null?tr('Inconnu','Unknown'):String(e.catalogLanguageCount)],
    [tr('Libellés de langue de la source','Source’s language labels'),e.languageLabels.join(', ')||tr('Non renseignés','Not given')],
    [tr('Langues réellement livrées','Languages actually delivered'),tr('Inconnues · fichiers non vérifiés','Unknown · files not checked')],
    [tr('Exigences système déclarées','Declared system requirements'),e.systemRequirements.join(' · ')||tr('Non renseignées','Not given')],
    [tr('Preuve de langues','Language evidence'),tr('Métadonnées source · version · non vérifiées','Source metadata · version · not checked')],
  ];
}
