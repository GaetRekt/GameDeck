"""GameSourceHub compact-index support.

v0.1.49 publishes ``catalog.index.json`` for browse/search/identity and keeps the
large ``catalog.json`` as the authoritative install-transport manifest.  GameDeck
uses the compact index for normal syncs, then resolves only the selected release
against the full manifest when the user actually installs/updates it.
"""
from __future__ import annotations

import threading
import time
import urllib.parse

from .gamesourcehub_transport import GSH_SCHEMA, _split_gsh_method_id, _https_artwork
from .gamesourcehub_rich import rich_metadata, apply_rich_artwork
from ..core.catalog_common import _title_compatible
from ..core.release_metadata import clean_canonical_title, steam_appid_from_canonical
from ..core.json_stream import DROP
from .gamesourcehub_spool import ManifestSpool
from ..core.i18n import tr

GSH_INDEX_SCHEMA = 'gamesourcehub-index-v1'
GSH_CATALOG_SET_SCHEMA = 'gamesourcehub-catalog-set-v1'
# Returned by a conditional catalogue fetch when the published file did not change.
NOT_MODIFIED = object()


def companion_urls(url: str) -> tuple[str, str]:
    """Return (preferred_index_url, full_catalog_url) without changing origin."""
    raw = str(url or '').strip()
    parts = urllib.parse.urlsplit(raw)
    path = parts.path or ''
    if path.endswith('/catalog.index.json'):
        index_path, full_path = path, path[:-len('catalog.index.json')] + 'catalog.json'
    elif path.endswith('/catalog.json'):
        full_path, index_path = path, path[:-len('catalog.json')] + 'catalog.index.json'
    else:
        return raw, raw
    return (
        urllib.parse.urlunsplit((parts.scheme, parts.netloc, index_path, parts.query, parts.fragment)),
        urllib.parse.urlunsplit((parts.scheme, parts.netloc, full_path, parts.query, parts.fragment)),
    )


def is_index_doc(doc) -> bool:
    return isinstance(doc, dict) and doc.get('schema') == GSH_INDEX_SCHEMA and isinstance(doc.get('items'), list)


def _catalog_href(value):
    if isinstance(value, str):return value.strip()
    if isinstance(value, dict):
        for key in ('href','url','path'):
            raw=str(value.get(key) or '').strip()
            if raw:return raw
    return ''


def catalog_set_resources(doc, document_url):
    """Resolve GameSourceHub 0.1.163 ``catalogSet`` links relative to this document."""
    cs=doc.get('catalogSet') if isinstance(doc,dict) else None
    if not isinstance(cs,dict) or str(cs.get('schema') or '')!=GSH_CATALOG_SET_SCHEMA:return {}
    resources=cs.get('resources');found={}
    if isinstance(resources,dict):
        for key,value in resources.items():
            href=_catalog_href(value)
            if href:found[str(key)]=href
    elif isinstance(resources,list):
        for row in resources:
            if not isinstance(row,dict):continue
            key=str(row.get('role') or row.get('id') or row.get('name') or '').strip();href=_catalog_href(row)
            if key and href:found[key]=href
    for key in ('catalog','index','hydra','hydra-enriched','runtimeResolver'):
        href=_catalog_href(cs.get(key))
        if href:found.setdefault(key,href)
    out={}
    for key,href in found.items():
        try:
            absolute=urllib.parse.urljoin(str(document_url or ''),href);parts=urllib.parse.urlsplit(absolute)
        except ValueError:continue
        if parts.scheme.casefold()!='https' or not parts.hostname or parts.username is not None or parts.password is not None:continue
        out[key]=absolute
    return out


def catalog_set_bootstrap(doc):
    cs=doc.get('catalogSet') if isinstance(doc,dict) else None
    if not isinstance(cs,dict) or str(cs.get('schema') or '')!=GSH_CATALOG_SET_SCHEMA:return False
    client=cs.get('GameDeck') or cs.get('gameDeck') or cs.get('gamedeck')
    if not isinstance(client,dict) and isinstance(cs.get('clients'),dict):
        client=cs['clients'].get('GameDeck') or cs['clients'].get('gamedeck')
    if not isinstance(client,dict):return True
    auto={str(x).casefold() for x in client.get('autoLoad') or []}
    return client.get('bootstrap') is not False and (not auto or bool(auto & {'catalog','index'}))


def index_meta(doc: dict, games_read=None) -> dict:
    # `games_read` — how many games the document had when they were taken as they were read
    games = [g for g in (doc.get('games') or []) if isinstance(g, dict)] if games_read is None else range(games_read)
    return {
        'generated_at': doc.get('generatedAt') or '',
        'manifest_source': 'GameSourceHub',
        'manifest_source_name': 'GameSourceHub',
        'manifest_stats': {
            'games': len(games),
            'releases': len(doc.get('items') or []),
            **(dict(doc.get('sourceStats') or {}) if isinstance(doc.get('sourceStats'), dict) else {}),
        },
        'manifest_mode': 'compact-index',
        'identity_binding': dict(doc.get('identityBinding') or {}) if isinstance(doc.get('identityBinding'), dict) else {},
    }


def index_game_map(doc: dict) -> dict[str, dict]:
    out = {}
    for game in doc.get('games') or []:
        if not isinstance(game, dict):
            continue
        gid = str(game.get('canonical_game_id') or '').strip()
        if gid:
            out[gid] = game
    return out


class GameBrief(dict):
    """What `decorate_index_rows` reads of one entry of games[], taken as the document is read: the few
    fields it copies, and `built` — what the game says of itself and its pictures, already made. The entry itself,
    with everything else it holds, is not kept."""
    FIELDS = ('latest_version', 'versions', 'canonical_title', 'display_title', 'external_ids', 'steam_appid', 'match_method', 'confidence',
              'identity_ambiguous', 'release_count')

    def __init__(self, game):
        super().__init__((name, game[name]) for name in self.FIELDS if name in game)
        rich = rich_metadata(game, {})
        self.built = (rich, apply_rich_artwork(_https_artwork(game.get('artwork')), rich))


def decorate_index_rows(rows: list[dict], games: dict[str, dict]) -> list[dict]:
    """Attach grouped version hints without copying the whole games[] structure.

    What a game says of itself is built once and shared, read-only, by its releases — as `rich_metadata` does
    with its memo for the full manifest. It was built again for each release: on a console's main
    source (51 194 releases of 15 939 games) 125 MB of the 229 MB these copies held were the same data again."""
    of_game = {}
    for row in rows:
        gid = str(row.get('canonical_game_id') or '').strip()
        game = games.get(gid) if gid else None
        row['index_compact'] = True
        if not game:
            continue
        row['canonical_latest_version'] = game.get('latest_version')
        row['canonical_versions'] = list(game.get('versions') or [])[:64]
        # GameSourceHub keeps canonical identity/artwork on games[] so clients can
        # render the catalogue without opening the large full manifest.  Release
        # values remain authoritative; grouped game metadata only fills gaps.
        if not row.get('canonical_title') and game.get('canonical_title'):row['canonical_title']=clean_canonical_title(str(game.get('canonical_title'))[:512])
        if not row.get('display_title') and game.get('display_title'):row['display_title']=clean_canonical_title(str(game.get('display_title'))[:512])
        game_ids=game.get('external_ids') if isinstance(game.get('external_ids'),dict) else {}
        row_ids=row.get('external_ids') if isinstance(row.get('external_ids'),dict) else {}
        if game_ids:row['external_ids']={**{str(k)[:64]:str(v)[:256] for k,v in game_ids.items() if str(k).strip() and str(v).strip()},**row_ids}
        if not row.get('igdb_id') and (row.get('external_ids') or {}).get('igdb_id'):row['igdb_id']=str(row['external_ids']['igdb_id'])[:64]
        if not row.get('steam_appid'):
            for value in (game.get('steam_appid'),(row.get('external_ids') or {}).get('steam_appid'),steam_appid_from_canonical(gid)):
                try:appid=int(value or 0)
                except (TypeError,ValueError):appid=0
                if 0<appid<0x80000000:row['steam_appid']=appid;break
        if gid not in of_game:
            built=getattr(game,'built',None)
            if built is None:rich=rich_metadata(game,{});built=(rich,apply_rich_artwork(_https_artwork(game.get('artwork')),rich))
            of_game[gid]=built
        game_rich,game_art=of_game[gid];row_art=_https_artwork(row.get('artwork'));own=row.get('_gsh_rich')
        if game_art:row['artwork']={**game_art,**row_art}
        if game_rich:row['_gsh_rich']={**game_rich,**own} if own else game_rich
        if not row.get('identity_match_method') and game.get('match_method'):row['identity_match_method']=str(game.get('match_method'))[:96]
        if not row.get('identity_confidence') and game.get('confidence') is not None:
            try:row['identity_confidence']=max(0.0,min(1.0,float(game.get('confidence'))))
            except (TypeError,ValueError):pass
        if game.get('identity_ambiguous') is True:row['identity_ambiguous']=True;row['catalog_identity']=''
        try:
            row['canonical_release_count'] = max(0, int(game.get('release_count') or 0))
        except (TypeError, ValueError):
            row['canonical_release_count'] = 0
    return rows


# The full-manifest snapshot lives on disk (gamesourcehub_spool), so it can be
# kept longer than the 300 s it was allowed when it cost ~1.5x the manifest in RAM.  A new
# compact-index generation still invalidates it immediately.
FULL_SNAPSHOT_TTL = 1800.0
# The spool is on disk and an expired one is revalidated with a conditional
# request (304 = no transfer).  Closing it after the 30 min freshness TTL forced a full
# re-download of a 100-200 MiB catalogue at the next install dialog.
FULL_SNAPSHOT_IDLE_CLOSE = 4 * 3600.0
_SNAPSHOT_TRY_LOCK_S = 0.05
WARM_RETRY_AFTER_MS = 1500


class FullManifestWarming(Exception):
    """Raised to an interactive caller while the full manifest is built in background."""

    def __init__(self, error=''):
        super().__init__(error or 'warming')
        self.error = str(error or '')
        self.retry_after_ms = WARM_RETRY_AFTER_MS


class GameSourceHubIndexMixin:
    """Lazy bridge from compact index rows to the full install manifest."""

    def _gsh_index_init(self):
        self._index_games = {}
        self._index_full_cache = {}
        self._index_rows_by_id = {}
        self._index_full_url = ''
        self._effective_manifest_url = self.url
        self._index_full_lock = threading.RLock()
        self._index_full_snapshot = None   # (built_at monotonic, ManifestSpool)
        self._index_generation = ''

    def _gsh_fetch_preferred(self, progress=None):
        index_url, full_url = companion_urls(self.url)
        self._index_full_url = full_url
        # Keep the historical provider injection point authoritative. Tests and
        # custom providers that override _fetch() must never trigger a surprise
        # network probe before their supplied document is consumed.
        if '_fetch' in getattr(self, '__dict__', {}):
            self._effective_manifest_url = self.url
            return self._fetch() if progress is None else self._fetch(progress)
        if index_url != self.url:
            try:
                # A missing optional sibling index answers 404 at once; production
                # providers use a dedicated (conditional) probe, while test/custom
                # instances that monkeypatch _fetch_url keep that injection point.
                fetch_index = self._fetch_url if '_fetch_url' in getattr(self, '__dict__', {}) else getattr(self, '_fetch_index_url', self._fetch_url)
                doc = fetch_index(index_url, progress)
                if doc is NOT_MODIFIED or is_index_doc(doc):
                    self._effective_manifest_url = index_url
                    if is_index_doc(doc):
                        links=catalog_set_resources(doc,index_url)
                        if links.get('catalog'):self._index_full_url=links['catalog']
                    return doc
            except Exception:
                pass
        doc = self._fetch() if progress is None else self._fetch(progress)
        self._effective_manifest_url = self.url
        if isinstance(doc,dict) and catalog_set_bootstrap(doc):
            links=catalog_set_resources(doc,self.url);advertised=links.get('index','')
            if links.get('catalog'):self._index_full_url=links['catalog']
            if advertised and advertised!=self.url and not is_index_doc(doc):
                try:
                    fetch_index=self._fetch_url if '_fetch_url' in getattr(self,'__dict__',{}) else self._fetch_index_url
                    preferred=fetch_index(advertised,progress)
                    if is_index_doc(preferred):
                        self._effective_manifest_url=advertised
                        return preferred
                except Exception:pass
        return doc

    def _gsh_index_prepare(self, doc, progress=None, owned=False):
        links=catalog_set_resources(doc,getattr(self,'_effective_manifest_url','') or self.url)
        if links.get('catalog'):self._index_full_url=links['catalog']
        generation = str(doc.get('generatedAt') or '')
        # A full-manifest snapshot belongs to one compact-index generation.  Keeping
        # the previous snapshot after a refresh can otherwise make a newly published
        # release look "method unavailable" for up to FULL_SNAPSHOT_TTL seconds.
        stale = None
        with self._index_full_lock:
            if not generation or generation != self._index_generation:
                self._index_full_cache.clear()
                stale, self._index_full_snapshot = self._index_full_snapshot, None
            self._index_generation = generation
        if stale:
            stale[1].close()
        # No per-item ``{**x, compact: True}`` copy (the whole index twice in RAM);
        # an owned (freshly streamed) document is consumed as the rows are built.
        raw = doc.pop('items', None) if owned else doc.get('items')
        if owned and getattr(doc, 'rows_as_read', None) is not None and isinstance(raw, list):
            # The releases became rows as the document was read (gamesourcehub_index_rows)
            rows, raw, meta = raw, None, index_meta(doc, getattr(doc, 'games_read', None))
            if progress:
                try:progress({'phase':'normalizing','items_done':len(rows),'items_total':len(rows)})
                except Exception:pass
        else:
            items = [x for x in (raw or []) if isinstance(x, dict) and x.get('title')]
            if owned and isinstance(raw, list):
                raw.clear()
            raw = None
            meta = index_meta(doc, getattr(doc, 'games_read', None))
            rows = self._gsh_normalize_items(items, meta, progress, compact_index=True, consume=True)
        games = getattr(doc, 'games_as_read', None)
        if games is None:games = index_game_map(doc)
        decorate_index_rows(rows, games)
        # games[] is only needed to decorate the rows. Keeping the map (nothing
        # reads it) held ~8 KiB per game for the whole session: ~110 MiB for 14 000 games.
        self._index_games = {}
        games = None
        by_id = {}
        for row in rows:
            if row.get('id'):by_id.setdefault(str(row.get('id')),row)
        self._index_rows_by_id = by_id
        return rows, meta

    @staticmethod
    def _gsh_full_item_score(item: dict, row: dict) -> int:
        """Score the exact full-manifest counterpart of one compact-index release.

        The index and full files are published separately, so a client can briefly
        observe adjacent generations where release_id/source_id changed.  Strong IDs
        remain preferred, but title+version+canonical identity provide a safe fallback.
        An obvious title/store mismatch is rejected even when an upstream canonical ID
        was accidentally shared by two different games.
        """
        if not isinstance(item,dict) or not isinstance(row,dict):return -1
        try:
            a=int(row.get('steam_appid') or row.get('store_appid') or 0);b=int(item.get('steam_appid') or item.get('store_appid') or 0)
        except Exception:a=b=0
        if a and b and a!=b:return -1
        # Never let derived identity hints conceal an explicit title that names a
        # different game.  This is the same fail-closed rule used by catalog_match.py
        # after a Forza/Euro Truck cross-game update incident.
        row_observed=row.get('source_title') or row.get('title')
        item_observed=item.get('source_title') or item.get('title')
        if row_observed and item_observed and not _title_compatible(row_observed,item_observed):return -1
        row_title=row_observed or row.get('identity_title') or row.get('canonical_title')
        item_title=item_observed or item.get('identity_title') or item.get('canonical_title')
        if row_title and item_title and not _title_compatible(row_title,item_title):return -1
        rc=str(row.get('canonical_game_id') or '').strip();ic=str(item.get('canonical_game_id') or '').strip()
        if rc and ic and rc!=ic:return -1
        score=0
        rid=str(row.get('release_id') or '').strip();irid=str(item.get('release_id') or '').strip();rid_match=bool(rid and irid and rid==irid)
        if rid_match:score+=120
        sid=str(row.get('source_id') or '').strip();isid=str(item.get('source_id') or '').strip();sid_match=bool(sid and isid and sid==isid)
        if sid_match:score+=70
        ruris={str(x).strip() for x in (row.get('uri_ids') or []) if str(x).strip()}
        iuris={str(x).strip() for x in (item.get('uri_ids') or []) if str(x).strip()};uri_match=bool(ruris and iuris and ruris&iuris)
        if uri_match:score+=100
        if rc and ic and rc==ic:score+=35
        if row_title and item_title and _title_compatible(row_title,item_title):score+=40
        rv=str(row.get('version') or '').strip().casefold();iv=str(item.get('version') or '').strip().casefold();version_match=bool(rv and iv and rv==iv)
        # A generic source_id can span many versions. Generation-skew fallback must
        # therefore keep the exact selected version unless a release/URI id proves
        # that the manifest row is the same release.
        if rv and iv and rv!=iv and not (rid_match or uri_match):return -1
        if version_match:score+=30
        origin=str(row.get('origin_source') or row.get('source') or '').strip().casefold()
        source=str(item.get('source') or item.get('origin_source') or '').strip().casefold()
        if origin and source and origin==source:score+=15
        return score

    def _gsh_index_full_row(self, gid: str, source_hint=None):
        base_id, _ = _split_gsh_method_id(gid)
        hint=source_hint if isinstance(source_hint,dict) else {}
        row=hint if str(hint.get('id') or '')==base_id and str(hint.get('provider') or self.id)==self.id else self._index_rows_by_id.get(base_id) or self._gsh_find_row(base_id)
        if not row:
            return None
        now = time.monotonic()
        with self._index_full_lock:
            cached = self._index_full_cache.get(base_id)
        if cached and now - float(cached[0]) < 120:
            return dict(cached[1])
        # The spool is closed by idle/generation cleanup under this lock: hold it while
        # ranking so cleanup can never close a snapshot an install resolution is reading.
        with self._index_full_lock:
            spool = self._gsh_full_snapshot()
            if spool is None:return None
            hit = self._gsh_rank_spool(spool, row)
        if hit is None:return None
        hit_index, hit_item = hit
        full_row = self._gsh_row(hit_item, hit_index)
        expected = str(row.get('canonical_game_id') or '').strip()
        actual = str(full_row.get('canonical_game_id') or '').strip()
        if expected and actual and expected != actual:
            return None
        # Provider identity remains the compact row chosen by the controller.  When
        # index/full files straddle a publication generation, the full row may generate
        # a different technical id; rebasing prevents the frontend from filtering out
        # otherwise valid methods as "not for this release".
        full_row['id']=base_id
        if expected:full_row['canonical_game_id']=expected;full_row['catalog_identity']=str(row.get('catalog_identity') or expected)
        if row.get('canonical_title'):full_row['canonical_title']=row.get('canonical_title')
        if row.get('display_title'):full_row['display_title']=row.get('display_title')
        full_row['index_compact']=True
        with self._index_full_lock:
            self._index_full_cache[base_id] = (now, dict(full_row))
            if len(self._index_full_cache) > 8:
                oldest = min(self._index_full_cache, key=lambda k: self._index_full_cache[k][0])
                self._index_full_cache.pop(oldest, None)
        return full_row

    def _gsh_rank_spool(self, spool, row):
        """Best full-manifest release for ``row``: candidates by release/URI id, then
        canonical id, then source id; full scan only when every identifier drifted."""
        strong=set(spool.candidates('release_id',row.get('release_id')))
        for value in (row.get('uri_ids') or []):strong.update(spool.candidates('uri_id',value))
        titles=set()
        for value in (row.get('canonical_title'),row.get('display_title'),row.get('title')):titles.update(spool.candidates('title',value))
        stages=[x for x in (strong,set(spool.candidates('canonical_game_id',row.get('canonical_game_id'))),
                            set(spool.candidates('source_id',row.get('source_id')),),titles) if x]
        ranked=[];seen=set()
        for stage in stages:
            ranked=[]
            for i in sorted(stage-seen):
                item=spool.item(i);score=self._gsh_full_item_score(item,row)
                if score>=70:ranked.append((score,i,item))
            seen|=stage
            if ranked:break
        if not ranked:
            best=[]  # full scan keeps the two best only (bounded memory)
            for i,item in spool.iter_items():
                if i in seen:continue
                score=self._gsh_full_item_score(item,row)
                if score>=70:
                    best.append((score,i,item));best.sort(key=lambda x:(-x[0],x[1]));del best[2:]
            ranked=best
        if not ranked:return None
        ranked.sort(key=lambda x:(-x[0],x[1]))
        # Ambiguous weak fallbacks are unsafe. Exact/URI IDs naturally score far above
        # this path; for a generation skew require the best candidate to be unique.
        if len(ranked)>1 and ranked[0][0]==ranked[1][0]:return None
        return ranked[0][1],ranked[0][2]

    def release_idle_snapshot(self, now=None):
        """Close an expired full-manifest spool (disk-backed).

        Called by the idle pump: never waits behind an install resolution or a manifest
        download that holds the snapshot lock — it simply tries again on the next tick.
        """
        lock = self.__dict__.get('_index_full_lock')
        if lock is None or not lock.acquire(timeout=_SNAPSHOT_TRY_LOCK_S):
            return False
        try:
            snap = getattr(self, '_index_full_snapshot', None)
            now = time.monotonic() if now is None else float(now)
            used = getattr(self, '_index_full_used_at', None)
            last = float(snap[0]) if snap else 0.0
            if used is not None:last = max(last, float(used))
            if not snap or now - last < FULL_SNAPSHOT_IDLE_CLOSE:
                return False
            self._index_full_snapshot = None
        finally:
            lock.release()
        snap[1].close()
        return True

    # One download of the full manifest per snapshot, shared by every release.
    # Built as a disk spool while the manifest is streamed (never parsed whole),
    # revalidated with a conditional request once its TTL expired.
    def gsh_index_lookup_ready(self, gid, source_hint=None):
        """Non-blocking: can ``_gsh_index_full_row`` answer without a network transfer?

        Never waits for the snapshot lock (held while the manifest streams in)."""
        base_id, _ = _split_gsh_method_id(gid)
        now = time.monotonic()
        lock = self.__dict__.setdefault('_index_full_lock', threading.RLock())
        if not lock.acquire(timeout=_SNAPSHOT_TRY_LOCK_S):
            return False
        try:
            cached = self._index_full_cache.get(base_id)
            if cached and now - float(cached[0]) < 120:
                return True
            snap = getattr(self, '_index_full_snapshot', None)
            return bool(snap and now - snap[0] < FULL_SNAPSHOT_TTL)
        finally:
            lock.release()

    def gsh_warm_full_snapshot(self):
        """Build/revalidate the full-manifest spool in one background thread (single flight).

        Returns the last warm error when the previous attempt failed recently."""
        state = self.__dict__.setdefault('_index_warm_state', {'thread': None, 'error': '', 'at': 0.0})
        thread = state.get('thread')
        if thread is not None and thread.is_alive():
            return ''
        if state.get('error') and time.monotonic() - float(state.get('at') or 0) < 10.0:
            error, state['error'] = state['error'], ''
            return error

        def run():
            try:
                self._gsh_full_snapshot()
                state['error'] = ''
            except Exception as exc:  # surfaced to the next interactive lookup
                state['error'] = tr(f'Catalogue en ligne complet indisponible : {str(exc)[:200]}', f'Full online catalog unavailable: {str(exc)[:200]}')
                state['at'] = time.monotonic()

        thread = threading.Thread(target=run, name=f'gamedeck-gsh-full-{self.id}'[:60], daemon=True)
        state['thread'] = thread
        thread.start()
        return ''

    def _gsh_full_snapshot(self):
        lock = self.__dict__.setdefault('_index_full_lock', threading.RLock())
        with lock:
            snap = getattr(self, '_index_full_snapshot', None)
            now = time.monotonic()
            self._index_full_used_at = now
            if snap and now - snap[0] < FULL_SNAPSHOT_TTL:
                return snap[1]
            url = self._index_full_url or companion_urls(self.url)[1]
            old = snap[1] if snap else None
            self._index_full_snapshot = None
            try:
                spool = self._gsh_build_spool(url, old if old is not None and old.meta.get('url') == url else None)
            except BaseException:
                if old is not None:old.close()
                raise
            if old is not None and spool is not old:
                old.close()
            if spool is None:
                return None
            self._index_full_snapshot = (now, spool)
            return spool

    def _gsh_build_spool(self, url, previous=None):
        injected = '_fetch_url' in getattr(self, '__dict__', {}) or not callable(getattr(self, '_fetch_url_streaming', None))
        validators = previous.meta if previous is not None and not injected else None
        from ..core.secure_fetch_dirs import download_dir
        spool = ManifestSpool(download_dir())
        try:
            meta = {}
            if injected:
                doc = self._fetch_url(url)
                items = doc.get('items') if isinstance(doc, dict) else None
                for i, item in enumerate(items if isinstance(items, list) else ()):
                    spool.add(item)
                    if not i & 127:time.sleep(0)
            else:
                def to_spool(key, value, text, _doc):
                    if key != 'items':return value
                    spool.add(value, text)
                    return DROP
                doc, meta = self._fetch_url_streaming(url, to_spool, validators=validators)
                if doc is None and (meta or {}).get('not_modified') and previous is not None:
                    spool.close()
                    return previous   # unchanged since the previous snapshot: no transfer
            if not isinstance(doc, dict) or doc.get('schema') != GSH_SCHEMA or not isinstance(doc.get('items'), list):
                spool.close()
                return None
            return spool.finish({'url': url, 'generation': str(doc.get('generatedAt') or ''),
                                 'etag': str((meta or {}).get('etag') or ''), 'last_modified': str((meta or {}).get('last_modified') or '')})
        except BaseException:
            spool.close()
            raise
