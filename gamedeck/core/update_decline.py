"""An update the player set aside is no longer offered.

Forza Horizon 6's update (461.691 → 483.970, 128 GB) was cancelled at the user's request; the Catalogue
went on offering it everywhere — the « Mise à jour » badge, the collection « Catalogue · mises à jour », the update count of
the Quick Access tab, a line of the console's history — and every synchronisation with automatic updates tried to start it
again. Now the version an update transfer was cancelled for (or the one the player sets aside from the game's page) is kept
on the game's library row (``update_declined``) and the Catalogue reads it where it lists a game's update releases
(``update_origin.update_sources``): that version and older ones are not offered, nor started by an automatic update; a newer
one is offered again. A version chosen by hand in the list of versions stays possible, and the offer can be asked back."""
from __future__ import annotations

from .versioning import newer

FIELD = 'update_declined'


def declined_version(entry) -> str:
    """The version set aside for a catalogue row or a library row, '' when none."""
    if not isinstance(entry, dict):
        return ''
    return str(entry.get(FIELD) or '').strip()[:120]


def beyond_declined(sources, declined):
    """The releases still offered: every one when nothing is set aside, else only those newer than the declined one."""
    declined = str(declined or '').strip()
    if not declined:
        return list(sources or [])
    return [s for s in sources or [] if isinstance(s, dict) and newer(str(s.get('version') or '').strip(), declined)]


def _settle(catalog, catalog_id):
    """The catalogue's row (its file, its index) brought to what the library now says: the badge, the collection and the
    list of updates read it."""
    try:
        return catalog.reconcile(catalog_id) if catalog is not None and catalog_id else None
    except Exception:
        return None


def remember_cancelled_update(library, job, offered='', catalog=None) -> dict | None:
    """An update transfer cancelled by the player: its target version is set aside on the game it was updating.

    ``job`` is the transfer's record (``update_mode``, ``update_target_game_id``, ``update_to_version``); ``offered`` the
    version the Catalogue offered when the job does not say it (a transfer started before). Nothing for an install."""
    if not isinstance(job, dict) or not job.get('update_mode'):
        return None
    game_id = str(job.get('update_target_game_id') or '').strip()
    version = str(job.get('update_to_version') or offered or '').strip()[:120]
    if not game_id or not version or library is None:
        return None
    result = library.merge(game_id, {FIELD: version})
    if not result.get('ok'):
        return None
    _settle(catalog, job.get('catalog_id'))
    return {'game_id': game_id, 'version': version}


def set_aside(library, catalog, catalog_id, aside=True) -> dict:
    """The game's page: set the offered update aside (``aside``), or ask for the offer back."""
    from .i18n import tr
    entry = catalog.get(catalog_id) if catalog is not None else None
    if not entry:
        return {'ok': False, 'error': tr('Ce jeu n’est plus dans le Catalogue.', 'This game is no longer in the Catalog.')}
    game_id = str(entry.get('installed_game_id') or '').strip()
    if not entry.get('installed') or not game_id or library.get(game_id) is None:
        return {'ok': False, 'error': tr('Ce jeu n’est pas installé.', 'This game is not installed.')}
    if not aside:
        library.merge(game_id, {FIELD: None})
        return {'ok': True, 'declined': '', 'entry': _settle(catalog, catalog_id)}
    version = str(entry.get('update_version') or '').strip()[:120]
    if not version:
        return {'ok': False, 'error': tr('Aucune mise à jour n’est proposée pour ce jeu.', 'No update is offered for this game.')}
    library.merge(game_id, {FIELD: version})
    return {'ok': True, 'declined': version, 'entry': _settle(catalog, catalog_id)}
