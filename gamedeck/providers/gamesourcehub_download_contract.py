"""Identity-checked projection of one release into the existing transport contract."""
from .gsh_download_selection import release_selection_blocked
from .gsh_execution_selection import validate_unit_execution
from .gsh_plan_identity import bind_release_selection
from .gamesourcehub_index import GSH_INDEX_SCHEMA
from .gamesourcehub import GSH_SCHEMA
from .gamesourcehub_download_http import StoreDownloadError, origin
from .gamesourcehub_row import build_gsh_row
from . import gamesourcehub_contract
from ..core.catalog_common import _title_compatible
from ..core.source_identity import project_identity, known_identity, same_identity
from ..core.transport_uri import is_magnet_uri, torrent_btih
from .gamesourcehub_download_facts import preserve_release_facts
from ..core.gsh_link_quality import summary as link_summary, unavailable as links_unavailable
from ..core.i18n import tr


def trusted_hint(provider, gid, hint):
    if not isinstance(hint, dict) or hint.get('identity_ambiguous') or hint.get('manifest_schema') != GSH_INDEX_SCHEMA:return None
    if str(hint.get('provider') or '') != provider.id or str(hint.get('id') or '') != gid:return None
    for key, limit in (('release_id', 128), ('canonical_game_id', 256), ('origin_source', 128), ('title', 512)):
        value = hint.get(key)
        if not isinstance(value, str) or not value or len(value) > limit or any(ord(c) < 32 or ord(c) == 127 for c in value):return None
    return hint


def project_release(provider, hint, document):
    fail = lambda: StoreDownloadError(tr('Cette version ne correspond plus à ce que la source publie ; actualiser la source.', 'This version no longer matches what the source publishes; refresh the source.'), 'gsh-download-identity')
    if not isinstance(document, dict) or document.get('schema') != 'gamesourcehub-store-download-v1' or document.get('contractVersion') != 1:raise fail()
    for key in ('release_id', 'canonical_game_id'):
        if document.get(key) != hint[key]:raise fail()
    validate_unit_execution(hint,document)
    identity = project_identity(provider, document)
    selected_identity = hint.get('source_identity')
    if (identity or {}).get('state') == 'conflict' or (known_identity(selected_identity) and not same_identity(selected_identity,identity)):
        raise StoreDownloadError(tr('La source publiée ne correspond plus à la sélection ; actualiser les versions.', 'The published source no longer matches the selection; refresh the versions.'),'release_source_mismatch',retryable=False,refresh_required=True)
    if not same_identity(selected_identity,identity) and str(document.get('source') or '').casefold() != hint['origin_source'].casefold():raise fail()
    if not _title_compatible(hint.get('source_title') or hint['title'], document.get('title') or ''):raise fail()
    if hint.get('version') and str(document.get('version') or '') != str(hint['version']):raise fail()
    if document.get('startsDownload') is not False or document.get('requiresFullCatalogFetch') is not False:raise fail()
    if links_unavailable(document):
        raise StoreDownloadError(tr('Les liens de cette version ont été retirés par le catalogue en ligne après un échec constaté. Actualiser les méthodes ou choisir une autre version ; les jeux installés sont conservés.', 'The links of this version were withdrawn by the online catalog after a recorded failure. Refresh the methods or choose another version; installed games are kept.'), 'known_unusable_links', retryable=False, refresh_required=True)
    if release_selection_blocked(document):raise StoreDownloadError(tr('Métadonnées de téléchargement contradictoires : actualiser la version ou choisir une autre option.', 'Conflicting download metadata: refresh the version or choose another option.'),'conflicting_download_metadata')
    uris = document.get('uris')
    if not isinstance(uris, list) or len(uris) > 1000:raise fail()
    for raw in uris:
        url = raw.get('url') if isinstance(raw, dict) else raw
        if not isinstance(url, str) or len(url) > 8192 or any(ord(c) <= 32 or ord(c) == 127 for c in url):raise fail()
        if not origin(url) and not (is_magnet_uri(url) and torrent_btih(url)):raise fail()
    # The wrapper version is NOT the manifest transport version (v2 is inferred by
    # the mature row parser from download_summary and descriptor readiness).
    item = {k:v for k,v in document.items() if k not in {'schema', 'contractVersion'}}
    try:
        full = build_gsh_row(provider, item, 0)
        # Preserve local presentation metadata without replacing transport/role/safety data.
        row = {k:hint[k] for k in ('description', 'artwork', 'genres', 'developers', 'publishers', 'canonical_title', 'display_title', 'identity_title') if k in hint}
        row.update(full)
        for key in ('description', 'artwork', 'genres', 'developers', 'publishers', 'canonical_title', 'display_title', 'identity_title'):
            if not row.get(key) and hint.get(key):row[key] = hint[key]
        row.update(id=hint['id'], provider=provider.id, index_compact=True)
        if identity is not None:row['source_identity'] = identity
        preserve_release_facts(hint, document, row)
        methods = provider._gsh_method_variants(row)
        if not methods and any(m.get('partial') for pkg in row.get('download_packages') or [] for m in pkg.get('methods') or []):raise StoreDownloadError(tr('Liste de fichiers incomplète : installation refusée. Réessayer ou choisir une autre source.', 'Incomplete file list: install refused. Try again or choose another source.'),'incomplete_listing')
        quality = link_summary(document)
        for method in methods:
            method['_gsh_unit_release'] = True
            if quality is not None:method['link_quality'] = dict(quality)
        return bind_release_selection(methods, document)
    finally:
        # The manifest parser's last-item memo must not retain a private/no-store reply.
        if gamesourcehub_contract._LAST_PACKAGES[0] is item:
            gamesourcehub_contract._LAST_PACKAGES = (None, None, [])
