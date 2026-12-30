"""A copy of a game's saves just before it starts and just after it ends.

Setting ``saves_session_backup`` (off by default), « Pouvoir revenir à l’état d’avant une partie » in Paramètres › Général ›
Sauvegardes des parties. The copies go through GameDeck's own save path (core/save_sync: the game's saves folder set in
Gérer › Sauvegardes, zipped into the sync folder), with the reason « avant partie » or « après partie »; a game without
a saves folder gets nothing and nothing is said. Copies identical to an earlier one are not made twice (save_sync's
fingerprint).

Only the ``saves_session_keep`` latest copies made this way are kept (1, 3, 5 or 10; 3 by default): manual copies and
those of « Copier à la fin de chaque partie » are never removed here. The copy before a session starts on Steam's signal
that the game starts; the backend waits for it ``WAIT`` seconds at most, then lets it finish behind and says so in the
log, so a large saves folder never holds the start back. With this setting on, the copy after the session replaces the
« fin de session » one of ``saves_auto_backup`` (one copy, not two).
"""
from __future__ import annotations

import threading

from .redaction import redact_text

BEFORE, AFTER = 'avant partie', 'après partie'
REASONS = (BEFORE, AFTER)
KEEP_CHOICES = (1, 3, 5, 10)
DEFAULT_KEEP = 3
WAIT = 2.0


def keep_choice(value) -> int:
    """The stored number of copies: one of :data:`KEEP_CHOICES`, anything else is the default."""
    try:
        n = int(str(value).strip()) if not isinstance(value, bool) else 0
    except (TypeError, ValueError):
        return DEFAULT_KEEP
    return n if n in KEEP_CHOICES else DEFAULT_KEEP


def enabled(cfg) -> bool:
    return isinstance(cfg, dict) and cfg.get('saves_session_backup') is True


def prune(save_sync, catalog_id, keep) -> list:
    """Removes the session copies beyond the ``keep`` latest. Returns the ids removed."""
    rows = [row for row in save_sync.list(catalog_id) if row.get('reason') in REASONS]   # newest first
    removed = []
    for row in rows[keep_choice(keep):]:
        if (save_sync.delete(catalog_id, row.get('id')) or {}).get('ok'):
            removed.append(row.get('id'))
    return removed


def copy(save_sync, catalog_id, reason, keep) -> dict:
    """One copy of the game's saves, then the older session copies beyond ``keep`` removed."""
    out = save_sync.backup(catalog_id, reason=reason)
    if isinstance(out, dict) and out.get('ok') and not out.get('unchanged'):
        pruned = prune(save_sync, catalog_id, keep)
        if pruned:
            out = {**out, 'pruned': len(pruned)}
    return out


def bounded(work, wait=WAIT, on_late=None, on_done_late=None, name='gamedeck-session-saves') -> dict:
    """Runs ``work`` in a thread and waits ``wait`` seconds at most; past that, returns ``{'ok': True, 'background': True}``
    and calls ``on_late`` at once, then ``on_done_late(result)`` when the work ends. Never raises."""
    done, box, late = threading.Event(), {}, threading.Event()
    lock = threading.Lock()

    def job():
        try:
            box['result'] = work()
        except Exception as exc:
            box['result'] = {'ok': False, 'error': redact_text(exc)}
        with lock:
            done.set()
            told = late.is_set()
        if told and on_done_late:
            try:
                on_done_late(box['result'])
            except Exception:
                pass

    threading.Thread(target=job, daemon=True, name=name).start()
    if done.wait(max(0.0, float(wait))):
        return box['result']
    with lock:
        if done.is_set():
            return box['result']
        late.set()
    if on_late:
        try:
            on_late()
        except Exception:
            pass
    return {'ok': True, 'background': True}


def _game_with_saves(app, app_id):
    """The catalogue entry of a GameDeck game whose saves folder is known, else None."""
    entry = app.catalog.by_appid(app_id)
    if not entry or not str(app.extras.config(entry['id']).get('save_path') or '').strip():
        return None
    return entry


def around_session(app, app_id, running, result, wait=WAIT) -> dict | None:
    """The copy of this moment for a GameDeck game, or None when there is none to make (setting off, game unknown or
    without a saves folder, a start or a stop that was not one)."""
    try:
        cfg = app.settings.get()
        if not enabled(cfg) or not isinstance(result, dict) or result.get('state') != ('running' if running else 'stopped'):
            return None
        entry = _game_with_saves(app, app_id)
        if entry is None:
            return None
        cid, reason, keep = entry['id'], BEFORE if running else AFTER, cfg.get('saves_session_keep', DEFAULT_KEEP)
        title = str(entry.get('title') or cid)[:80]

        def late():
            app.logs.add('info', f'saves {cid}: copie « {reason} » longue, poursuivie en arrière-plan · {title}')

        def done_late(out):
            app.logs.add('info' if (out or {}).get('ok') else 'warning',
                         f"saves {cid}: copie « {reason} » terminée en arrière-plan · {'ok' if (out or {}).get('ok') else redact_text((out or {}).get('error') or '?')}")

        out = bounded(lambda: copy(app.save_sync, cid, reason, keep), wait, late, done_late, name=f'gamedeck-saves-{"before" if running else "after"}')
        if not out.get('ok'):
            app.logs.add('warning', f"saves {cid}: copie « {reason} » impossible · {redact_text(out.get('error') or '?')}")
        return out
    except Exception as exc:
        try:
            app.logs.add('warning', f'saves: copie de partie impossible · {redact_text(exc)}')
        except Exception:
            pass
        return None


__all__ = ['AFTER', 'BEFORE', 'DEFAULT_KEEP', 'KEEP_CHOICES', 'REASONS', 'WAIT', 'around_session', 'bounded', 'copy',
           'enabled', 'keep_choice', 'prune']
