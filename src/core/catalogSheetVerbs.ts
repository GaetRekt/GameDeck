/** The verbs of a game's sheet in the Catalogue — ONE list, whether the sheet opens from the Selection or from « Tous les
 * jeux » (one sheet of the Catalogue, never two): the main verb first, with Découvrir's words for the same action
 * (« Installer avec le Catalogue », « Installer avec Steam », « Jouer »), then the lines of « Pour ce jeu »: the game's page in
 * the library (installed), the update set aside, « Jeux similaires ». A game the console has already by another way (installed by
 * Steam, a shortcut of the library: catalogHere) says « Jouer » too, as Découvrir does for it. Pure: the screens give the state
 * and the actions. */
import { tr } from './i18n';
import type { SheetVerb } from './storeGamePresentation';

export type CatalogSheetState = {
  /** the game is installed by the Catalogue */ installed: boolean;
  /** … and its files are no longer on the console (filesGone): « Réinstaller » or « Retirer de la liste » */ gone?: boolean;
  /** its Steam link still loading */ linkPending?: boolean;
  /** an action runs (its words: `busyLabel`) */ working?: boolean; busyLabel?: string;
  /** its last try failed: the same action, said « Réessayer » */ again?: boolean;
  /** its download, when one runs */ activity?: any;
  /** owned in Steam's library and not installed by the Catalogue: Steam installs it first, the Catalogue stays the second way */ steamOwned?: boolean;
  /** … and Steam is downloading it */ coming?: boolean;
  /** the console has the game already, not by the Catalogue (catalogHere): installed by Steam, or a shortcut of the
   * library — « Jouer » as Découvrir's, never « Installer avec le Catalogue » a second time */ here?: 'steam' | 'shortcut';
  /** the Catalogue no longer offers it */ unoffered?: boolean;
  /** the sheet still links the game to a local entry (the Selection) */ linking?: boolean;
  /** no local entry and no free install: nothing to install */ unavailable?: boolean;
  /** installed, in a version nobody knows (catalogGameState.versionUnknown) */ version_unknown?: boolean;
  update_available?: boolean; update_version?: string; update_declined?: string;
  /** « Jeux similaires » leads somewhere */ similar?: boolean;
};
export type CatalogSheetActs = { play: () => void; install: () => void; openInstalled: () => void; setAside: () => void; similar: () => void; back: () => void; openSteam: () => void;
  /** the game the console has already (`here`): started, and its page in the library */ playHere?: () => void; openHere?: () => void; /** a version picked in the game's list, laid over the installed one */ pickVersion?: () => void; /** to its row in Téléchargements */ transfer?: () => void; /** out of the library, its files gone */ forget?: () => void };

export function catalogSheetVerbs(s: CatalogSheetState, a: CatalogSheetActs): SheetVerb[] {
  const out: SheetVerb[] = [];
  const installWords = s.again ? tr('Réessayer', 'Try again') : tr('Installer avec le Catalogue', 'Install from the Catalog'), again = s.again ? { again: true } : {};
  const here = !s.installed && s.here && a.playHere ? s.here : undefined;
  // on its way (an update, a copy the Catalogue installs beside the one that plays): that first, as its tile and X say; « Jouer » second
  if ((s.installed || here) && a.transfer && s.activity && s.activity.blocksInstall !== false) out.push({ id: 'transfer', words: tr('Voir le téléchargement', 'See the download'), place: tr('Catalogue', 'Catalog'), verb: tr('Voir le téléchargement', 'See the download'), onActivate: a.transfer });
  if (here) out.push({ id: 'play', words: s.working ? tr('Lancement…', 'Starting…') : tr('Jouer', 'Play'), verb: tr('Jouer', 'Play'), disabled: s.working, onActivate: () => { if (!s.working) a.playHere!(); } });
  else if (s.unoffered && !s.installed) out.push({ id: 'back', words: tr('Retour au Catalogue', 'Back to the Catalog'), verb: tr('Retour', 'Back'), onActivate: a.back });
  else if (s.steamOwned && !s.installed && !(s.activity && s.activity.blocksInstall !== false)) {
    out.push({ id: 'steam', words: tr('Installer avec Steam', 'Install with Steam'), verb: tr('Installer avec Steam', 'Install with Steam'), coming: s.coming, onActivate: a.openSteam });
    if (!s.linking && !s.unavailable) out.push({ id: 'install', words: s.working ? (s.busyLabel || installWords) : installWords, place: tr('Catalogue', 'Catalog'), verb: installWords, ...again, disabled: s.working, onActivate: () => { if (!s.working) a.install(); } });
  }
  else if (s.installed && s.gone && !s.linkPending) {
    const words = s.again ? tr('Réessayer', 'Try again') : tr('Réinstaller', 'Reinstall');
    out.push({ id: 'repair', words: s.working ? (s.busyLabel || words) : words, verb: words, ...again, disabled: s.working, onActivate: () => { if (!s.working) a.install(); } });
    if (a.forget) out.push({ id: 'forget', words: tr('Retirer de la liste', 'Remove from the list'), place: tr('Fichiers introuvables', 'Files missing'), note: tr('Retirés de la console sans le Catalogue', 'Removed from the console without the Catalog'), verb: tr('Retirer de la liste', 'Remove from the list'), disabled: s.working, onActivate: () => { if (!s.working) a.forget!(); } });
  }
  else if (s.installed && !s.linkPending) out.push({ id: 'play', words: s.working ? tr('Lancement…', 'Starting…') : tr('Jouer', 'Play'), verb: tr('Jouer', 'Play'), disabled: s.working, onActivate: () => { if (!s.working) a.play(); } });
  else if (s.installed) out.push({ id: 'play', words: tr('Chargement du lien Steam…', 'Loading the Steam link…'), verb: '', disabled: true, onActivate: () => undefined });
  else if (s.linking) out.push({ id: 'install', words: tr('Association au catalogue…', 'Linking to the catalog…'), verb: installWords, onActivate: a.install });
  else if (s.unavailable) out.push({ id: 'install', words: tr('Installation indisponible', 'Install unavailable'), verb: '', disabled: true, onActivate: () => undefined });
  else if (s.activity) out.push({ id: 'install', words: s.activity.blocksInstall === false ? tr('Choisir une autre source', 'Choose another source') : tr('Voir le téléchargement', 'See the download'),
    verb: s.activity.blocksInstall === false ? installWords : tr('Voir le téléchargement', 'See the download'), onActivate: a.install });
  else out.push({ id: 'install', words: s.working ? (s.busyLabel || installWords) : installWords, verb: installWords, ...again, disabled: s.working, onActivate: () => { if (!s.working) a.install(); } });
  if (s.installed) out.push({ id: 'page', words: tr('Page du jeu', 'Game page'), place: tr('Page du jeu', 'Game page'),
    note: s.linkPending ? tr('Chargement du lien Steam…', 'Loading the Steam link…') : tr('Dans la bibliothèque', 'In your library'), verb: tr('Ouvrir', 'Open'),
    disabled: s.working || s.linkPending, onActivate: () => { if (!s.linkPending && !s.working) a.openInstalled(); } });
  if (here) out.push({ id: 'page', words: tr('Page du jeu', 'Game page'), place: tr('Page du jeu', 'Game page'), note: tr('Dans la bibliothèque', 'In your library'),
    verb: tr('Ouvrir', 'Open'), disabled: s.working, onActivate: () => { if (!s.working) (a.openHere || a.playHere!)(); } });
  if (s.version_unknown && a.pickVersion) out.push({ id: 'version', words: tr('Choisir une version…', 'Choose a version…'), place: tr('Version inconnue', 'Unknown version'), note: tr('Mise à jour à la main seulement', 'Updated by hand only'),
    verb: tr('Choisir une version…', 'Choose a version…'), disabled: s.working, onActivate: () => { if (!s.working) a.pickVersion!(); } });
  if (s.installed && (s.update_available || s.update_declined)) {
    const v = s.update_available ? s.update_version || '' : s.update_declined || '';
    out.push({ id: 'aside', words: s.update_available ? tr(`Ne plus proposer la version ${v}`.trim(), `Stop offering version ${v}`.trim()) : tr(`Proposer de nouveau la version ${v}`, `Offer version ${v} again`),
      place: tr(`Version ${v}`.trim(), `Version ${v}`.trim()), note: s.update_available ? tr('Proposée en mise à jour', 'Offered as an update') : tr('Écartée des mises à jour', 'Set aside from updates'),
      verb: s.update_available ? tr('Écarter', 'Set aside') : tr('Proposer', 'Offer'), disabled: s.working, onActivate: () => { if (!s.working) a.setAside(); } });
  }
  if (s.similar) out.push({ id: 'similar', words: tr('Jeux similaires', 'Similar games'), place: tr('Jeux similaires', 'Similar games'), note: tr('Du même genre', 'Of the same kind'), verb: tr('Voir', 'See'), onActivate: a.similar });
  return out.map((v) => ({ ...v, disabled: !!v.disabled }));
}
