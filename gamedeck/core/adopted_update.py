"""The update of an adopted game: Steam launches the file its own shortcut names, and GameDeck never rewrites that shortcut.

An update therefore counts only when it reached that file. Measured on a console: a game adopted from its Windows files
received two Linux packages of the same game (`game/` with its own Wine, and a `start`); each was laid beside, in new
folders, the history said « Installation terminée », the page said the new version, and Steam went on launching the
untouched file of the first day.

- What a payload does to the launched file is read before anything is written (`delivery`): it replaces it, it is a patch of
  the files around it, or it goes beside.
- An automatic update that would go beside is not applied (`before_overlay`), and the next one is only offered
  (`offered_only`): the form of the package is known by then.
- One the player applies is laid, but the game keeps its version and its launched file, and the line says what is left to
  do (`held_beside`). It counts once the Steam shortcut names a file the update brought.
- A version recorded before this rule for a file no update reached is not said (`read_launched_versions`), from the lists of
  files the updates kept; nothing of the library is rewritten.
"""
import os
from pathlib import Path, PurePosixPath

from .i18n import tr
from .redaction import redact_text
from .safety import is_elf

REPLACED, PATCHED, BESIDE = 'replaced', 'patched', 'beside'
_PROGRAMS = {'.exe', '.sh', '.x86_64', '.x86', '.appimage', '.bat', '.run'}
_NOTES = {'.txt', '.nfo', '.md', '.url', '.html', '.htm', '.pdf'}
_WRAPPERS = {'start', 'start.sh'}


def is_adopted(game):
    game = game or {}
    return bool(game.get('adopted_shortcut') or game.get('adopted_external') or game.get('launch_backend') == 'steam-shortcut') and not game.get('steam_native_link')


def adopted_launch_keep(existing):
    """What an update never changes of an adopted game; nothing for a game GameDeck installed."""
    if not (existing.get('adopted_shortcut') or existing.get('adopted_external') or existing.get('launch_backend')=='steam-shortcut'):
        return {}
    keys=('executable','install_dir','runner','launch_backend','steam_appid','store_appid',
          'adopted_shortcut','adopted_external','original_steam_exe','original_steam_start_dir')
    keep={k:existing.get(k) for k in keys if existing.get(k) is not None}
    keep['launch_backend']=existing.get('launch_backend') or 'steam-shortcut'
    keep['adopted_shortcut']=True;keep['adopted_external']=True
    return keep


def _launched(game):
    return str((game or {}).get('executable') or '').strip()


def _inside(path, root):
    try:
        return PurePosixPath(os.path.relpath(os.path.realpath(path), os.path.realpath(root))).as_posix()
    except ValueError:
        return ''


def _sign(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return [st.st_size, st.st_mtime_ns, st.st_ino]


def delivery(launched, brought, replaced, settled=False):
    """What files laid over a game do to the file Steam launches. `launched`: its path inside the folder they are laid in;
    `brought`: every file laid there; `replaced`: those that were already there; `settled`: new data in the game's own folders
    (`_settled`), which a patch may bring without replacing anything."""
    if launched in brought:
        return REPLACED
    name = PurePosixPath(launched).name.casefold()
    for path in brought:
        file = PurePosixPath(path)
        if file.name.casefold() in _WRAPPERS or file.name.casefold() == name:
            return BESIDE   # another way to start the game, or the game itself in another folder
        if file.suffix.casefold() in _PROGRAMS and path not in replaced:
            return BESIDE
    return PATCHED if replaced or settled else BESIDE


def _payload(src, dst):
    brought, replaced = set(), set()
    for folder, _dirs, names in os.walk(src):
        for name in names:
            rel = (Path(folder) / name).relative_to(src).as_posix()
            brought.add(rel)
            if os.path.lexists(Path(dst) / rel):
                replaced.add(rel)
    return brought, replaced


def _settled(src, dst, launched, brought, replaced):
    """Whether files that replace nothing are still of the installed game: data only, all in folders it already has, some of
    them beside the launched file or in one of its folders."""
    known, home = False, PurePosixPath(launched).parent
    for rel in brought - replaced:
        file = PurePosixPath(rel)
        if not (Path(dst) / file.parent).is_dir() or (not file.suffix and is_elf(Path(src) / rel)):
            return False
        known = known or (file.suffix.casefold() not in _NOTES and (file.parent == home or file.parent != PurePosixPath('.')))
    return known


def _wanted_version(job):
    return str(job.get('update_from_version') or '').strip()


def before_overlay(pipe, job, game, src, dst, automatic):
    """Read before an update is laid over an adopted game: what it does to the launched file (None: not such an update).
    An automatic one that would go beside stops here, with nothing written."""
    if not (job.get('update_mode') and is_adopted(game) and _launched(game)):
        return None
    settled = False
    if Path(src).is_dir():
        brought, replaced = _payload(src, dst)
        settled = _settled(src, dst, _inside(_launched(game), dst), brought, replaced)
    else:
        brought = {Path(dst).name}
        replaced = brought if os.path.lexists(dst) else set()
        dst = Path(dst).parent
    said = delivery(_inside(_launched(game), dst), brought, replaced, settled)
    if said == BESIDE and automatic:
        remember(pipe, job, game, applied=False)
        version = _wanted_version(job)
        raise RuntimeError(tr('Mise à jour automatique non appliquée : ce paquet ne contient pas le fichier que Steam lance pour ce jeu, elle irait à côté. '
                              + (f'Le jeu reste en version {version}.' if version else 'Le jeu reste tel quel.'),
                              'Automatic update not applied: this package does not hold the file Steam launches for this game, it would go beside it. '
                              + (f'The game stays at version {version}.' if version else 'The game stays as it is.')))
    return said


def after_overlay(pipe, job, game, said):
    """Kept with the line, for its registration: the best of what its files did (an archive inside an archive is laid twice)."""
    if said is None:
        return
    order = (BESIDE, PATCHED, REPLACED)
    known = (pipe.get(job['id'], False) or job).get('adopted_delivery') if hasattr(pipe, 'get') else job.get('adopted_delivery')
    if known in order and order.index(known) > order.index(said):
        said = known
    pipe._patch(job['id'], adopted_delivery=said, adopted_launched=_launched(game))


def refuse_other_file(game, launched, src, dest):
    """A single file downloaded for an adopted game: laid only as the file Steam launches. An `.exe` of another name is another
    program (a setup, most often), never written over the game's; an AppImage is the whole game, whatever its name."""
    if not is_adopted(game) or not _launched(game):
        return
    same = Path(src).name.casefold() == Path(launched).name.casefold()
    if Path(dest) != Path(launched) or not (same or Path(src).suffix.casefold() == '.appimage'):
        raise RuntimeError(tr(f'Mise à jour non appliquée : « {Path(src).name} » n’est pas {Path(launched).name}, le fichier que Steam lance pour ce jeu. Le jeu reste tel quel.',
                              f'Update not applied: “{Path(src).name}” is not {Path(launched).name}, the file Steam launches for this game. The game stays as it is.'))


def note_launched(pipe, job):
    """When the installation of an update starts: the launched file as it is, for the ways that lay nothing themselves (an
    installer that runs in the game's folder)."""
    if not job.get('update_mode'):
        return
    game = _game(pipe, job)
    if is_adopted(game) and _launched(game) and not job.get('adopted_delivery'):
        pipe._patch(job['id'], adopted_launched=_launched(game), adopted_launched_sign=_sign(_launched(game)))


def _game(pipe, job):
    library = getattr(getattr(pipe, 'installer', None), 'library', None) or getattr(pipe, 'library', None)
    gid = str(job.get('update_target_game_id') or '')
    return (library.get(gid) if library and gid else None) or {}


def reached(pipe, job, game):
    """Whether the update reached the file Steam launches: replaced or patched by its files, changed by its installer, or
    named since by the shortcut among what it brought."""
    job = (pipe.get(job['id'], False) if hasattr(pipe, 'get') else None) or job
    launched, before = _launched(game), str(job.get('adopted_launched') or '')
    if not launched or not before:
        return True   # nothing to compare: a line started by an earlier version
    if launched != before:
        return _brought(pipe, job, launched)
    if os.path.isabs(launched) and not os.path.isfile(launched):
        return False   # said gone, whatever its files did
    if job.get('adopted_delivery') in (REPLACED, PATCHED):
        return True
    return 'adopted_launched_sign' in job and _sign(launched) not in (None, job['adopted_launched_sign'])


def _brought(pipe, job, launched):
    """Whether the file the shortcut names now is one this update laid (from the list it kept; without it, that it exists)."""
    if not os.path.isfile(launched):
        return False
    try:
        doc = pipe.update_safety.manifest_info(job.get('update_manifest') or '')
        return _inside(launched, doc.get('target') or '') in set(doc.get('touched') or [])
    except (OSError, ValueError, TypeError, RuntimeError, AttributeError):
        return True


def held_beside(pipe, job, executable, install_dir):
    """None when the game may be registered in its new version; otherwise the answer to give: the update is beside, the game
    keeps its version and its launched file, and the line waits for a choice."""
    if not job.get('update_mode'):
        return None
    game = _game(pipe, job)
    if not is_adopted(game) or reached(pipe, job, game):
        return None
    launched, new = Path(_launched(game)), Path(str(executable))
    try:
        shown = str(new.relative_to(Path(install_dir)))
    except ValueError:
        shown = new.name
    other = new.is_file() and os.path.realpath(new) != os.path.realpath(launched)
    if launched.is_absolute() and not launched.is_file():
        return _gone(pipe, job, game, launched)
    text = tr(f'Mise à jour posée à côté, à choisir : Steam lance toujours {launched.name}, que ce paquet n’a pas remplacé.'
              + (f' Pour jouer à la nouvelle version, la cible du raccourci Steam doit être « {shown} ».' if other else ''),
              f'Update laid beside the game, to choose: Steam still launches {launched.name}, which this package did not replace.'
              + (f' To play the new version, the target of the Steam shortcut must be “{shown}”.' if other else ''))
    remember(pipe, job, game, applied=True)
    pipe._trace_install(job['id'], 'update-beside', 'Le fichier lancé par Steam n’a pas été remplacé : version du jeu inchangée', launched=launched, found=new, version=job.get('version') or '')
    patched = pipe._patch(job['id'], status='needs-selection', error=text, extracting=False, install_progress=100, install_progress_indeterminate=False,
                          install_message=tr('Mise à jour posée à côté, à choisir', 'Update laid beside the game, to choose'),
                          update_beside={'executable': str(new) if other else '', 'install_dir': str(new.parent) if other else ''})
    return {'ok': False, 'code': 'update-beside', 'needs_selection': True, 'error': text, 'game': game, 'job': patched, 'torrent_job': patched}


def _gone(pipe, job, game, launched):
    """The file Steam launches is not there any more: said as it is, neither beside nor done."""
    text = tr(f'Mise à jour non terminée : {launched.name}, le fichier que Steam lance pour ce jeu, est introuvable dans {launched.parent}.',
              f'Update not finished: {launched.name}, the file Steam launches for this game, cannot be found in {launched.parent}.')
    remember(pipe, job, game, applied=True)
    patched = pipe._patch(job['id'], status='needs-selection', error=text, extracting=False, install_progress_indeterminate=False,
                          install_message=tr('Mise à jour non terminée', 'Update not finished'))
    return {'ok': False, 'code': 'launched-file-gone', 'error': text, 'game': game, 'job': patched, 'torrent_job': patched}


def remember(pipe, job, game, applied):
    """The history of the game's updates keeps that this package went beside (or would have)."""
    import time
    history = getattr(pipe, 'update_history', None)
    if history is None:
        return
    line = (pipe.get(job['id'], False) if hasattr(pipe, 'get') else None) or job
    row = {'id': f"{job['id']}-beside", 'job_id': job['id'], 'game_id': game.get('id'), 'catalog_id': job.get('catalog_id') or game.get('catalog_id'),
           'at': time.time(), 'action': 'update-beside', 'from_version': job.get('update_from_version'), 'to_version': job.get('version'),
           'provider': job.get('provider'), 'source_id': job.get('source_id'), 'executable': _launched(game), 'applied': bool(applied),
           'snapshot_id': (line.get('update_snapshot') or '') if applied else '', 'manifest_id': (line.get('update_manifest') or '') if applied else ''}

    def write(rows):
        rows[:] = [x for x in rows if x.get('id') != row['id']] + [row]
        del rows[:-200]
    try:
        history.mutate(write)
    except Exception as exc:
        pipe._log('warning', f'update beside: {redact_text(exc)}')


def _went_beside(pipe, row, game):
    """What an update of the history did to the launched file, from the list of files it kept; None when there is no telling."""
    try:
        launched = _launched(game)
        if os.stat(launched).st_mtime > float(row.get('at') or 0):
            return None   # changed since, by something else
        doc = pipe.update_safety.manifest_info(row.get('manifest_id') or '')
        rel = _inside(launched, doc.get('target') or '')
        if not rel or rel.startswith('..'):
            return None
        brought, replaced = set(doc.get('touched') or []), set(doc.get('modified') or [])
        beside = delivery(rel, brought, replaced) == BESIDE
        return None if beside and delivery(rel, brought, replaced, True) != BESIDE else beside   # new data only: no telling
    except (OSError, ValueError, TypeError, RuntimeError):
        return None


def beside_last_time(pipe, game):
    """Whether the last update of an adopted game went beside the file Steam launches (or would have)."""
    row = next((x for x in pipe.update_history_for(game.get('id')) if x.get('action') in ('update', 'update-beside', 'rollback')), None)
    if not row or row['action'] == 'rollback':
        return False
    if row['action'] == 'update-beside':
        return row.get('executable') == _launched(game)
    return _went_beside(pipe, row, game) is True


def offered_only(pipe, game):
    """The refusal of an automatic update of an adopted game whose packages do not have its form; None otherwise."""
    if not is_adopted(game) or not beside_last_time(pipe, game):
        return None
    return {'ok': False, 'code': 'adopted-form', 'offered_only': True,
            'error': tr('Mise à jour proposée seulement : les paquets de cette source ne remplacent pas le fichier que Steam lance pour ce jeu.',
                        'Update only offered: this source’s packages do not replace the file Steam launches for this game.')}


def launched_version(pipe, game):
    """The version of the file Steam launches, when the updates recorded for it did not reach it: the one before the first
    of them ('' when it is not known). None: the recorded version stands."""
    from .steam_native import is_launcher_executable
    version = str(game.get('version') or '').strip()
    if not version or not is_adopted(game) or not _launched(game) or is_launcher_executable(Path(_launched(game))):
        return None   # a shared launcher starts a file of its own list: nothing here says which
    said, found = version, False
    for row in pipe.update_history_for(game.get('id')):
        if row.get('action') == 'update-beside':
            continue
        if row.get('action') != 'update' or str(row.get('to_version') or '').strip() != said:
            break
        other = str(row.get('executable') or '')
        if not (_went_beside(pipe, row, game) or (found and not row.get('manifest_id') and other and other != _launched(game))):
            break
        said, found = str(row.get('from_version') or '').strip(), True
        if not said:
            break
    return said if found else None


def read_launched_versions(pipe, games):
    """At the start: the recorded versions no launched file has are not said (`version_override.effective_game_version`)."""
    from .version_override import not_launched
    for game in games or []:
        if isinstance(game, dict) and is_adopted(game):
            try:
                version = launched_version(pipe, game)
            except Exception as exc:
                pipe._log('warning', f'launched version: {redact_text(exc)}')
                continue
            if version is not None:
                not_launched(game, version)
