"""A launch mode's name in the interface's language.

A mode keeps the French name it was set up with (community_cb_config, community_plutonium_recipe): it is part of the plan
the shortcut asks with, so it is never rewritten. The question at launch says it in the interface's language; a name not
known stays as it is."""
from .i18n import tr

_ENGLISH = {'Solo': 'Single-player', 'Multijoueur': 'Multiplayer', 'Hors ligne': 'Offline', 'En ligne': 'Online',
            'Connexion et mise à jour Plutonium': 'Plutonium sign-in and update'}


def mode_word(label):
    said = str(label or '')
    return tr(said, ' / '.join(_ENGLISH.get(part, part) for part in said.split(' / ')))
