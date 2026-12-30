"""A release the local catalogue keeps but its source no longer publishes.

The catalogue is a copy of the sources taken at its last synchronisation. A source can rename itself and give its
releases new ids (« Online-Fix.me » became « Online-Fix »), or withdraw an edition: the copy then offers a release the
source answers with 404, « No installable source » or dead mirrors. Before an installation starts from the copy, the
release is looked up in the source's live list: the same source's current release takes its place, and an edition the
source no longer has is refused with a sentence instead of a failed transfer."""
import asyncio
import re

from ..core.i18n import tr


def origin_key(row):
    """« Online-Fix.me », « Online-Fix » and « online-fix » are one source."""
    key = re.sub(r'[^a-z0-9]', '', str((row or {}).get('origin_source') or '').casefold())
    return key[:-2] if key.endswith('me') and len(key) > 4 else key


def _listed(row, provider, source_id):
    if str(row.get('provider') or '') != provider:
        return False
    return str(row.get('id') or '') == source_id or source_id in {str(a) for a in row.get('alias_source_ids') or []}


async def still_published(app, catalog_id, src, variant_chosen=False):
    """``(row, refusal)``: the release to install — ``src`` itself, or its source's current release — or a refusal."""
    provider, source_id = str(src.get('provider') or ''), str(src.get('id') or '')
    cached = getattr(app, '_cached_release_choice', None)
    if callable(cached) and cached(catalog_id, provider, source_id):
        return src, None
    choices_of = getattr(app, 'catalog_release_choices', None)
    if not callable(choices_of):
        return src, None
    try:
        choices = await choices_of(catalog_id)
    except Exception:
        return src, None
    if not (isinstance(choices, dict) and choices.get('ok') and choices.get('fresh_release_list')):
        return src, None
    live = [row for row in choices.get('items') or [] if isinstance(row, dict) and str(row.get('provider') or '') == provider]
    if not live or any(_listed(row, provider, source_id) for row in live):
        return src, None   # The source did not answer for this game, or the release is still there.
    app._catalog_index_stale = True   # The next check at rest synchronises the catalogue (freshness.py)
    origin = origin_key(src)
    current = sorted((row for row in live if origin and origin_key(row) == origin),
                     key=lambda row: str(row.get('upload_date') or ''), reverse=True)
    logs = getattr(app, 'logs', None)
    if current and not variant_chosen:
        if logs:
            await asyncio.to_thread(logs.add, 'info', f'install catalog: {source_id} no longer published, its source now publishes {current[0].get("id")}')
        return dict(current[0]), None
    if logs:
        await asyncio.to_thread(logs.add, 'warning', f'install catalog: {source_id} no longer published by its source')
    return None, {'ok': False, 'release_gone': True, 'selection_rejected': True,
                  'error': tr('Cette édition n’est plus publiée par sa source. Choisir une autre version.',
                              'This edition is no longer published by its source. Choose another version.')}
