"""What the frontend's collection keeper (src/steamCollectionsKeeper.ts) did, in
GameDeck's log — a failure as a warning (« Installés : 0 jeu retrouvé dans Steam sur 19 »), a change as one line. The
same failure is written once until it changes or a success comes."""
from .redaction import redact_text

_last = {'error': ''}


def record(logs, result) -> dict:
    r = result if isinstance(result, dict) else {}
    error = redact_text(str(r.get('error') or ''))[:240]
    if not r.get('ok'):
        if error != _last['error']:
            logs.add('warning', f"Collections Steam : échec ({error or 'cause inconnue'})")
        _last['error'] = error
        return {'ok': True, 'logged': 'warning'}
    _last['error'] = ''
    changed = int(r.get('changed') or 0) if str(r.get('changed') or '0').isdigit() else 0
    if changed:
        logs.add('info', f'Collections Steam : {changed} collection(s) mise(s) à jour')
    return {'ok': True, 'logged': 'info' if changed else ''}
