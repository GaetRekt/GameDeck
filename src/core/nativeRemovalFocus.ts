import { findRenderedNativePrimary } from '../steamCatalogNativeDom';
import { focusLost, shownElement } from './focusReturn';
import { takeSteamFocus } from './steamFocus';
import { steamWindowInFront } from './steamWindowFront';
import { onCapture } from './inputBus';
import { tr } from './i18n';

/** One explicit uninstall may remove the Options opener after its dialog restored it. */
export function nativeRemovalFocus(anchor: HTMLElement | null): () => void {
  const primary=anchor?findRenderedNativePrimary(anchor):null;
  if(!primary)return ()=>{};
  const doc=primary.ownerDocument,href=doc.defaultView?.location.href;
  let used=false;
  return ()=>{
    if(used)return;used=true;
    let cancelled=false;
    const cancel=()=>{cancelled=true;};
    const off=onCapture(doc,['vgp_onbuttondown','keydown','pointerdown'],cancel,'nativeRemovalFocus');
    setTimeout(()=>{
      off();
      if(cancelled||doc.defaultView?.location.href!==href||!steamWindowInFront(doc)||!focusLost(doc)||!shownElement(primary))return;
      // The same native Play node is repurposed by the successful uninstall render.
      // Failed operations and a different page/overlay never receive this hand-off.
      if(primary.getAttribute('data-gamedeck-native-install')==='1')takeSteamFocus(primary,true);
    },300);
  };
}

export function nativeRemovalAction(anchor:HTMLElement|null,title:string,remove:()=>Promise<unknown>,confirm:(title:string,body:string,button:string)=>Promise<boolean>) {
  const restore=nativeRemovalFocus(anchor);
  return async()=>{
    if(await confirm(tr('Désinstaller','Uninstall'),tr(`Supprimer les fichiers de « ${title} » ? Le jeu reste dans la bibliothèque, prêt à être réinstallé.`,`Delete the files of “${title}”? The game stays in the library, ready to be installed again.`),tr('Désinstaller','Uninstall'))) {await remove();restore();}
  };
}
