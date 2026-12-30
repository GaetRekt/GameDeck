"""Byte-bound component policies reviewed from actual setup metadata and logs."""
PROFILES = {
    # Exact setup, a console: click/release restores the lock's child focus before Up.
    # Kept /VERYSILENT: actual extraction and exit 0 observed, no Xalia override.
    '540f1de90ba019b9e46f32faf03a0bd85865d7dd347db86f4649409a722d1077': {
        'id': 'cod2-dodi-private-v2', 'size': 6788830,
        'private_startup_gate': 'dodi-up-v1', 'private_startup_drag': False,
        'private_startup_focus_click': True, 'private_install_menu': 'cod2-grey-v1',
        'private_title_progress': True, 'ignore_optional_web_links': True,
        'message': 'Installation DODI · déverrouillage privé et progression fournie par le setup',
    },
    # Same DODI template as CoD2 (World at War repack of 2019). Left on
    # /VERYSILENT it waited 18 minutes on the locked splash; focus click, Up and the grey
    # Install tile were then delivered by hand in its private display: extraction, exit 0.
    'd4292c6e8f9c4fe616ed5da8c7c2a91e33e4c0c35a01a7087d00e3e604c5c472': {
        'id': 'waw-dodi-private-v1', 'size': 6788859,
        'private_startup_gate': 'dodi-up-v1', 'private_startup_drag': False,
        'private_startup_focus_click': True, 'private_install_menu': 'cod2-grey-v1',
        'private_title_progress': True, 'ignore_optional_web_links': True,
        'message': 'Installation DODI · déverrouillage privé et progression fournie par le setup',
    },
    # Missing optional C++ bootstrap, actual setup/components read.
    '5eb281f8ce80ffcc9f83899eb8da696957d01207d7c13dc7af55a15d35c3c25f': {
        'id': 'tinyglade-fitgirl-main-v1', 'size': 5589950, 'components': 'text',
        'postinstall_verifier': 'quicksfv-md5-v1', 'ignore_optional_web_links': True,
        'manifest_sha256': 'a7742cfe74ed6788f923e556f9e1764891024bef0af23cad069b1b65350e7037', 'manifest_files': 1648,
        'verifier_sha256': 'a6371461da7439f4ef7008ed53331209747cba960b85c70a902d46451247a29c',
        'message': 'Fichiers du jeu · vérification MD5 après copie ; redistribuables optionnels exclus, prérequis gérés au lancement',
    },
    # The full supplied manifest passed before reviewing this wait.
    '34b686bac4c1bf52cfa5df1489257ea878d4d214cade5d2cdbdfa8e91a96cb65': {
        'id': 'silksong-fitgirl-main-v1', 'postinstall_verifier': 'quicksfv-md5-v1',
        'manifest_sha256': 'a60c86e563e6db0cb1bfc30b1581ad99e763224edb4422ad722179b2a1411308',
        'manifest_files': 2262, 'components': 'text',
        'verifier_sha256': 'a6371461da7439f4ef7008ed53331209747cba960b85c70a902d46451247a29c',
        'size': 4588460,
        'message': 'Fichiers du jeu · vérification MD5 après copie ; DirectX web exclu, prérequis gérés au lancement',
    },
    '20107cfa0afd2a93b35d10ed4dd7989c8442850cd6e096e3225a3141214a8dd6': {
        'id': 'small-saga-dodi-startup-v1', 'size': 2463059,
        'private_startup_gate': 'dodi-up-v1', 'private_install_menu': 'small-saga-v1', 'disable_xalia': True, 'allow_startup_retry': True, 'ignore_optional_web_links': True,
        'message': 'Installation DODI automatisée · déverrouillage et copie dans son affichage privé',
    },
    # Innoextract debug metadata and the real Inno log.
    # text is fixed; dotnet4full/xna copy absent files from {tmp}, while their
    # downloader wizard is bypassed by /VERYSILENT. DirectX is optional as well.
    'fcf979c5f116e4213e825c8582455b0fb7ce1453ccbadcb9158380635b37f402': {
        'id': 'stardew-fitgirl-main-v2', 'postinstall_verifier': 'quicksfv-md5-v1',
        'manifest_sha256': 'c1da78c2f350de370865cd81df3ef229ffb9552b11d183a99d93ab3395b1b2c4', 'manifest_files': 3777,
        'manifest_ignored_line_sha256': '9f8bff1e30112feaad996e3af9f5f012b07040ed447c2e0152379f8681c061cf',
        'verifier_sha256': 'a6371461da7439f4ef7008ed53331209747cba960b85c70a902d46451247a29c', 'size': 5383362, 'components': 'text',
        'message': 'Fichiers du jeu · redistribuables optionnels exclus (.NET 4, XNA, DirectX) ; dépendances à vérifier au lancement',
    },
    # a console exact Inno metadata, missing external XNA MSI and
    # embedded manifest reviewed. This selects payload, not runtime readiness.
    'bd5d3692bdae1e05b6b8cc7cfeb4e2730032c940417317eaaa8fadd79fbf3024': {
        'id': 'carrion-fitgirl-main-v1', 'size': 3843618, 'components': 'text',
        'postinstall_verifier': 'quicksfv-md5-v1', 'ignore_optional_web_links': True,
        'manifest_sha256': '168315c78b35506fd3249529086aba040356b32cdccce6e9d9a691bfa619d83d', 'manifest_files': 240,
        'verifier_sha256': 'a6371461da7439f4ef7008ed53331209747cba960b85c70a902d46451247a29c',
        'message': 'Fichiers du jeu · vérification MD5 après copie ; XNA et DirectX optionnels exclus, dépendances à vérifier au lancement',
    },
}
