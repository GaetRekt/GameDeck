import {releaseListError,withReleaseContext} from './releaseListContext';
import { tr } from './i18n';

/** One explicit base at a time, through the existing release/method/location dialogue. */
export async function installCommunityBase(base:any,actionRpc:any,dialogs:any,current:()=>boolean,launcherId:string){
 if(!/^[a-z0-9-]+$/.test(launcherId||'')||!base?.key||typeof base.key!=='string')throw Error(tr('Identité du jeu de base non résolue','Base game identity not resolved'));
 const identity=await actionRpc('resolve_community_launcher_base',[launcherId,base.key],tr('Vérification des sources du jeu de base','Checking the base game’s sources'),45000);
 if(!current())return {cancelled:true};
 if(!identity?.ok||!/^pc:(?:steam|igdb):[1-9][0-9]{0,11}$/.test(identity.canonical_game_id||''))throw Error(identity?.error||tr('Identité du jeu de base non résolue','Base game identity not resolved'));
 const prepared=await actionRpc('prepare_gsh_discovery_install',[identity.canonical_game_id,identity.name],tr('Préparation du jeu de base','Preparing the base game'),45000);
 if(!current())return {cancelled:true};
 if(!prepared?.ok||!prepared.entry?.id)throw Error(prepared?.error||tr('Jeu de base indisponible','Base game unavailable'));
 const game=prepared.entry;
 if(game.installed)return {alreadyInstalled:true};
 const choices=prepared.choices??await actionRpc('get_catalog_release_choices',[game.id],tr('Versions du jeu de base','Base game versions'),45000);
 if(!current())return {cancelled:true};
 if(releaseListError(choices))throw Error(releaseListError(choices));
 const sources=choices?.ok&&Array.isArray(choices.items)?choices.items:[];
 if(!sources.length)throw Error(tr('Aucune version PC disponible pour ce jeu de base','No PC version available for this base game'));
 const choice=await dialogs.openInstallDialog(String(game.title||base.name),sources,0,Number(game.store_appid||0),'',game,{chooseVersion:true});
 if(!current())return {cancelled:true};
 if(!choice){const reason=dialogs.takeInstallDialogError();if(reason)throw Error(reason);return {cancelled:true};}
 const picked=choice.source||sources[Math.max(0,Math.min(sources.length-1,Number(choice.sourceIndex||0)))];
 if(!picked?.id||!picked?.provider)throw Error(tr('Source du jeu de base invalide','Invalid base game source'));
 const options:any=withReleaseContext({},picked,choice.downloadOnly);
 if(choice.variantId)options.variant_id=String(choice.variantId);
 if(choice.installRoot&&!choice.isDefault)options.install_root=String(choice.installRoot);
 const result=await actionRpc('install_catalog',[game.id,picked.provider,picked.id,options],tr('Installation du jeu de base','Installing the base game'),1800000);
 if(!result?.ok&&!result?.queued)throw Error(result?.error||tr('Installation du jeu de base refusée','Base game install refused'));
 return {queued:!!result.queued,installed:!!result.ok&&!result.queued};
}
