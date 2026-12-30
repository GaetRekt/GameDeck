import { tr } from './i18n';
import { gib } from './sizeUnits';
/** Server observations are displayed separately from locally inspected installer support. */
export function installerHintFacts(source:any):Array<[string,string]>{
 const hint=source?.installer_hints||source?.release_installer_hints;
 if(!hint||hint.schema!=='gamesourcehub-installer-hints-v1'||hint.contractVersion!==1)return [];
 const labels:Record<string,string>={inno_setup:'Inno Setup',gog_mojosetup_makeself:'GOG / MojoSetup / Makeself',ysi:'YSI',linuxrulez_ysi:'YSI'};
 const format=labels[hint.format];if(!format)return [];
 const rows:Array<[string,string]>=[[tr('Installeur observé','Installer observed'),format+tr(' · retour de test client, non vérifié par le serveur',' · client test report, not checked by the server')],
  [tr('Lien avec la méthode','Link with the method'),hint.scope==='method'?tr('Torrent correspondant · format du fichier à vérifier','Matching torrent · file format to check'):tr('Observation de la version · fichier interne à vérifier','Version observation · inner file to check')],
  [tr('Installation silencieuse','Silent install'),tr('Non démontrée · aucune recette fournie','Not shown · no recipe given')],[tr('Composants et redistribuables','Components and redistributables'),tr('Inconnus · vérification locale requise','Unknown · local check required')]];
 if(hint.formatVersionKind==='container_signature'&&hint.formatVersion)rows.push([tr('Signature de conteneur','Container signature'),String(hint.formatVersion).slice(0,64)+tr(' · ne décrit pas la version du jeu',' · does not describe the game version')]);
 const size=Number(hint.sizes?.unpackedBytes||0);
 if(size>0)rows.push([tr('Taille décompressée observée','Unpacked size observed'),gib(size)+tr(' · déclarée, hors espace d’installation et temporaire',' · declared, without install and temporary space')]);
 return rows;
}
