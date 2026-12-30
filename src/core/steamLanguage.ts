const ISO:Record<string,string>={fr:'french',en:'english',de:'german',es:'spanish',it:'italian',pt:'portuguese',ru:'russian',uk:'ukrainian',pl:'polish',cs:'czech',hu:'hungarian',ro:'romanian',bg:'bulgarian',el:'greek',tr:'turkish',ar:'arabic',th:'thai',vi:'vietnamese',id:'indonesian',fi:'finnish',sv:'swedish',no:'norwegian',da:'danish',nl:'dutch',ja:'japanese',ko:'koreana',zh:'schinese'};
export function normalizeSteamLanguage(raw:any):string{
  const value=String(raw||'').trim().toLowerCase().replace('_','-');
  if(Object.values(ISO).includes(value)||['brazilian','latam','tchinese'].includes(value))return value;
  if(value==='pt-br')return 'brazilian';if(value==='zh-tw'||value==='zh-hant')return 'tchinese';
  return ISO[value.split('-')[0]]||'english';
}
export function steamLanguageLocale(language:string):string{
  const special:Record<string,string>={brazilian:'pt-BR',latam:'es-419',schinese:'zh-CN',tchinese:'zh-TW'};
  return special[language]||Object.keys(ISO).find(code=>ISO[code]===language)||'en';
}
export async function readSteamLanguage():Promise<string>{
  const w=globalThis as any,fallback=()=>normalizeSteamLanguage(w.document?.documentElement?.lang||w.navigator?.language);
  let timer:ReturnType<typeof setTimeout>|undefined;
  try{return normalizeSteamLanguage(await Promise.race([Promise.resolve().then(()=>w.SteamClient?.Settings?.GetCurrentLanguage?.()).then(value=>value||fallback()),new Promise(resolve=>{timer=setTimeout(()=>resolve(fallback()),1500);})]));}
  catch{return fallback();}finally{if(timer)clearTimeout(timer);}
}
/** The client's locale known at once — the page's own language — for a date drawn without a hook.
 * Measured on a console: with a French client, `toLocaleString` alone gives « 12:08:19 AM ». */
export function pageLocale(w:any=globalThis):string|undefined{
  const raw=w?.document?.documentElement?.lang||w?.navigator?.language;
  return raw?steamLanguageLocale(normalizeSteamLanguage(raw)):undefined;
}
/** A time given in seconds as the client's language writes it; '' when there is none. */
export function localDateTime(seconds:any,dateOnly=false,locale=pageLocale()):string{
  const date=new Date(Number(seconds||0)*1000);
  if(!(Number(seconds)>0)||!Number.isFinite(date.getTime()))return '';
  return dateOnly?date.toLocaleDateString(locale):date.toLocaleString(locale);
}
/** The country of the console's Steam store (`SteamClient.User.GetIPCountry`, read once per session, as NovaHome reads it),
 * else the region of the page's locale (« fr-FR » → FR), else '' (the backend then says France): the prices and the
 * promotions of a game's sheet are the ones the player's own store shows, the same as Découvrir's. */
let storeCountryRead:Promise<string>|null=null;
/** The console's store once read, '' before. */
export const storeCountryKnown=()=>storeCountry;
let storeCountry='';
export function readStoreCountry(w:any=globalThis):Promise<string>{
  if(storeCountryRead)return storeCountryRead;
  const region=()=>{const m=/^[a-z]{2,3}[-_]([A-Za-z]{2})\b/.exec(String(w?.navigator?.language||w?.document?.documentElement?.lang||''));return m?m[1].toUpperCase():'';};
  storeCountryRead=(async()=>{let timer:ReturnType<typeof setTimeout>|undefined;
    try{const c=String(await Promise.race([Promise.resolve().then(()=>w?.SteamClient?.User?.GetIPCountry?.()),new Promise(resolve=>{timer=setTimeout(()=>resolve(''),1500);})])||'').trim().toUpperCase();return /^[A-Z]{2}$/.test(c)?c:region();}
    catch{return region();}finally{if(timer)clearTimeout(timer);}})();
  void storeCountryRead.then((c)=>{storeCountry=c;});
  return storeCountryRead;
}
