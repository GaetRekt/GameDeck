import { confirmAction } from './controllerUx';
import { applyArtwork } from './steamCatalogArtwork';
import { nameMayBePatched } from './steamCatalogPresentationRepair';
import { linuxRulezRepairMenuItem } from './steamCatalogLinuxRulez';
import { gameRunning } from './core/gameActivity';
import { sanitizeFrontendError } from './core/frontendError';
import { programChoiceMenuItem } from './steamCatalogProgramChoice';
import { tr, said } from './core/i18n';

/** Repairs stay explicit and scoped to this game; background sync preserves custom images. */
export function gameRepairMenuItems(args:any,sources:any[]) {
  const items:any[]=[],linux=linuxRulezRepairMenuItem(args,sources);
  if(linux)items.push(linux);
  const {g,setBusy,setMsg}=args,appId=Number(g?.steam_appid||0);
  const program=programChoiceMenuItem(g,setMsg,args.anchor);if(program)items.push(program);   // Before the Steam checks — it does not need the shortcut
  if(!g?.id||g.steam_native_link||g.adopted_shortcut||g.adopted_external||!Number.isSafeInteger(appId)||appId<0x80000000||appId>0xffffffff)return items;
  let running=false;
  items.push({id:'steam-capsule',label:tr('Restaurer la vignette Steam…','Restore the Steam capsule…'),onSelected:async()=>{
    if(running)return;running=true;
    try{
      if(gameRunning()){setMsg(said.warn(tr('Quitte le jeu avant de restaurer sa vignette.','Quit the game before restoring its capsule.')));return;}
      if(!await confirmAction(tr('Restaurer la vignette Steam','Restore the Steam capsule'),tr(`Remplacer uniquement l’image paysage de « ${String(g.title||'ce jeu')} » ? La capsule Steam avec titre est privilégiée. Le portrait, le fond et le logo sont conservés. Une image paysage personnalisée sera remplacée.`,`Replace only the landscape image of “${String(g.title||'this game')}”? The Steam capsule with the title is preferred. The portrait, the background and the logo are kept. A custom landscape image is replaced.`), tr('Restaurer','Restore')))return;
      const owned=await nameMayBePatched(g,appId);
      if(gameRunning()||!owned){setMsg(said.error(tr('Raccourci du Catalogue non confirmé ou jeu en cours · aucune image modifiée.','Catalog shortcut not confirmed or game running · no image changed.')));return;}
      setBusy(tr('Vignette Steam…','Steam capsule…'));setMsg(tr('Chargement de la vignette…','Loading the capsule…'));
      const r=await applyArtwork(appId,g,true,['header']);
      setMsg(r?.ok&&r.applied===1?said.ok(tr('Vignette Steam restaurée','Steam capsule restored')):r?.deferred?said.warn(tr('Restauration différée · réessayer une fois du Catalogue prêt','Restore postponed · try again once Catalog is ready')):said.error(tr('Vignette indisponible · réessayer plus tard','Capsule unavailable · try again later')));
    }catch(error){setMsg(said.error(sanitizeFrontendError(error)));}
    finally{setBusy('');running=false;}
  }});
  return items;
}
