"""Re-resolve expiring private GET contracts immediately before a transfer attempt."""
import asyncio
import time
from .safety import safe_filename
from .torrent_direct_state import validate_direct_url, runtime_direct_headers
from .i18n import tr


class ExpiredContract(RuntimeError):
    retryable = False


async def refresh_part(part):
    end = part.get('_expires_at') or 0
    if not end or end > time.time() + 5:return False
    refresh = part.get('_gsh_refresh')
    if not callable(refresh):raise ExpiredContract(tr('Lien expiré : relancer la préparation depuis la fiche du jeu.', 'Link expired: start the preparation again from the game page.'))
    result = await asyncio.to_thread(refresh)
    if not isinstance(result,dict):raise ExpiredContract(tr('Réponse de renouvellement invalide ; relancer la préparation.', 'Invalid renewal answer; start the preparation again.'))
    rows = result.get('parts')
    index, count = part.get('_part_index', 0), part.get('_part_count', 1)
    if not result.get('_trusted_hoster_resolution') or not isinstance(rows, list) or len(rows) != count:
        raise ExpiredContract(tr('La nouvelle résolution ne contient plus les mêmes volumes ; relancer la préparation.', 'The new resolution no longer holds the same volumes; start the preparation again.'))
    raw = rows[index]
    if not isinstance(raw,dict):raise ExpiredContract(tr('Volume renouvelé invalide ; relancer la préparation.', 'Invalid renewed volume; start the preparation again.'))
    url = validate_direct_url(raw.get('url'))
    if not url or safe_filename(str(raw.get('filename') or '')) != part['filename']:
        raise ExpiredContract(tr('Le fichier résolu a changé ; relancer la préparation.', 'The resolved file changed; start the preparation again.'))
    end = raw.get('_expires_at') or 0
    if end and end <= time.time() + 5:raise ExpiredContract(tr('Le lien résolu est déjà expiré ; choisir une autre méthode.', 'The resolved link has already expired; choose another method.'))
    # Match every refreshed identity, not merely the first target's readiness.
    if part.get('checksum') and raw.get('checksum') != part['checksum']:
        raise ExpiredContract(tr('L’empreinte du fichier résolu a changé ; relancer la préparation.', 'The fingerprint of the resolved file changed; start the preparation again.'))
    part.update(url=url, mirrors=[], _headers=runtime_direct_headers(result, raw),
                _expires_at=end, _aria2c_ready=raw.get('_aria2c_ready') is True,
                _gsh_refresh=result.get('_gsh_refresh') or refresh)
    return True
