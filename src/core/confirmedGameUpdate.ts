import { tr } from './i18n';
/** Keep source changes, unknown versions and downgrades separate, explicit decisions. */
export async function confirmedGameUpdate(call:(options:any)=>Promise<any>,initial:any,confirm:(title:string,text:string,label:string)=>Promise<boolean>){
  let options={...initial};
  const handled=new Set<string>();
  for(let attempt=0;attempt<5;attempt++){
    const result=await call(options),reason=String(result?.requires_confirmation||'');
    const flag=({source_change:'allow_source_change',unknown_local:'allow_unknown_local',non_newer:'allow_non_newer',uncomparable:'allow_non_newer'} as Record<string,string>)[reason];
    if(result?.ok||!flag||handled.has(flag))return result;
    const title=reason==='source_change'?tr('Confirmer le changement de source','Confirm the source change'):reason==='unknown_local'?tr('Version inconnue','Unknown version'):tr('Confirmer cette version','Confirm this version');
    if(!await confirm(title,String(result?.error||tr('Appliquer cette version dans le dossier du jeu ?','Apply this version in the game folder?')),tr('Appliquer','Apply')))return {ok:false,cancelled:true};
    handled.add(flag);options={...options,[flag]:true};
  }
  return {ok:false,error:tr('La confirmation a changé. Actualiser les versions avant de réessayer.','The confirmation changed. Refresh the versions before trying again.')};
}
