"""Optional session receipt after successful non-pipeline installs; never a job status."""
import asyncio
from .steam_session import completion_fields
from .redaction import redact_text


async def record_completion(app, result, item):
    if not result.get('ok') or result.get('queued') or item.get('trial') is True or item.get('kind') not in {'http', 'gogdl', 'itch', 'flatpak'}:
        return
    if (result.get('game') or {}).get('flatpak_preinstalled'):
        return
    gid = (result.get('game') or {}).get('id')
    if not gid:
        return
    try:
        marker = await asyncio.to_thread(completion_fields, app.home)
        if marker:
            marker.update(version=item.get('version'), origin_source=item.get('origin_source'), update_mode=bool(item.get('update_mode')))
            await asyncio.to_thread(app.library.merge, gid, {'download_completion': marker})
    except Exception as exc:
        # The install already succeeded. A missing optional receipt cannot undo it.
        await asyncio.to_thread(app.logs.add, 'warning', f'Historique de session indisponible : {redact_text(exc)}')
