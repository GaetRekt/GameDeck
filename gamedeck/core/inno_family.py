"""Installer families recognised from the setup's own bytes, when no byte-bound profile exists.

A family never proves what a setup will do: it only lets the private gate *look* for the
family's locked splash and menu. Every input stays in the owned private display and is sent
only after that exact artwork is recognised there; otherwise the setup runs as before.
"""

DODI_FAMILY_ID = 'dodi-family-v1'
# PE version resource of every DODI setup measured on a console (CoD2, World at War, CoD4,
# Black Ops, Black Ops II, Modern Warfare 3; three template sizes, 2019-2021).
_COMPANY = 'CompanyName'.encode('utf-16-le')
_DODI = 'DODI-Repacks'.encode('utf-16-le')
_INNO = 'This installation was built with Inno Setup.'.encode('utf-16-le')

DODI_FAMILY = {
    'id': DODI_FAMILY_ID, 'family': 'dodi',
    'private_startup_gate': 'dodi-up-v1', 'private_startup_drag': False,
    'private_startup_focus_click': True, 'private_install_menu': DODI_FAMILY_ID,
    'private_title_progress': True, 'ignore_optional_web_links': True,
    'message': 'Installation DODI · gabarit reconnu, déverrouillage privé si son écran d’accueil apparaît',
}


FITGIRL_FAMILY_ID = 'fitgirl-family-v1'
_COPYRIGHT = 'LegalCopyright'.encode('utf-16-le')
_FITGIRL = 'FitGirl'.encode('utf-16-le')
# Every FitGirl setup reviewed on a console keeps its game files in the fixed component "text" and
# puts redistributables (VC++, .NET, XNA, DirectX) in optional ones whose files are fetched by
# the wizard; a silent, offline run aborts on the first of them (Black Ops II, Modern Warfare 2).
FITGIRL_FAMILY = {
    'id': FITGIRL_FAMILY_ID, 'family': 'fitgirl', 'components': 'text', 'ignore_optional_web_links': True,
    # Its own QuickSFV window never closes in a silent run (Modern Warfare 2): GameDeck re-hashes the listed files, then closes it.
    'postinstall_verifier': 'quicksfv-md5-family-v1',
    'message': 'Fichiers du jeu · gabarit FitGirl reconnu, redistribuables optionnels exclus ; dépendances à vérifier au lancement',
}


def _value_follows(data, key, value):
    at = data.find(key)
    # The value follows its key in the same version block.
    return at >= 0 and value in data[at:at + 256]


def family_policy(data):
    """Family of an unreviewed Windows setup, or None. ``data`` is the whole file."""
    if not isinstance(data, (bytes, bytearray)) or data[:2] != b'MZ' or _INNO not in data:
        return None
    if _value_follows(data, _COMPANY, _DODI):
        return dict(DODI_FAMILY)
    if _value_follows(data, _COPYRIGHT, _FITGIRL):
        return dict(FITGIRL_FAMILY)
    return None
