/** The style and the words of the game's heading above Steam's Play row (steamCatalogNativeHeading.tsx), the words in
 * the language of Steam. Apart so that the heading keeps its size. */
import {tr} from './core/i18n';
import { gx } from './core/gdLook';
export const HEADING_CSS=`@media(max-width:1000px){.gd-native-heading-brand{display:none}}.gd-native-game-heading>span[hidden]{display:none}.gd-native-game-heading[data-gd-native-title-present]{top:-36px}.gd-native-game-heading[data-gd-native-title-present]>small{padding:2px 8px;border:0;border-radius:6px;background:color-mix(in srgb,${gx.shade} 55%,transparent);color:${gx.text}}.gd-native-game-heading>span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.gd-native-game-heading>small{flex:0 0 auto;display:inline-flex;align-items:center;gap:7px;font-size:calc(16px * var(--cx-text-scale, 1));line-height:1.25;padding:4px 0 4px 12px;border-left:1px solid currentColor;font-weight:500;letter-spacing:0;font-variant-numeric:tabular-nums;text-shadow:none}.gd-native-game-heading>small:before{content:"";width:5px;height:5px;border-radius:50%;background:${gx.accent}}`;
// An installed game's page only shows this pill above Play; an edition whose
// multiplayer signs in to Epic says it here.
// « steam » — an Online-Fix edition whose files hold no fix; the game asks for Steam.
const epicNote=(account?:string)=>account==='epic'?tr(' · multijoueur par une connexion Epic',' · multiplayer through an Epic sign-in'):account==='steam'?tr(' · édition sans correctif : le jeu demande Steam',' · edition without its fix: the game asks for Steam'):'';
/** « Version 21092026 » is a date — « Version du  » (DDMMYYYY or YYYYMMDD). */
export function versionDate(version?:string):string{
  const v=String(version||'').trim(),a=/^(\d{2})(\d{2})(\d{4})$/.exec(v),b=/^((?:19|20)\d{2})(\d{2})(\d{2})$/.exec(v);
  const [y,m,d]=b?[+b[1],+b[2],+b[3]]:a?[+a[3],+a[2],+a[1]]:[0,0,0],at=new Date(Date.UTC(y,m-1,d,12));
  return y>=1990&&y<=2100&&at.getUTCMonth()===m-1&&at.getUTCDate()===d?at.toLocaleDateString(tr('fr-FR','en-GB'),{timeZone:'UTC'}):'';
}
/** A build that is no date is not shown on the page (« Version 461.691 », « Version 296.5968.49… ») — it stays
 * in what a screen reader says. `brand` is hidden under 1000 px only when something follows it. */
const versionWords=(version?:string)=>{const date=versionDate(version);return date?tr(`Version du ${date}`,`Version of ${date}`):'';};
export const headingVersion=(version?:string,account?:string)=>{const rest=[versionWords(version),epicNote(account).replace(/^ · /,'')].filter(Boolean).join(' · ');
  return {aria:tr(`Version installée ${version||'inconnue'}`,`Installed version ${version||'unknown'}`)+epicNote(account),text:tr('Catalogue','Catalog')+(rest?' · '+rest:''),brand:rest?tr('Catalogue','Catalog')+' · ':tr('Catalogue','Catalog'),rest};};
