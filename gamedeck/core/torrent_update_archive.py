"""Archive-safety delegates and update overlay source selection."""
from pathlib import Path


class TorrentUpdateArchiveMixin:
    @staticmethod
    def _validate_archive_budget(entries, total, largest, compressed, free_bytes=0):
        from .torrent_archive_policy import validate_budget
        return validate_budget(entries, total, largest, compressed, free_bytes)

    @classmethod
    def _archive_budget(cls, entries, total, largest, compressed, dest):
        from .torrent_archive_policy import archive_budget
        return archive_budget(entries, total, largest, compressed, dest, cls._validate_archive_budget)

    @staticmethod
    def _check_tree(dest):
        from .torrent_archive_policy import check_tree
        return check_tree(dest)

    @classmethod
    def _extract_tar(cls, archive, dest, progress=None):
        from .torrent_archive_policy import extract_tar
        return extract_tar(archive, dest, cls._archive_budget, progress=progress)

    @classmethod
    def _extract_zip(cls, archive, dest, progress=None):
        from .torrent_archive_policy import extract_zip
        return extract_zip(archive, dest, cls._archive_budget, progress=progress)

    @classmethod
    def _check_7z_listing(cls, seven, archive, dest=None, runner=None, password=''):
        from .torrent_archive_policy import check_7z_listing
        return check_7z_listing(seven, archive, dest, runner, password=password, budget=cls._archive_budget)

    @staticmethod
    def _overlay_source(work, target):
        """Pick the extracted directory to overlay on an existing install."""
        work, target = Path(work), Path(target)
        entries = [x for x in work.iterdir() if not x.name.startswith('.')]
        if len(entries) != 1 or not entries[0].is_dir() or entries[0].is_symlink():
            return _aligned_game_folder(work, target), target
        wrapper = entries[0]
        if (target / wrapper.name).is_dir():
            return work, target
        installed = [x for x in target.iterdir() if not x.name.startswith('.')] if target.is_dir() else []
        dirs = [x for x in installed if x.is_dir() and not x.is_symlink()]
        if len(dirs) == 1 and len(installed) == 1:
            return wrapper, dirs[0]
        return work, target


# Top-level folders that come with a game but are not the game: never taken for its folder.
_BESIDE = ('_commonredist', 'commonredist', '_redist', 'redist', 'redistributables', 'directx', '__installer', '_support')
# A version in a folder name: dotted numbers, « v12 », « build 123 », a long build number. A lone small number stays: it can be a sequel's.
_VERSION = __import__('re').compile(r'(?i)\bv(?:ersion)?\s*\d[\d._-]*|\bbuild\s*\d+|\b\d+(?:[._-]\d+)+\b|\b\d{4,}\b|[^a-z0-9]+')


def _game_folders(root):
    return [x for x in root.iterdir() if x.is_dir() and not x.is_symlink() and not x.name.startswith('.') and x.name.casefold() not in _BESIDE]


def _aligned_game_folder(work, target):
    """`work`, after its game folder took the name of the installed one when only a version separates them.

    Measured on a console (Hollow Knight · SteamRIP, « Build 22529139 » → « 1.5.78.11833 »): the new
    archive holds `Hollow Knight v1.5.78.11833/` beside `_CommonRedist/` and two notes, the installed game is in
    `Hollow Knight/`; the update put the new folder next to the old one (4.9 GB + 7.5 GB) and asked which program to
    launch. One game folder on each side, the same name once versions are removed: the new one is overlaid on the old."""
    try:
        new, old = _game_folders(work), _game_folders(target) if target.is_dir() else []
        if len(new) != 1 or len(old) != 1 or new[0].name == old[0].name or (work / old[0].name).exists() or (target / new[0].name).exists():
            return work
        plain = lambda name: _VERSION.sub(' ', name.casefold()).split()
        if not plain(old[0].name) or plain(new[0].name) != plain(old[0].name):
            return work
        new[0].rename(work / old[0].name)
    except OSError:
        pass
    return work
