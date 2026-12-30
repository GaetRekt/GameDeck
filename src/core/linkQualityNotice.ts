import { tr } from './i18n';
/** Bounded release-wide evidence. Never display raw reasons or removed URLs. */
export function linkQualityNotice(source:any):string {
  const quality=source?.link_quality,count=quality?.suppressedUriCount;
  if(quality?.contractVersion!==1||!Number.isInteger(count)||count<=0||count>1000)return '';
  return tr(`${count} lien${count>1?'s':''} retiré${count>1?'s':''} de cette version par le catalogue en ligne · vérification des fichiers toujours nécessaire.`,`${count} link${count>1?'s':''} removed from this version by the online catalog · file check still needed.`);
}
