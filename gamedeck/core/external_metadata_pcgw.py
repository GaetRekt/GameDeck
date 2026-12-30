"""Anonymous PCGamingWiki fallback for :class:`ExternalMetadata`."""
import urllib.parse

from .secure_fetch import fetch_json as _secure_fetch_json


def _fetch_json(*args,**kwargs):
    from . import external_metadata as public
    return getattr(public,'fetch_json',_secure_fetch_json)(*args,**kwargs)
from .external_metadata_shared import PCGW_API, STEAM_APPID_SCORE, _clean_list


class ExternalPcgwMixin:
    def _pcgw_query(self, title):
        """Anonymous no-key fallback using MediaWiki search.

        PCGamingWiki's anonymous Cargo endpoint is no longer a reliable public API and
        the old Infobox_game table was renamed. MediaWiki search remains explicitly
        available without a bot password, so use it for a canonical page, intro and
        page image. IGDB remains the rich metadata source when configured.
        """
        from .steam_live_names import unmarked
        title = unmarked(title)   # « HITMAN™ 2 » finds nothing there, « HITMAN 2 » its page
        q = urllib.parse.urlencode({
            'action': 'query', 'generator': 'search', 'gsrsearch': str(title)[:200],
            'gsrnamespace': '0', 'gsrlimit': '10', 'redirects': '1',
            'prop': 'extracts|pageimages', 'exintro': '1', 'explaintext': '1', 'exchars': '4000',
            'piprop': 'thumbnail|original', 'pithumbsize': '900', 'format': 'json', 'formatversion': '2',
        })
        self._pace('pcgw', 1.05)  # current public API limit is 60 requests/minute.
        doc, _ = _fetch_json(f'{PCGW_API}?{q}', headers={
            'User-Agent': 'GameDeck/2.2 (Decky plugin; local self-hosted client)', 'Accept': 'application/json'
        }, timeout=10)
        pages = ((doc or {}).get('query') or {}).get('pages') if isinstance(doc, dict) else None
        out = []
        for p in pages or []:
            if not isinstance(p, dict) or not p.get('title'):
                continue
            image = ''
            for k in ('original', 'thumbnail'):
                v = p.get(k)
                if isinstance(v, dict) and str(v.get('source') or '').startswith('https://'):
                    image = str(v['source']); break
            out.append({'page': str(p.get('title') or ''), 'description': str(p.get('extract') or '')[:4000], 'cover': image})
        # Some MediaWiki installations can disable one of the optional query props. Keep
        # a very small opensearch fallback instead of turning that into a provider outage.
        if not out and isinstance(doc, dict) and doc.get('error'):
            oq = urllib.parse.urlencode({'action': 'opensearch', 'search': str(title)[:200], 'limit': '10', 'namespace': '0', 'redirects': 'resolve', 'format': 'json'})
            self._pace('pcgw', 1.05)
            odoc, _ = _fetch_json(f'{PCGW_API}?{oq}', headers={'User-Agent': 'GameDeck/2.2 (Decky plugin; local self-hosted client)', 'Accept': 'application/json'}, timeout=10)
            if isinstance(odoc, list) and len(odoc) >= 2:
                names = odoc[1] if isinstance(odoc[1], list) else []
                desc = odoc[2] if len(odoc) > 2 and isinstance(odoc[2], list) else []
                out = [{'page': str(n), 'description': str(desc[i])[:4000] if i < len(desc) else '', 'cover': ''} for i, n in enumerate(names) if n]
        return out

    @staticmethod
    def _pcgw_result(row, score):
        cover = str(row.get('cover') or '').strip()
        meta = {
            'name': str(row.get('page') or ''),
            'description': str(row.get('description') or '')[:4000],
            'developers': _clean_list(row.get('developers')),
            'publishers': _clean_list(row.get('publishers')),
            'genres': _clean_list(row.get('genres')),
            'release_date': str(row.get('released') or '').split(';')[0][:32],
            'match_method': 'pcgamingwiki',
            'match_score': round(float(score), 4),
            'matched_name': str(row.get('page') or ''),
        }
        # Keep compatibility with authenticated/legacy Cargo-shaped rows supplied by
        # tests or future optional integrations, even though the anonymous runtime path
        # now uses MediaWiki search and usually does not expose Steam_AppID.
        steam = str(row.get('steam_appid') or '').split(',')[0].strip()
        out = {'source': 'pcgamingwiki', 'metadata': meta, 'artwork': {'cover': cover} if cover.startswith('https://') else {}}
        if steam.isdigit() and score >= STEAM_APPID_SCORE:
            out['steam_appid'] = int(steam)
        return out
