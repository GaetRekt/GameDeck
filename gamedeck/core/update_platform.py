"""An update keeps the platform of the game it updates.

Measured on a console: Trine 2 and Project Zomboid, installed from the Linux release of a source,
were offered that source's Windows release as their update — the newest version of the same published source. An
update is laid over the installed folder and keeps its runner: it would have put a Windows build under a native
launcher.

What a release's files are for is what its source said of them (``payload_platforms``), or what was remembered of
it (release_platform_memory) — never the catalogue's ``platforms``, which mixes in the platforms of the game. The
platform of an installed game is the one of its runner when the library row is at hand, otherwise the one of the
release it came from. A release known to be for other systems than the game's is not its update. Whenever one of the
two is not known nothing changes: the release stays a candidate, as before.
"""
from . import release_platform_memory as memory
from .release_platform_memory import systems
from .i18n import tr

WINDOWS_RUNNERS = {'proton', 'umu', 'wine'}
NAMES = {'windows': 'Windows', 'linux': 'Linux', 'macos': 'macOS'}


def release_platforms(source):
    if not isinstance(source, dict):
        return set()
    said = source.get('payload_platforms')
    return systems(said) if isinstance(said, list) else memory.remembered(source.get('provider'), source.get('id'))


def listed_systems(source):
    """The systems the catalogue lists for a release — its own and its game's: enough to know that a doubt exists."""
    return systems(source.get('platforms')) if isinstance(source, dict) else set()


def installed_platforms(entry, game=None):
    runner = str((game or {}).get('runner') or '').strip().casefold()
    if runner == 'native':
        return {'linux'}
    if runner in WINDOWS_RUNNERS:
        return {'windows'}
    provider, release = str(entry.get('installed_source') or ''), str(entry.get('installed_source_id') or '')
    if not release:
        return set()
    for source in entry.get('sources') or []:
        if (isinstance(source, dict) and str(source.get('provider') or '') == provider
                and release in {str(source.get('id') or ''), *map(str, source.get('alias_source_ids') or [])}):
            found = release_platforms(source)
            if found:
                return found
    return memory.remembered(provider, release)


def same_platform(source, installed):
    named = release_platforms(source)
    return not installed or not named or bool(named & installed)


def platform_change_error(source, installed):
    """None, or the refusal of an update that would change the platform of the installed game."""
    if same_platform(source, installed):
        return None
    wanted = tr(' ou ', ' or ').join(NAMES[name] for name in sorted(release_platforms(source)))
    current = tr(' ou ', ' or ').join(NAMES[name] for name in sorted(installed))
    return {'ok': False, 'code': 'update_platform_change', 'selection_rejected': True,
            'error': tr(f'Cette version est pour {wanted} ; le jeu installé est la version {current}. Une mise à jour garde la '
                        f'plateforme du jeu : pour changer, le désinstaller, puis installer l’autre version.',
                        f'This version is for {wanted}; the installed game is the {current} version. An update keeps the '
                        f'game’s platform: to change it, uninstall the game, then install the other version.')}
