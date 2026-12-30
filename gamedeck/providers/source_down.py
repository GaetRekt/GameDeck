"""What the player reads when a source's own list cannot be read: the source, never the game.

A source whose list answers 404 made « Installer » say « Ce fichier n'est plus sur le serveur », as if the game's own file were
gone while it still answered."""
from ..core.i18n import tr

_UNREADABLE = ('illisible', 'unreadable', 'json', 'manifest root', 'manifest schema', 'hydra items')


def _status(exc):
    """The HTTP status the source answered with, 0 for any other failure."""
    seen = 0
    while exc is not None and seen < 8:
        code = getattr(exc, 'code', None)
        if isinstance(code, int):
            return code
        exc, seen = exc.__cause__ or exc.__context__, seen + 1
    return 0


def source_down(provider, exc):
    name = str(getattr(provider, 'name', '') or getattr(provider, 'id', '') or '').strip()[:80]
    if name.casefold().startswith('gamesourcehub'):
        return tr('Le catalogue en ligne ne répond pas. Réessayez dans quelques minutes.', 'The online catalog is not answering. Try again in a few minutes.')
    if _status(exc) in (404, 410):
        return tr(f'La liste de la source « {name} » n’est plus à son adresse. Le jeu n’est pas en cause : réessayez plus tard, ou choisissez une autre source.',
                  f'The list of the source “{name}” is no longer at its address. The game is not at fault: try again later, or choose another source.')
    if any(word in str(exc).casefold() for word in _UNREADABLE):
        return tr(f'La liste de la source « {name} » est illisible. Le jeu n’est pas en cause : réessayez plus tard, ou choisissez une autre source.',
                  f'The list of the source “{name}” cannot be read. The game is not at fault: try again later, or choose another source.')
    return tr(f'La source « {name} » ne répond pas. Réessayez dans quelques minutes, ou choisissez une autre source.',
              f'The source “{name}” is not answering. Try again in a few minutes, or choose another source.')


class SourceDown(RuntimeError):
    """A source whose list cannot be read, in the player's words; the reason itself is its cause."""


def reason(exc):
    """What the log keeps of a failure: the technical reason too, which the player is not shown."""
    return f'{exc} [{type(exc.__cause__).__name__}: {exc.__cause__}]' if isinstance(exc, SourceDown) else str(exc)


async def named(provider, loading):
    """The first load of a source, asked for one of its games: its failure names the source."""
    try:
        return await loading
    except Exception as exc:
        raise SourceDown(source_down(provider, exc)) from exc
