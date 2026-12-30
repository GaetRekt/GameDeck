/** The way to the upkeep of GameDeck's shortcuts in Steam (steamCatalogUpkeep: the orphans, the links given back, « Alléger »):
 * a chunk of its own, loaded when a pass starts instead of with Steam. A chunk that does not load is said; nothing is touched. */
import { tr } from './core/i18n';
import type * as Upkeep from './steamCatalogUpkeep';

/** The long pass that runs, kept here: the screens ask it at every render, chunk loaded or not. */
export const bulk={epoch:0,kind:''};
export function cancelSteamCatalogBulkOperation(){if(!bulk.kind)return false;bulk.epoch++;return true;}
export function steamCatalogBulkOperation(){return bulk.kind;}

async function opened<T>(run:(m:typeof Upkeep)=>Promise<T>){
  let module:typeof Upkeep;
  try{module=await import('./steamCatalogUpkeep');}
  catch{return {ok:false as const,removed:0,skipped:0,linked:0,error:tr('L’entretien des raccourcis Steam n’a pas pu s’ouvrir · réessayer','The upkeep of the Steam shortcuts could not open · try again')};}
  return run(module);
}
export const cleanupLegacyGameDeckShortcuts=(...a:Parameters<typeof Upkeep.cleanupLegacyGameDeckShortcuts>):Promise<any>=>opened((m)=>m.cleanupLegacyGameDeckShortcuts(...a));
export const relinkCatalogShortcuts=(...a:Parameters<typeof Upkeep.relinkCatalogShortcuts>):Promise<any>=>opened((m)=>m.relinkCatalogShortcuts(...a));
export const cleanupCatalogPlaceholders=(...a:Parameters<typeof Upkeep.cleanupCatalogPlaceholders>):Promise<any>=>opened((m)=>m.cleanupCatalogPlaceholders(...a));
