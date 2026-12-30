import {Navigation} from '@decky/ui';
import {openDiscoverySuggestion} from './core/storeDiscoveryEntry';
import {confirmAction} from './controllerModals';
import { tr } from './core/i18n';

/** Open the verified installed shortcut, never launch or use the canonical Store appid. */
export function openDownloadGame(item:any):boolean{
  const id=Number(item.steam_appid||0);
  if(Number.isSafeInteger(id)&&id>0&&id<=0xffffffff){
    try{Navigation.Navigate('/library/app/'+id);(Navigation as any).CloseSideMenus?.();return true;}catch{}
  }
  if(item.catalog_id&&openDiscoverySuggestion({...item,id:item.catalog_id,installed:true,update_available:item.kind==='update'}))return true;
  void confirmAction(tr('Installation terminée','Install complete'),[item.title,item.origin_source,item.version?tr('Version ','Version ')+item.version:''].filter(Boolean).join(' · '),tr('Fermer','Close'));
  return false;
}
