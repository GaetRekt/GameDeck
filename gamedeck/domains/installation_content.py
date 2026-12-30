"""Installation safety for full-game vs update-only releases."""
from __future__ import annotations

from ..core.release_content import is_update_only
from ..core.i18n import tr


UPDATE_ONLY_ERROR = (
    "Cette version contient uniquement une mise à jour. "
    "Installer d’abord un jeu complet, puis l’appliquer depuis Mise à jour."
)
UPDATE_ONLY_ERROR_EN = "This version holds only an update. Install a full game first, then apply it from Update."


def fresh_install_source(entry, selected, provider='', source_id=''):
    """Choose a safe source for a fresh install without hiding explicit choices.

    If the caller explicitly selected a concrete update-only release, return it so
    the common install guard can explain why it is refused. For automatic/default
    choice, prefer the first non-metadata source that is not update-only.
    """
    if not isinstance(selected, dict) or not is_update_only(selected):
        return selected
    if str(source_id or '').strip():
        return selected
    sources = list((entry or {}).get('sources') or [])
    if provider:
        same = [s for s in sources if str(s.get('provider') or '') == str(provider)]
        candidates = same or sources
    else:
        candidates = sources
    usable = [s for s in candidates if str(s.get('kind') or '') != 'metadata' and not is_update_only(s)]
    if not usable:
        usable = [s for s in candidates if not is_update_only(s)]
    return usable[0] if usable else selected


def reject_update_only_fresh_install(item, extra=None):
    """Return a stable RPC error for update-only payloads outside update mode."""
    if is_update_only(item) and not bool((extra or {}).get('update_mode')):
        return {
            'ok': False,
            'error': tr(UPDATE_ONLY_ERROR, UPDATE_ONLY_ERROR_EN),
            'requires_installed': True,
            'content_kind': 'update',
        }
    return None
