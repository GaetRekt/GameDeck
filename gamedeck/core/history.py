import time
import uuid
from .store import JsonStore
from .redaction import redact_text, redact_value


class EventHistory:
    """Small persistent audit trail for user-visible GameDeck actions.

    It is intentionally append-only from the public API.  Sensitive values (tokens,
    passwords, URLs containing credentials) must never be stored by callers.
    """
    MAX_ITEMS = 2500

    def __init__(self, path):
        self.store = JsonStore(path, [], records=True)
        self._migrate_redaction()

    def _clean_row(self, row):
        if not isinstance(row, dict):
            return row
        out = dict(row)
        for key in ('event','status','catalog_id','game_id','title','detail','provider'):
            if key in out:
                out[key] = redact_text(out.get(key))
        out['meta'] = redact_value(out.get('meta') or {})
        return out

    def _migrate_redaction(self):
        if not self.store.path.exists():
            return
        rows=self.store.load();cleaned=[self._clean_row(row) for row in rows]
        if cleaned != rows:
            self.store.save(cleaned)

    def add(self, event, *, status='ok', catalog_id='', game_id='', title='', detail='', provider='', meta=None):
        row = {
            'id': str(uuid.uuid4()),
            'ts': int(time.time()),
            'event': redact_text(event or 'event')[:64],
            'status': redact_text(status or 'ok')[:32],
            'catalog_id': redact_text(catalog_id or '')[:160],
            'game_id': redact_text(game_id or '')[:160],
            'title': redact_text(title or '')[:240],
            'detail': redact_text(detail or '')[:1000],
            'provider': redact_text(provider or '')[:80],
            'meta': redact_value(dict(meta or {})),
        }
        def mut(rows):
            rows.append(row)
            if len(rows) > self.MAX_ITEMS:
                del rows[:-self.MAX_ITEMS]
        self.store.mutate(mut)
        return row

    def list(self, *, limit=200, event='', status='', catalog_id=''):
        rows = list(reversed(self.store.load()))
        if event:
            rows = [x for x in rows if x.get('event') == event]
        if status:
            rows = [x for x in rows if x.get('status') == status]
        if catalog_id:
            rows = [x for x in rows if x.get('catalog_id') == catalog_id]
        return rows[:max(1, min(1000, int(limit or 200)))]

    def clear(self):
        rows=self.store.load();removed=len(rows) if isinstance(rows,list) else 0
        self.store.save([])
        return {'ok': True,'removed':removed}

    def stats(self):
        rows = self.store.load()
        by_event = {}
        errors = 0
        for x in rows:
            e = str(x.get('event') or 'event')
            by_event[e] = by_event.get(e, 0) + 1
            if x.get('status') not in {'ok', 'success', 'queued'}:
                errors += 1
        return {'count': len(rows), 'errors': errors, 'by_event': by_event}
