"""A repack delivered as an archive: its installer runs from staging, as when the same repack arrives by torrent.

Measured on a console (Hollow Knight · FitGirl by direct download, two RAR volumes): the volumes hold
`setup.exe` and its data files, not the game. Placed in the game's final folder they were taken for the game itself,
the staging was cleaned and the job ended on « Fichiers téléchargés introuvables ». The unpacked tree now replaces
the volumes as the job's payload, inside the job's own staging folder, and the tracked installer takes over from there.
Only an installer GameDeck can run and follow silently is handled here; any other keeps the previous path.

The same holds for an update (Dune: Imperium · FitGirl 2.17 → 4.0): the archive
was unpacked over the installed game — `setup.exe`, `fg-01.bin`, `fg-02.bin` and `MD5/` beside the game's own files,
282 MB that are not the game. The unpacked setup now stays in the job's staging and is installed aside
(torrent_inno_update), when the installed game is one whose update GameDeck can apply by itself.
"""
import shutil
from pathlib import Path

from .inno_installer import inspect_inno
from .safety import is_within

FOLDER = 'unpacked'


def run_unpacked_installer(pipe, job, work, candidate, runner, compat_tool, depth):
    """Result of the installation started from the unpacked tree, or None when this is not such a package."""
    work, selected = Path(work), Path(str(candidate.get('path') or ''))
    save = Path(str(job.get('save_path') or ''))
    from .torrent_inno_update import tracked
    if (not tracked(pipe, job) or not job.get('save_path') or not save.is_absolute() or save.is_symlink() or not save.is_dir()
            or selected.is_symlink() or not selected.is_file() or not is_within(selected, work) or selected.suffix.lower() != '.exe'):
        return None
    info = inspect_inno(selected)
    if not info or not info.get('silent_supported'):
        return None
    relative = selected.relative_to(work)
    target = save / FOLDER
    if target.is_symlink() or target.is_file():
        target.unlink()
    elif target.exists():
        shutil.rmtree(target)
    shutil.move(str(work), str(target))
    if not pipe._keep_payload(job):  # Only once the unpacked copy is in place: it is the payload from here on, the volumes are freed.
        for name in [str(x) for x in (job.get('part_files') or [job.get('name') or '']) if str(x)]:
            volume = save / name
            if volume.parent == save and not volume.is_symlink() and volume.is_file():
                volume.unlink()
    pipe._trace_install(job['id'], 'installer-unpacked', 'Installeur du repack extrait dans le staging', staging=target, installer=target / relative)
    job = pipe._patch(job['id'], content_path=str(target), name=FOLDER, part_files=[], extracting=False, unpacked_installer=True) or job
    return pipe._install_candidate(job, {**candidate, 'path': str(target / relative)}, runner, compat_tool, depth + 1)
