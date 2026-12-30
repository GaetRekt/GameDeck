import { confirmAction } from './controllerUx';
import { refreshCatalogCache, rpc, safeRpc } from './steamCatalogState';
import { readableSourceName } from './steamLike';
import { sanitizeFrontendError } from './core/frontendError';
import { tr, said } from './core/i18n';

export function linuxRulezRepairMenuItem(args:any, sources:any[]) {
  const { g, setG, setBusy, setMsg } = args;
  const hints=[g?.origin_source,g?.source,g?.provider,g?.release_group,...(sources||[]).map((s:any)=>readableSourceName(s))];
  const linuxRulez=hints.some((x:any)=>String(x||'').toLowerCase().replace(/[^a-z0-9]/g,'').includes('linuxrulez'));
  if(!g?.installed || !linuxRulez)return null;
  return { label:tr('Corriger / vérifier LinuxRuleZ…','Fix / check LinuxRuleZ…'), onSelected:async()=>{
    setBusy(tr('Analyse du dossier LinuxRuleZ…','Analyzing the LinuxRuleZ folder…'));setMsg('');
    try{
      let layout=await safeRpc('get_linuxrulez_layout_status',g.id);
      if(layout?.ok===false){setMsg(said.error(layout?.error||tr('Analyse impossible','Analysis failed')));return;}
      if(layout?.blocked_by_owner){setMsg(said.error(tr('Le dossier LinuxRuleZ correct est déjà associé à une autre installation du Catalogue. Aucune fusion automatique ne sera faite.','The correct LinuxRuleZ folder already belongs to another Catalog install. No automatic merge is done.')));return;}
      let layoutChanged=false;
      if(layout?.needs_repair){
        const from=String(layout.current||'');const to=String(layout.canonical||'');
        const ok=await confirmAction(tr('Corriger le dossier LinuxRuleZ','Fix the LinuxRuleZ folder'),tr(`Le Catalogue va remettre « ${g.title} » dans le dossier créé par LinuxRuleZ.\n\nActuel : ${from}\nCorrect : ${to}\n\nSi le dossier correct existe déjà, les fichiers seront fusionnés transactionnellement. Le raccourci Steam adopté n’est pas réécrit.`,`The Catalog will put “${g.title}” back in the folder created by LinuxRuleZ.\n\nNow: ${from}\nCorrect: ${to}\n\nIf the correct folder already exists, the files are merged in one transaction. The adopted Steam shortcut is not rewritten.`), tr('Corriger','Fix'));
        if(!ok)return;
        setBusy(tr('Correction du placement…','Fixing the location…'));
        const r=await safeRpc('repair_linuxrulez_layout',g.id);
        if(!r?.ok){setMsg(said.error(r?.error||tr('Correction impossible','Fix failed')));return;}
        if(r?.repaired && r?.postcheck_ok===false){setMsg(said.error(tr('La migration a été faite mais sa vérification finale a échoué','The move was done but its final check failed')));return;}
        layoutChanged=!!r?.repaired;
        await refreshCatalogCache();const fresh=await rpc('get_catalog_entry')(g.id);if(fresh)setG(fresh);
        // The backend already restages GameDeck-owned launchers and deliberately leaves
        // adopted shortcuts untouched. Do not re-sync the Steam shortcut here: doing so
        // with a stale frontend projection could undo the just-committed canonical path.
      }
      setBusy(tr('Recherche de contamination historique…','Looking for past contamination…'));
      const contamination=await safeRpc('get_linuxrulez_contamination_status',g.id);
      if(contamination?.ok===false){setMsg(said.error(contamination?.error||tr('Vérification de contamination impossible','Contamination check failed')));return;}
      if(contamination?.contaminated){
        const offenders=(contamination.offenders||[]).map((x:any)=>String(x?.title||tr('jeu inconnu','unknown game'))).filter(Boolean);
        const names=[...new Set(offenders)].slice(0,3).join(', ');
        if(!contamination?.cleanable){
          setMsg(said.warn(tr(`Dossier remis au bon endroit, mais une ancienne installation croisée (${names||'autre jeu'}) a écrit dedans. Aucun manifeste complet de référence n’est disponible : le Catalogue refuse de supprimer des fichiers au hasard.`,`Folder put back in the right place, but an old crossed install (${names||'another game'}) wrote into it. No complete reference manifest is available: the Catalog won’t delete files at random.`)));return;
        }
        const ok=await confirmAction(tr('Nettoyer la contamination LinuxRuleZ','Clean the LinuxRuleZ contamination'),tr(`Une ancienne installation de ${names||'un autre jeu'} a écrit dans le dossier de « ${g.title} ».\n\nLe Catalogue possède le manifeste de la copie complète LinuxRuleZ utilisée pour la migration. Les fichiers absents de ce manifeste seront déplacés dans une quarantaine réversible, jamais supprimés.\n\nLes éventuels mods/configs ajoutés manuellement peuvent aussi être mis en quarantaine.`,`An old install of ${names||'another game'} wrote into the folder of “${g.title}”.\n\nThe Catalog has the manifest of the complete LinuxRuleZ copy used for the move. Files missing from that manifest are moved to a reversible quarantine, never deleted.\n\nMods/configs you added by hand may be quarantined too.`), tr('Mettre en quarantaine','Quarantine'));
        if(!ok){setMsg(layoutChanged?said.ok(tr('Dossier LinuxRuleZ corrigé · contamination laissée intacte','LinuxRuleZ folder fixed · contamination left as is')):said.warn(tr('Contamination détectée · nettoyage annulé','Contamination found · cleanup cancelled')));return;}
        setBusy(tr('Nettoyage réversible de la contamination…','Reversible contamination cleanup…'));setMsg(said.busy(tr('Nettoyage LinuxRuleZ en cours · progression dans Téléchargements. Cette fiche peut être quittée sans l’interrompre.','LinuxRuleZ cleanup running · progress in Downloads. You can leave this page without stopping it.')));
        const cleaned=await safeRpc('clean_linuxrulez_contamination',g.id);
        if(cleaned?.busy){setMsg(said.busy(tr('Un nettoyage LinuxRuleZ est déjà en cours · voir Opérations/Téléchargements.','A LinuxRuleZ cleanup is already running · see Operations/Downloads.')));return;}
        if(!cleaned?.ok){setMsg(said.error(cleaned?.error||tr('Nettoyage impossible','Cleanup failed'))+(cleaned?.rolled_back?tr(' · fichiers restaurés',' · files restored'):'') );return;}
        await refreshCatalogCache();const fresh=await rpc('get_catalog_entry')(g.id);if(fresh)setG(fresh);
        setMsg(said.ok(tr(`LinuxRuleZ réparé · ${Number(cleaned.files_quarantined||0)} ${(Number(cleaned.files_quarantined||0))>1?'fichiers étrangers':'fichier étranger'} mis en quarantaine`,`LinuxRuleZ repaired · ${Number(cleaned.files_quarantined||0)} foreign ${(Number(cleaned.files_quarantined||0))>1?'files':'file'} quarantined`))+(cleaned?.quarantine?' · '+cleaned.quarantine:''));return;
      }
      setMsg(layoutChanged?said.ok(tr('Dossier LinuxRuleZ corrigé et vérifié','LinuxRuleZ folder fixed and checked')):said.ok(tr('Dossier LinuxRuleZ cohérent · aucune contamination croisée détectée','LinuxRuleZ folder consistent · no crossed contamination found')));
    }catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}
    finally{setBusy('');}
  }};
}
