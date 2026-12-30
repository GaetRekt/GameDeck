import { tr } from './i18n';
/** Entry hosts and source declarations never certify the final downloaded file. */
const cleanHost=(value:any)=>typeof value==='string'&&/^[a-z0-9.-]{1,253}$/i.test(value)?value:'';
export const sourceDisplayLabel=(value:any)=>typeof value==='string'?value.replace(/[\x00-\x1f\x7f]/g,' ').replace(/https?:\/\/\S+/gi,tr('[lien]','[link]')).trim().slice(0,96):'';
export function sourceNeedsResolution(source:any):boolean{
  return (Array.isArray(source?.download_uris)?source.download_uris:[]).some((u:any)=>u?.hosting?.requiresResolution===true);
}
export function sourceHostingRows(source:any):string[]{
  const uris=(Array.isArray(source?.download_uris)?source.download_uris:[]).filter((u:any)=>u&&typeof u==='object'&&(u.displayLabel||u.hosting&&typeof u.hosting==='object'));
  const rows=uris.slice(0,64).map((u:any)=>{
    const h=u.hosting||{},entry=cleanHost(h.entryHost)||tr('Entrée inconnue','Unknown entry'),announced=cleanHost(h.declaredHoster),destination=cleanHost(h.destinationHost);
    const target=h.requiresResolution===true?tr('destination obtenue au lancement','destination fetched at start'):destination||tr('destination inconnue','unknown destination');
    const claim=announced?tr(' · annoncé : ',' · announced: ')+announced:'';
    const proof=h.fileEquivalenceVerified===true?tr('équivalence déclarée par la source','equivalence declared by the source'):tr('identité des fichiers non vérifiée','file identity not checked');
    const label=sourceDisplayLabel(u.displayLabel);
    return (label?label+' : ':'')+entry+' → '+target+claim+' · '+proof;
  });
  if(uris.length>64)rows.push(((uris.length-64)+' '+((uris.length-64)>1?tr('autres liens','other links'):tr('autre lien','other link')))+tr(' · détails limités à 64 candidats',' · details limited to 64 candidates'));
  return rows;
}
export function sourceHostingLabel(source:any):string{
  const rows=sourceHostingRows(source);
  return rows.slice(0,4).join(' ; ')+(rows.length>4?' ; +'+((rows.length-4)+' '+((rows.length-4)>1?tr('autres liens','other links'):tr('autre lien','other link'))):'');
}
