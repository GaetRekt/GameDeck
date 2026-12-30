import time

from .catalog_common import _title_compatible, normalize_title
from .catalog_perf import catalog_worker_guard
from .gil_friendly import release_owned
from .title_scripts import title_key


_DEFAULT_FALSE=frozenset(('identity_unreliable','identity_ambiguous','index_compact','has_dlc','all_dlcs','has_bonus','multi_language'))
_DEFAULT_ZERO=frozenset(('language_count','dlc_count','bonus_count'))


def _is_default(key,value):
    if value is False:return key in _DEFAULT_FALSE
    if type(value) is int:return value==0 and key in _DEFAULT_ZERO
    return value=='' or value==[] or value=={}


def _by_appid(aid,aid_identities):  # The identity the rows of this AppID carry, when one only: SuperTux's official build and its RuTracker releases were two games
    named=aid_identities.get(aid) or ();return next(iter(named)) if len(named)==1 else aid

class CatalogSyncSourcesMixin:
    def _group_rows(self, rows):
        """Group provider rows using structured identity before title fallback.

        A common mixed-source case is one release carrying an authoritative Steam
        AppID while mirrors of the same game only have a clean title.  The old
        per-row identity split those into two catalogue games.  If an exact
        normalized title has exactly one explicit Steam AppID, attach the ID-less
        mirrors to that same identity.  Conflicting AppIDs stay separate and an
        ID-less row remains isolated because choosing between them would be unsafe.
        """
        with catalog_worker_guard():
            prepared=[];title_ids={};explicit_rows={};aid_identities={}
            for index,raw in enumerate(rows or [],1):
                if not isinstance(raw,dict) or not raw.get('title') or not raw.get('id'):continue
                row=raw;named=row.get('identity_title') or row.get('title');title=title_key(normalize_title(named),named)
                try:aid=int(row.get('steam_appid') or 0)
                except (TypeError,ValueError):aid=0
                explicit=str(row.get('catalog_identity') or '').strip();observed=str(row.get('source_title') or row.get('title') or '').strip()
                prepared.append((row,title,aid,explicit,observed))
                if title and aid:title_ids.setdefault(title,set()).add(aid)
                if explicit and observed:explicit_rows.setdefault(explicit,[]).append((observed,str(row.get('canonical_title') or row.get('identity_title') or '').strip()))
                if explicit and aid:aid_identities.setdefault(aid,set()).add(explicit)
                if not (index & 127): time.sleep(0)
            collisions={};
            for explicit,items in explicit_rows.items():
                names=[x[0] for x in items]
                if any(not _title_compatible(a,b) for i,a in enumerate(names) for b in names[i+1:]):
                    canonical=next((c for _,c in items if c),names[0]);collisions[explicit]=canonical
            groups={}
            for index,(row,title,aid,explicit,observed) in enumerate(prepared,1):
                if explicit:
                    canonical=collisions.get(explicit);ident=(f"explicit:{explicit}" if not canonical or not observed or _title_compatible(canonical,observed) else f"title:{title_key(normalize_title(observed),observed)}")
                elif title and len(title_ids.get(title) or ())==1:ident=f"explicit:{_by_appid(next(iter(title_ids[title])),aid_identities)}"
                elif aid:ident=f"explicit:{_by_appid(aid,aid_identities)}"
                elif title:ident=f"title:{title}"
                else:ident=f"source:{row.get('provider')}:{row.get('id')}"
                groups.setdefault(ident,[]).append(self._source(row))
                if not (index & 127): time.sleep(0)
            # Strong explicit identities claim historical catalogue rows before split
            # title fallbacks, so a poisoned alias cannot steal the old Forza id.
            # One plain-string key per group (tuple keys made the C sort hold the GIL
            # ~4x longer at 130k groups); intermediate rows are freed in slices.
            ordered={k:groups[k] for k in sorted(groups,key=lambda k:('0' if str(k).startswith('explicit:') else '1')+str(k))}
            release_owned(prepared,title_ids,explicit_rows,aid_identities,groups)
            return ordered

    @staticmethod
    def _consensus_external_ids(sources):
        """Return only external IDs that do not conflict across releases."""
        values={}
        for src in sources or []:
            ids=src.get('external_ids') if isinstance(src.get('external_ids'),dict) else {}
            for key,value in ids.items():
                k=str(key or '').strip()[:64];v=str(value or '').strip()[:256]
                if k and v:values.setdefault(k,[]).append(v)
        out={}
        for key,items in values.items():
            unique=[]
            for value in items:
                if value not in unique:unique.append(value)
            if len(unique)==1:out[key]=unique[0]
        return out

    def _source(self,row):
        keep=('provider','id','title','identity_title','release_title','search_titles','version','runner','description','artwork','asset','base_id','external_id','steam_appid','kind','gog_platform','demo','achievements','genres','developers','publishers','size_bytes','size_text','seeders','upload_date','filename_hint','tags','flatpak_app_id','flatpak_remote','checksum','release_url','umu_gameid','store','transport','transport_fingerprint','alias_source_ids','identity_unreliable','manifest_schema','origin_source','page_url','content_kind','multiplayer','coop','release_store','emulator','languages','language_count','multi_language','language_evidence','bonus_evidence', 'version_display','date_evidence','has_dlc','all_dlcs','dlc_count','dlcs','has_bonus','bonus_count','bonuses','release_group','play_via','platforms','release_date','published_at','updated_at','source_added_at','scraped_at','capability','uri_ids','hydra_date','hydra_date_kind','download_uris','source_extra','external_ids','igdb_id','screenshots','canonical_game_id','canonical_title','display_title','release_id','catalog_identity','_gsh_rich','identity_match_method','identity_confidence','identity_binding_version','identity_ambiguous','source_id','source_identity','index_compact','canonical_latest_version','canonical_versions','canonical_release_count','content_role','base_game_identity','mod_identity','auxiliary_identity','composite_components','identity_class','identity_class_reason','includes_base_game','requires_base_game','online_fix_available','online_play','client_observations','size_meaning','size_full_bytes','release_variant','hypervisor_bypass','hypervisor_required','hypervisor_provider','hypervisor_cpu_support','hypervisor_guide_url','hypervisor_requires_virtualization','hypervisor_requires_reboot','hypervisor_requires_test_signing','launch_requirements','execution_context')
        # Persist only meaningful values.  Empty strings/lists/dicts and the default
        # False/0 of flags/counters were ~20 % of catalog.json (≈ 90 MiB for a 450 MiB
        # GameSourceHub source); every reader already treats a missing key as that default.
        out={k:v for k in keep if (v:=row.get(k)) is not None and not _is_default(k,v)}
        out['provider']=str(row.get('provider') or 'unknown');out['id']=str(row.get('id') or '')
        return out

    @staticmethod
    def _source_refs(sources):
        refs=set()
        for src in sources or []:
            provider=src.get('provider')
            sid=str(src.get('id') or '')
            if provider and sid:refs.add((provider,sid))
            for alias in src.get('alias_source_ids') or []:
                alias=str(alias or '')
                if provider and alias:refs.add((provider,alias))
        return refs

    def _library_for(self,catalog_id,sources):
        """The library's row for a catalogue game. By the one look-up every reader of the catalogue uses
        (`_library_lookup`) — what is changed in place for one game is what a load says for all of them."""
        return self._library_lookup(self.library.list())(catalog_id,sources)

    @staticmethod
    def _best_art(sources):
        out={}
        for s in sources:
            a=s.get('artwork') if isinstance(s.get('artwork'),dict) else {}
            for k in ('cover','hero','logo','header','icon'):
                if not out.get(k) and a.get(k):out[k]=a[k]
        return out
