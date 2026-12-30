"""Filename and multipart-archive recognition for GameSourceHub direct downloads."""
import re
import urllib.parse
from pathlib import Path

from .gamesourcehub_transport import _installable

ARCHIVE_OR_INSTALLER = (
    '.zip', '.7z', '.rar', '.tar', '.tgz', '.gz', '.xz', '.bz2', '.zst', '.exe', '.msi',
    '.appimage', '.sh', '.run', '.iso', '.bin', '.pkg', '.deb', '.flatpak', '.torrent',
)


def _safe_filename_hint(label, url):
    base = Path(urllib.parse.unquote(urllib.parse.urlsplit(url).path)).name
    if base and '.' in base:
        return base
    lab = str(label or '').strip()
    if lab and '/' not in lab and '\\' not in lab and lab.lower().endswith(ARCHIVE_OR_INSTALLER):
        return lab
    return base or 'download.bin'


def _direct_filename(row):
    explicit = str((row or {}).get('filename') or '').strip()
    if explicit and Path(explicit).name == explicit and explicit not in {'.', '..'}:
        return explicit[:255]
    return _safe_filename_hint((row or {}).get('label'), (row or {}).get('url') or '')


def _multipart_descriptor(name):
    low = str(name or '').casefold()
    match = re.match(r'^(.*)\.part(\d+)\.rar$', low)
    if match:
        index = int(match.group(2))
        return ('rar-part', match.group(1), index, index == 1)
    match = re.match(r'^(.*)\.(7z|zip)\.(\d+)$', low)
    if match:
        index = int(match.group(3))
        return (match.group(2) + '-split', match.group(1), index, index == 1)
    match = re.match(r'^(.*)\.r(\d{2,3})$', low)
    if match:
        return ('rar-rxx', match.group(1), int(match.group(2)) + 1, False)
    if low.endswith('.rar'):
        return ('rar-rxx', low[:-4], 0, True)
    match = re.match(r'^(.*)\.z(\d{2,3})$', low)
    if match:
        return ('zip-zxx', match.group(1), int(match.group(2)), False)
    return None


def _multipart_http_parts(rows):
    groups = {}
    for row in rows or []:
        if not _installable(row):
            continue
        url = str(row.get('url') or '')
        if not url.lower().startswith('https://') or url.lower().split('?', 1)[0].endswith('.torrent'):
            continue
        filename = _direct_filename(row)
        desc = _multipart_descriptor(filename)
        if not desc:
            continue
        family, base, index, first = desc
        groups.setdefault((family, base), []).append((index, first, row, filename))

    def part_from(candidates):
        candidates = list(candidates or [])
        candidates.sort(key=lambda x: (0 if x[2].get('checksum') else 1, str(x[2].get('url') or '')))
        _, _, primary, filename = candidates[0]
        checksum = primary.get('checksum')
        urls = []
        for _, _, row, _ in candidates:
            other = row.get('checksum')
            if checksum and other and str(other).casefold() != str(checksum).casefold():
                continue
            url = str(row.get('url') or '')
            if url and url not in urls:
                urls.append(url)
        out = {'url': urls[0], 'filename': filename}
        if len(urls) > 1:
            out['mirrors'] = urls[1:]
        if checksum:
            out['checksum'] = checksum
        if primary.get('size_bytes') is not None:
            out['size_bytes'] = primary.get('size_bytes')
        return out

    candidates = []
    for key, values in groups.items():
        family, base = key
        by_index = {}
        for item in values:
            by_index.setdefault(item[0], []).append(item)
        indexes = sorted(by_index)
        if family == 'zip-zxx':
            if not indexes or indexes[0] != 1 or indexes != list(range(1, indexes[-1] + 1)):
                continue
            tails = []
            for row in rows or []:
                if not _installable(row):
                    continue
                url = str(row.get('url') or '')
                if not url.lower().startswith('https://'):
                    continue
                filename = _direct_filename(row)
                if filename.casefold() == base + '.zip':
                    tails.append((0, True, row, filename))
            if not tails:
                continue
            parts = [part_from(tails), *[part_from(by_index[index]) for index in indexes]]
        else:
            if len(indexes) < 2 or not any(item[1] for item in values):
                continue
            if indexes != list(range(indexes[0], indexes[-1] + 1)):
                continue
            parts = [part_from(by_index[index]) for index in indexes]
        if len(parts) >= 2:
            candidates.append((len(parts), key, parts))
    if not candidates:
        return []
    candidates.sort(key=lambda x: (-x[0], x[1]))
    return candidates[0][2]
