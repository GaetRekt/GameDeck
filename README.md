<p align="center">
  <img src="assets/logo.svg" alt="Logo de GameDeck" width="128" height="128">
</p>

# GameDeck

**Un catalogue et une bibliothèque de jeux PC intégrés à Steam en mode Jeu, pensés pour la manette.**

Version **2.2.0-rc943** · Plugin pour [Decky Loader](https://decky.xyz/) · Licence MIT · **Français** · [English](README.en.md)

<!-- ai-notice -->
> [!IMPORTANT]
> **Projet réalisé avec l'IA, à l'état d'ébauche.** Le code et la documentation de ce dépôt ont été écrits avec l'aide de l'intelligence artificielle. Ce n'est pas un produit fini : il sert à proposer des idées et à montrer ce qu'il est possible de faire. Libre à vous de l'essayer et de le reprendre ; il est fourni sans garantie ni suivi promis.

GameDeck ajoute à Steam un Catalogue plein écran : vous y parcourez les jeux publiés par les sources que vous avez configurées, vous les installez d'un appui, et ils rejoignent votre bibliothèque Steam avec leurs images, prêts à être lancés. Téléchargement, décompression, installeur Windows, Proton, raccourci et mises à jour : tout se fait à la manette, sans clavier ni bureau. Son but est de savoir installer le plus de formats possible : archives, installeurs et images disque. Il ne fournit ni jeu ni source.

> [!WARNING]
> **Projet expérimental.** GameDeck évolue vite et n'offre aucune garantie. Mieux vaut l'installer sur une machine d'essai et garder une sauvegarde de vos données avant chaque mise à jour.

![Le Catalogue à l'ouverture : le jeu en focus en scène, la première rangée entière](assets/screenshots/selection.jpg)

| Tous les jeux | Fiche d'un jeu |
| --- | --- |
| ![Tous les jeux, les plus récents d'abord : la recherche, « Filtres », « Trier », « Lettre », puis deux rangées entières de jeux avec leur plateforme et leur année](assets/screenshots/all-games.jpg) | ![La fiche d'un jeu, composée comme celle de Découvrir et avec les mêmes faits : le jeu en scène sur toute la largeur, « Installer » avec sa taille et ses versions, sans prix ni offre de Steam, les avis, la manette, les modes, quatre captures](assets/screenshots/game-page.jpg) |
| **Fenêtre d'installation** | **Envies et catégories** |
| ![La fenêtre d'installation : la taille, la plateforme, le disque, le Proton prévu et la note ProtonDB, et « Installer »](assets/screenshots/install.jpg) | ![Sous les rangées de la Sélection : les envies, puis les catégories avec leur nombre de jeux](assets/screenshots/categories.jpg) |
| **Clients tiers** | **Paramètres** |
| ![Les clients tiers et autonomes : la jaquette du jeu de chacun, une carte dessinée pour ceux qui n'en ont pas, et ce que la console en a](assets/screenshots/community-clients.jpg) | ![Paramètres › Général en plein écran : les sept rubriques à gauche, la rubrique choisie en blanc craie comme les réglages de la console](assets/screenshots/settings.jpg) |
| **Sélection, sans aucun thème** | **Téléchargements, sans aucun thème** |
| ![La Sélection sans thème : la même page, la première rangée entière dès l'ouverture](assets/screenshots/selection-no-theme.jpg) | ![Téléchargements sans thème : « Parcourir le Catalogue » sous le focus, « Pendant une partie », « Depuis un fichier ou un support amovible »](assets/screenshots/downloads-no-theme.jpg) |

La Sélection, « Tous les jeux », la fiche et la fenêtre d'installation montrent ici des jeux libres, réunis pour les captures.

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Ce que GameDeck ne fait pas](#ce-que-gamedeck-ne-fait-pas)
- [Compatibilité](#compatibilité)
- [Installation](#installation)
- [Premiers pas](#premiers-pas)
- [Écrire une source](#écrire-une-source)
- [Paramètres](#paramètres)
- [À la manette](#à-la-manette)
- [Confidentialité et sécurité](#confidentialité-et-sécurité)
- [Dépannage](#dépannage)
- [Construire depuis les sources](#construire-depuis-les-sources)
- [Licence](#licence)

## Fonctionnalités

### Le Catalogue

- **Un écran plein écran dans Steam**, ouvert depuis le menu Steam (**Catalogue**) ou depuis le panneau de GameDeck. Quatre rubriques dans une barre à gauche : **Sélection**, **Tous les jeux**, **Téléchargements** et **Clients tiers** ; LB et RB passent de l'une à l'autre.
- **La Sélection montre ses jeux dès l'ouverture** : le jeu choisi en grand, avec ce qu'il pèse et le nombre de ses versions, puis une rangée entière de jaquettes, titres compris. ▼ passe à la rangée suivante, qui vient à la même place. Sous chaque jaquette, partout la même ligne : la plateforme et l'année (« PC · 2019 », « Switch · 2023 »), et au bout ce que vous avez du jeu, « Installé », « Possédé », « Mise à jour » ou l'installation en cours. La taille est dans la scène, sur la fiche et au choix de la version. Le Catalogue ne montre que ses sources : ni prix, ni promotion, ni offre du Magasin Steam, ni rangée construite sur Steam — ils sont dans Découvrir, le magasin commun de NovaHome. L'état du jeu, le grand bouton, X et la première case de la fiche suivent la même règle : ce qui est en cours d'abord, puis ce qui est installé, puis ce que vous possédez dans la bibliothèque Steam. A ouvre la fiche, X installe, joue ou ouvre la bibliothèque, Y recherche.
- **Recherche et filtres** sur tout le catalogue, servis par un index local : une recherche répond sans attendre le réseau et donne d'abord les jeux les plus connus. Deux entrées d'un même jeu n'y font qu'une tuile ; un ancien jeu et son remake gardent chacun la leur, avec leur année quand ils portent le même nom. « Tous les jeux », les résultats et les catégories sont la même page : une ligne (la recherche, « Filtres », « Trier », « Lettre », le nombre de jeux), puis deux rangées entières ; LT et RT tournent les pages.
- **« Tous les jeux » s'ouvre sur les plus récents**, par date de sortie. « Trier » propose aussi le nom ou les jeux installés d'abord, et votre choix est gardé. « Lettre » mène droit à une lettre de A à Z, ou à « # » pour les chiffres et les autres alphabets, avec les filtres et la recherche en place : la liste passe alors au tri par nom.
- **Une fiche par jeu**, composée comme celle de Découvrir dans le magasin commun. Tout ce qui compte est là dès l'ouverture : l'image du jeu, son nom, ses genres, sa date, ses modes et ce qu'il raconte ; quatre cases, d'abord les façons de l'avoir (le Catalogue avec la taille et le nombre de versions, la bibliothèque Steam quand vous y avez le jeu, les versions d'une autre entrée du même jeu, les versions console quand ROMDeck en a), puis les avis des joueurs, la manette, les modes ou la presse ; et quatre captures (A les agrandit, ◀ ▶ passent de l'une à l'autre). En dessous : « À propos du jeu » (le texte de la page Steam dans votre langue, ou celui des sources, et le tableau des faits ; sans texte français, le texte anglais est montré, avec la mention « En anglais »), « Autres sources » au-delà de quatre, « Pour ce jeu » (sa page dans la bibliothèque, les jeux similaires, les favoris…) et, à la demande, les détails techniques (version, source, origine des informations). La même fiche s'ouvre depuis la Sélection et depuis « Tous les jeux ». LB et RB n'en sortent pas ; B la referme et rend le focus à la tuile. Un jeu que vous possédez déjà sur Steam le dit et ouvre sa page du jeu ; un jeu que la console a déjà — installé par Steam ou par un raccourci de la bibliothèque — dit « Jouer », comme dans Découvrir. La description, la date, les genres, les modes, la manette et les langues suivent la même règle que Découvrir, tirée d'un module que les deux plugins partagent.
- **Images et informations** reprises de Steam, et de SteamGridDB ou IGDB si vous leur donnez une clé. Les images gardées sur le disque sont bornées à 2 Go ; celles des jeux installés ou présents dans Steam restent toujours.
- **Des images justes dans la bibliothèque Steam** : les images officielles de Steam d'abord quand le jeu est connu de Steam, jamais une jaquette étirée ni un fond flou en grand visuel (la jaquette entière est alors posée sur son propre flou), un logo et une icône. Une passe vérifie les raccourcis de GameDeck au démarrage puis chaque semaine, et après chaque installation ; une image que vous avez choisie reste.
- **Contenu pour adultes masqué** par défaut, d'après les données de Steam et d'IGDB ; un filtre du Catalogue l'affiche.
- **Dans un magasin commun** : un autre plugin peut réunir les jeux du Catalogue avec ceux d'autres sources (contrat ouvert `nova.stores`). Le Catalogue y donne la fiche complète de chaque jeu, lue sur la console — seulement ses propres captures (IGDB, SteamGridDB, Steam) et son résumé, jamais les bannières ou les notes d'une version —, et son installation passe toujours par sa propre fenêtre : version, disque, confirmation. Un jeu que la bibliothèque lance déjà par un raccourci y est dit installé et se lance par ce raccourci.

### Télécharger et installer

- **Un seul appui sur « Installer »** prend la version recommandée et le disque qui a la place. La fenêtre dit sur quoi le jeu tourne, « Linux » ou « Windows · Proton », et la version Linux d'un jeu, proposée en téléchargement direct, passe avant ses versions Windows ; les autres versions, sources et méthodes restent à portée, repliées.
- **Lien direct, torrent ou fichier en plusieurs parties.** Un téléchargement direct interrompu reprend là où il s'était arrêté quand le serveur le permet, ou sur le lien suivant quand il donne le même fichier ; sans réseau, il attend et repart seul. Pause, reprise et annulation suivent l'état réel du transfert ; un transfert annulé rend sa place, et une installation qui ne tiendrait pas sur le disque attend la place au lieu de le remplir.
- **De nombreux formats d'installation.** Archives `.zip`, `.7z`, `.rar`, `.tar` (gz, bz2, xz) et `.zst`, en un ou plusieurs volumes, même l'une dans l'autre ; images disque `.iso` ; installeurs Windows `.exe` et `.msi`, sans fenêtre quand l'installeur le permet, à l'écran sinon ; programmes Linux, AppImage et installateurs GOG pour Linux ; jeux déjà installés, livrés en archive. Une version très compressée, longue à décompresser, est attendue tant que son installeur travaille.
- **L'installation reste à sa place.** Un installeur Windows ou une décompression par 7-Zip tourne dans sa propre unité systemd, quand le système en a, à l'écart de Decky : si la mémoire manque, seule l'installation s'arrête, et elle repart d'elle-même quand la mémoire est revenue.
- **À la fin d'un téléchargement**, « <jeu> est installé · Jouer » s'affiche en haut du Catalogue, quelle que soit la rubrique ouverte, le focus sur « Jouer » dans Téléchargements.
- **Pendant une partie**, les téléchargements continuent, ralentissent à 2, 5 ou 10 Mo/s, ou se mettent en pause ; les installations passent derrière le jeu (débit disque, priorité) ou attendent sa fin ; la mise à jour du catalogue s'arrête et reprend après, ou continue. Les trois choix sont au même endroit, ouvert aussi depuis la page Téléchargements.
- **Installer depuis un fichier** déjà présent sur une clé USB, une carte ou un disque (`.zip`, `.7z`, `.rar`, `.exe`, volumes `.001`) : le fichier est lu sur place, jamais déplacé ni supprimé.
- **Service debrid facultatif** (TorBox ou Real-Debrid) : avec votre clé, un jeu que le service garde déjà se télécharge directement depuis lui.
- **Étape humaine** : quand un hébergeur exige une vérification (CAPTCHA, bouton, compte à rebours), GameDeck ne la contourne pas ; il affiche un QR code pour la faire sur votre téléphone.

### Dans Steam

- **Les jeux installés deviennent des raccourcis Steam** avec jaquette, bannière, logo et icône, rangés au choix dans des collections (« Catalogue », « Catalogue · installés », « Catalogue · à installer », « Catalogue · mises à jour »). Elles suivent la langue de Steam : renommées sur place, elles gardent leurs jeux et leur place dans les onglets.
- **La page Téléchargements de Steam** montre aussi les transferts de GameDeck ; la page d'un jeu reçoit les actions du Catalogue.
- **La page d'un jeu installé** dit aussi sa dernière partie (jour, durée, nouveaux succès, captures d'écran) et l'avis de Steam pour le Steam Deck. Un jeu qui n'est associé à aucun jeu de Steam propose « Choisir le jeu sur Steam… » : une liste avec images et noms, et rien n'est associé sans votre confirmation.
- **Jeux Windows** : Proton (ou GE-Proton, installé à la demande) et un préfixe par jeu ; les composants courants dont un jeu a besoin peuvent être posés à son premier lancement : « Jouer » répond tout de suite, les installe puis démarre le jeu. Le programme lancé se change depuis les options du jeu si le choix automatique n'est pas le bon. S'il a changé de dossier et qu'une seule copie s'y trouve, « Utiliser le nouveau programme » la prend d'un appui. Avant l'installation, la fenêtre dit le Proton prévu, l'anti-triche connu du jeu (liste publique AreWeAntiCheatYet) et sa note ProtonDB quand elles sont connues. Un jeu resté sur un GE-Proton plus ancien, ou sur un outil disparu ou inconnu, se voit proposer le GE-Proton le plus récent installé (« Gérer › Proton du jeu… »), jeu par jeu, avec retour possible ; aucun outil n'est retiré.
- **Version inconnue** : quand GameDeck ne sait pas quelle version d'un jeu est installée, la fiche le dit et propose « Choisir une version… ». Rien n'est mis à jour sans votre choix.
- **Mises à jour des jeux** depuis leur source : fichiers remplacés, sauvegardes et réglages gardés, retour possible à la version précédente. Une mise à jour garde la plateforme du jeu (Linux ou Windows), et une mise à jour que vous avez écartée n'est plus proposée. Avec **Mises à jour automatiques des jeux** (coupé par défaut), le Catalogue est vérifié une fois par jour au repos (aucun jeu ni transfert en cours, dans la plage choisie) ; le réglage dit la date de la dernière vérification. Une mise à jour automatique garde la version remplacée 14 jours pour y revenir ; sans la place pour cette copie, elle attend votre accord. Sa fin, réussie ou non, est dite dans Téléchargements et dans l'historique.
- **Sauvegardes des parties** : avant une désinstallation, GameDeck dit si les parties ont une copie et propose « Copier puis désinstaller ». Les copies faites à la fin des parties ne remplacent que des copies du même genre : une copie faite par vous, ou celle gardée avant une restauration ou une désinstallation, reste.
- **Un jeu dont le dossier a disparu** (supprimé à la main, par exemple) n'est plus dit installé : sa fiche dit « Fichiers introuvables » et propose « Réinstaller » ou « Retirer de la liste », qui ne supprime rien. Un disque débranché ne compte pas comme une disparition.
- **Aide au quotidien** : la cause probable d'un jeu qui s'arrête tout de suite, la langue des jeux, une copie des sauvegardes à la fin de chaque partie quand leur dossier est indiqué (et avant chacune, si vous l'activez), le nombre de joueurs en ligne, et « Nettoyage des restes » pour ce que laissent les jeux désinstallés et les téléchargements abandonnés, après confirmation.
- **Les boutons de la console** : en plein écran, les boutons du Catalogue, de la fiche d'un jeu et de plusieurs fenêtres de GameDeck (question avant une suppression, images, annonces, choix du mode au lancement, hébergeurs, jeu qui s'arrête tout de suite) sont ceux des autres applications de la console — un contour au repos, l'aplat de la teinte sous le focus, le bouton principal plein —, avec ou sans thème. Dans le menu d'accès rapide, ils restent ceux de Steam.
- **Une apparence au choix** (**Paramètres › Apparence**) : une palette parmi six — Escales par défaut, une couleur par lieu (bleu ciel pour le Catalogue, blanc craie pour ses Paramètres comme pour les réglages de la console), Veillée, Craie, Ardoise, Menthe 2026 ou une teinte personnalisée, réglée à la manette avec un contraste garanti —, la couleur du fond (graphite, brun, bleuté ou noir), la taille du texte, les animations réduites et la densité. Le réglage suit celui de la console, partagé avec les autres applications qui le connaissent, ou reste propre à GameDeck. Sans aucun thème installé, GameDeck a le même rendu.

### Jouer en ligne

- **Clients tiers** (Plutonium, CB Launcher…) associés à un jeu de base installé, avec un bouton « Jouer via … » sur la fiche du jeu.
- **Clients autonomes** installés d'un appui avec leur jeu libre : OpenRA (Red Alert, Tiberian Dawn, Dune 2000), Odamex avec Freedoom, CnCNet Tiberian Sun, Unreal Tournament et Unreal Tournament 2004 (OldUnreal), le launcher de Toontown Rewritten.
- **Choix du mode et des serveurs au lancement** : un raccourci de client tiers propose ses modes de jeu, et la liste des serveurs publics quand le jeu peut les rejoindre.

| Choix du mode au lancement | Serveurs publics avant le lancement |
| --- | --- |
| ![Le choix du mode au lancement d'un raccourci de client tiers](assets/screenshots/launch-mode.jpg) | ![La liste des serveurs publics d'un jeu](assets/screenshots/servers.jpg) |

## Ce que GameDeck ne fait pas

- **Il ne fournit aucun jeu.** Il lit les catalogues — les « sources » — que vous configurez. Sans source, le Catalogue est vide. N'utilisez que des sources et des contenus que vous avez le droit d'utiliser.
- **Il ne résout aucun CAPTCHA.** Il lit la page des hébergeurs qu'il connaît pour trouver l'adresse du fichier ; une vérification humaine reste la vôtre.
- **Il ne vérifie pas vos droits.** Il ne retire lui-même aucune protection, mais il installe une version telle que votre source la publie, même modifiée par son éditeur, applique les réglages Proton que ses fichiers demandent, et retrouve ses sauvegardes et ses succès. À vous de n'ajouter que des sources que vous pouvez utiliser.
- **Il ne garantit pas** qu'un lien publié, un fichier téléchargé et un jeu qui démarre aillent ensemble : une source peut publier un fichier incomplet ou une version qui ne fonctionne pas sous Linux.
- **Il ne modifie pas le système** : ni `pacman`, ni `rpm-ostree`, ni `steamos-readonly`. Les outils dont il a besoin sont installés dans ses propres dossiers, sans droits d'administration.

## Compatibilité

| Élément | Pris en charge |
| --- | --- |
| **Steam** | Mode Jeu, client actuel et client précédent |
| **Decky Loader** | 3.x et 4.x |
| **Systèmes** | SteamOS, Bazzite, CachyOS et toute distribution qui fait tourner Steam en mode Jeu avec Decky |
| **Processeur** | x86-64 |
| **Langues** | Français et anglais : elle suit la langue de Steam (français si Steam est en français, anglais sinon) |

Chaque version est essayée sur une machine sous CachyOS (édition Handheld). Les autres systèmes sont pris en charge par conception, sans essai régulier : les retours sont les bienvenus.

### Avec les autres plugins

GameDeck fonctionne seul et ne dépend d'aucun autre plugin. Il ajoute ses éléments aux pages de Steam sans remplacer ceux des autres, laisse de côté les raccourcis créés par un autre plugin ou un émulateur, et garde son apparence avec ou sans thème. Chaque intégration à Steam a son interrupteur, et **Paramètres › Général › Intégrations dans Steam** les coupe toutes d'un coup.

| Avec | Ce que cela ajoute | Sans lui |
| --- | --- | --- |
| [NovaHome](https://github.com/GaetRekt/NovaHome) | Découvrir, son magasin commun, réunit les jeux du Catalogue avec ceux des autres sources ; son accueil suit les transferts et les succès de GameDeck. | Le Catalogue s'ouvre seul. |
| [ConsoleDeck](https://github.com/GaetRekt/ConsoleDeck) | Les notifications de GameDeck passent par la file de la console, ses jeux sont dans la page Stockage, ses pages pour téléphone dans la télécommande. | GameDeck affiche ses notifications lui-même ; son QR code suffit. |
| [MediaDeck](https://github.com/GaetRekt/MediaDeck) | Pendant une vidéo, GameDeck suspend sa surveillance des pages de Steam, comme pendant un jeu. | Rien ne change. |
| [ROMDeck](https://github.com/GaetRekt/ROMDeck) | La fiche d'un jeu propose aussi ses versions console. | La ligne n'est pas affichée. |
| [DeckLink](https://github.com/GaetRekt/DeckLink) | GameDeck lui dit le jeu et le serveur en cours, pour que vos amis puissent vous rejoindre, et rejoint la partie d'un ami à sa demande. | Rien n'est transmis. |
| [SplitDeck](https://github.com/GaetRekt/SplitDeck) | « Peut se jouer à deux avec SplitDeck » sur les jeux concernés, « à plusieurs » quand le jeu en accepte trois ou quatre ; SplitDeck retrouve les jeux installés par GameDeck. | La mention n'est pas affichée. |
| Thème BC250 Nova ([BC250-Console](https://github.com/GaetRekt/BC250-Console)) | Le même dessin dans toute l'interface de Steam. | GameDeck garde son apparence. |

### Service de catalogue

Une source peut être un simple fichier JSON servi en HTTPS : aucun service n'est nécessaire. Une source peut aussi passer par un service de catalogue compatible ; il ajoute alors des sélections éditoriales, la résolution des liens d'hébergeurs à page intermédiaire et une liste de clients tiers plus large.

## Installation

GameDeck n'est pas distribué par le magasin de Decky : il s'installe depuis le fichier ZIP de ses versions.

1. Installer [Decky Loader](https://decky.xyz/) en suivant sa documentation.
2. Télécharger `GameDeck-<version>.zip` depuis la page des [versions](https://github.com/GaetRekt/GameDeck/releases). Le fichier `.sha256` qui l'accompagne permet de vérifier l'archive ; le fichier `-source.zip` contient les sources.
3. Dans les réglages de Decky, activer le **mode développeur**, puis, dans la page **Développeur**, choisir **Installer un plugin depuis un ZIP** et l'archive téléchargée.
4. Ouvrir le menu d'accès rapide (bouton **…**), puis l'onglet de Decky : GameDeck y apparaît.

**Mises à jour du plugin** : dans **Paramètres › Général › Mises à jour du plugin**, indiquez l'adresse du dépôt (<https://github.com/GaetRekt/GameDeck>, saisie sur le téléphone par QR code). Les versions actuelles sont des pré-versions (rc), et une pré-version installée suit d'office les pré-versions ; si **Canal** est réglé sur **versions stables**, la vérification dit combien de pré-versions il laisse de côté. GameDeck vérifie alors les nouvelles versions, les installe à la demande et peut revenir à la précédente (« Revenir à la version … »). L'installation automatique n'accepte que des versions signées par une clé Ed25519 que vous avez configurée.

**Désinstallation** : depuis la liste des plugins de Decky. Les jeux installés, leurs préfixes et vos réglages restent sur le disque, de même que les raccourcis Steam tant que vous ne les retirez pas.

## Premiers pas

1. **Choisir un dossier de jeux** dans **Paramètres › Général › Stockage**, sur le disque voulu (carte SD, disque USB ou disque interne).
2. **Ajouter une source** depuis le panneau de GameDeck, **Plus › Sources** : son adresse HTTPS et un nom. Une adresse longue se saisit sur le téléphone, par QR code. Tester la source, puis la synchroniser.
3. **Ouvrir le Catalogue** depuis le menu Steam ou le panneau de GameDeck, choisir un jeu et appuyer sur **Installer**.
4. **Suivre l'installation** dans la rubrique **Téléchargements** ; à la fin, le jeu est dans votre bibliothèque Steam.

Pour les torrents, GameDeck installe et règle sa propre instance de qBittorrent (**Paramètres › Téléchargements**), ou utilise la vôtre. Les outils nécessaires (7-Zip, UMU, un Proton…) sont proposés au moment où un parcours en a besoin ; un outil déjà présent est réutilisé.

## Écrire une source

GameDeck sait lire plusieurs types de sources : un manifeste JSON, les versions d'un dépôt GitHub ou Gitea, Flathub, itch.io (avec butler), votre compte GOG (par la session de Heroic) ou un dossier local ou réseau.

Pour écrire la vôtre, il suffit d'un fichier JSON servi en **HTTPS**. Le format le plus simple tient en quelques lignes :

```json
{
  "schema": 1,
  "games": [
    {
      "id": "supertux",
      "title": "SuperTux",
      "version": "0.7.0",
      "kind": "http",
      "url": "https://github.com/SuperTux/supertux/releases/download/v0.7.0/SuperTux-v0.7.0.glibc2.38-x86_64.AppImage",
      "filename": "SuperTux-v0.7.0.glibc2.38-x86_64.AppImage",
      "runner": "native",
      "executable": true
    }
  ]
}
```

Un format plus riche (une liste `items` au lieu de `games` ; son `schema` et ses champs sont dans `gamedeck/providers/manifest.py` et les fichiers voisins) ajoute description, genres, plateformes, images (`artwork` : `cover`, `hero`, `header`, `logo`, `icon`), captures et plusieurs méthodes par version (`uris` : lien direct, torrent, archive en plusieurs parties avec ses volumes et leurs empreintes).

Quelques règles :

- **Identifiants stables** : `id` ne change pas d'une version à l'autre ; la version va dans `version`, pas dans le titre.
- **Données exactes** : une information inconnue reste absente plutôt que devinée ; `steam_appid` n'est donné que s'il désigne vraiment le jeu.
- **Des fichiers, jamais des commandes** : une source ne peut fournir ni script ni commande. Les noms de fichiers et les chemins sont assainis, et rien de ce qu'elle publie ne peut sortir des dossiers de GameDeck.
- **Empreintes** : un `checksum` (`sha256:<hex>` ou `sha512:<hex>`) est vérifié avant l'installation.

## Paramètres

Les réglages sont rangés en sept pages, dans le panneau de GameDeck (**Paramètres**).

| Page | Contenu |
| --- | --- |
| **Général** | Dossier de jeux et disques, intégrations dans Steam, Catalogue plein écran, notifications, mises à jour du plugin |
| **Téléchargements** | Installation automatique des jeux, file d'attente, « Pendant une partie », qBittorrent, service debrid |
| **Jeux et lancement** | Proton et compatibilité Windows, aide au premier lancement, pseudo dans les jeux, mises à jour des jeux |
| **Sauvegardes** | Copies des parties, sauvegarde et restauration du Catalogue |
| **Catalogue et sources** | Synchronisation au démarrage, nettoyage des anciennes entrées, catalogue en ligne |
| **Apparence** | Palette, couleurs par lieu, fond, couleurs du jeu, taille du texte, animations réduites, densité ; « Suivre la console » ou un réglage propre à GameDeck |
| **Avancé** | Outils de compatibilité (Proton et paquets), diagnostics, journal, vue complète de tous les réglages |

Les saisies longues (adresse d'une source, clé d'un service) se font sur le téléphone : GameDeck affiche un QR code qui ouvre une page de saisie servie par la machine sur le réseau local, le temps de la saisie. Cette page n'est pas chiffrée : à n'utiliser que sur votre réseau domestique.

## À la manette

| Bouton | Action |
| --- | --- |
| **Croix, stick gauche** | Déplacer le focus |
| **A** | Valider ; la légende de Steam dit ce que fait A |
| **B** | Revenir ; depuis la barre des rubriques, quitter le Catalogue |
| **LB / RB** | Rubrique précédente ou suivante du Catalogue ; depuis un jeu, on reste dans les jeux |
| **≡** | Sur un jeu, son menu |
| **LT / RT** | Page précédente ou suivante d'une liste |

Aucune saisie au clavier n'est nécessaire dans les parcours courants.

## Confidentialité et sécurité

**Ce qui est gardé sur la machine.** Réglages, catalogue synchronisé, index de recherche et suivi des transferts dans `~/homebrew/settings/GameDeck` ; les jeux dans le dossier choisi, leurs préfixes Windows à côté. Les clés que vous donnez (debrid, SteamGridDB, IGDB) y restent et ne sont plus jamais affichées. Une sauvegarde du Catalogue (**Paramètres › Sauvegardes**) contient ces clés : elle est à garder privée. Pour une source GOG, GameDeck lit la session de Heroic sur la machine et s'en sert auprès de GOG ; il ne la copie pas dans ses réglages.

**Ce qui sort sur le réseau.** Ce qu'un parcours demande :

- les adresses des sources que vous avez ajoutées, et les hébergeurs de la version que vous installez ;
- les informations et images des jeux : Steam, et SteamGridDB ou IGDB si une clé est donnée ; PCGamingWiki, sans clé, pour un jeu que Steam ou IGDB n'ont pas identifié ;
- le nombre public de joueurs d'un jeu, demandé à Steam quand sa page est ouverte (réglable) ;
- les listes publiques de serveurs et les sites des clients tiers, quand vous les ouvrez ou les installez ;
- GOG, itch.io, Flathub ou GitHub, si vous les avez ajoutés comme sources ;
- avant l'installation d'un jeu Windows : la liste publique des anti-triches d'AreWeAntiCheatYet (une fois par semaine) et la note ProtonDB du jeu (gardée 30 jours) ;
- le service debrid choisi, seulement avec votre clé ;
- les serveurs des outils installés à la demande (qBittorrent, 7-Zip, Proton, paquets d'exécution), dont l'empreinte est vérifiée ;
- le dépôt de versions que vous avez indiqué, pour les mises à jour du plugin ;
- quand un téléchargement s'interrompt : une simple connexion à Steam ou à 1.1.1.1, sans rien envoyer, pour savoir si le réseau est là.

GameDeck n'envoie **aucune télémétrie**. Le rapport de diagnostic n'est créé qu'à votre demande, reste sur la machine, et en retire clés, jetons et liens signés.

**Droits.** Le backend tourne avec le drapeau `root` de Decky, pour pouvoir mettre à jour son propre dossier. Les jeux, installeurs et outils sont toujours lancés sous votre compte, jamais en root ; les installeurs Windows tournent dans un bac à sable Bubblewrap, sans réseau : ils voient le disque en lecture seule et n'écrivent que dans les dossiers de GameDeck, le dossier d'installation, leur préfixe et quelques dossiers temporaires et de cache. Sans Bubblewrap, un installeur ouvert à l'écran est lancé sans cette protection. Les archives sont extraites avec un contrôle des chemins et des liens symboliques, et une suppression ne touche jamais qu'un dossier géré par GameDeck.

## Dépannage

| Symptôme | Que faire |
| --- | --- |
| Le Catalogue est vide | Ajouter une source (**Plus › Sources**), la tester, puis la synchroniser. |
| Une source ne se synchronise pas | Vérifier que l'adresse est en HTTPS et renvoie le JSON lui-même (sur une forge, l'adresse du fichier brut). Le dernier catalogue valide est gardé. |
| Un téléchargement n'avance plus | Ouvrir sa ligne dans **Téléchargements** : l'état dit ce qui manque (place, hébergeur, étape humaine sur le téléphone). |
| Un jeu Windows ne démarre pas | Dans les options du jeu, essayer une autre version de Proton ou un autre programme de lancement ; **Paramètres › Jeux et lancement** propose l'aide au premier lancement. |
| Une installation s'est arrêtée faute de mémoire | Elle reprend seule quand la mémoire est revenue ; quitter le jeu en cours accélère la reprise. |
| GameDeck n'apparaît plus après une mise à jour | Réinstaller le ZIP de la version voulue depuis la page **Développeur** de Decky : les réglages et les jeux restent. Si GameDeck s'ouvre encore, **Paramètres › Général › Mises à jour du plugin › Revenir à la version …**. |

**Rapport de diagnostic** : **Paramètres › Avancé › Diagnostics** crée une archive à joindre à un signalement (versions, état des outils, transferts récents, journal), sans clé ni identifiant ; elle se récupère sur le téléphone par QR code.

## Construire depuis les sources

Il faut Node.js 20 ou plus récent, [pnpm](https://pnpm.io/) 9 et Python 3.11 ou plus récent.

```bash
pnpm install --frozen-lockfile
pnpm run build                 # construit dist/index.js
sudo bash scripts/install.sh   # copie le plugin dans ~/homebrew/plugins/GameDeck et relance Decky
```

`scripts/install.sh --no-restart` copie le plugin sans relancer Decky.

| Chemin | Rôle |
| --- | --- |
| `src/` | Interface (TypeScript, React), chargée dans Steam par Decky |
| `gamedeck/` | Backend (Python) : sources, catalogue, téléchargements, installations, intégration à Steam |
| `main.py` | Point d'entrée du backend pour Decky |
| `gamedeck_launch.py` | Lanceur appelé par les raccourcis Steam des jeux installés |
| `gamedeck_update.py` | Mise à jour du plugin, gardée hors du paquet `gamedeck/` pour pouvoir revenir en arrière même si une version livre un paquet cassé |
| `scripts/` | Configuration du build (Rollup) et script d'installation |
| `assets/` | Logo et captures d'écran |

`plugin.json` porte le numéro de version ; le [journal des versions](CHANGELOG.md) décrit chaque version.

## Licence

GameDeck est distribué sous [licence MIT](LICENSE). Les composants tiers intégrés à l'interface et leurs licences sont listés dans [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
