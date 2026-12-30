"""What the Steam launcher script adds to a game's start, for a start by GameDeck itself.

« Jouer » from GameDeck (a game without its Steam shortcut, or « Forcer le lancement ») started the bare program: the
package's own arguments (``launch_data``, e.g. a ``--bundle-dir`` a game cannot start without), the Unreal language and
the library rules of a community client were only in the script Steam runs. A game that started from Steam could fail,
or start in another language, from GameDeck. Both starts now take them from the same functions.
"""
WINDOWS = ('wine', 'proton', 'umu')


def merge_rule(env, rule):
    """Adds ``rule`` (``name=n,b``) to WINEDLLOVERRIDES unless that library is already set — the script's ``gd_of_add``."""
    key = rule.split('=', 1)[0].lower().replace(' ', '')
    current = str(env.get('WINEDLLOVERRIDES') or '')
    hay = ';' + current.lower().replace(',', ';').replace(' ', '') + ';'
    if f';{key}=' in hay:
        return
    env['WINEDLLOVERRIDES'] = f'{current};{rule}' if current else rule


def same_as_script(game, env, cmd):
    """``cmd`` with the game's arguments after it; ``env`` with the client's library rules."""
    from .launch_data import arguments
    from .launcher_loader import client_rules
    if str(game.get('runner') or 'native') in WINDOWS:
        for rule in client_rules(game):
            merge_rule(env, rule)
    return [*cmd, *(str(a) for a in arguments(game))]
