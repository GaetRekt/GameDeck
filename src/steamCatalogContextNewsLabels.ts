import { steamLanguageLocale } from './core/steamLanguage';
import { tr } from './core/i18n';
/** The backend wrote « Annonces Steam » in every language, and a cached list keeps it. */
export function newsFeedLabel(feed:any):string{const f=String(feed||'').trim();return /^(annonces steam|steam announcements)$/i.test(f)?tr('Annonces Steam','Steam announcements'):f;}
export function newsLanguageLabel(item:any,requested:string):string{
  if(!item.language)return tr('Langue non précisée','Language not given');
  if(!item.language_fallback)return '';
  let name=item.language;
  try{name=new Intl.DisplayNames([steamLanguageLocale(requested)],{type:'language'}).of(steamLanguageLocale(item.language))||name;}catch{}
  return `${name.charAt(0).toUpperCase()+name.slice(1)}`+tr(' · traduction non fournie',' · no translation given');
}
