from ..providers.gamesourcehub_rich import merge_rich_sources
from .genre_names import genres as genres_only; from .company_names import whole_companies
class CatalogSyncEnrichmentMixin:
    SOURCE_ENRICHMENT_KEYS=('description','genres','developers','publishers','release_date','platforms','coop','multiplayer','tags','screenshots','igdb_id','languages','language_supports','artworks','websites','videos','game_modes','themes','franchises','collections','player_perspectives','alternative_names','multiplayer_details','game_type','game_status','igdb_url','parent_game_id','rating','rating_count','aggregated_rating','aggregated_rating_count','total_rating','total_rating_count','protondb','coop_slots','multi_slots','steam_build_posted','steam_build_latest','build_behind')

    @classmethod
    def _source_enrichment_only(cls, existing):
        """Keep only fields provided by the game's own source (``metadata_source='source'``)."""
        e=dict(existing or {})
        if str(e.get('metadata_source') or '').casefold()=='source':
            return {k:v for k,v in e.items() if k in cls.SOURCE_ENRICHMENT_KEYS or k=='metadata_source'}
        return {}

    # What a sheet can have found for a game (`gsh_metadata_batch._META_FIELDS`), but its capabilities: recomputed.
    FOUND_KEYS=('description','genres','themes','game_modes','platforms','developers','publishers','franchises','collections','player_perspectives','screenshots','release_date','rating')

    @classmethod
    def _projection_again(cls, projected, previous):
        """The projection of a game's sources, computed again by a synchronisation, with what a sheet had found for
        that game (marked `metadata_source_fallback`) and its sources still do not give. It was dropped with the
        rest: on a console a source refresh took back the descriptions written an hour before, and each
        sheet asked for them again. What the sources give wins, as when the sheet found the rest."""
        marker=previous.get('metadata_source_fallback')
        kept={key:previous[key] for key in cls.FOUND_KEYS if previous.get(key) and not projected.get(key)} if marker else {}
        return {**projected,**kept,'metadata_source_fallback':marker} if kept else projected

    @staticmethod
    def _merge_enrichment(existing, incoming):
        """Merge a metadata patch without throwing away useful provider fields.

        Association-only Steam patches contain little more than name/AppID/match
        provenance.  Older code replaced the whole ``enrichment`` object with that
        tiny dict, which silently discarded GameSourceHub descriptions, genres and
        gameplay flags.  Full Steam hydration should override fields it actually
        knows, while empty/missing values must never erase richer source/IGDB data.
        """
        out=dict(existing or {})
        for k,v in dict(incoming or {}).items():
            if v is None or v=='' or v==[] or v=={}:
                continue
            out[k]=v
        return out

    @staticmethod
    def _persist_sources(sources):
        """Drop transient rich GSH payload already projected once into game enrichment."""
        return [{k:v for k,v in dict(src).items() if k!='_gsh_rich'} for src in sources or []]

    @staticmethod
    def _source_enrichment(sources, title=''):
        """Rich metadata fallback for games which do not exist on Steam.

        GameSourceHub/provider metadata should remain useful even when there is no
        Steam Store AppID.  Steam metadata, when later available, replaces this
        projection; until then the details UI gets developer/publisher/genre/date
        information instead of an empty Steam-only panel.
        """
        sources=list(sources or [])
        def union(key, limit=64):
            out=[];seen=set()
            for src in sources:
                value=src.get(key)
                values=value if isinstance(value,list) else ([value] if isinstance(value,str) else [])
                for raw in values:
                    x=str(raw or '').strip()
                    if not x or x.casefold() in seen:continue
                    seen.add(x.casefold());out.append(x)
                    if len(out)>=limit:return out
            return out
        description=max([str(s.get('description') or '') for s in sources]+[''],key=len)
        release_date=next((str(s.get('release_date') or '') for s in sources if s.get('release_date')), '')
        igdb_ids=[]
        for src in sources:
            ids=src.get('external_ids') if isinstance(src.get('external_ids'),dict) else {}
            value=str(src.get('igdb_id') or ids.get('igdb_id') or '').strip()
            if value and value not in igdb_ids:igdb_ids.append(value)
        out={
            'name':str(title or ''), 'description':description,
            'genres':genres_only(union('genres')), 'developers':whole_companies(union('developers')), 'publishers':whole_companies(union('publishers')),
            'release_date':release_date, 'platforms':union('platforms'), 'tags':union('tags'),
            'screenshots':union('screenshots',24),
            # Only promote a non-conflicting upstream IGDB identity. No API call is
            # needed: GameSourceHub already performed the bind and supplied media.
            'igdb_id':igdb_ids[0] if len(igdb_ids)==1 else '',
            'metadata_source':'source',
        }
        out.update(merge_rich_sources(sources))
        # Expose compact language names too: existing UI/install summaries already consume this field.
        supports=out.get('language_supports') or []
        if supports:out['languages']=union('languages') or [str(x.get('language') or x.get('locale') or '') for x in supports if isinstance(x,dict) and (x.get('language') or x.get('locale'))]
        # Structured gameplay flags are useful on non-Steam releases too.  Keep
        # unknown separate from False: the UI must never invent capabilities.
        for key in ('coop','multiplayer'):
            # A game-level capability is a synthesis, not a vote.  Only expose it
            # when every source explicitly supplies the flag and all agree; a single
            # malformed release must never make the whole game look COOP/MULTI.
            known=[s.get(key) for s in sources if isinstance(s.get(key),bool)]
            if sources and len(known)==len(sources) and all(v==known[0] for v in known):
                out[key]=known[0]
        return {k:v for k,v in out.items() if v not in ('',[],None)}
