"""Inspect one active Steam account's artwork slots; never write or scan other users."""
from pathlib import Path
import re
import struct

from .image_shape import is_landscape_file, unfit_hero_file

SUFFIXES = {'cover': 'p', 'header': '', 'hero': '_hero', 'logo': '_logo', 'icon': '_icon'}


def steam_artwork_present(home, app_id, kind, account_id):
    if type(account_id) is not int or not 0 < account_id <= 0xffffffff:
        return None
    if type(app_id) is not int or not 0 < app_id <= 0xffffffff or kind not in SUFFIXES:
        return None
    base = Path(home)
    roots = [base/'.local/share/Steam', base/'.steam/steam',
             base/'.var/app/com.valvesoftware.Steam/.local/share/Steam']
    seen, available = set(), False
    for root in roots:
        grid = root/'userdata'/str(account_id)/'config/grid'
        try:
            resolved = grid.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            if not grid.parent.is_dir():
                continue
            available = True
            for ext in ('png', 'jpg', 'jpeg', 'webp', 'gif', 'avif', 'bmp'):
                p = grid/(str(app_id)+SUFFIXES[kind]+'.'+ext)
                # A custom symlink is also the user's choice; never replace it.
                if p.is_symlink() or (p.is_file() and p.stat().st_size > 0):
                    # A landscape picture in the portrait slot is a header set as a cover: it counts as absent,
                    # so the next pass sets a real cover (or a framed one).
                    if kind == 'cover' and not p.is_symlink() and is_landscape_file(p):
                        continue
                    # A hero that is a stretched cover, a small picture or a blurred store background counts as
                    # absent too: the repair pass sets a real one (or a cover framed in the hero's band).
                    if kind == 'hero' and not p.is_symlink() and unfit_hero_file(p):
                        continue
                    return True
        except OSError:
            return None
    return False if available else None


def landscape_portrait_slots(home, account_id, limit=50000):
    """Shortcuts whose portrait slot holds a landscape picture (a header set as a cover); links are left out."""
    if type(account_id) is not int or not 0 < account_id <= 0xffffffff: return []
    wide, portrait = set(), set()   # a shortcut counts only when none of its portrait files is portrait
    for root in (Path(home)/'.local/share/Steam', Path(home)/'.steam/steam'):
        try:
            for p in (root/'userdata'/str(account_id)/'config/grid').glob('*p.*'):
                stem = p.name.split('p.', 1)[0]
                if stem.isdigit() and int(stem) >= 0x80000000 and len(wide) < limit:
                    (wide if not p.is_symlink() and is_landscape_file(p, 4096) else portrait).add(int(stem))
        except OSError:
            continue
    return sorted(wide - portrait)


def steam_artwork_file(home, app_id, kind, account_id):
    """The picture Steam shows in one custom slot of one account (a link left out: the user's own choice), or None."""
    if type(account_id) is not int or not 0 < account_id <= 0xffffffff: return None
    if type(app_id) is not int or not 0 < app_id <= 0xffffffff or kind not in SUFFIXES: return None
    for root in (Path(home)/'.local/share/Steam', Path(home)/'.steam/steam', Path(home)/'.var/app/com.valvesoftware.Steam/.local/share/Steam'):
        grid = root/'userdata'/str(account_id)/'config/grid'
        for ext in ('png', 'jpg', 'jpeg', 'webp'):
            p = grid/(str(app_id)+SUFFIXES[kind]+'.'+ext)
            try:
                if p.is_symlink(): return None
                if p.is_file() and p.stat().st_size > 0: return p
            except OSError:
                return None
    return None


_APPID = re.compile(rb'\x02appid\x00(.{4})', re.I | re.S)
_FIELD = rb'\x01%s\x00([^\x00]*)\x00'


def account_shortcuts(home, account_id, limit=4096):
    """{appid: {'exe': ..., 'icon': ...}} from one account's shortcuts.vdf (binary), read only; {} when unreadable."""
    if type(account_id) is not int or not 0 < account_id <= 0xffffffff: return {}
    for root in (Path(home)/'.local/share/Steam', Path(home)/'.steam/steam'):
        try:
            raw = (root/'userdata'/str(account_id)/'config/shortcuts.vdf').read_bytes()
        except OSError:
            continue
        out, marks = {}, list(_APPID.finditer(raw))[:limit]
        for i, mark in enumerate(marks):
            # Steam writes appid first in each record: a record's fields run to the next record's appid.
            end = marks[i + 1].start() if i + 1 < len(marks) else len(raw)
            body = raw[mark.end():end]
            fields = {}
            for name in ('exe', 'icon'):
                found = re.search(_FIELD % name.encode(), body, re.I)
                fields[name] = found.group(1).decode('utf-8', 'replace') if found else ''
            out[struct.unpack('<I', mark.group(1))[0]] = fields
        return out
    return {}
