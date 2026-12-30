"""Chunked filesystem copy primitives for MoveManager."""
import os
import shutil
import time
from pathlib import Path
from .i18n import tr


def copy_file_progress(manager_cls, cancelled_exc, src, dst, tick, cancel=None, user_context=None):
    out = user_context.open_binary(dst, append=False, mode=0o600) if user_context else open(dst, 'wb')
    inp = user_context.open_read_binary(src) if user_context else open(src, 'rb')
    with inp as fi, out as fo:
        size = os.fstat(fi.fileno()).st_size
        done = 0
        while done < size:
            if cancel is not None and cancel.is_set():
                raise cancelled_exc(tr('Déplacement annulé', 'Move cancelled'))
            count = min(manager_cls.CHUNK, size - done)
            try:
                copied = os.copy_file_range(fi.fileno(), fo.fileno(), count)
            except (AttributeError, OSError):
                copied = os.sendfile(fo.fileno(), fi.fileno(), done, count) if hasattr(os, 'sendfile') else 0
                if copied and hasattr(os, 'sendfile'):
                    fi.seek(done + copied)
            if not copied:
                fi.seek(done)
                fo.seek(done)
                buf = fi.read(count)
                if not buf:
                    break
                fo.write(buf)
                copied = len(buf)
            done += copied
            tick(done)
    shutil.copystat(src, dst)


def copytree(manager_cls, cancelled_exc, src, dst, row=None, progress_cb=None, cancel=None, user_context=None):
    src = Path(src)
    dst = Path(dst)
    if dst.exists():
        raise FileExistsError(str(dst))
    if user_context:
        user_context.ensure_dir(dst)
    else:
        dst.mkdir(parents=True, exist_ok=False)
    copied = 0
    total = max(1, int((row or {}).get('source_bytes') or 0))
    last_save = 0.0
    for base, dirs, names in os.walk(src, followlinks=False):
        base = Path(base)
        rel = base.relative_to(src)
        outbase = dst / rel
        if user_context:
            user_context.ensure_dir(outbase)
        else:
            outbase.mkdir(parents=True, exist_ok=True)
        for dirname in list(dirs):
            source_path = base / dirname
            dest_path = outbase / dirname
            if source_path.is_symlink():
                os.symlink(os.readlink(source_path), dest_path, target_is_directory=True)
                if user_context:
                    user_context.own(dest_path)
                dirs.remove(dirname)
            elif user_context:
                user_context.ensure_dir(dest_path)
            else:
                dest_path.mkdir(exist_ok=True)
        for name in names:
            if cancel is not None and cancel.is_set():
                raise cancelled_exc(tr('Déplacement annulé', 'Move cancelled'))
            source_path = base / name
            dest_path = outbase / name
            if source_path.is_symlink():
                os.symlink(os.readlink(source_path), dest_path)
                if user_context:
                    user_context.own(dest_path)
            elif not source_path.is_file():
                continue
            else:
                size = source_path.stat().st_size
                if row is not None and progress_cb and size >= manager_cls.CHUNKED_MIN:
                    base_copied = copied
                    def tick(done, _base=base_copied):
                        nonlocal last_save
                        now = time.monotonic()
                        if now - last_save >= 0.35:
                            row['copied_bytes'] = _base + done
                            row['progress'] = min(99, int((_base + done) * 100 / total))
                            progress_cb(row)
                            last_save = now
                    copy_file_progress(manager_cls, cancelled_exc, source_path, dest_path, tick, cancel, user_context)
                else:
                    if user_context:
                        with user_context.open_read_binary(source_path) as fi, user_context.open_binary(dest_path, append=False, mode=0o600) as fo:
                            shutil.copyfileobj(fi, fo, 1024 * 1024)
                        shutil.copystat(source_path, dest_path, follow_symlinks=False)
                    else:
                        shutil.copy2(source_path, dest_path)
                copied += size
            now = time.monotonic()
            if row is not None and progress_cb and (now - last_save >= 0.35 or copied >= total):
                row['copied_bytes'] = copied
                row['progress'] = min(99, int(copied * 100 / total))
                progress_cb(row)
                last_save = now
    for base, _dirs, _names in os.walk(src, topdown=False, followlinks=False):
        base = Path(base)
        rel = base.relative_to(src)
        try:
            shutil.copystat(base, dst / rel, follow_symlinks=False)
        except OSError:
            pass
    if row is not None and progress_cb:
        row['copied_bytes'] = copied
        row['progress'] = 100
        progress_cb(row)



def restore_library_source(manager, game_id, original, src):
    """Restore the pre-move library paths or fail closed before deleting staging."""
    patch={'install_dir':str(src),'executable':original.get('executable')}
    patch.update({k:original.get(k) for k in ('prefix','wrapper_dir','launch_modes') if k in original})
    result=manager.library.merge(game_id,patch)
    if not isinstance(result,dict) or not result.get('ok'):
        raise RuntimeError((result or {}).get('error') if isinstance(result,dict) else tr('Rollback bibliothèque impossible', 'Library rollback impossible'))
    return result

def tree_stats(root):
    files = total = symlinks = 0
    for base, dirs, names in os.walk(root, followlinks=False):
        for name in list(dirs) + list(names):
            path = Path(base) / name
            try:
                if path.is_symlink():
                    symlinks += 1
                    continue
                if path.is_file():
                    st = path.stat();files += 1;total += st.st_size
                elif not path.is_dir():
                    # FIFOs/devices/sockets are deliberately not copied, but they must
                    # still make source/destination verification fail closed.
                    files += 1
            except OSError:
                pass
    return files, total, symlinks
