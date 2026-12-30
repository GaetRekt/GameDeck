"""Pinned local installer manifests: bounded reads through no-follow directory FDs."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import PureWindowsPath
import posixpath
import re
import stat
import time
from .i18n import tr


@contextmanager
def member(root_fd, relative, uid):
    parts = relative.split('/')
    if not parts or any(p in {'', '.', '..'} or '\0' in p for p in parts):raise ValueError(tr('Chemin de vérification invalide', 'Invalid verification path'))
    directory = os.dup(root_fd)
    fd = None
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory);directory = child
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != uid:raise ValueError(tr('Fichier de vérification non régulier ou propriétaire différent', 'Verification file not regular or owned by someone else'))
        with os.fdopen(fd, 'rb') as stream:
            fd = None
            yield stream
    finally:
        if fd is not None:os.close(fd)
        os.close(directory)


def read_small(root_fd, relative, uid, limit):
    with member(root_fd, relative, uid) as stream:
        if os.fstat(stream.fileno()).st_size > limit:raise ValueError(tr('Fichier de vérification trop volumineux', 'Verification file too large'))
        raw = stream.read(limit + 1)
        if len(raw) > limit:raise ValueError(tr('Fichier de vérification trop volumineux', 'Verification file too large'))
        return raw


FAMILY_MANIFEST_MAX = 16 * 1024**2
FAMILY_MANIFEST_FILES = 200_000


class ManifestVerifier:
    def __init__(self, raw, expected_sha256, expected_count, ignored_lines=(), *, budget=8 * 1024**3, comments=False):
        # A family manifest is not pinned: its own bytes are the reference, comment lines are allowed, the size cap is wider.
        self.budget = budget
        # A family manifest lists every file of the game: Borderlands 2 (FitGirl) is 15 727 lines, 1.4 MiB — the
        # 1 MiB cap stopped the check and left QuickSFV's window waiting for a hand.
        if len(raw) > (FAMILY_MANIFEST_MAX if comments else 1024**2) or hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise ValueError(tr('Empreinte du manifeste de vérification non concordante', 'Verification manifest checksum does not match'))
        self.rows, self.cache, seen = [], {}, {}
        for line in raw.decode('utf-8-sig').splitlines():
            if not line.strip():continue
            match = re.fullmatch(r'([0-9a-fA-F]{32}) [ *](.+)', line)
            if not match:
                if comments and line.lstrip().startswith(';'):continue
                # QuickSFV's own trailer, no checksum in it, which QuickSFV skips: Dead Cells (FitGirl) ends with
                # « *..\\*..\\*..\\*..\\*..\\ 0.sfv ». Only that exact shape; any other line stays refused.
                if comments and re.fullmatch(r'\s*(?:\*\.\.\\)+\s*\d+\.sfv\s*', line):continue
                # One reviewed non-checksum line in the pinned real manifest is
                # ignored by QuickSFV. No unknown line or valid MD5 row is skipped.
                if hashlib.sha256(line.encode('utf-8')).hexdigest() in ignored_lines:continue
                raise ValueError(tr('Format du manifeste inconnu', 'Unknown manifest format'))
            raw_path = match[2].replace('\\', '/')
            path = posixpath.normpath('_Redist/' + raw_path)
            # FitGirl's Black Ops III list names 16 files twice, each time with the same checksum:
            # the check gave up and QuickSFV's window waited for a hand. A family manifest may repeat a line word for word;
            # the same file with two checksums stays refused.
            if comments and seen.get(path.casefold()) == match[1].lower():continue
            if (PureWindowsPath(raw_path).drive or raw_path.startswith('/') or path.startswith('../') or path in {'.', '..'}
                    or ':' in path or '\0' in path or len(path) > 4096 or path.casefold() in seen):
                raise ValueError(tr('Chemin du manifeste hors installation ou dupliqué', 'Manifest path outside the installation or duplicated'))
            seen[path.casefold()] = match[1].lower();self.rows.append((path, match[1].lower()))
            if len(self.rows) > (FAMILY_MANIFEST_FILES if comments else 10000):raise ValueError(tr('Trop de fichiers dans le manifeste', 'Too many files in the manifest'))   # Borderlands 2 lists 15 727
        if (expected_count is not None and len(self.rows) != expected_count) or not self.rows:raise ValueError(tr('Liste de vérification incomplète', 'Incomplete verification list'))

    def verify(self, root_fd, uid, cancelled, progress, foreign=()):
        """True when every listed file matches. `foreign`: name codes of the languages a selective repack was installed
        without — their files are substitutes or absent, cannot match the list, and are excused; nothing else is."""
        good, excused, total_bytes, last = 0, 0, 0, 0
        for index, (path, expected) in enumerate(self.rows):
            if cancelled():return False
            try:
                with member(root_fd, path, uid) as stream:
                    before = os.fstat(stream.fileno())
                    key = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                    total_bytes += before.st_size
                    if total_bytes > self.budget:raise ValueError(tr('Budget de vérification dépassé', 'Verification budget exceeded'))
                    digest = self.cache.get(path)
                    if digest != (key, expected):
                        md5 = hashlib.md5(usedforsecurity=False)
                        while True:
                            if cancelled():return False
                            chunk = stream.read(1024**2)
                            if not chunk:break
                            md5.update(chunk)
                        after = os.fstat(stream.fileno())
                        stable = key == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                        if stable and md5.hexdigest() == expected:self.cache[path] = (key, expected)
                        else:self.cache.pop(path, None)
                    matched = path in self.cache and self.cache[path] == (key, expected)
            except (OSError, ValueError):
                self.cache.pop(path, None);matched = False
            if matched:good += 1
            elif foreign:
                from .torrent_language import carries
                excused += int(carries(path, foreign))
            now = time.monotonic()
            if now - last >= .25 or index + 1 == len(self.rows):
                progress(good, len(self.rows) - excused);last = now
        return good > 0 and good + excused == len(self.rows)
