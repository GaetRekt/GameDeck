"""An automatic installation waits for the end of the game when the system is short of memory.

A FitGirl repack was installed automatically
while two instances of a game ran. Its unpacker took 4.9 GB; the kernel ran out of memory, killed Steam's interface,
then the unpacker. Automatic installs already waited for the game's end when « pause downloads while playing » was on;
with that setting off they started at once, whatever memory was left.

During a game, an automatic installation now starts only when the system can still give ``GAME_MEMORY`` (MemAvailable);
otherwise it waits — the line says so — and starts by itself once the game ends or memory is back. Outside a game, and
for an installation the player starts by hand, nothing changes.
"""
import os
import time

from .i18n import tr

GAME_MEMORY = 6 * 1024 ** 3


def available(meminfo='/proc/meminfo'):
    """MemAvailable in bytes, or None when it cannot be read."""
    try:
        with open(meminfo, encoding='ascii', errors='replace') as handle:
            for line in handle:
                if line.startswith('MemAvailable:'):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        return None
    return None


def steam_game_alive(proc='/proc'):
    """Whether a game Steam started still runs — a process of Steam's ``reaper`` (``SteamLaunch``),
    which lives exactly as long as the game. False when none does, None when the processes cannot be read.

    An installation waited « after the game » a quarter of an hour after the last game had
    ended: the list of running games GameDeck keeps had missed the end (it is repaired from Steam's own list only while
    Steam's interface runs GameDeck's notifier). The processes are now asked at the moment of deciding."""
    me, read = os.getpid(), 0
    try:
        entries = [entry for entry in os.scandir(proc) if entry.name.isdigit() and int(entry.name) != me]
    except OSError:
        return None
    for entry in entries:
        try:
            with open(os.path.join(entry.path, 'cmdline'), 'rb') as handle:
                words = handle.read(8192).split(b'\0')
        except OSError:
            continue
        read += 1
        if b'SteamLaunch' in words and any(word.startswith(b'AppId=') for word in words):
            return True
    return False if read else None


def playing(app):
    """A game runs: GameDeck's list says so and — when the processes can be read — Steam's reaper of a game lives."""
    lock = getattr(app, '_controller_lock', None)
    if lock is None:
        return False
    with lock:
        listed = bool(getattr(app, '_active_apps', ()))
    return listed and steam_game_alive() is not False


def short_during_game(app, meminfo='/proc/meminfo'):
    """The free memory in bytes when a game runs and less than ``GAME_MEMORY`` is left; None otherwise."""
    if not playing(app):
        return None
    free = available(meminfo)
    return free if free is not None and free < GAME_MEMORY else None


WAITING = 'Installation automatique après la partie · pas assez de mémoire libre pendant le jeu'
WAITING_EN = 'Automatic installation after the game · not enough free memory while playing'


def _gib(amount):
    """« 2,5 Gio » / « 2.5 GiB », by half GiB: the line is rewritten only when that changes."""
    value = round(max(0, int(amount or 0)) / 1024 ** 3 * 2) / 2
    text = f'{value:.1f}'.removesuffix('.0')
    return tr(text.replace('.', ',') + ' Gio', text + ' GiB')


HELD = 'Installation automatique après la partie'
HELD_EN = 'Automatic installation after the game'


def _over_its_game(app, job):
    """An update or a repair whose game is the one running: its files would be laid under the game, whatever the setting."""
    if not (job.get('update_mode') or job.get('repair_mode') or job.get('adopted_external_update')):
        return False
    game = app.library.get(str(job.get('update_target_game_id') or '')) or {}
    from .game_busy import busy_answer
    return bool(game) and busy_answer(app, game, 'd’appliquer une mise à jour') is not None


def held_during_game(app, pipeline, job_id):
    """True when the player chose that installations wait for the end of the game and one runs, or when the line updates
    or repairs the game that runs: said on the line."""
    if not playing(app):
        return False
    job = pipeline.get(job_id, False) or {}
    if not app.settings.get().get('hold_installs_while_playing') and not _over_its_game(app, job):
        return False
    if job.get('status') == 'ready' and job.get('auto_install_requested') is True and job.get('install_message') != tr(HELD, HELD_EN):
        pipeline._patch(job_id, install_message=tr(HELD, HELD_EN))
    return True


def say_waiting(pipeline, job_id, free=None):
    """Writes the sentence on the line of an automatic installation still to start, with the free memory when given
    (the real amount is said). Rewritten only when the amount, by half GiB, changes."""
    job = pipeline.get(job_id, False) or {}
    if job.get('status') != 'ready' or job.get('auto_install_requested') is not True:
        return
    if free is None:
        message = tr(WAITING, WAITING_EN)
        if job.get('install_message') not in (WAITING, WAITING_EN):
            pipeline._patch(job_id, install_message=message)
        return
    message = tr(f'{WAITING} · {_gib(free)} libres', f'{WAITING_EN} · {_gib(free)} free')
    if job.get('install_message') != message:
        pipeline._patch(job_id, install_message=message, memory_free=int(free))


# A finished download waiting for another installation stayed at « prêt »
# with an empty line, the same as one stuck: seen through the API, nothing told « in the queue » from « blocked ».
QUEUED = 'Installation automatique en attente · une autre installation est en cours'
QUEUED_EN = 'Automatic installation waiting · another installation is running'


def say_queued(pipeline, job_id, blocker=None):
    """Marks an automatic installation still to start as waiting for another one (``install_queued``), once — Naming the one it waits for when it is known (``install_blocked_by``)."""
    job = pipeline.get(job_id, False) or {}
    if (job.get('status') != 'ready' or job.get('auto_install_requested') is not True or job.get('auto_install_attempted_at')
            or job.get('error')):
        return
    title = str((blocker or {}).get('title') or '').strip()[:80]
    message = tr(f'{QUEUED} · {title}', f'{QUEUED_EN} · {title}') if title else tr(QUEUED, QUEUED_EN)
    if not job.get('install_queued') or (title and job.get('install_message') != message):
        pipeline._patch(job_id, install_queued=True, install_message=message,
                        install_blocked_by=str((blocker or {}).get('id') or '') or None)


# Ground Branch waited « another installation is running » with none running —
# Star Wars Galactic Battlegrounds was « awaiting-finalize »: its interactive setup had been opened and the line waited for
# the player to name the game's program. Such a line holds the queue only while its setup still runs.
FINALIZE_STATES = {'awaiting-finalize', 'installer-launched'}
FINALIZE_HOLD = 6 * 3600


def _prefix_in_use(prefix, proc='/proc'):
    """True when a process runs in the Wine prefix ``prefix`` (its WINEPREFIX or Proton's data path), False when none
    does, None when the processes cannot be read."""
    root = str(prefix or '').rstrip('/')
    if not root:
        return None
    me, read = os.getpid(), 0
    try:
        entries = [entry for entry in os.scandir(proc) if entry.name.isdigit() and int(entry.name) != me]
    except OSError:
        return None
    for entry in entries:
        try:
            with open(os.path.join(entry.path, 'environ'), 'rb') as handle:
                words = handle.read(262144).split(b'\0')
        except OSError:
            continue
        read += 1
        for word in words:
            name, _, value = word.partition(b'=')
            if name in (b'WINEPREFIX', b'STEAM_COMPAT_DATA_PATH') and value:
                text = value.decode('utf-8', 'replace').rstrip('/')
                if text == root or text.startswith(root + '/') or root.startswith(text + '/'):
                    return True
    return False if read else None


def holds_queue(job, now=None, proc='/proc'):
    """Whether this line keeps the automatic installations waiting: an installation or an unpacking under way; a setup
    waiting to be finished only while it still runs (or, when that cannot be told, for six hours after it opened)."""
    status = job.get('status')
    if status == 'installing' or (job.get('extracting') and status not in {'cancelled', 'installed', 'error'}):
        return True
    if status not in FINALIZE_STATES:
        return False
    from .game_busy import folder_in_use
    signs = [_prefix_in_use(job.get('prefix'), proc)]
    candidate = str(job.get('installer_candidate') or '')
    if candidate:
        signs.append(folder_in_use(os.path.dirname(candidate), proc))
    if any(sign is True for sign in signs):
        return True
    if any(sign is False for sign in signs):
        return False
    try:
        opened = float(job.get('installer_launched_at') or 0)
    except (TypeError, ValueError):
        opened = 0
    return bool(opened) and (now or time.time()) - opened < FINALIZE_HOLD


# An installation the lack of memory stopped (install_scope) starts again by itself once, when the memory
# it needs is free; a second stop asks the player.
STOPPED = ('Installation arrêtée : il ne restait plus assez de mémoire', 'Installation stopped: the system ran out of memory')
RETRY = ('Installation arrêtée faute de mémoire · elle reprend seule dès qu’assez de mémoire est libre, le téléchargement est gardé',
         'Installation stopped for lack of memory · it starts again by itself once enough memory is free; the download is kept')
AGAIN = ('L’installation s’est arrêtée deux fois faute de mémoire · fermer le jeu ou les applications ouvertes, puis « Réessayer l’installation »',
         'The installation stopped twice for lack of memory · close the game or the open apps, then « Retry the install »')
RETRIES = 1


class MemoryStopped(RuntimeError):
    """An extraction the kernel stopped for lack of memory (its own unit, Decky untouched)."""

    def __init__(self, peak=0):
        super().__init__(tr(*STOPPED))
        self.memory_peak = int(peak or 0)


def unpacking_stopped(pipeline, job_id, scopes, stopped, archive, work, error):
    """After a failed unpacking: raises ``MemoryStopped`` when its unit ended for lack of memory (its folder removed)."""
    from .install_scope import memory_verdict
    memory = memory_verdict(scopes, stopped)
    if memory and not stopped:
        import shutil
        pipeline._trace_install(job_id, 'extract-memory', 'Décompression arrêtée faute de mémoire', archive=archive, temp_dir=work,
                                peak=memory.get('memory_peak') or 0)
        shutil.rmtree(work, ignore_errors=True)
        raise MemoryStopped(memory.get('memory_peak')) from error


def ysi_memory_stopped(pipeline, job_id, scopes, work, clean):
    """A YSI extraction its unit ended for lack of memory — its folder removed (``clean``), the line
    set for its new try as for any other installation; False when the lack of memory did not end it."""
    from .install_scope import memory_verdict
    memory = memory_verdict(scopes, (pipeline.get(job_id, False) or {}).get('status') == 'cancelled')
    if not memory:
        return False
    clean()
    pipeline._trace_install(job_id, 'extract-memory', 'Extraction YSI arrêtée faute de mémoire', temp_dir=work, peak=memory.get('memory_peak') or 0)
    memory_stopped(pipeline, job_id, memory.get('memory_peak'))
    return True


def memory_answer(pipeline, job_id, exc):
    """The answer of ``install`` for an unpacking the lack of memory stopped (the line set for its new try); None otherwise."""
    if not isinstance(exc, MemoryStopped):
        return None
    memory_stopped(pipeline, job_id, exc.memory_peak)
    return {'ok': False, 'memory_stopped': True, 'error': str(exc)}


def memory_stopped(pipeline, job_id, peak=0):
    """The line of an installation the lack of memory stopped: a new automatic try (once), then the player's turn."""
    job = pipeline.get(job_id, False) or {}
    tries = int(job.get('memory_retries') or 0)
    from .install_scope import clear_trial_ceiling
    lowered = clear_trial_ceiling(job_id)   # A trial run lowers the first try only; the new try has the machine's
    pipeline._trace_install(job_id, 'install-memory', 'Installation arrêtée faute de mémoire', peak=int(peak or 0), tries=tries + 1,
                            **({'trial_ceiling': lowered} if lowered else {}))
    common = dict(status='ready', extracting=False, install_progress_indeterminate=False, memory_retries=tries + 1,
                  memory_peak=max(int(peak or 0), int(job.get('memory_peak') or 0)), memory_stopped_at=time.time(),
                  install_queued=False)
    if tries < RETRIES:
        return pipeline._patch(job_id, error=None, auto_install_requested=True, auto_install_attempted_at=0,
                               install_message=tr(*RETRY), **common)
    return pipeline._patch(job_id, error=tr(*AGAIN), install_message=tr(*STOPPED), auto_install_attempted_at=time.time(), **common)


def retry_short(job, meminfo='/proc/meminfo'):
    """For an installation stopped by the lack of memory and to be tried again: the free memory while it is still less
    than what it needs (what it took, plus a fifth, at least ``GAME_MEMORY``, at most 70 % of the machine); else None."""
    if not int((job or {}).get('memory_retries') or 0) or (job or {}).get('error'):
        return None
    free = available(meminfo)
    if free is None:
        return None
    total = 0
    try:
        with open(meminfo, encoding='ascii', errors='replace') as handle:
            for line in handle:
                if line.startswith('MemTotal:'):
                    total = int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        total = 0
    need = max(GAME_MEMORY, int(int(job.get('memory_peak') or 0) * 1.2))
    if total:
        need = min(need, int(total * 0.7))
    return free if free < need else None


RETRY_WAIT = 'Nouvel essai automatique dès qu’assez de mémoire est libre'
RETRY_WAIT_EN = 'Automatic retry once enough memory is free'


def say_retry_waiting(pipeline, job_id, free):
    job = pipeline.get(job_id, False) or {}
    message = tr(f'{RETRY_WAIT} · {_gib(free)} libres', f'{RETRY_WAIT_EN} · {_gib(free)} free')
    if job.get('install_message') != message:
        pipeline._patch(job_id, install_message=message, memory_free=int(free))


__all__ = ['GAME_MEMORY', 'HELD', 'held_during_game', 'QUEUED', 'STOPPED', 'WAITING', 'MemoryStopped', 'available', 'holds_queue', 'memory_answer', 'memory_stopped', 'unpacking_stopped', 'playing', 'retry_short',
           'say_queued', 'say_retry_waiting', 'say_waiting', 'short_during_game', 'steam_game_alive']
