"""Programs that are not the full game, set back and never registered without the player's word.

Five packages announced complete registered a program that was not the game:
-, Redneck Rampage Collection: ``DEMO/REDNECK.EXE``, the demo, and no other program of the game;
-, Hexen II (GOG): ``splash/SPLASH.EXE``, the presentation screen, while ``h2.exe`` sat at the top;
-, Quake III Arena: only ``q3test_1_05.exe``, ``q3DemoTEST(1.09).exe``…, tests and a demo, no ``pak0.pk3``;
-, Rush Rally 3: ``Crack/RushRally3.exe`` without its data, which were in ``Rush Rally 3.7z`` beside it;
-, Quake II 3.05: two patches only, the game being in an MDF disc image GameDeck does not open;
-, Trail & Error: ``Binaries/Win64/TrailNError.exe``, a development build the studio left beside
  ``TrailNError-Win64-Shipping.exe`` (« Bad export index »), the one ``Manifest_NonUFSFiles_Win64.txt`` names.

Such a program gets ``doubt`` (``demo``, ``splash``, ``crack``, ``development``, ``update``) and a lower score. A crack's copy beside an
archive of the release goes under that archive: the archive holds the game. When the program left first is still one of
these, the installation stops on the choice with a sentence that says why (``hold``); a program the player chose is
registered as before.
"""
import re
from pathlib import Path

from .i18n import tr

SET_BACK, UNDER_ARCHIVE = 45, 90
PLAIN = 60                     # a program as the analysis left it, no helper's name (launcher_choice.PLAIN)
DEMO_DIRS = {'demo', 'demos', 'trial', 'shareware', 'test', 'tests'}
UPDATE_DIRS = {'patch', 'patches', 'update', 'updates', 'hotfix', 'hotfixes'}
IMAGES = {'.mdf', '.nrg', '.cdi', '.isz', '.b5t', '.b6t', '.mdx', '.ccd'}   # disc images 7-Zip does not open (an .iso it does)
IMAGE_MIN = 32 * 1024 * 1024
SPLASH_DIRS = {'splash', 'registration', 'register', 'regist', 'orderform'}
CRACK_DIRS = {'crack', 'cracked', 'crackfix', 'crackonly', 'crk', 'nocd', 'nocdcrack', 'codex', 'skidrow', 'plaza', 'cpy',
              'reloaded', 'prophet', 'tenoke', 'empress', 'rune', 'flt', 'hoodlum', 'razor1911', 'simplex', 'darksiders'}
_DEMO = re.compile(r'(?:^|[^a-z])(?:demo|test|trial)(?=[^a-z]|$|demo|test)')
_SPLASH = re.compile(r'^(?:splash|register|registration|regist|orderform)(?:[._ -]|\d|$)')
_UNREAL = re.compile(r'-win(?:64|32)-shipping$')
BOOTSTRAP = 4 * 1024 * 1024
MANIFESTS = ('Manifest_NonUFSFiles_Win64.txt', 'Manifest_NonUFSFiles_Win32.txt')
PROGRAM_KINDS = {'windows-executable', 'native-executable', 'portable', 'script', 'windows-installer'}


def _folders(row):
    return [re.sub(r'[^a-z0-9]', '', part.casefold()) for part in Path(str(row.get('relative') or '')).parts[:-1]]


def _named(text):
    return re.sub(r'[^a-z0-9]', '', str(text or '').casefold())


def _in_title(word, title):
    return bool(re.search(r'(?:^|[^a-z])' + word, str(title or '').casefold()))


def _manifest_names(row):
    """The program paths a studio's ``Manifest_NonUFSFiles`` lists, read up to three folders above the program."""
    names = set()
    path = Path(str(row.get('path') or ''))
    for folder in list(path.parents)[1:4]:
        for name in MANIFESTS:
            try:
                text = (folder / name).read_text(encoding='utf-8', errors='ignore')[:1_000_000]
            except OSError:
                continue
            names.update(Path(line.split('\t')[0].strip().replace('\\', '/')).name.casefold() for line in text.splitlines() if line.strip())
    return names


def _development(row, programs):
    """An Unreal program named like the ``-Win64-Shipping`` build beside it, unless the studio's manifest names it."""
    name = Path(str(row.get('name') or '')).stem.casefold()
    place = Path(str(row.get('relative') or '')).parent
    if int(row.get('size') or 0) <= BOOTSTRAP or _UNREAL.search(name):
        return False
    shipping = [other for other in programs if other is not row and Path(str(other.get('relative') or '')).parent == place
                and _UNREAL.search(Path(str(other.get('name') or '')).stem.casefold())
                and _UNREAL.sub('', Path(str(other.get('name') or '')).stem.casefold()) == name]
    if len(shipping) != 1:
        return False
    named = _manifest_names(row)
    return not named or str(row.get('name') or '').casefold() not in named


def _unreal_name(stem, rows):
    """`UI_Test.exe` with `UI_Test/Binaries/Win64/UI_Test-Win64-Shipping.exe`: how the studio calls its game (School
    Labyrinth), not a test build. A « demo » or a « trial » made with Unreal has the same two files and stays one."""
    stem = _UNREAL.sub('', stem)
    if 'demo' in stem or 'trial' in stem:
        return False
    relatives = [str(r.get('relative') or '').casefold() for r in rows]
    return any(rel.endswith(f'/{stem}.exe') or rel == f'{stem}.exe' for rel in relatives) and any(
        f'/{rel}'.endswith(f'/{stem}/binaries/{bits}/{stem}-{bits}-shipping.exe') for rel in relatives for bits in ('win64', 'win32'))


def doubt_of(row, rows, title=''):
    """'' or why ``row`` is not the full game's program."""
    if row.get('kind') not in PROGRAM_KINDS or row.get('recipe_match'):
        return ''
    folders = _folders(row)
    stem = Path(str(row.get('name') or '')).stem.casefold()
    if any(f in CRACK_DIRS and not _in_title(f, title) for f in folders):   # « Rune/System/Rune.exe » is the game Rune
        return 'crack'
    if any(f in SPLASH_DIRS and not _in_title(f, title) for f in folders) or _SPLASH.search(stem):
        return 'splash'
    hit = _DEMO.search(stem)
    if (any(f in DEMO_DIRS and not _in_title(f, title) for f in folders)
            or (hit and not _in_title(hit.group(0).strip('._- 0123456789()'), title) and not _unreal_name(stem, rows))):
        return 'demo'
    if any(f in UPDATE_DIRS and not _in_title(f, title) for f in folders):
        return 'update'
    if row.get('kind') in {'windows-executable', 'native-executable'} and _development(row, [r for r in rows if r.get('kind') == row.get('kind')]):
        return 'development'
    return ''


def mark_doubts(rows, title=''):
    """Sets ``doubt`` and lowers the score of such programs in place; returns the ids of the rows marked."""
    archives = [r for r in rows if r.get('kind') == 'archive' and not any(f in CRACK_DIRS for f in _folders(r))]
    marked = set()
    for row in rows:
        why = doubt_of(row, rows, title)
        if not why:
            continue
        row['doubt'] = why
        row['score'] = int(row.get('score') or 0) - (UNDER_ARCHIVE if why == 'crack' and archives else SET_BACK)
        row.setdefault('selection_note', tr(*NOTES[why]))
        marked.add(id(row))
    return marked


NOTES = {
    'demo': ('Démo ou version de test', 'Demo or test build'),
    'splash': ('Écran de présentation ou d’enregistrement', 'Splash or registration screen'),
    'crack': ('Copie d’un crack, sans les données du jeu', 'A crack’s copy, without the game’s data'),
    'development': ('Compilation de développement laissée par le studio', 'Development build left by the studio'),
    'update': ('Mise à jour ou correctif séparé', 'Separate update or patch'),
}
HELD = {
    'demo': ('Seuls une démo ou des versions de test ont été trouvés ({name}) : ce paquet ne semble pas contenir le jeu complet. '
             'Choisir le programme à enregistrer, ou une autre édition.',
             'Only a demo or test builds were found ({name}): this package does not seem to hold the full game. '
             'Choose the program to register, or another edition.'),
    'splash': ('Le premier programme trouvé est un écran de présentation ({name}) : choisir le programme du jeu.',
               'The first program found is a splash screen ({name}): choose the game’s program.'),
    'crack': ('Le programme trouvé est la copie d’un crack ({name}), sans les données du jeu : choisir l’archive ou le programme du jeu.',
              'The program found is a crack’s copy ({name}), without the game’s data: choose the game’s archive or program.'),
    'development': ('Le programme trouvé est une compilation de développement ({name}) : choisir le programme du jeu.',
                    'The program found is a development build ({name}): choose the game’s program.'),
    'update': ('Les programmes trouvés sont des mises à jour séparées ({name}) : choisir le programme du jeu.',
               'The programs found are separate updates ({name}): choose the game’s program.'),
}
IMAGE_HELD = ('Le jeu est dans une image disque {image} ({size}) que GameDeck n’ouvre pas ; les programmes trouvés ({name}) ne sont pas le jeu. '
              'Choisir une autre édition, ou monter l’image à la main.',
              'The game is in a disc image {image} ({size}) GameDeck does not open; the programs found ({name}) are not the game. '
              'Choose another edition, or mount the image yourself.')


def disc_images(root, max_files=5000):
    """[(relative path, bytes)] of the disc images under ``root`` that GameDeck cannot open, biggest first (Quake II 3.05 held its game in a 761 MB MDF image beside two patches)."""
    from .payload_walk import shallow_first
    root = Path(str(root or ''))
    try:
        files = [root] if root.is_file() else shallow_first(root, max_files)[0] if root.is_dir() else []
    except OSError:
        return []
    found = []
    for path in files:
        try:
            if path.suffix.lower() in IMAGES and not path.is_symlink() and path.stat().st_size >= IMAGE_MIN:
                found.append((str(path.relative_to(root.parent if root.is_file() else root)).replace('\\', '/'), path.stat().st_size))
        except (OSError, ValueError):
            continue
    return sorted(found, key=lambda item: -item[1])


def doubted_lead(chosen, analysis=None):
    """The doubted program that stands for the package, or None: ``chosen`` itself, or — when ``chosen`` is a program no
    better than a helper (below ``PLAIN``) — the first doubted one (Redneck Rampage: the demo, beside a build tool)."""
    if not isinstance(chosen, dict):
        return None
    if chosen.get('doubt') in HELD:
        return chosen
    if chosen.get('kind') == 'archive' or chosen.get('recipe_match') or int(chosen.get('score') or 0) >= PLAIN:
        return None
    return next((row for row in ((analysis or {}).get('candidates') or []) if isinstance(row, dict) and row.get('doubt') in HELD), None)


def held_message(chosen, analysis=None):
    row = doubted_lead(chosen, analysis)
    if row is None:
        return ''
    name = str(row.get('relative') or row.get('name') or '')
    images = disc_images((analysis or {}).get('root')) if row['doubt'] in {'update', 'demo'} else []
    if images:
        image, size = images[0]
        human_size = lambda n: tr(f'{n / 1e6:.0f} Mo', f'{n / 1e6:.0f} MB')
        fr, en = IMAGE_HELD
        return tr(fr.format(image=image, size=human_size(size), name=name), en.format(image=image, size=human_size(size), name=name))
    fr, en = HELD[row['doubt']]
    return tr(fr.format(name=name), en.format(name=name))


def hold(pipe, job, chosen, analysis, candidate=''):
    """None, or the answer that stops an installation on the choice: the program first in line is not the game's and
    the player did not choose it."""
    message = '' if candidate else held_message(chosen, analysis)
    if not message:
        return None
    pipe._trace_install(job['id'], 'candidate-doubt', 'Programme écarté sans choix explicite', candidate=chosen.get('relative') or '', doubt=doubted_lead(chosen, analysis).get('doubt'))
    patched = pipe._patch(job['id'], status='needs-selection', error='', install_message=message)
    return {'ok': False, 'needs_selection': True, 'error': message, 'analysis': analysis, 'job': patched}


def settled(pipe, jid, answer):
    """The answer of a program taken by itself: its line stays « Installation » meanwhile, never one second of « Choix requis »
    nobody has to make; one that was refused without a word on its line is then the player's choice."""
    if not (isinstance(answer, dict) and answer.get('ok')) and (pipe.get(jid, False) or {}).get('status') == 'installing':
        pipe._patch(jid, status='needs-selection')
    return answer


__all__ = ['disc_images', 'doubt_of', 'doubted_lead', 'held_message', 'hold', 'mark_doubts', 'settled']
