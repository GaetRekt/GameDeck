/** The words of the install window (steamLikeInstall.tsx), in the language of Steam. Apart so that the window keeps its
 * size; read once, when the plugin loads. */
import { tr } from './core/i18n';
export function subtitleFor(updateMode:boolean):string{return updateMode?tr('Préparation de la mise à jour','Preparing the update'):tr('Préparation de l’installation','Preparing the install');}
export const installHeading=(sourceStep:boolean,updateMode:boolean)=>sourceStep?(updateMode?tr('Choisir la version','Choose the version'):tr('Choisir une version','Choose a version')):subtitleFor(updateMode);
export const installSubtitle=(sourceStep:boolean,downloadOnly:boolean,updateMode:boolean)=>sourceStep?tr('Sélectionner une version, puis continuer vers la méthode et le disque.','Select a version, then go on to the method and the drive.'):downloadOnly?tr('Téléchargement seul : passer ensuite par « Continuer l’installation » dans Téléchargements.','Download only: then use “Continue the install” in Downloads.'):updateMode?tr('Les fichiers de cette version seront appliqués au jeu installé.','The files of this version will be applied to the installed game.'):'';   // No help written in the page (charter § 4)
export const versionCount=(n:number)=>n>1?tr(`${n} versions disponibles`,`${n} versions available`):tr('1 seule version disponible','Only 1 version available');
export const INSTALL_TEXT={
  facts:tr('Informations de la version','Version information'),
  firstStep:tr('1 · Version','1 · Version'),
  refreshing:tr('Actualisation des versions en arrière-plan…','Refreshing the versions in the background…'),
  noMethod:tr('Aucune méthode chargée pour le moment. Réessayer ou choisir une autre édition.','No method loaded yet. Try again or choose another edition.'),
  human:tr('Vérification sur la page de l’hébergeur','Check on the host’s page'),
  methodUnavailable:tr('Méthode indisponible','Method unavailable'),
  methodsLoading:tr('Chargement des méthodes…','Loading the methods…'),
  chooseMethod:tr('Choisir une méthode','Choose a method'),
  // one press, said once — what the edition asks is written above the button, never a second press on it
  installHypervisor:tr('Installer l’édition Hypervisor','Install the Hypervisor edition'),
  applyVersion:tr('Appliquer cette version','Apply this version'),
  install:tr('Installer','Install'),
  downloadVersion:tr('Télécharger cette version','Download this version'),
  download:tr('Télécharger','Download'),
};
