"""The user's preferred language for installed games: which repack archives are downloaded, and the game's own setting."""


def preferred_language(settings):
    """The user's language for installed games (a Steam API language name), or '' when none is set."""
    try:
        value = str((settings.get() or {}).get('games_language') or '')
    except Exception:
        return ''
    from .game_language import NAMES
    return value if value in NAMES else ''


def torrent_language(pipeline, job, torrent):
    """Once per transfer: do not download the other languages' archives of a selective repack; then, while it runs, give
    way when the swarm cannot provide the chosen language. Job fields to record."""
    if job.get('language_files') is not None:
        import time
        from .torrent_language import follow
        return follow(pipeline.qbit.client, job, torrent, time.time(), getattr(pipeline, '_log', None))
    from .torrent_language import apply
    return apply(pipeline.qbit.client(), job, torrent, preferred_language(getattr(pipeline, 'settings', None)), getattr(pipeline, '_log', None))


def apply_preferred_language(game, known, settings, ctx=None, logs=None):
    """On a first installation: set the game to the preferred language when GameDeck recognises how and the game ships it."""
    language = preferred_language(settings)
    if not language or known or game.get('steam_native_link') or game.get('adopted_shortcut'):
        return None
    from . import game_language
    try:
        state = game_language.describe(game, ctx)
        if not state.get('supported') or state.get('current') == language or language not in {row['id'] for row in state.get('options') or []}:
            return None
        result = game_language.apply(game, language, ctx)
    except (ValueError, OSError):
        return None
    if logs and result.get('changed'):
        logs.add('info', f"Langue demandée au jeu à l’installation : {game.get('title')} → {result.get('label')}")
    return result
