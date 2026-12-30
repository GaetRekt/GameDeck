"""The names an earlier version cut, given back once.

an earlier version’s ``clean_title`` took the signs at the end of a title for a separator a source left (« N++ » became « N »,
« Pac-Man Museum+ » « Pac-Man Museum »). The transfers named under it kept the cut name, the library its game, the desktop
entries (``Name=``) the cut name. Once per console (a mark in the settings' folder), what was cut that way — the current
name is the game's own title of the Catalogue less signs only — takes the whole name back. Nothing else is renamed: a name
the player or a source changed otherwise stays. Steam's shortcuts are renamed by the interface (src/steamNameRestore.ts)."""
from __future__ import annotations

import re
from pathlib import Path

from .steam import clean_title

MARK = 'titles-restored-rc893'
_SIGNS = re.compile(r'^[\s+\-–—:·|,;/]+$')


def restored(current, raw):
    """The whole name when ``current`` is the Catalogue's title ``raw`` cut of its last signs only; None otherwise."""
    if not isinstance(current, str) or not current.strip() or not raw:
        return None
    want = clean_title(raw)
    if want == current or not want.startswith(current):
        return None
    return want if _SIGNS.match(want[len(current):]) else None


def _raw_title(app, catalog_id):
    try:
        entry = app.catalog.get(str(catalog_id or '')) if catalog_id else None
    except Exception:
        entry = None
    return (entry or {}).get('title') if isinstance(entry, dict) else None


def _desktop_names(desktop: Path, want: str) -> bool:
    try:
        text = desktop.read_text(encoding='utf-8')
    except OSError:
        return False
    m = re.search(r'(?m)^Name=(.*)$', text)
    if not m or restored(m.group(1), want) is None:
        return False
    tmp = desktop.with_name(desktop.name + '.gd-tmp')
    tmp.write_text(text[:m.start(1)] + clean_title(want) + text[m.end(1):], encoding='utf-8')
    tmp.replace(desktop)
    return True


def restore_when_ready(app, settings_dir=None, wait=lambda s: __import__('time').sleep(s), tries=20) -> dict:
    """In the background at the plugin's start: once the Catalogue is read (30 s between looks, ten minutes at most)."""
    done = {'skipped': True}
    for _ in range(tries):
        wait(30)
        done = restore_cut_titles(app, settings_dir)
        if not done.get('skipped') or (settings_dir and (Path(settings_dir) / MARK).exists()):
            return done
    return done


def restore_cut_titles(app, settings_dir=None) -> dict:
    """Once per console: the library's games, the transfers and the desktop entries that an earlier version cut. Returns the counts."""
    done = {'games': 0, 'transfers': 0, 'desktop': 0, 'skipped': False}
    mark = Path(settings_dir) / MARK if settings_dir else None
    if mark is not None and mark.exists():
        done['skipped'] = True
        return done
    library = getattr(app, 'library', None)
    linked = known = 0
    for game in (library.list() if library else []) or []:
        if not isinstance(game, dict) or not game.get('id'):
            continue
        raw = _raw_title(app, game.get('catalog_id'))
        linked += bool(game.get('catalog_id'))
        known += bool(raw)
        patch = {}
        for key in ('title', 'display_title'):
            new = restored(game.get(key), raw)
            if new:
                patch[key] = new
        if patch:
            library.merge(game['id'], patch)
            done['games'] += 1
        steam = getattr(app, 'steam', None)
        if steam is not None and raw:
            try:
                desktop = steam.desktop_dir / f"gamedeck-{steam._name({**game, **patch})}.desktop"
                old = steam.desktop_dir / f"gamedeck-{steam._name(game)}.desktop"
                for path in {desktop, old}:
                    if path.is_file() and _desktop_names(path, raw):
                        done['desktop'] += 1
            except Exception:
                pass
    pipeline = getattr(app, 'torrent_pipeline', None)
    if pipeline is not None:
        try:
            jobs = pipeline.list(False)
        except Exception:
            jobs = []
        for job in jobs or []:
            if not isinstance(job, dict) or not job.get('id'):
                continue
            raw = _raw_title(app, job.get('catalog_id'))
            patch = {key: new for key in ('title', 'display_title') for new in [restored(job.get(key), raw)] if new}
            if patch:
                pipeline._patch(job['id'], **patch)
                done['transfers'] += 1
    if linked and not known:
        done['skipped'] = True   # the Catalogue is not read yet: asked again at the next start
        return done
    if mark is not None:
        try:
            mark.write_text(f"{done['games']} {done['transfers']} {done['desktop']}\n", encoding='utf-8')
        except OSError:
            pass
    return done


def start(app, settings_dir=None):
    """In a thread of its own, out of the event loop; never raises."""
    try:
        import threading
        threading.Thread(target=lambda: restore_when_ready(app, settings_dir), name='gamedeck-title-restore', daemon=True).start()
    except Exception:
        pass
