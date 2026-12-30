"""Symlink-safe path ownership and directory policy for :class:`UserContext`."""
import os
import stat
from pathlib import Path

from .redaction import redact_text
from .i18n import tr


def _hardlinks_protected():
    """True when the kernel forbids users from hard-linking files they do not own."""
    try:
        with open('/proc/sys/fs/protected_hardlinks', encoding='ascii') as fh:
            return fh.read().strip() == '1'
    except (OSError, ValueError):
        return False


class UserPathMixin:
    def _foreign_hardlink(self, entry):
        """A multiply-linked non-directory owned by someone else may be a hard link to a
        system file planted in a user tree: never chown it unless the kernel prevents that."""
        return (not stat.S_ISDIR(entry.st_mode) and entry.st_nlink > 1 and entry.st_uid != self.uid
                and not _hardlinks_protected())

    def own(self, path, recursive=False):
        """Restore Decky-user ownership without following links or escaping user trees."""
        if not self.privileged:
            return
        from .user_context import _open_parent
        path = Path(path)
        try:
            parent_fd = _open_parent(path)
        except OSError:
            return
        try:
            if os.fstat(parent_fd).st_uid != self.uid:
                return
            try:
                entry = os.stat(path.name, dir_fd=parent_fd, follow_symlinks=False)
                if self._foreign_hardlink(entry):
                    return
                os.chown(path.name, self.uid, self.gid, dir_fd=parent_fd, follow_symlinks=False)
            except OSError:
                return
            if not recursive or not stat.S_ISDIR(entry.st_mode):
                return
            try:
                top_fd = os.open(path.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
            except OSError:
                return
        finally:
            os.close(parent_fd)
        try:
            self._own_tree(top_fd)
        finally:
            os.close(top_fd)

    def _own_tree(self, dir_fd, depth=0):
        if depth > 64 or os.fstat(dir_fd).st_uid != self.uid:
            return
        try:
            names = os.listdir(dir_fd)
        except OSError:
            return
        for name in names:
            try:
                entry = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
                if self._foreign_hardlink(entry):
                    continue
                os.chown(name, self.uid, self.gid, dir_fd=dir_fd, follow_symlinks=False)
            except OSError:
                continue
            if not stat.S_ISDIR(entry.st_mode):
                continue
            try:
                sub = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=dir_fd)
            except OSError:
                continue
            try:
                self._own_tree(sub, depth + 1)
            finally:
                os.close(sub)

    def path_error(self, path):
        """Why a user-chosen path must not be touched by the root backend ('' if safe)."""
        if not self.privileged:
            return ''
        try:
            real = Path(os.path.realpath(str(Path(str(path)).expanduser())))
        except (OSError, ValueError):
            return tr('Chemin invalide', 'Invalid path')
        text = str(real)
        home = Path(os.path.realpath(str(self.home)))
        if real == home or home in real.parents:
            return ''
        if text == '/' or any(text == prefix or text.startswith(prefix + '/') for prefix in self.SYSTEM_PREFIXES):
            return tr('Dossier système refusé', 'System folder refused')
        probe = real
        while not probe.exists() and probe != probe.parent:
            probe = probe.parent
        try:
            owner = probe.stat().st_uid
        except OSError:
            return tr('Chemin inaccessible', 'Path unreachable')
        if owner != self.uid:
            return tr('Emplacement n’appartenant pas à l’utilisateur Decky : refusé en mode root', 'Place not owned by the Decky user: refused in root mode')
        return ''

    def file_error(self, path):
        """Validate a user-selected file before privileged backend reads it."""
        error = self.path_error(path)
        if error or not self.privileged:
            return error
        try:
            entry = os.stat(str(path), follow_symlinks=False)
        except OSError:
            return tr('Fichier introuvable', 'File not found')
        return '' if entry.st_uid == self.uid else tr('Fichier n’appartenant pas à l’utilisateur Decky : refusé en mode root', 'File not owned by the Decky user: refused in root mode')

    def ensure_dir(self, path, mode=None):
        """Create user-facing directories as the Decky user, never root-then-chown."""
        path = Path(path).expanduser()
        error = self.path_error(path)
        if error:
            raise PermissionError(error)
        if self.privileged:
            try:
                fd = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            except FileNotFoundError:
                fd = None
            except OSError as exc:
                raise PermissionError(tr(f'Dossier inaccessible : {path}: {exc}', f'Folder unreachable: {path}: {exc}')) from exc
            if fd is not None:
                try:
                    entry = os.fstat(fd)
                    if entry.st_uid != self.uid:
                        raise PermissionError(tr(f'Dossier non détenu par l’utilisateur Decky : {path}', f'Folder not owned by the Decky user: {path}'))
                    if mode is not None:
                        os.fchmod(fd, int(mode))
                finally:
                    os.close(fd)
            else:
                result = self.run(['mkdir', '-p', '--', str(path)], capture_output=True, text=True, timeout=30)
                if result.returncode != 0:
                    raise PermissionError(redact_text((result.stderr or result.stdout or tr(f'Impossible de créer {path}', f'Cannot create {path}')).strip()))
                if mode is not None:
                    result = self.run(['chmod', f'{int(mode):o}', '--', str(path)], capture_output=True, text=True, timeout=30)
                    if result.returncode != 0:
                        raise PermissionError(redact_text((result.stderr or result.stdout or tr(f'Impossible de protéger {path}', f'Cannot protect {path}')).strip()))
        else:
            path.mkdir(parents=True, exist_ok=True)
            if mode is not None:
                os.chmod(path, int(mode))
        if not path.is_dir():
            raise NotADirectoryError(str(path))
        return path
