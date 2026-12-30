"""Persistent per-game version override helpers.

A manually declared local version is user state, not a detection hint. Keep it
separate from the mutable/detected ``version`` field so catalogue reconciliation,
shortcut refresh and metadata work cannot silently erase it.  The legacy
``adopted_version_method == 'manual'`` form is treated as an implicit override so
upgrading from older GameDeck releases does not lose an already-entered value.
"""


def manual_game_version(game):
    if not isinstance(game, dict):
        return ''
    manual = str(game.get('manual_version') or '').strip()
    if manual:
        return manual
    if str(game.get('adopted_version_method') or '').strip().lower() == 'manual':
        return str(game.get('version') or '').strip()
    return ''


# A version recorded for an adopted game whose launched file no update reached (adopted_update.read_launched_versions):
# {game: ((recorded version, launched file), version of that file)}. Kept in memory, the library is not rewritten.
_NOT_LAUNCHED = {}


def not_launched(game, version):
    _NOT_LAUNCHED[str(game.get('id') or '')] = ((game.get('version'), game.get('executable')), version)


def effective_game_version(game):
    if not isinstance(game, dict):
        return None
    manual = manual_game_version(game)
    if manual:
        return manual
    recorded, launched = _NOT_LAUNCHED.get(str(game.get('id') or ''), (None, None))
    return (launched or None) if recorded == (game.get('version'), game.get('executable')) else game.get('version')


def clear_manual_version(game):
    if isinstance(game, dict):
        game.pop('manual_version', None)
        game.pop('manual_version_set_at', None)
        if game.get('adopted_version_method') == 'manual':
            game['adopted_version_method'] = 'release'
    return game
