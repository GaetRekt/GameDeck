# Changelog

Journal des versions de GameDeck, de la plus récente à la plus ancienne. Le paquet installable de chaque version est dans la page des [versions](https://github.com/GaetRekt/GameDeck/releases).

**Français** · [English](CHANGELOG.en.md)

## 2.2.0-rc943 — 30 décembre 2026

- **Une source en panne est nommée** : quand la liste d'une source ne répond pas, le Catalogue dit laquelle, et que le jeu n'est pas en cause. Avant, il affirmait que le fichier du jeu n'était plus sur le serveur.
- **La fiche reste ouverte à la fin d'une installation** : « Jouer » prend la place de « Installer », déjà sous le focus. Avant, la fiche se fermait et vous reveniez à la grille. Si vous aviez quitté la fiche, le bandeau « … est installé » vous attend toujours dans le Catalogue.
- **« Depuis un fichier »** : l'installation se suit dans Téléchargements, sur la même carte que les autres, avec le focus dessus, puis « Jouer ». « Choix de l'exécutable requis » ne s'affiche plus quand il n'y a rien à choisir. « Jouer » lance aussi un jeu qui n'est pas dans le Catalogue.
- **Au début d'un téléchargement**, la carte dit « Préparation… » au lieu de « Progression non fournie ».
- **Avec SplitDeck** : un jeu qui accepte trois ou quatre joueurs « peut se jouer à plusieurs ». Un jeu confirmé à deux reste dit « à deux ».

## 2.2.0-rc942 — 30 décembre 2026

- **« Tous les jeux » s'ouvre sur les plus récents** : par date de sortie, du plus récent au plus ancien, et plus sur les jeux déjà installés. « Trier » dit « Date de sortie », « Nom » ou « Installés d'abord ». L'ordre que vous choisissez est gardé d'un démarrage à l'autre ; dans une recherche, les résultats restent par pertinence.
- **Aller à une lettre** : le bouton « Lettre » ouvre une grille de « # » à « Z ». Un appui mène au premier jeu de cette lettre, sans passer par les autres pages, avec vos filtres et votre recherche. La liste passe alors au tri par nom, et la fenêtre le dit. « # » réunit les chiffres et les autres alphabets.
- **Le tri par nom suit l'ordre de lecture** : les accents et la ponctuation du début ne comptent plus. « Éclair » est à E, plus après Z.
- **La présentation d'un jeu jamais vide pour une question de langue** : quand Steam n'a pas de texte français, la fiche montre le texte anglais, avec la mention « En anglais ».
- **Version inconnue** : quand GameDeck ne sait pas quelle version d'un jeu est installée, la fiche le dit simplement et propose « Choisir une version… ». Rien n'est mis à jour sans votre choix ni votre confirmation.
- **Page du dépôt** : elle dit mieux ce que GameDeck sait installer (archives, installeurs, images disque) et ce qu'il ne vérifie pas pour vous.

## 2.2.0-rc941 — 30 décembre 2026

- **Un jeu dont les fichiers ont disparu n'est plus dit installé** : si son dossier a été supprimé à la main, sa jaquette et sa fiche disent « Fichiers introuvables ». La fiche propose « Réinstaller », ou « Retirer de la liste » après une question : rien n'est supprimé du disque. Un jeu sur un disque débranché reste parmi les installés. Le panneau compte ces jeux à part.
- **Le catalogue en ligne reste là quand il est lent** : ses dernières rangées s'affichent tout de suite, et GameDeck les redemande derrière la page. Avant, la Sélection et Découvrir les perdaient tant que le service mettait plus de quelques secondes à répondre. Une source en panne n'est plus redemandée à chaque lettre d'une recherche.
- **La manette répond comme dans Découvrir** : LB / RB depuis un jeu ouvrent la rubrique suivante sans quitter les jeux, et ≡ ouvre le menu du jeu : installer ou jouer, voir la fiche, aller à une rangée, paramètres du Catalogue. Au retour dans la Sélection, le jeu que vous aviez quitté au bout d'une rangée est entier, plus coupé au bord.
- **Vos listes et vos réglages mieux protégés** : une lecture ratée du disque ne peut plus vider la bibliothèque ni une autre liste. Ce que vous avez coupé dans les pages de Steam ne revient plus le temps du démarrage. GameDeck finit d'enregistrer quand Decky l'arrête, même si Decky ne répond plus.
- **Mises à jour du plugin plus sûres** : une pré-version suit les pré-versions sans réglage, et le canal stable dit combien il en laisse de côté au lieu de « à jour ». L'adresse complète d'un dépôt suffit, quel que soit son serveur. Une installation automatique qui échoue attend avant de recommencer. Une version qui ne peut pas démarrer laisse la place à la précédente. Les messages suivent la langue de Steam.
- **Le bon programme des jeux Unreal** : il est choisi d'office même quand le jeu et son dossier n'ont pas le même nom. Une archive posée à côté d'un jeu et le programme de rapport d'erreurs d'Unreal ne sont plus proposés.
- **Collections de Steam** : « Catalogue » et « Catalogue · installés » s'accordent, clients tiers compris. « Catalogue · à installer » ne compte que les jeux que Steam montre ; vide, elle reste en place, pour les onglets qui s'en servent.
- **Paramètres plus courts** : une ou deux phrases par réglage. Les trois réglages de sauvegarde disent ce que chacun fait : « Copier à la fin de chaque partie », « Pouvoir revenir à l'état d'avant une partie » et « Ajouter les jeux du Catalogue à Ludusavi ».
- **À l'écran** : un jeu sans image large montre sa jaquette sur toute la hauteur de la scène, sur un fond à ses couleurs. Les consoles portent les mêmes noms que dans Découvrir (« Nintendo Switch », « Super Nintendo », « PlayStation 2 »). Le nom de la page reste entier en haut de la colonne des Paramètres. Dans le menu d'accès rapide, le panneau s'appelle « Catalogue ».
- **Une palette ou des couleurs choisies avant cette version** sont à choisir de nouveau, une seule fois, dans Paramètres › Apparence.

## 2.2.0-rc940 — 30 décembre 2026

- **« Catalogue » et « Paramètres » entiers en tête de colonne** : le nom de la page est mesuré dans la graisse où il s'affiche, puis réduit juste assez pour tenir, en 24 px au moins. Sans thème et avec la plus grande taille de texte, « Paramètres » dépassait un peu de la colonne. La mesure est maintenant celle du module partagé avec NovaHome : le nom se comporte comme celui de Découvrir.
- **Page du dépôt précisée** : ce qu'ajoute chacun des autres plugins de la console, le canal à choisir pour recevoir les pré-versions, les types de sources, ce qui sort sur le réseau et ce que le bac à sable des installeurs protège vraiment.

## 2.2.0-rc939 — 29 décembre 2026

- **« Portage PC » dès l'ouverture de Découvrir** : après un redémarrage, la fiche de Super Mario Galaxy disait « Avec émulateur » tant qu'aucune recherche n'avait été faite. La forme du jeu, portage ou émulateur, est maintenant lue tout de suite dans le catalogue de la console.
- **« Turok 2008 » n'est plus proposé parmi les versions de Turok (2015)** : une année plus ancienne écrite sans parenthèses juste après le nom du jeu est reconnue aussi, au choix de la version. Les jeux dont le nom finit par un nombre (Cyberpunk 2077, Anno 1800, FIFA 2005) gardent toutes leurs versions.
- **Plus de soulignement rouge sous les noms de jeux** : le correcteur orthographique est coupé dans « Rechercher partout » (panneau de GameDeck), dans les autres recherches du panneau et dans le nom d'un jeu installé depuis un fichier. Il l'était déjà dans le Catalogue plein écran.

## 2.2.0-rc938 — 29 décembre 2026

- **Des fiches complètes dans Découvrir** : un jeu ouvert depuis une rangée du catalogue en ligne (Super Mario Galaxy, Portal 2…) montre sa taille, ses captures et sa date quand le catalogue de la console les connaît. Avant, ces fiches restaient sans taille ni captures. « Jouer » fonctionne aussi depuis ces fiches pour un jeu installé. Dans le doute sur l'identité d'un jeu, la fiche ne dit rien plutôt que de montrer les faits d'un autre.
- **Un jeu à venir n'est plus confondu avec un ancien du même nom** : « Fable », annoncé pour 2027, était proposé à 136–429 Mo avec des versions mises en ligne depuis 2008. Découvrir ne le propose plus à l'installation. Dans le Catalogue, ces versions restent sous leur nom, sans l'année ni la jaquette du jeu à venir ; Cyberwar, Disciples, Lurking, Quilt et Starcraft étaient dans le même cas. Une version dont le nom porte une année plus ancienne (« Nocturne (1999) ») n'est plus proposée avec celles du jeu récent, au choix de la version non plus.
- **Pas de fausse date de sortie** : la fiche de « Soulcalibur II + HD pack » dans Découvrir ne donne plus le jour de mise en ligne de la version comme date du jeu.
- **Au premier démarrage**, l'index du Catalogue se reconstruit une fois ; les tailles peuvent manquer pendant ce temps.

## 2.2.0-rc937 — 29 décembre 2026

- **La même ligne sous chaque jaquette** : la plateforme et l'année, « PC · 2019 », « Switch · 2023 », « PS2 · 2005 », ou la plateforme seule quand l'année n'est pas sûre. Plus de taille sous une jaquette : elle reste dans la scène, sur la fiche et au choix de la version. Ce que vous avez du jeu (« Installé », « Possédé », « Mise à jour », « Installation 40 % ») ou « Extension » se lit à part, au bout de la ligne, par ses mots ou par son seul signe quand la place manque.
- **Installer depuis Découvrir** pose tout de suite la question du Catalogue (la version conseillée, le disque) : la fiche ne s'ouvre plus une deuxième fois. B ramène au jeu dans Découvrir. En cas d'échec, une phrase dit pourquoi, avec « Réessayer » et « Voir la fiche ».
- **Des erreurs en mots** : « HTTP 502 » devient « Le catalogue en ligne ne répond pas. Réessayez dans quelques minutes. », et « Installer » devient « Réessayer ». Le code reste dans le diagnostic.
- **Des jaquettes à l'endroit** : un jeu dont l'image venait d'une page de téléchargement prend la jaquette verticale que donnent ses autres versions (Mario Kart World, Paper Mario, Super Mario Bros. Wonder…), dans Découvrir comme sur sa fiche.
- **Toutes les collections du catalogue en ligne** sont données à Découvrir, au lieu des trois premières. « Magasin Steam » choisi comme source préférée dans Découvrir vaut « Automatique » dans le Catalogue.
- **Paramètres en grand texte** : « Téléchargements » et « Jeux et lancement » s'écrivent en entier dans la colonne, jusqu'à la plus grande taille de texte.

## 2.2.0-rc936 — 29 décembre 2026

- **Le Catalogue ne montre que ses sources** : plus aucun prix ni promotion de Steam sous les jaquettes, dans la scène de la Sélection ni sur la fiche d'un jeu ; plus de case « Magasin Steam », de « Voir sur Steam », d'« Obtenir » ni de Y « Page du Magasin Steam ». X installe depuis le Catalogue. Les rangées construites sur le Magasin Steam (« Pic de joueurs Steam sur 24 h », « Meilleures ventes Steam », « À venir — listes de souhaits Steam ») et les jeux sans aucune source quittent la Sélection. L'offre de Steam reste dans Découvrir, le magasin commun de NovaHome, qui garde ses prix et ses promotions.
- **Ce que vous avez par Steam reste dit** : un jeu installé, en cours d'installation ou possédé dans la bibliothèque Steam garde « Jouer », « Voir le téléchargement » ou « Voir dans la bibliothèque » ; sa case s'appelle désormais « Bibliothèque Steam ».

## 2.2.0-rc935 — 29 décembre 2026

- **Paramètres aux couleurs des réglages de la console** : les Paramètres de GameDeck (rubrique choisie, interrupteurs, « Suivre la console ») prennent la teinte des réglages de la console, comme ceux de NovaHome et de ConsoleDeck : blanc craie avec la palette Escales. Le reste du Catalogue garde son bleu. La teinte reste réglable dans Paramètres › Apparence, lieu par lieu.
- **Outils de compatibilité : un seul nom** : les lignes qui renvoyaient à « Runtimes & dépendances », une page qui n'existe pas sous ce nom, renvoient désormais à « Outils de compatibilité », en bas de Paramètres › Avancé ; de même pour le message d'erreur de l'installeur et l'étape de l'assistant de démarrage.
- **Clients tiers sans jaquette : une carte dessinée** : Odamex, Toontown Rewritten et ElDewrito, dont le jeu n'est pas un jeu Steam, n'ont plus une case grise vide : une carte à la teinte du Catalogue porte le nom du client et celui du jeu. Sous chaque tuile, le nom du client puis le jeu, comme pour les clients qui ont une jaquette.

## 2.2.0-rc934 — 28 décembre 2026

- **Menu du Catalogue entier en grand texte** : « Catalogue » et « Téléchargements » ne sont plus coupés en deux avec un tiret quand le texte de la console est agrandi ou que la police est plus large que celle du thème. Un mot trop large s'écrit un peu plus petit (jamais sous 16 px pour une ligne, 24 px pour le titre), et les lignes du menu gardent toutes la même taille.
- **Décompression ZIP et tar à priorité basse** : une archive ZIP ou tar décompressée par GameDeck lui-même passe désormais derrière le jeu, comme 7-Zip le faisait déjà (priorité processeur basse, disque en dernier). Le reste du plugin garde sa priorité et répond toujours aussi vite.

## 2.2.0-rc933 — 28 décembre 2026

- **Annuler un téléchargement libère sa place** : le dossier du transfert annulé est supprimé, même quand une décompression ou un programme y écrivait encore au moment de l'annulation. GameDeck attend alors que plus rien n'y travaille, puis réessaie seul (quelques secondes, puis quelques minutes plus tard, et au démarrage suivant). Une suppression qui échoue ne fait plus échouer l'annulation. Seul le dossier du transfert est supprimé : jamais un lien suivi, ni un dossier qu'un autre transfert utilise ou qui contient un jeu.
- **Téléchargements abandonnés** (Stockage) : les transferts torrent annulés qui avaient gardé leurs fichiers y sont proposés, avec leur titre et leur taille, à côté des dossiers sans transfert. Rien n'est supprimé sans votre accord. Un transfert en pause, prêt ou à finir n'y apparaît jamais.
- **Place vérifiée avant un installeur** : un installeur suivi (GOG, Inno Setup) qui ne tiendrait pas sur le disque n'est plus lancé. La ligne dit « Espace insuffisant : X Go nécessaires, Y Go libres » et l'installation reprend seule dès que la place est libérée ; les fichiers téléchargés sont gardés. Ce qu'une tentative précédente avait déjà écrit compte comme place disponible. Un installeur qui s'arrête quand même sur un disque presque plein le dit (« Disque plein : l'installeur s'est arrêté (code 5) avec 143 Mo libres… ») au lieu d'un simple code de sortie.

## 2.2.0-rc932 — 28 décembre 2026

- **Archives .tar.gz, .tar.xz et .tar.bz2** : elles sont décompressées en une seule passe au lieu de deux, de 1,6 à 1,9 fois plus vite selon le format, et la barre avance dès le début. Chaque fichier passe les mêmes contrôles qu'avant. Un fichier qui ne tiendrait pas dans la place libre au départ n'est jamais écrit : la ligne attend la place, comme pour les autres archives.
- **Décompression plus légère** : la ligne de Téléchargements est enregistrée une fois par seconde au plus, au lieu de quatre ou cinq. Une annulation arrête l'extraction tout de suite, et la ligne garde « Annulé ».
- **Outils et images téléchargés** : un serveur qui n'envoie plus que quelques octets de temps en temps ne retient plus le téléchargement indéfiniment. Passé son délai, un téléchargement doit avancer d'au moins 32 Ko/s en moyenne, sinon il s'arrête avec un message clair.

## 2.2.0-rc931 — 27 décembre 2026

- **Fiche du Catalogue** : une version console sans date rejoint son jeu quand elle porte exactement son nom et son édition, comme dans Découvrir. La fiche de Super Mario Galaxy propose ainsi la Switch à côté de la Wii et de la Wii U. Un nom porté par deux jeux différents ne rejoint rien.
- **Steam en anglais** : une offre de Steam sans prix lisible s'appelle « For purchase », et les textes des réglages d'apparence s'écrivent à l'américaine (« color », « gray »).
- **Interface plus légère** : 7,7 Ko de moins chargés au démarrage de Steam et 3,4 Ko de moins à l'ouverture des écrans, sans changement de comportement ni d'apparence.

## 2.2.0-rc930 — 27 décembre 2026

- **Jaquettes** : quand Steam n'a pour un jeu qu'une image fabriquée à partir de sa bannière (FINAL FANTASY XIII-2, LIGHTNING RETURNS), la case du Catalogue prend la jaquette du jeu donnée par le catalogue en ligne, seulement si elle porte le même numéro Steam. Sinon l'image de Steam reste. Un catalogue en ligne lent ou muet ne retarde plus les autres jaquettes de la page.
- **CB Launcher** : sa ligne dit quels jeux il associe tout seul : Call of Duty 2, Call of Duty 4 et Modern Warfare 2 (Solo, Multijoueur), Black Ops 4 (Hors ligne, En ligne).
- **Steam en anglais** : les modes proposés au lancement (« Multiplayer », « Offline »…), les tailles d'un programme après un arrêt et la cible d'une installation (« 1.5 GB ») et les noms de boutons dans les messages (« Continue the install ») sont écrits en anglais. Les messages déjà enregistrés par une version précédente aussi.

## 2.2.0-rc929 — 27 décembre 2026

- **Décompression coupée** : au démarrage, GameDeck retire les dossiers cachés d'une décompression coupée dont la ligne a quitté la liste des transferts (effacée, ou jeu installé par un autre moyen). Le ménage se fait en arrière-plan et ne retarde pas l'ouverture. Le dossier d'une ligne qui peut encore reprendre reste en place, comme tout dossier qui contient un jeu de la bibliothèque ou qui se trouve hors des dossiers de jeux.

## 2.2.0-rc928 — 27 décembre 2026

- **Sauvegardes des parties** : les copies faites à la fin des parties ne remplacent plus que des copies du même genre. Une copie que vous avez faite, ou celle gardée avant une restauration ou une désinstallation, reste après dix parties. La fenêtre d'arrêt et les succès n'attendent plus la fin de cette copie.
- **Annuler** : un téléchargement direct annulé pendant que l'hébergeur impose une attente reste annulé ; l'annulation s'entend aussi pendant l'attente avant un nouvel essai, et arrête aussitôt la décompression d'un .zip ou d'un .tar. Les dossiers cachés d'une décompression coupée, et celui d'un téléchargement ponctuel en erreur, ne restent plus sur le disque. Un téléchargement que vous arrêtez dit « Annulé », jamais « aria2c exited 7 ».
- **Téléchargements directs** : un disque plein s'arrête et le dit, sans nouvel essai ni autre miroir ; chez un hébergeur lent, la progression et la pause suivent les octets reçus. Un torrent en pause ne réécrit plus la liste des transferts à chaque passage.
- **Jouer** : quand des composants Windows manquent, « Jouer » répond tout de suite, les installe puis démarre le jeu ; un second appui ne relance rien. Un jeu lancé par GameDeck reçoit les mêmes arguments, la même langue et les mêmes règles de bibliothèques que par son raccourci Steam. Un lancement qui n'a rien démarré (disque débranché, programme absent) ne compte plus pour « n'a pas démarré les trois dernières fois ».
- **Réparer, mettre à jour, désinstaller** : « Réparer » attend que le jeu soit fermé, une réparation à la fois. Une mise à jour téléchargée pendant que son jeu tourne attend la fin de la partie. Une erreur du disque au milieu d'une désinstallation est dite en clair, le jeu reste dans la liste pour un nouvel essai et l'historique la note.
- **Fiches et Catalogue plus rapides** : le texte français d'une fiche arrive plus tôt et une attente de GameDeck n'est plus gardée comme une réponse de Steam ; les étagères de Découvrir n'attendent plus derrière un sondage du serveur ; le panneau lit son aperçu pendant une synchronisation ; une alerte « quand dispo » est annoncée une fois.
- **Tous les jeux** : « counter-strike 2 » met Counter-Strike 2 avant Counter-Strike 2D. Une tuile sans taille dit l'espace que demande Steam, en estimation (« ≈ 12 Go »), lu en arrière-plan.
- **Manette** : le focus revient sur la tuile après la page du Magasin Steam ou le visionneur d'images ; un seul appui à la fois sur l'action principale d'une fiche ; après « Installer », Téléchargements s'ouvre d'abord.
- **Services** : une demande envoyée au service debrid ou à un hébergeur n'est plus renvoyée une seconde fois après un délai dépassé.

## 2.2.0-rc927 — 27 décembre 2026

- **Changer le Proton d'un jeu** : son association CB Launcher ou Plutonium suit le nouveau Proton. Les modes (Solo, Multijoueur…) restent proposés et « Jouer » démarre avec le nouveau Proton, sans réglage à refaire. Rien n'est téléchargé pour cela.
- **Jaquettes dans « Tous les jeux »** : The Legend of Zelda: Tears of the Kingdom montre sa jaquette au lieu de son image large. FINAL FANTASY XIII-2 et LIGHTNING RETURNS prennent l'image en portrait que Steam leur donne, la même que dans la bibliothèque Steam.

## 2.2.0-rc926 — 27 décembre 2026

- **Recherche dans « Tous les jeux »** : un jeu se trouve aussi sous son nom plus récent, quand une de ses versions le porte (« counter-strike 2 » trouve Counter-Strike: Global Offensive).
- **Jeux de vieilles consoles** : la scène du Catalogue ne donne plus pour année le jour où le paquet a été mis en ligne (Soulcalibur II + HD pack) ; comme sous la jaquette, c'est l'année du jeu ou rien.
- **Programme d'un jeu** : GameDeck ne lit ni n'écrit plus le fichier d'un lanceur tiers. Un jeu dont le lanceur est en place reste « Installé » ; seul le programme du jeu lui-même est proposé quand il a changé de dossier.
- **Catalogue plus solide** : une demande faite au catalogue dont l'identifiant contient un caractère illisible, ou un nombre trop grand, reçoit une réponse au lieu d'une erreur, et l'index du catalogue n'est plus effacé pour autant.

## 2.2.0-rc925 — 26 décembre 2026

- **Un jeu dont le programme a changé de dossier** : quand une seule copie se trouve dans le dossier du jeu, le bouton « Utiliser le nouveau programme » remplace « Réparer l'installation ». Aucun fichier du jeu n'est touché. Avec plusieurs copies, le choix vous revient.
- **Tous les jeux** : chaque page est pleine, sans trou, et aucun jeu n'est sauté ni montré deux fois d'une page à l'autre.
- **Sous les jaquettes** : un jeu de console prêt pour PC dit aussi sa taille ; la ligne n'est plus jamais vide.
- **Noms et images** : plus de nom d'auteur ni de version entre parenthèses, la même écriture que le reste de la page, et la jaquette du jeu d'origine pour une reprise qui n'a pas la sienne.
- **Source préférée** : celle que vous avez choisie dans Découvrir vaut aussi dans le Catalogue.
- **Fiche d'un jeu** : un jeu installé par Steam est « Sur la console », comme dans Découvrir, et le nombre de versions n'est dit qu'une fois connu.
- **Page d'un jeu dans Steam** : « À propos du jeu » s'arrête à la fin d'une phrase ; la pastille « Catalogue » ne touche plus le bouton « Jouer ».

## 2.2.0-rc924 — 26 décembre 2026

- **Les jeux installés ne sont plus jamais effacés par le ménage** : quand une mise à jour contenait un installeur à fenêtre, « Terminer » effaçait le dossier du jeu, parties comprises. Tout nettoyage refuse désormais un dossier qui est, ou qui contient, un jeu de la bibliothèque ; et rien n'est nettoyé tant que la mise à jour n'a pas réussi.
- **Mise à jour d'un jeu ajouté depuis votre bibliothèque Steam** : elle ne compte que si elle atteint le fichier que Steam lance. Un paquet d'une autre forme (une version Linux pour un jeu Windows, par exemple) était posé à côté et dit réussi. En automatique, il n'est plus appliqué, seulement proposé ; à la main, la ligne dit « Mise à jour posée à côté, à choisir » et le jeu garde sa version. Une version affichée à tort ne l'est plus.
- **Recherche**, dans « Tous les jeux » comme à l'accueil : les jeux connus d'abord, où que soit le mot dans leur nom. « mario » donne Super Mario Odyssey et Galaxy, « final fantasy » la série ; les titres que personne n'a reconnus viennent après, les contenus additionnels à la fin.
- **LB et RB** : la rubrique prend le focus dès l'appui, sa page suit.
- **Ce qui est en cours passe devant** : une mise à jour en téléchargement est dite avant « Mise à jour » et « Installé », avec son avancement. Un premier téléchargement par Steam est dit « Installation », et X mène à la page du jeu.
- **Jeu gratuit sur Steam** : X et la première case de la fiche disent « Obtenir » et ouvrent sa page Steam ; la copie du Catalogue vient ensuite.
- **« Possédé »** : seulement pour les jeux que votre compte Steam possède vraiment.
- **Sous les jaquettes** : la promotion de Steam, sinon la taille, sinon l'année. Le plein prix se lit dans la scène et sur la fiche, qui le disent dès qu'il est connu.
- **Images** : plus de logo seul sur un fond noir en guise de décor ; une jaquette du catalogue en ligne remplace une image large posée dans une case haute. Un ancien jeu de console n'est plus daté de sa mise en ligne.
- **Page d'un jeu dans Steam** : la section des amis n'a plus qu'un cadre, sans zéros quand aucun ami n'a le jeu.
- **Mise à jour du catalogue** : interrompue par un jeu, elle reprend moins de deux minutes après la partie, au lieu d'un quart d'heure.

## 2.2.0-rc923 — 26 décembre 2026

- **Une même réponse pour un jeu, partout** : la ligne sous la jaquette, le grand bouton, X et la première case de la fiche disent la même chose, dans le même ordre que Découvrir. Un jeu possédé sur Steam propose d'abord « Voir dans la bibliothèque » ; le Catalogue vient ensuite. Une mise à jour en cours passe avant « Jouer ».
- **Prix et promotions sous les jaquettes** : le prix de Steam (« −60 % 19,99 € ») quand il est connu, sinon la taille, sinon l'année. La fiche dit ce prix dès qu'elle s'ouvre, et l'ordre de ses cases ne dépend plus de la source qui répond la première : Catalogue, Steam, consoles.
- **Ouverture sur un jeu, par toutes les portes** : par l'accueil aussi, le Catalogue s'ouvre sur le jeu quitté, sinon sur le premier, au lieu du menu.
- **Fiches qui ne changent plus sous les yeux** : plus d'anglais au passage ; en attendant Steam, les places de la description, des cases et des captures sont gardées.
- **Jeux sans image** : la jaquette du seul jeu de ce nom exact dans le catalogue en ligne ; sinon une fiche avec une rangée de jeux du même nom ou du même genre. B revient à la fiche d'où l'on vient.
- **Images** : plus de petite image étirée en bannière floue, plus de capture montrée deux fois ; un logo trop sombre laisse la place au nom du jeu.
- **« Clients tiers »** : la même page que « Tous les jeux », avec des jaquettes et deux rangées entières.
- **Recherche** : un nom écrit cherche dans tout le Catalogue, sans garder en silence le genre choisi avant. Sans résultat, « Effacer la recherche » est sous le focus.
- **Noms** : sans ® ni ™, sans année répétée ni mention laissée par une source.
- **« Pendant une partie »** : un seul endroit pour choisir ce que deviennent les téléchargements, les installations et la mise à jour du catalogue, dans Paramètres › Téléchargements et depuis la page Téléchargements. Les réglages déjà faits ne changent pas.
- **Mise à jour du catalogue** : en priorité basse ; elle s'arrête quand un jeu démarre et reprend ensuite, au repos. Un réglage permet de la laisser continuer.
- **Installation** : la version conseillée dit sa taille quand une version équivalente la donne (God of War disait « Taille non fournie »).

## 2.2.0-rc922 — 25 décembre 2026

- **La Sélection s'ouvre sur ses jeux** : le jeu choisi en grand, avec son logo, ses avis, ce qu'il raconte, sa taille et son prix sur Steam, puis une rangée entière de jaquettes, titres compris, et le nom de la rangée suivante. ▼ amène chaque rangée à cette même place. La barre de recherche, la bannière qui tournait et « Explorer les jeux » ne sont plus au-dessus des jeux ; les envies et les catégories ont leur page sous les rangées.
- **Tuiles** : la jaquette seule, plein cadre, puis une ligne utile (l'installation en cours, « Mise à jour », « Installé », « Possédé », la taille ou l'année) et le titre sur deux lignes. Un jeu sans image a une carte à son nom.
- **« Tous les jeux », recherche, envies et catégories** : la même page partout. Une ligne avec la recherche, « Filtres », « Tri » et le nombre de pages, puis deux rangées entières. LT et RT tournent les pages ; ▼ et ▲ au bord aussi, sans changer de colonne. Les filtres et le tri s'ouvrent dans les menus de Steam. Tri par titre ou par année.
- **Fiche d'un jeu** : l'image, l'essentiel, les façons de l'avoir avec leur taille ou leur prix, les avis et quatre captures dès l'ouverture, comme dans Découvrir. « À propos du jeu » montre le texte de la page Steam, plus seulement sa phrase d'accroche.
- **Boutons de la manette** : A ouvre toujours la fiche ; X joue, installe ou montre le téléchargement, comme l'écrit le grand bouton ; Y recherche ; ≡ ouvre les options du magasin.
- **Téléchargements** : chaque bouton a la largeur de son texte, plus aucun mot coupé. Une ligne par jeu (« 18,9 sur 45 Go · 42 % · fin vers 15 h 20 »), avec sa barre, en cours comme en pause ; Y met en pause ou reprend. « Annuler » devient « Arrêter ».
- **Tailles** : comptées comme Steam les compte, donc le même chiffre sur la tuile, la fiche, la fenêtre d'installation et les téléchargements.
- **Version conseillée** : une collection de plusieurs jeux n'est plus proposée d'office pour un seul d'entre eux (« God of War Collection » passait devant les versions de God of War). Elle reste dans « Autres versions ».
- **Mémoire** : la mise à jour du catalogue se fait dans un programme à part, qui rend toute sa mémoire en finissant ; le service ne lit plus le catalogue entier.
- À la première ouverture après la mise à jour, « Tous les jeux » prépare sa liste : la page peut rester vide quelques secondes, une seule fois.

## 2.2.0-rc921 — 25 décembre 2026

- **Versions console** : un « ® » ou un « ™ » dans le nom donné par Steam ne les fait plus disparaître de la fiche (Black Ops 6 : PS5 et PS4). Les recherches sur PCGamingWiki et SteamGridDB n'envoient plus ces signes non plus. Plusieurs versions pour la même console tiennent sur une ligne (« 2 versions »).
- **Jeu déjà sur la console** : un raccourci de la bibliothèque qui porte le nom donné par Steam compte aussi ; la fiche et la tuile disent alors « Installé » et « Jouer », comme dans Découvrir (HITMAN World of Assassination).
- **Année incertaine, pas d'année** : une entrée dont les versions nomment deux jeux différents n'en dit plus aucune. Deux jeux du même nom sur une page disent la leur quand elle est sûre (« Resident Evil 2 (2019) » à côté de « Resident Evil 2 (1998) »).
- **Mêmes noms que dans Découvrir** : le nom du jeu, sans la version ni ce que l'archive ajoute (« Metro Redux », « RESIDENT EVIL 1 »).
- **« Tous les jeux »** : la recherche lit aussi le nom que donnent plusieurs versions d'un jeu (« metro 2033 » trouve METRO 2033 Redux). Un contenu additionnel le dit sur sa tuile et vient après les jeux trouvés.
- **Une seule page** : « Précédent » et « Suivant » ne s'affichent plus quand il n'y a rien à tourner.
- **Images gardées sur le disque** : tant qu'il en reste à retirer, un passage toutes les dix minutes au lieu d'une heure. Rien d'autre ne change : 400 au plus par passage, jamais celles d'un jeu installé ou présent dans Steam, jamais pendant une partie ou un transfert.

## 2.2.0-rc920 — 25 décembre 2026

- **Un jeu, une seule tuile** : deux entrées du Catalogue qui sont le même jeu n'en font plus qu'une dans une recherche, une page de « Tous les jeux », les rangées et le magasin commun (The Witcher 3 et son édition Remastered, deux « Grand Theft Auto » de 1997). Dans sa fiche, « Catalogue · 5 autres versions » ouvre celles de l'autre entrée. Un ancien jeu et son remake gardent chacun leur tuile ; dans le doute aussi.
- **Même nom, même année partout** : le nom que Steam donne au jeu et l'année de sa première sortie, jamais celle de sa mise en vente sur Steam (« Resident Evil 2 (1998) », « Resident Evil 4 (2005) »). Un jeu revendu plus tard dit les deux dans sa fiche (Ninja Gaiden Sigma : « Sortie 2007 », « Sur Steam depuis le 10 juin 2021 »).
- **Jeu Steam retrouvé** : une entrée connue d'IGDB seul rejoint le jeu que Steam vend sous ce nom, si l'année est la même ou s'il est revendu dans une collection (Ninja Gaiden Sigma). Un mauvais titre parmi les versions ne fait plus perdre le numéro (Metro 2033 Redux).
- **HITMAN 3** : « HITMAN World of Assassination », avec son logo, son prix et ses versions console, quelle que soit la porte.
- **Versions console** : cherchées sous chaque nom du jeu ; une sortie plus tardive compte aussi (Resident Evil 4 sur PS3 et Xbox 360).
- **Logos sombres** : un logo sombre d'une seule couleur est dessiné en clair au lieu de laisser la place au titre (Mini Metro).
- **Genres** : un seul mot par genre (« RPG », « Course », « Plateformes », « Beat them all »).
- **Bas de la Sélection** : le nombre de jeux est sous le nom de la catégorie ; le bouton « Actualiser la page » tient sur une ligne.

## 2.2.0-rc919 — 25 décembre 2026

- **« Choisir le jeu sur Steam… »** : dans l'onglet Communauté d'un jeu qui n'est associé à aucun jeu de Steam, et dans ses options avancées. Une liste de huit jeux au plus, avec leur image et leur nom, et « Chercher un autre nom… ». Rien n'est associé sans une confirmation qui nomme les deux jeux ; quand le jeu choisi est déjà une autre entrée du Catalogue, elle dit que les deux ne feront plus qu'un et s'ouvre sur « Annuler ». Une correspondance automatique incertaine ouvre cette liste, et un numéro Steam tapé à la main passe par la même question.
- **Deux entrées réunies** : le jeu installé garde son raccourci Steam, son temps de jeu et la date de sa dernière partie. Ils étaient perdus quand il rejoignait une entrée non installée.
- **« Dernière partie »** dans l'onglet Activité : le jour et la durée (« Hier · 1 h 12 »), les nouveaux succès et les captures d'écran de cette partie. La durée est gardée à partir de cette version.
- **Compatibilité PC** : l'avis de Steam pour le Steam Deck (« Vérifié sur Steam Deck »), à côté de la note ProtonDB.
- **Packs et collections** : ils montrent leurs propres images, plus celles du seul jeu dont ils portent le numéro Steam (Ninja Gaiden: Master Collection, HITMAN 3). Une collection que Steam vend sous ce nom exact retrouve ses faits Steam.
- **Sociétés** : chacune une fois, sans reste de forme juridique ; un éditeur cité parmi les développeurs à côté du studio n'est plus dit développeur. Même règle dans la fiche et dans le magasin commun.
- **Âge** : seulement le classement du pays de la console.
- **Images** : un jeu récent (Call of Duty: Black Ops 6) a sa grande image nette ; une tuile ne garde plus la jaquette du numéro Steam que le jeu avait avant.
- **Titres** : « (GTA) » n'est plus répété après « Grand Theft Auto » ; « Retour à la Sélection » tient sur une ligne.
- **Transfert en attente** : la ligne dit « En attente du réseau » ou « Téléchargeur arrêté », et qu'il reprend de lui-même ; plus de vitesse, de sources ni de minutes sans progression à ce moment-là. Un téléchargement repris après un arrêt de la console ne reste plus « en attente ».
- **Recherche dans « Tous les jeux »** : « call of duty black ops » trouve « Call of Duty: Black Ops » et « baldurs gate » trouve « Baldur's Gate » ; il fallait taper les deux-points et l'apostrophe. Le texte tapé reste clair sur le champ sombre, au lieu de passer au noir.
- **LB et RB** : une grille ne fait plus calculer deux fois la mise en page.

## 2.2.0-rc918 — 25 décembre 2026

- **Un téléchargement direct garde ce qu'il a reçu** : après une coupure, il continue sur le lien suivant quand les deux donnent le même fichier (même longueur, même dernier mébioctet), sinon il repart de zéro. Seuls les octets nouveaux comptent dans la limite des essais, et la ligne dit où le fichier reprend.
- **Une nuit sans réseau** : le téléchargement attend (« En attente du réseau · 40 Go gardés ») et repart seul, au lieu de finir en erreur. Après 24 heures sans réseau, il s'arrête comme avant.
- **Mémoire** : un jeu inconnu du catalogue ne fait plus relire le catalogue entier. Le service garde environ 250 Mo au lieu de 1 Go et plus, et la fiche n'attend plus.
- **LB et RB** : la barre des rubriques et la recherche restent en place, seule la page change ; la Sélection revient aussitôt, sans redemander ce qu'elle vient de recevoir.
- **Démarrage** : le catalogue compact arrive dans Steam par pages, trois fois plus léger ; un changement n'envoie que les jeux concernés.
- **Au repos** : une réponse identique ne redessine plus rien, et les suivis passent à une lecture par minute pendant une partie.
- **Mise en veille** : un transfert qui n'a rien reçu depuis cinq minutes n'empêche plus la console de s'endormir.
- **Numéros, prix et dates de Steam** : demandés pour les tuiles proches de l'écran seulement, et gardés douze heures ; les fiches ouvertes gardent leur part des questions que Steam accepte.
- **« Gérer avec le Catalogue »** complète vraiment la fiche en arrière-plan ; il n'ajoute que les images qui manquent, jamais à la place de celles du raccourci.
- **Raccourcis** : celui d'un jeu à installer n'est retiré que si le jeu est vraiment possédé ou prêté sur Steam, plus sur la seule foi d'un jeu connu de Steam.
- **Client tiers autonome** : page quittée pendant l'installation, son raccourci est créé quand même et sa fin est dite par une notification.
- **Recherche** : le jeu du nom exact présent dans le catalogue local complète une recherche en ligne qui ne le connaît plus (Resident Evil 4 de 2005) ; « Σ » et « Sigma » sont le même mot ; « IO Interactive A » n'est plus un nom de société.
- **Images du catalogue** : le dossier est borné à 2 Go. Partent lentement, à partir du lendemain, celles des jeux ni installés ni présents dans Steam, inutilisées depuis un mois ; elles se retéléchargent à la demande.
- **qBittorrent arrêté** : le débit passe à zéro et la ligne le dit, au lieu de garder la dernière vitesse.
- **Limite de débit pendant une partie** : elle s'applique aussi à un fichier déjà en cours avec aria2.

## 2.2.0-rc917 — 24 décembre 2026

- **Un seul jeu Steam par jeu** : la fiche, les tuiles, le carrousel et le magasin commun rattachent un jeu au même jeu Steam. Un pack ou une collection (« HITMAN 3: The Disruptor Pack / HITMAN World of Assassination », « Ninja Gaiden: Master Collection ») n'est rattaché à aucun ; un numéro que Steam a donné depuis à un autre jeu est remplacé par celui que le Magasin Steam vend aujourd'hui (Call of Duty: Black Ops 6), et la fiche ne garde rien de l'ancien.
- **Magasin Steam** : la ligne n'apparaît que pour un jeu que Steam vend (avec son prix) ou que la bibliothèque contient, jamais vide.
- **Tuiles et carrousel** : les genres sont ceux de la fiche (ceux du Magasin Steam pour un jeu de Steam) et le titre suit le nom que Steam donne au jeu.
- **Description** : le même texte de Steam que Découvrir (Metro 2033 : le texte de sa page quand Steam n'a pas de description courte).
- **Modes de jeu hors Steam** : une seule table, partagée avec NovaHome (« Solo · Coopération »).
- **Titres abîmés** : un titre dont les lettres ont été perdues (« Ninja Gaiden ? ») n'apparaît plus ; un numéro de build n'est plus présenté comme une version.
- **Installé** : la tuile d'un jeu présent par un raccourci de la bibliothèque porte la pastille « Installé », comme sa fiche.
- **Retour à la Sélection** : les rangées du bas reviennent quelques-unes à la fois, sans tâche longue.

## 2.2.0-rc916 — 24 décembre 2026

- **Un jeu déjà sur la console** : un jeu installé par Steam ou présent dans la bibliothèque par un raccourci dit « Jouer » dans la fiche du Catalogue, comme dans Découvrir (« Sur la console · Installé par Steam », « Bibliothèque · Installé ») ; un jeu possédé sur Steam et pas installé propose « Installer avec Steam » ; « Installer avec le Catalogue » n'est plus proposé pour un jeu que la console a déjà.
- **Les mêmes textes que Découvrir** : la description, la date, les genres, les modes, la manette, les langues (avec les sous-titres) et la ligne des qualités suivent un seul module partagé avec NovaHome. Resident Evil 4 (2005) dit « 2005 » et « Sur Steam : depuis le 28 février 2014 » des deux côtés ; les phrases criées en capitales sont retirées, la casse des noms est rétablie, les guillemets suivent la langue.
- **Images** : les tuiles, le carrousel et les fiches n'affichent que les images du jeu lui-même (IGDB, SteamGridDB, Steam), jamais la bannière d'un site de téléchargement.
- **Logos** : à la taille de Découvrir, partie visible du logo, jusqu'à 96 px de haut pour un logo compact.
- **Détails techniques** : une seule date sur la fiche, plus de « Origine non précisée » ni de « Version installée » pour un jeu non installé.
- **Titres** : un titre coupé par sa source est refermé ; un titre écrit dans un autre alphabet n'entre pas dans le magasin commun ; un pack ou une collection n'est plus confondu avec un seul jeu de Steam.
- **Retour à la Sélection** : B depuis une fiche ne relit plus la mise en page de chaque rangée.
- **Amis qui possèdent ce jeu** : une section de la fiche, dessinée comme les autres.
- **Anglais** : guillemets anglais dans les textes anglais.

## 2.2.0-rc915 — 24 décembre 2026

- **Les mêmes faits partout** : un jeu dit la même chose dans la fiche du Catalogue et dans Découvrir. « Presse » est la note Metacritic du Magasin Steam quand Steam la donne, sinon celle des critiques d'IGDB, jamais les deux ; « Avis des joueurs » reprend le libellé de Steam (« Très positif, 93 % sur 612 345 ») ; les genres sont ceux du Magasin Steam dans la langue de Steam ; chaque société est nommée une fois, sans sa forme juridique (« Développement et édition : FromSoftware » quand c'est la même) ; la date est celle que donne Steam (« 25 février 2022 »).
- **Description** : la description courte de Steam, sans son slogan en capitales ni ses intertitres ; un texte mal écrit par une source ou un texte de site de téléchargement n'est jamais repris.
- **Magasin Steam** : la ligne dit comment le jeu tourne (« Windows · Proton »), la promotion et sa date de fin, puis le prix, avec une seule action (« Voir dans le Magasin Steam », « Installer avec Steam » pour un jeu déjà possédé).
- **Versions console** : quand ROMDeck a le même jeu sur une console, la fiche le propose sous « Sur console ».
- **Une seule fiche** : la même fiche, avec les mêmes boutons, qu'on vienne de la Sélection ou de « Tous les jeux » ; le bouton principal dit « Installer avec le Catalogue », comme Découvrir ; « Jeux similaires » est partout.
- **Détails techniques** : un tableau à la manière de « À propos du jeu » ; le nom du site de la version n'apparaît que là ; « Actualiser les informations » est une ligne de la fiche.
- **Retour** : B depuis une fiche rend le focus directement à la tuile, sans passer par le menu de gauche.
- **Images** : une tuile du magasin commun n'utilise que les images du jeu lui-même (IGDB, SteamGridDB, Steam).

## 2.2.0-rc914 — 24 décembre 2026

- **Fiche d'un jeu, comme dans Découvrir** : le jeu en scène sur toute la largeur, sous un voile (son logo ou son titre, « Catalogue · Installé », ses genres, son année, son éditeur), un seul bouton principal (« Jouer » ou « Installer »), puis « Autres sources » avec le prix du Magasin Steam et sa promotion, « Pour ce jeu » (sa page dans la bibliothèque, les jeux similaires, une version écartée, les favoris), « À propos du jeu » et « Captures ».
- **À propos du jeu** : la description en colonne lisible à côté du tableau des faits, dans la langue de Steam ou pas du tout (plus de texte anglais sur une console en français), jamais en capitales (« DEVENEZ 007 » devient « Devenez 007 »), sans ligne de titre ni adresse. Le tableau dit les mêmes choses que Découvrir, avec les mêmes mots et les mêmes dates : sortie (« 24 mars 2023 »), studio, genres, presse, modes de jeu, manette, âge, langues.
- **Captures** : un seul arrêt pour la rangée ; A les agrandit, ◀ ▶ passent de l'une à l'autre. Seules les images du jeu lui-même (IGDB, SteamGridDB, Steam) sont montrées, jamais celles d'un site de téléchargement.
- **Détails techniques** : plus de taille affichée comme version (« From 16.8 GB ») ni de note entre crochets (« V 447 [43.0.-1.0] ») ; la source est dite par son nom, tel que les joueurs le connaissent.
- **Installation** : une version « Linux » d'un jeu que Steam ne vend que pour Windows est dite « Windows · Wine fourni » (le jeu Windows livré avec son propre Wine), jamais comme un portage Linux.
- **Succès** : GameDeck suit l'heure calme de la console telle qu'elle est réglée, le repos et « Ne pas déranger » ; à ce moment, le succès est dit sans son, et jamais par la notification de Steam (qui sonne à toute heure) quand Achievement Customizer est installé.
- **Recherche du Catalogue** : ▲ depuis le champ de recherche ne mène plus à la recherche de Steam.
- **Paramètres plein écran** : les réglages à quelques valeurs ont la liste de la console ; les fenêtres de saisie et d'association ont les boutons de la console.

## 2.2.0-rc913 — 24 décembre 2026

- **Fiche d'un jeu** : la fiche du Catalogue a la même composition que celle de Découvrir — le jeu en scène, son action principale, puis « Autres sources » (sa page du Magasin Steam), « À propos du jeu », « Captures » et les détails techniques à la demande, sur une seule colonne. LB et RB ne la quittent plus ; B la referme, Y ouvre la page du Magasin Steam.
- **Données justes** : une version n'est affichée que si c'en est une. « Version From 16.8 GB » devient « Installé le 3 décembre 2026 », une version datée se lit par sa date et une version trop longue est raccourcie. Une version ne passe pour Linux que si ses fichiers le disent, et un jeu déjà dans la bibliothèque Steam dit « Dans la bibliothèque ».
- **Un seul vocabulaire** : « fiche » pour le magasin, « page du jeu » pour la bibliothèque, « Page du Magasin Steam » pour celle de Steam. Le téléchargeur de torrents, les modules de sources et l'ajout à Steam sont dits avec des mots de joueur ; les noms techniques restent dans les détails techniques.
- **Installation** : l'édition Hypervisor s'installe en un seul appui, ses conditions écrites au-dessus du bouton.
- **Boutons** : les fenêtres de lancement, des hébergeurs et d'un jeu qui s'arrête tout de suite ont les boutons de la console. Les Paramètres ont leur page plein écran, ouverte depuis le panneau.
- **Succès** : aucun son de GameDeck pendant l'heure calme (23 h – 8 h) ni pendant un essai.
- **Sélection** : ◀ ▶ sur « Voir le jeu » déplacent le focus au lieu de changer de jeu.
- **Apparence** : le logo prend les couleurs de la palette Escales ; le kit partagé de la console passe en 4.1.0.

## 2.2.0-rc912 — 24 décembre 2026

- **Icônes** : quand Steam répond pour un jeu par la fiche d'un autre sans son icône (Call of Duty: Modern Warfare 3 et son multijoueur), l'icône est demandée à ce jeu-là. La passe des images est refaite une fois après cette mise à jour, pour les icônes qu'elle n'avait pas trouvées.

## 2.2.0-rc911 — 23 décembre 2026

- **Mises à jour automatiques : toujours une copie de retour** : une mise à jour automatique appliquée plus tard par son installeur (un installeur Inno Setup lancé à côté, un installeur à l'écran) gardait la version remplacée seulement si elle s'appliquait aussitôt ; elle garde maintenant sa copie dans tous les cas, même après un redémarrage de GameDeck pendant l'installeur. Une mise à jour que vous appliquez vous-même suit toujours le réglage.
- **Un jeu adopté garde sa tuile** : quand le Catalogue est ajouté à Steam, un jeu dont vous avez adopté le raccourci (ses réglages Proton, son préfixe et ses images) le garde, même caché ; aucune seconde tuile n'est plus créée pour lui.
- **Icônes** : un jeu dont Steam rattache l'icône à un autre numéro (Call of Duty: Modern Warfare 3) reçoit la sienne ; une image ou une icône qui n'a pas pu être posée est redemandée une heure plus tard, plus une semaine.
- **Magasin commun** : la taille donnée pour un jeu du Catalogue est celle de ses versions complètes, sans ses mises à jour ni une entrée minuscule (Baldur's Gate 3 : de 80 à 160 Go, plus « de 202 Mo »).

## 2.2.0-rc910 — 23 décembre 2026

- **Dans le magasin commun, seulement le jeu** : les captures données pour un jeu du Catalogue sont celles d'IGDB, de SteamGridDB ou de Steam, jamais les bannières d'un site de téléchargement (Undertale montrait quatre images « Pre-Installed », « Reviews »…). Le résumé n'est jamais les notes d'une version (« … Gold Edition Notes: - Items contained… ») ni un texte dans une autre écriture pour un lecteur anglais.
- **Un jeu déjà là par un raccourci** : un jeu que la bibliothèque de Steam lance déjà par un raccourci (installé à la main ou par un autre lanceur) est dit « Installé · Raccourci de la bibliothèque » dans le magasin commun, et « Jouer » lance ce raccourci ; « Installer avec le Catalogue » n'est plus proposé une seconde fois. Le raccourci d'un jeu de console (émulateur, Consoles) ou un lanceur de GameDeck ne compte pas.
- **Un appui rapide n'est plus perdu** : un A pressé sur « Installer » pendant que la fiche associe encore le jeu (« Association au catalogue… ») ouvre la question d'installation dès que le jeu est connu.
- **Sur la page Steam d'un jeu**, « Autre édition · Catalogue » dit « Recherche des versions… » au lieu de « Téléchargement… » pendant que rien ne se télécharge, et la question s'ouvre sans attendre plus de 3 s les informations de Steam.
- **Apparence** (kit commun 4.0.1) : sur une ligne de teinte, ◀ ▶ et Y ne font plus qu'un aperçu ; A l'enregistre, B rend la teinte d'avant. Dans le menu d'accès rapide, ▼ puis ▶ ne change plus la teinte de toute la console sans le vouloir.

## 2.2.0-rc909 — 23 décembre 2026

- **Les boutons de la console, avec ou sans thème** : en plein écran, les boutons gris et carrés de Steam laissent la place à ceux des autres applications de la console, comme dans Découvrir — un contour au repos, l'aplat de la teinte et un léger agrandissement sous le focus, le bouton principal plein (« Jouer », « Installer »), « Annuler » d'un transfert et la confirmation d'une suppression en rouge. Cela vaut pour toutes les rubriques du Catalogue, la fiche d'un jeu, Tous les jeux, les clients tiers, les serveurs, « Depuis un fichier… » et les fenêtres de GameDeck (question avant une suppression, images, annonces) ; la fenêtre d'installation et celles du lancement gardent ceux de Steam pour l'instant. Dans le menu d'accès rapide, les boutons restent ceux de Steam ; dans la page d'un jeu de Steam, les panneaux de GameDeck gardent les boutons de cette page.
- **Des largeurs communes** : la Sélection occupe toute la largeur, Tous les jeux et les clients tiers celle d'une galerie, Téléchargements et ses transferts celle d'une page de réglages, comme dans les autres applications de la console.

## 2.2.0-rc908 — 23 décembre 2026

- **Une apparence au choix** (**Paramètres › Apparence**, une page de plus) : la section commune aux applications de la console. Le réglage suit celui de la console (« Suivre la console ») ou reste propre à GameDeck. Six palettes : Escales par défaut, Veillée, Craie, Ardoise, Menthe 2026 et Personnalisée ; l'aperçu s'affiche dès que le focus arrive sur une carte, A choisit, B rend ce qui était là. S'y règlent aussi la teinte de chaque lieu à la croix, l'encre du fond, la taille du texte, les animations réduites et la densité. La page existe même quand GameDeck est installé seul.
- **Le bleu de Rigel par défaut** : GameDeck est rangé dans le lieu « magasins ». Ses écrans, son panneau et sa fenêtre d'installation prennent la teinte de ce lieu dans la palette choisie, avec ou sans thème, au lieu du vert menthe d'avant. Le vert menthe reste au choix (Menthe 2026).
- **Plus aucune couleur écrite dans GameDeck** : tout passe par les couleurs de la console. Plus de lueur colorée sous le bouton principal ni de dégradé sous le focus, et les couleurs ne sont plus déduites des boutons de Steam.
- **Les cartes dessinées** des clients autonomes (OpenRA, Odamex…) sont redessinées une fois, en ambre sur l'encre graphite, sans halo.

## 2.2.0-rc907 — 23 décembre 2026

- **Avant l'installation d'un jeu Windows**, la fenêtre dit le Proton prévu, l'anti-triche connu du jeu et ce qu'il en est sous Linux (liste publique AreWeAntiCheatYet), et sa note ProtonDB, chacun seulement quand il est connu. La liste est lue au plus une fois par semaine, la note gardée 30 jours : rien n'est demandé à chaque appui.
- **Un seul GE-Proton récent conseillé** : un jeu resté sur un GE-Proton plus ancien, sur un outil qui n'est plus installé ou sur un outil inconnu se voit proposer le GE-Proton le plus récent installé : « Gérer › Proton du jeu… » sur sa fiche, ou Compatibilité dans ses options. Le changement se fait jeu par jeu, après confirmation, et la même place permet de revenir à l'outil d'avant. Rien n'est changé pour tous les jeux d'un coup, aucun outil n'est retiré, et un jeu dont le correctif demande un Proton 10 garde le sien.
- **Mises à jour automatiques des jeux plus sûres** : une mise à jour appliquée d'elle-même garde la version qu'elle remplace pendant 14 jours (« Gérer › Restaurer la version précédente »). Sur le disque du jeu, les fichiers sont déplacés et non copiés : la copie ne prend pas plus de place que l'ancienne version. Si la copie ne tient pas, la mise à jour n'est pas appliquée et attend votre accord. Le réglage reste coupé par défaut.
- **Une mise à jour est dite** : sa fin, réussie ou non, est écrite dans l'historique (versions, automatique ou non, copie gardée, ou « le jeu reste en version … »), et la ligne de Téléchargements dit « Mise à jour automatique terminée · version précédente gardée » ou « Mise à jour non appliquée : le jeu reste en version … ». Aucune notification de plus.

## 2.2.0-rc906 — 23 décembre 2026

- **Un même jeu, une seule fiche dans un magasin commun** : quand un autre plugin réunit les jeux de plusieurs sources (contrat ouvert `nova.stores`), chaque jeu du Catalogue dit ce qui permet de le reconnaître ailleurs : son identifiant IGDB, son année, et un titre qui garde ce qui en fait un autre produit (« Resident Evil 2 (2019) », « Remake », « + HD Project »). Une ligne nommée d'après une édition que son jeu n'a pas (« … The Complete Edition ») ne prête jamais le numéro Steam du jeu.
- **« Installer avec le Catalogue » depuis ce magasin** ouvre directement la fenêtre d'installation du jeu : version, disque, confirmation. B y ramène au magasin, sur la même ligne ; une installation lancée aussi, et la ligne suit sa progression. Rien ne s'installe sans cette fenêtre.
- **« Jouer » depuis ce magasin** lance le jeu comme « Jouer » de sa fiche : par son raccourci Steam, sinon par GameDeck.
- **Une fiche complète** : le magasin reçoit les informations du Catalogue, lues sur la console sans appel réseau : date de sortie, studios, genres, modes de jeu, taille (de la plus petite à la plus grande version) et nombre de versions, version installée, note de la presse, logo et captures. Un jeu en cours d'installation dit sa progression et ouvre sa ligne de Téléchargements.
- **Une installation qui attend de la place ne bloque plus les suivantes** : un jeu prêt après elle s'installe s'il tient sur le disque, puis celle qui attendait est retentée.

## 2.2.0-rc905 — 23 décembre 2026

- **Images des jeux dans la bibliothèque Steam** : un grand visuel qui était une jaquette étirée (300 × 450), une image trop petite ou le fond flou bleuté d'une page de magasin compte désormais comme absent, et une passe de réparation le remplace. Les images officielles de Steam passent en premier quand le jeu Steam est sûr ; sinon une illustration, jamais une capture d'écran du jeu ; à défaut, la jaquette entière posée sur son propre flou, dans le bandeau du grand visuel. Un visuel 16:9 ou une boîte 3:4 déjà en place ne cède que devant l'image officielle de Steam.
- **Logos et icônes** : le logo officiel de Steam quand il manque, et l'icône de Steam du jeu sur les raccourcis de GameDeck qui n'en avaient pas.
- **Unreal Tournament et UT2004 (OldUnreal)** prennent les images officielles de leur jeu Steam au lieu d'une carte avec leur seul titre ; ce qui manque chez Steam garde la carte de la console.
- **Après une installation**, les images mises de côté parce que vous naviguiez sont reposées une minute plus tard, au repos (SuperTux n'avait pas de grand visuel).
- **Une image composée montre son flou** : la jaquette posée dans un cadre l'était sur un fond noir uni, la couleur du voile n'étant pas lue ; le flou de l'image se voit désormais autour d'elle.
- La passe ne touche qu'aux raccourcis de GameDeck (Catalogue et clients tiers), jamais à ceux d'un autre plugin ni aux vôtres, et une image que vous avez choisie reste.

## 2.2.0-rc904 — 23 décembre 2026

- **Fenêtre d'installation** : B recule d'un cran. Un volet ouvert (« Autres versions et méthodes », « Détails techniques ») se replie d'abord, le focus sur son titre ; puis B revient à la liste des versions si vous l'aviez ouverte ; il ne ferme la fenêtre qu'ensuite. La légende du bouton principal dit ce que fait A (« A Installer »), le titre du jeu n'est écrit qu'une fois, et le disque s'appelle « Stockage interne ».
- **Après « Quitter »**, un jeu lancé depuis sa fiche du Catalogue ramène sur cette fiche, et non sur la page Steam de son raccourci.
- **« <jeu> est installé »** : depuis la recherche, ▼ passe par ce moment avant la page.
- **Page Steam d'un jeu que vous possédez** : « Installer » de Steam est le bouton à choisir, et la page le dit ; l'offre du Catalogue passe au second plan (« Autre édition · Catalogue »).
- **Une question, une fenêtre** : retirer un client tiers, supprimer un de ses espaces, restaurer la version précédente d'un jeu ou le désinstaller passent par une fenêtre de confirmation, au lieu de « Appuyer de nouveau pour confirmer ».
- **Des mots de tous les jours** : la rubrique « Clients communautaires » devient « Clients tiers » et tient sur une ligne ; « Pioché dans le Catalogue » ; plus de hook, Decky, Wine, Ludusavi, launcher, provider, MAJ, rollback, torrent, ETA ni workers dans les écrans courants (ils restent dans les détails techniques).
- **Lisible du canapé** : plus de texte sous 16 px en plein écran, pastilles du Catalogue comprises, et plus aucun mot coupé entre deux lettres ; les couleurs suivent les jetons de la console (une seule palette, sombre).
- **Alignés** : sur la page Steam d'un jeu, le panneau du Catalogue prend la marge de Steam au lieu de coller au bord ; dans le menu d'accès rapide, le titre d'un écran s'aligne sur ses sections ; « Depuis un fichier » dit « une archive ou un programme d'installation » plutôt que des extensions.

## 2.2.0-rc903 — 23 décembre 2026

- **Une installation qui manque de place attend au lieu d'échouer** : la ligne de Téléchargements dit « En attente de place sur le disque » et combien il manque. L'archive téléchargée est gardée, et l'installation reprend d'elle-même dès que la place revient : après la désinstallation d'un jeu, ou au passage suivant de la surveillance. « Réessayer » relance tout de suite, à la manette.
- **Un installeur n'est plus arrêté parce qu'il est long** (une version très compressée, par exemple) : seul un installeur qui ne calcule ni n'écrit plus rien pendant vingt minutes est arrêté. Le dossier qu'il avait commencé est alors retiré, l'archive est gardée, et le message dit en clair ce qui s'est passé et quoi faire.
- **Plus d'édition sans fichier à télécharger** : un lien qui exige un compte sur le site de la source (archives réservées aux membres) n'est plus proposé ni essayé, même parmi les hébergeurs d'une méthode résolue au clic ; s'il ne reste aucun autre moyen, l'édition est mise de côté pendant sept jours au lieu d'apparaître dans la liste des versions.
- **Un A pressé juste à l'arrivée sur une fiche** n'est plus perdu : seul l'appui qui a ouvert la fiche, encore tenu, est ignoré ; un nouvel appui agit tout de suite.
- **Noms des lieux** : « Ouvrir le Catalogue en plein écran », « Paramètres » dans le menu rapide et dans ce document ; en anglais, « Multiplayer » au lieu de « Play together ».
- **Le jeu de démonstration n'est plus livré** : la source « GameDeck Demo » ne servait qu'aux essais.

## 2.2.0-rc902 — 23 décembre 2026

- **Le rail du Catalogue est celui de la console** : la rubrique dont la ligne garde le focus s'ouvre d'elle-même, ▶ n'entre que dans la rubrique ouverte (sur une autre ligne, il l'ouvre et le focus reste sur la ligne), B depuis le contenu revient à la ligne de la rubrique, et ◀ depuis le contenu se pose sur la rubrique ouverte au lieu de la plus proche.
- **Paramètres en plein écran** : même rail, mêmes gestes ; B dans une page revient à sa ligne.
- **Interrupteurs** : un réglage qui s'active ou se désactive montre l'interrupteur de la console ; l'état n'est plus écrit en mots à côté du nom, la légende de A dit « Activer » ou « Désactiver ».
- **Compatibilité d'un jeu** : le changement passe par une fenêtre de confirmation, au lieu de « Appuyer deux fois ».
- **Menu d'accès rapide** : une seule flèche de retour en haut, celle de Decky ; les pages de GameDeck n'affichent plus que leur titre.
- **« <jeu> est installé »** : quand une installation se termine pendant que vous attendez sur la fiche du jeu, la fiche laisse la place à ce moment et « Jouer » prend le focus ; si vous êtes ailleurs, le focus reste où vous êtes.

## 2.2.0-rc901 — 23 décembre 2026

- **Mises à jour automatiques qui tournent vraiment** : une fois par jour, au repos (aucun jeu ni transfert en cours, dans la plage choisie), le Catalogue est vérifié et les versions plus récentes des jeux installés sont téléchargées puis appliquées. Le réglage dit la date de la dernière vérification. Une mise à jour écartée n'est toujours pas proposée.
- **Une édition que sa source ne publie plus** n'est plus lancée : GameDeck prend la plus récente de la même source quand vous n'aviez pas choisi une édition précise, sinon il le dit et propose de choisir une autre version.
- **Un seul jeu par jeu Steam** : la version Linux officielle et les versions Windows d'un même jeu sont sur la même fiche. La fenêtre d'installation dit sur quoi le jeu tourne (« Linux » ou « Windows · Proton »), et la version Linux du jeu, proposée en téléchargement direct, passe en tête (une version « Linux » refaite par un tiers garde sa place par date).
- **Une version listée une seule fois** quand deux sources du Catalogue mènent à la même version.
- **Jeux Unreal lancés par une petite amorce** (`<Nom>.exe` à la racine, le vrai programme dans `<Projet>/Binaries/Win64/`) : l'amorce est choisie d'office, même quand les deux noms diffèrent.
- **Le panneau du Catalogue sur la page d'un jeu Steam** se pose dans la page, sous « Installer », « Mettre à jour » ou « Reprendre », et plus au-dessus de la barre du haut ; ▼ depuis « Installer » y entre au lieu de sauter aux onglets, et le panneau remonte au-dessus de la légende des boutons.
- **« <jeu> est installé · Jouer »** s'affiche aussi hors de Téléchargements, sa légende dit « Plus tard », et « Plus tard » rend la main à la page ; un A pressé juste à l'arrivée sur une fiche n'est plus perdu sans réponse.
- **Noms des lieux** : « Magasin Steam » pour le magasin de Steam, « Catalogue » pour celui de GameDeck, « Images » pour l'onglet des captures d'une fiche.

## 2.2.0-rc900 — 23 décembre 2026

- **Rapport de diagnostic** : son en-tête dit simplement ce qu'est GameDeck et où commencer la lecture ; il ne renvoie plus à des fichiers absents du paquet.
- **Commentaires du code** : relus un par un là où le ménage précédent laissait une phrase bancale, une date, une étiquette d'audit ou un renvoi vers un document non publié ; ils expliquent ce que fait le code et pourquoi.
- **Avis de licences** : versions exactes de `@decky/api` (1.2.0) et de `react-icons` (5.7.0), et renvoi vers la bonne section du README.

## 2.2.0-rc899 — 23 décembre 2026

- **Une seule fiche par jeu**, depuis la Sélection, la recherche et Découvrir : elle s'ouvre le focus sur « Installer », ou sur « Jouer » pour un jeu installé, quel que soit le temps de chargement ; la légende de A dit « Jouer ».
- **Le carrousel de la Sélection s'arrête quand le focus est dessus**, et son bouton dit « Voir <jeu> ».
- **Fin d'un téléchargement** : « <jeu> est installé · Jouer » s'affiche dans Téléchargements, le focus sur « Jouer ».
- **Téléchargements vide** dit simplement « Aucun téléchargement en cours » ; y revenir depuis le dock ouvre la rubrique principale du Catalogue.
- **Les collections du Catalogue suivent la langue de Steam** : elles sont renommées sur place, avec leurs jeux et leur place dans les onglets, au lieu d'être créées une seconde fois.
- **Une version écartée le reste** après une synchronisation complète du Catalogue, et une version dont le nom porte d'autres noms après « / » (numéro de build, date) n'est plus prise pour une nouvelle.
- **L'écran de certification de la console** n'est plus dans les réglages.
- **Commentaires du code** : ils expliquent le code, sans étiquette de version ni date d'essai.

## 2.2.0-rc898 — 22 décembre 2026

- **Un nouveau logo** : une grille de jaquettes, celle qui a le focus en menthe. Il accompagne aussi le paquet du plugin.
- **Une page de présentation réécrite**, en français et en anglais : fonctionnalités, compatibilité, installation, premiers pas, écriture d'une source, réglages, confidentialité, dépannage et construction depuis les sources.
- **Un journal des versions pour les utilisateurs**, en français et en anglais.
- **Le dépôt ne contient plus que le plugin** : son code, ce qu'il faut pour le construire, sa documentation, ses licences, son logo et ses captures.
- **Le rapport de diagnostic s'appelle `RAPPORT_DIAGNOSTIC.md`** dans l'archive exportée par **Réglages › Avancé › Diagnostics**.
- **Code nettoyé** : commentaires réécrits en explications techniques, code mort retiré.

## 2.2.0-rc897 — 22 décembre 2026

- **Une mise à jour écartée n'est plus proposée nulle part** : annuler le transfert d'une mise à jour l'écarte aussitôt de la pastille « Mise à jour », de la collection « Catalogue · mises à jour », du compteur du menu rapide et des mises à jour automatiques, jusqu'à ce que la source publie une version plus récente ; la fiche du jeu permet de la proposer de nouveau.
- **Les titres écrits avec une lettre d'un autre alphabet sont reconnus** : un raccourci nommé avec une lettre cyrillique ou grecque qui ressemble à une lettre latine (« Split Fictiоn ») retrouve son jeu dans le Catalogue.
- **Le Catalogue s'ouvre sur la rubrique affichée**, le focus sur sa ligne ; au retour de « Précédent » · « Suivant », le focus revient dans la colonne d'où il venait.
- **La légende de A dit ce que fait A** sur la fiche d'un jeu : « Jouer », « Ouvrir », « Installer »…
- **« Jouer » répond en mots simples**, en français ou en anglais, quand le jeu n'est pas installé, introuvable ou refuse de démarrer.

## 2.2.0-rc896 — 22 décembre 2026

- **Les installations sur une carte SD ou un disque USB sont elles aussi bridées pendant une partie.**
- **La catégorie d'un jeu se choisit dans une liste**, dans le menu d'accès rapide, la catégorie actuelle cochée.

## 2.2.0-rc895 — 21 décembre 2026

- **Une vraie fiche de jeu** dans « Tous les jeux » : grande image, titre, état, « Jouer » ou « Installer » en tête, puis les autres actions et les détails.
- **B dans le Catalogue** ramène à la barre des rubriques, puis quitte le Catalogue.
- **Une installation ne gêne plus le jeu en cours** : pendant une partie, chaque installation est tenue par un débit disque et une priorité bornés.
- **Les raccourcis des jeux à installer** restent rangés dans les jeux cachés de Steam jusqu'à leur installation.

## 2.2.0-rc894 — 20 décembre 2026

- **Les raccourcis des jeux à installer** sont bien rangés dans les jeux cachés de Steam dès le premier démarrage.

## 2.2.0-rc893 — 20 décembre 2026

- **Compatible avec le nouveau client Steam et Decky 4.**
- **Un seul lieu pour tous les jeux** : la rubrique « Tous les jeux » du Catalogue montre les jeux installés d'abord ; les filtres sont repliés derrière « Filtres ».
- **Contenu pour adultes écarté du Catalogue** par défaut, d'après les données de Steam et d'IGDB ; un filtre l'affiche.
- **Les contenus additionnels de Steam** sont reconnus comme tels.
- **Les raccourcis des jeux à installer** sont rangés dans les jeux cachés de Steam et rendus visibles une fois le jeu installé.
- **Les titres gardent leurs signes** (« N++ », « Pac-Man Museum+ »).
- **Installation** : une archive auto-extractible `.run` est dépliée sans lancer son script ; un script qui installerait des paquets du système n'est jamais lancé.

## 2.2.0-rc892 — 20 décembre 2026

- **Tous les jeux du Catalogue triés** : les jeux installés d'abord ; un titre qui n'est qu'un message d'erreur laissé par une source passe à la fin ; la ponctuation en tête d'un titre ne décide plus de sa place.
- **Le menu d'accès rapide** garde la même apparence avec ou sans thème.
- **Typographie française** : espaces insécables avant « : », « ; », « ! », « ? » et dans « ».

## 2.2.0-rc891 — 20 décembre 2026

- **Une recherche répond tout de suite**, sans attendre les informations demandées en arrière-plan.
- **Les interrupteurs disent « Activé » / « Désactivé »** (« On » / « Off » en anglais).
- **Les fichiers écrits par le service** appartiennent à votre compte, plus à root.
- **Recherche plus juste** : le mot le plus rare d'une recherche est exigé ; les contenus additionnels sont reconnus d'après les données du jeu.

## 2.2.0-rc890 — 20 décembre 2026

- **Recherche** : une faute de frappe ne change plus un numéro (« persona 4 » ne donne plus Persona 3 ni 5) ; la recherche d'un mot est plus rapide et utilise moins de mémoire.

## 2.2.0-rc889 — 20 décembre 2026

- **Une recherche en une fraction de seconde**, même sur un catalogue de plus de 30 000 jeux.
- **Tous les mots cherchés comptent** : un titre qui n'en contient qu'une partie n'est plus une réponse ; une faute de frappe reste trouvée.
- **Contenus additionnels et éditions** reconnus d'après leurs données.
- **Des mots simples** à la place des termes techniques dans les réglages et les diagnostics.

## 2.2.0-rc888 — 20 décembre 2026

- **Les jeux de console du catalogue en ligne** sont rangés sous leur console.
- **Une recherche de plusieurs mots compte les mots** et met devant le titre qui les contient tous, dans l'ordre tapé.
- **Le nom du jeu** est affiché, jamais celui d'une de ses versions.
- **Des mots simples** dans la fenêtre d'installation et les réglages, en français et en anglais.

## 2.2.0-rc887 — 20 décembre 2026

- **« Sélection » plus lisible** : chaque partie de la page a son titre et son état.
- **Des mots simples** dans la fenêtre d'installation et le Catalogue.
- **Une seule palette de couleurs** pour toute l'interface.
- **La fin d'un jeu annonce ses succès avec un seul son.**
- **Recherche** : un mot court compte comme un mot entier (« halo » met Halo Infinite avant Dahalo).
- **Une installation qui manque de mémoire** est arrêtée proprement plutôt que poussée dans le fichier d'échange.

## Versions précédentes

Les versions 2.2.0 précédentes ont construit l'essentiel de GameDeck : le Catalogue plein écran et ses rubriques, l'installation en un appui, les téléchargements directs, torrent et en plusieurs parties, les installeurs Windows dans leur propre unité, les mises à jour des jeux avec retour arrière, les clients communautaires et autonomes, l'intégration à la bibliothèque et à la page Téléchargements de Steam, le service debrid, les sauvegardes des parties, l'interface en français et en anglais, et la mise à jour signée du plugin. Leurs paquets restent disponibles dans la page des [versions](https://github.com/GaetRekt/GameDeck/releases).
