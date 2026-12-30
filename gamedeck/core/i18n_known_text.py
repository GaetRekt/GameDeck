"""Messages a job or the history keeps, known in both languages.

A message is stored in the language of the moment it was written: « Installation terminée » stayed French in an
English interface, « Direct download · volume 3/9 » stayed English after Steam went back to French. `i18n.shown`
gives it in the current language when it is sent to the screen. Each pair passed to `tr` is learnt while GameDeck
runs; these are the ones a job written by an earlier run, or written without `tr`, most often shows. Digits are free
(« volume 1/2 » stands for every volume), and a pair may be one part of a message cut by « · ».
"""

PAIRS = (
    # The end of a job
    ('Installation terminée', 'Install complete'),
    ('cette édition se connecte à un compte Epic au premier lancement', 'this edition signs in to an Epic account at first launch'),
    ('le multijoueur de cette édition passe par une connexion Epic', 'the multiplayer of this edition goes through an Epic sign-in'),
    ('édition sans correctif : le jeu demande Steam', 'edition without its fix: the game asks for Steam'),
    ('Annulé', 'Cancelled'),
    ('Échec installation', 'Install failed'),
    ('Échec du transfert', 'Transfer failed'),
    ('Installation automatique impossible', 'Automatic install failed'),
    ('Installation interrompue', 'Installation interrupted'),
    ('Installation interrompue · fichiers conservés', 'Installation interrupted · files kept'),
    ('Installeur arrêté', 'Installer stopped'),
    ('Finalisation', 'Finishing'),
    ('Retiré · le jeu avait été désinstallé', 'Removed · the game had been uninstalled'),
    ('Remplacé par la méthode suivante', 'Replaced by the next method'),
    ('échec', 'failed'),
    ('Espace disque insuffisant', 'Not enough space on the disk'),
    ('Dossier de destination refusé', 'Destination folder refused'),
    ('Fichiers téléchargés supprimés ou inaccessibles', 'Downloaded files deleted or unreachable'),
    ('Bloqué · source incompatible', 'Blocked · incompatible source'),
    # Transfer phases
    ('Téléchargement direct', 'Direct download'),
    ('Reprise du téléchargement…', 'Resuming the download…'),
    ('Reprise du téléchargement direct demandée', 'Direct download resume requested'),
    ('Reprise directe · volume 1/2 déjà validé', 'Direct resume · volume 1/2 already checked'),
    ('Repli miroir', 'Mirror fallback'),
    ('Miroir 1/2 inaccessible', 'Mirror 1/2 unreachable'),
    ('repli suivant', 'next fallback'),
    ('miroir 1 en échec', 'mirror 1 failed'),
    ('nouveau départ dans 1 s', 'new start in 1 s'),
    ('déjà validé', 'already checked'),
    ('lien de l’hébergeur', 'host link'),
    ('attente imposée par l’hébergeur', 'wait imposed by the host'),
    ('Lien demandé à l’hébergeur · il peut imposer une attente', 'Link asked of the host · it may impose a wait'),
    ('Fichier local retrouvé · prêt à reprendre l’installation', 'Local file found · ready to resume the installation'),
    ('Vérification des fichiers', 'Checking files'),
    # Unpacking and installers (the frontend reads « Unpacking », « Preparing 7-Zip automatically », « Processing the archive »)
    ('Décompression · 1 %', 'Unpacking · 1 %'),
    ('Décompression en cours · progression non fournie par le moteur', 'Unpacking · progress not reported by the engine'),
    ('Décompression terminée · vérification du contenu', 'Unpacking finished · checking the content'),
    ('Décompression terminée · recherche du lanceur', 'Unpacking finished · looking for the launcher'),
    ('Décompression · progression fournie par l’installeur', 'Unpacking · progress reported by the installer'),
    ('Préparation automatique de 7-Zip · vérification de l’outil', 'Preparing 7-Zip automatically · checking the tool'),
    ('Traitement de l’archive · le moteur ne fournit pas de nouvelle mesure', 'Processing the archive · the engine gives no new measurement'),
    ('Décompression · plus de mesure depuis 1 min', 'Unpacking · no new measurement for 1 min'),
    ('Extraction terminée · sélection requise', 'Extraction finished · choice needed'),
    ('Extraction terminée · lanceur trouvé', 'Extraction finished · launcher found'),
    ('Extraction terminée · choisir l’exécutable', 'Extraction finished · choose the executable'),
    ('Extraction GOG terminée · vérification et placement', 'GOG extraction finished · checking and placing'),
    ('Extraction LinuxRuleZ en cours', 'LinuxRuleZ extraction under way'),
    ('Installeur terminé · vérification du lanceur', 'Installer finished · checking the launcher'),
    ('Installeur terminé · application sur le jeu installé', 'Installer finished · applying to the installed game'),
    ('Mise à jour appliquée · enregistrement', 'Update applied · saving'),
    # The history
    ('Téléchargement en file', 'Download queued'),
    ('Désinstallation terminée', 'Uninstall complete'),
    ('Déjà au bon endroit', 'Already in the right place'),
    ('Opération lancée en arrière-plan', 'Operation started in the background'),
    # A job cut by a restart, a list of games to add lost: the button each names, as kept by an earlier run
    ('reprendre avec « Continuer l’installation ».', 'pick up again with “Continue the install”.'),
    ('Liste des jeux à ajouter perdue · relancer « Ajouter tout »', 'The list of games to add was lost · run “Add the whole catalog” again'),
)

# Pieces found inside a longer error (« volume 2/9: tous les miroirs ont échoué: HTTP 403 »), replaced where they stand.
FRAGMENTS = (
    ('Téléchargement direct : ', 'Direct download: '),
    ('tous les miroirs ont échoué', 'every mirror failed'),
)


def constant_pairs():
    """Messages kept as constants by their modules, read when the first message is shown (no import cycle)."""
    out = []
    for module, names in (('gamedeck.core.install_memory', ('WAITING', 'HELD')),
                          ('gamedeck.core.installer_stall', ('STALL_MESSAGE', 'RESUMED_MESSAGE')),
                          ('gamedeck.domains.install_next_method', ('NONE_LEFT',))):
        try:
            mod = __import__(module, fromlist=['_'])
        except Exception:
            continue
        out.extend((getattr(mod, n, ''), getattr(mod, n + '_EN', '')) for n in names)
    return [(fr, en) for fr, en in out if fr and en]
