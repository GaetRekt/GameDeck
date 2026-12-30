"""GE-Proton TAR: validate all paths, extract data first, create internal links last."""
import os
import posixpath
import copy
from pathlib import Path
from .i18n import tr


def extract_proton(tf, target, root_name, max_files=100000, max_unpacked=16 * 1024**3):
    target = Path(target)
    if not target.is_dir() or target.is_symlink() or any(target.iterdir()):
        raise RuntimeError(tr('Staging Proton non vide ou non sûr', 'Proton staging not empty or unsafe'))
    if not root_name or '/' in root_name or root_name in {'.', '..'}:
        raise RuntimeError(tr('Racine Proton invalide', 'Invalid Proton root'))
    members = tf.getmembers()
    if len(members) > max_files:
        raise RuntimeError(tr('Archive Proton : trop de fichiers', 'Proton archive: too many files'))
    paths, links, regular, total = {}, {}, [], 0
    for member in members:
        name = member.name.rstrip('/')
        if (not name or name.startswith('/') or '\\' in name or '\0' in name or
                posixpath.normpath(name) != name or '..' in name.split('/') or name.split('/')[0] != root_name or name in paths):
            raise RuntimeError(tr('Archive Proton : chemin dangereux ou dupliqué', 'Proton archive: dangerous or duplicate path'))
        paths[name] = member
        if member.issym():
            raw = member.linkname
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), raw))
            if not raw or raw.startswith('/') or '\\' in raw or '\0' in raw or resolved.split('/')[0] != root_name:
                raise RuntimeError(tr('Archive Proton : lien hors racine', 'Proton archive: link outside the root'))
            links[name] = raw
        elif member.isfile() or member.isdir():
            total += max(0, member.size) if member.isfile() else 0
            if total > max_unpacked:
                raise RuntimeError(tr('Archive Proton : taille décompressée excessive', 'Proton archive: unpacked size too large'))
            safe = copy.copy(member)
            safe.mode &= 0o755
            safe.uid, safe.gid = os.geteuid(), os.getegid()
            safe.uname = safe.gname = ''
            regular.append(safe)
        else:
            raise RuntimeError(tr('Archive Proton : type de fichier refusé', 'Proton archive: file type refused'))
    # No archive entry may use a link (or a file) as a parent, regardless of TAR order.
    for name in paths:
        parent = posixpath.dirname(name)
        while parent:
            if parent in links or (parent in paths and not paths[parent].isdir()):
                raise RuntimeError(tr('Archive Proton : parent non répertoire', 'Proton archive: parent is not a folder'))
            parent = posixpath.dirname(parent)
    for name, raw in links.items():
        _resolve_link(name.split('/')[:-1] + raw.split('/'), links, root_name)
    # Staging is private and empty; data extraction never sees a symlink. Python's
    # data filter additionally rejects unsafe modes/paths on supported runtimes.
    try:
        tf.extractall(target, members=regular, filter='data')
    except TypeError:
        tf.extractall(target, members=regular)
    for name, raw in links.items():
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(raw, destination)
    return {'entries': len(members), 'links': len(links), 'unpacked_bytes': total}


def _resolve_link(parts, links, root_name):
    """Resolve chains before .., as the filesystem does; lexical normpath is insufficient."""
    remaining = list(parts)
    resolved, expanded = [], 0
    while remaining:
        part = remaining.pop(0)
        if part in {'', '.'}:
            continue
        if part == '..':
            if len(resolved) <= 1:
                raise RuntimeError(tr('Archive Proton : lien indirect hors racine', 'Proton archive: indirect link outside the root'))
            resolved.pop()
            continue
        resolved.append(part)
        if resolved[0] != root_name:
            raise RuntimeError(tr('Archive Proton : lien hors racine', 'Proton archive: link outside the root'))
        path = '/'.join(resolved)
        if path in links:
            expanded += 1
            if expanded > 64:
                raise RuntimeError(tr('Archive Proton : liens cycliques ou trop profonds', 'Proton archive: cyclic or too deep links'))
            resolved.pop()
            remaining = links[path].split('/') + remaining
    return '/'.join(resolved)
