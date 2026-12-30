"""Keep the selected generation through confirmation, including expired UI caches."""
import time
import re
from ..core.gsh_execution_context import valid_selection_context, context_matches_execution
from ..core.source_identity import published_id, known_identity, resolved_identity_error
from ..core.i18n import tr


def contextual_source(source, options):
    if isinstance(options, dict) and 'release_identity' in options:
        guard = options['release_identity']
        if not known_identity(guard):
            return None, {'ok':False,'error':tr('Identité de sélection invalide ; actualiser les versions.', 'Invalid selection identity; refresh the versions.'),'code':'release_source_mismatch','refreshRequired':True,'retryable':False}
        mismatch = resolved_identity_error(guard, source.get('source_identity'))
        if mismatch:return None, mismatch
    raw = options.get('release_context') if isinstance(options, dict) else None
    if raw is None:return source, None
    if (not valid_selection_context(raw)
            or raw.get('canonical_game_id') != source.get('canonical_game_id')
            or re.fullmatch(r'[a-f0-9]{24}', str(raw.get('catalog_revision') or '')) is None):
        return None, {'ok':False,'error':tr('Contexte de version périmé ; actualiser les versions.', 'Version context out of date; refresh the versions.'), 'refreshRequired':True,'retryable':False}
    proof = source.get('_gsh_list_context')
    if not context_matches_execution(raw,proof):
        return None, {'ok':False,'error':tr('Contexte de plateforme périmé ; actualiser les versions.', 'Platform context out of date; refresh the versions.'),'code':'execution_context_mismatch','refreshRequired':True,'retryable':False}
    expected = proof.get('source_id') if isinstance(proof,dict) else None
    if raw.get('source_id') != expected or ('source_id' in raw and published_id(raw['source_id']) is None):
        return None, {'ok':False,'error':tr('Provenance de sélection périmée ; actualiser les versions.', 'Selection origin out of date; refresh the versions.'),'code':'release_source_mismatch','refreshRequired':True,'retryable':False}
    return {**source, '_gsh_list_context':dict(raw)}, None


async def selected_variant(manager, source, variant_id):
    pid, gid = source.get('provider'), source.get('id')
    if source.get('_gsh_list_context'):
        # Unit replies are no-store: validate association/generation again at Install.
        result = await manager.variants_detailed(pid, gid, source)
        if not result.get('ok'):return None, result
        rows = result.get('items') or []
    else:
        cached = manager.cached_variant(pid, gid, variant_id) if hasattr(manager, 'cached_variant') else None
        if cached:return cached, None
        rows = await manager.variants(pid, gid, source) if hasattr(manager,'cached_variant') else await manager.variants(pid, gid)
    return next((r for r in rows if str((r or {}).get('id') or '') == variant_id), None), None


async def listed_variant(manager, pid, gid, variant_id, source_hint=None):
    """One method of a release as the backend lists it now (cache first, then the same lookup as the method list), or None."""
    if any(not isinstance(value, str) or not value or len(value) > 512 for value in (pid, gid, variant_id)):
        return None
    cached = manager.cached_variant(pid, gid, variant_id) if hasattr(manager, 'cached_variant') else None
    if cached:
        return cached
    result = await manager.variants_detailed(pid, gid, source_hint if isinstance(source_hint, dict) else None)
    rows = result.get('items') or [] if isinstance(result, dict) and result.get('ok') else []
    return next((dict(row) for row in rows if isinstance(row, dict) and str(row.get('id') or '') == variant_id), None)


def alternatives(rows, variant):
    """Among these methods, the others of the same release that deliver the same package in as many files, from other hosters."""
    if not isinstance(variant, dict) or not variant.get('release_id'):
        return []
    def names(row):
        return [str(part.get('filename') or '').casefold() if isinstance(part, dict) else '' for part in row.get('resolver_parts') or []]
    mine, found = names(variant), []
    for other in rows:
        if not isinstance(other, dict) or str(other.get('id') or '') == str(variant.get('id') or ''):
            continue
        theirs = names(other)
        same = all(other.get(field) == variant.get(field) for field in ('release_id', 'package_type')) and bool(other.get('requires_existing_game')) == bool(variant.get('requires_existing_game'))
        # Several files must be the same files, by name; a single file is often named after its hoster page only.
        if same and mine and len(theirs) == len(mine) and (len(mine) == 1 or theirs == mine):
            found.append(dict(other))
    return found[:6]


def cached_alternatives(manager, pid, gid, variant):
    """The same choice among the methods last listed for this release and still remembered."""
    cache = getattr(manager, '_variant_selection_cache', None)
    if not isinstance(cache, dict):
        return []
    now = time.monotonic()
    return alternatives([held[1] for key, held in list(cache.items())
                         if key[:2] == (pid, gid) and isinstance(held, tuple) and len(held) == 2 and float(held[0] or 0) > now], variant)


async def listed_with_alternatives(manager, pid, gid, variant_id, source_hint=None):
    """(one method of a release, the release's other methods of the same package), as the backend lists them now."""
    if any(not isinstance(value, str) or not value or len(value) > 512 for value in (pid, gid, variant_id)):
        return None, []
    cached = manager.cached_variant(pid, gid, variant_id) if hasattr(manager, 'cached_variant') else None
    if cached:
        return cached, cached_alternatives(manager, pid, gid, cached)
    result = await manager.variants_detailed(pid, gid, source_hint if isinstance(source_hint, dict) else None)
    rows = [row for row in (result.get('items') or [] if isinstance(result, dict) and result.get('ok') else []) if isinstance(row, dict)]
    variant = next((dict(row) for row in rows if str(row.get('id') or '') == variant_id), None)
    return variant, alternatives(rows, variant)
