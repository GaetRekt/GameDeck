"""IGDB/Twitch provider implementation for :class:`ExternalMetadata`."""
import json
import re
import time
import urllib.error
import urllib.parse

from .atomic_io import atomic_read_text, atomic_write_text
from .secure_fetch import fetch_json_request as _secure_fetch_json_request; from .i18n import tr

def _fetch_json_request(*args,**kwargs):
    from . import external_metadata as public
    return getattr(public,'fetch_json_request',_secure_fetch_json_request)(*args,**kwargs)
from .external_metadata_igdb_auth import clean_credential, oauth_diagnostic
from .external_metadata_shared import (
    IGDB_TOKEN_URL, IGDB_GAMES_URL, IGDB_IMG, STEAM_APPID_SCORE,
    _clean_list, _esc, _http_error_message,
)

class ExternalIgdbMixin:
    def probe_igdb_credentials(self,client_id,client_secret):
        from .external_metadata_igdb_probe import probe_igdb_credentials
        return probe_igdb_credentials(client_id,client_secret,_fetch_json_request)

    def _igdb_token(self):
        c = self._cfg()
        cid = clean_credential(c.get('igdb_client_id'), max_len=96)
        secret = clean_credential(c.get('igdb_client_secret'), max_len=160)
        if not cid or not secret:
            raise RuntimeError(tr('IGDB/Twitch : Client ID et Client Secret requis', 'IGDB/Twitch: Client ID and Client Secret required'))
        tok = self._token
        if tok is None:
            try:
                tok = json.loads(atomic_read_text(self.token_path,encoding='utf-8',max_bytes=1024*1024))
            except (OSError, ValueError):
                tok = {}
        if tok.get('client_id') == cid and tok.get('access_token') and float(tok.get('expires_at') or 0) > time.time() + 3600:
            self._token = tok
            return tok['access_token']
        # Twitch documents the client-credentials parameters as an
        # application/x-www-form-urlencoded POST body.  Keeping secrets out of the
        # URL also avoids leaking them through proxy/history diagnostics.
        form = urllib.parse.urlencode({
            'client_id': cid, 'client_secret': secret, 'grant_type': 'client_credentials'
        }).encode('ascii')
        try:
            doc, _ = _fetch_json_request(
                IGDB_TOKEN_URL, method='POST', raw=form,
                headers={'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': 'GameDeck/2.2'},
                timeout=10,
            )
        except urllib.error.HTTPError as e:
            msg = _http_error_message(e, 'Twitch OAuth').replace(secret, '***').replace(cid, '***')
            raise RuntimeError(oauth_diagnostic(msg)) from None
        except Exception as e:
            msg = str(e).replace(secret, '***').replace(cid, '***')
            raise RuntimeError(oauth_diagnostic(msg)) from None
        if not isinstance(doc, dict) or not doc.get('access_token'):
            raise RuntimeError(tr('Identifiants IGDB/Twitch refusés', 'IGDB/Twitch credentials refused'))
        tok = {'client_id': cid, 'access_token': str(doc['access_token']), 'expires_at': time.time() + int(doc.get('expires_in') or 3600)}
        self._token = tok
        try:
            self.token_path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_text(self.token_path, json.dumps(tok, separators=(',', ':')), 0o600)
        except OSError:
            pass
        return tok['access_token']

    def _igdb_request(self, body, *, token=None):
        token=token or self._igdb_token()
        cid=str(self._cfg().get('igdb_client_id') or '').strip()
        for attempt in (0,1):
            try:
                doc,_=_fetch_json_request(IGDB_GAMES_URL,method='POST',raw=body.encode('utf-8'),timeout=10,
                    headers={'Client-ID':cid,'Authorization':f'Bearer {token}','Accept':'application/json',
                             'Content-Type':'text/plain','User-Agent':'GameDeck/2.2'})
                return doc if isinstance(doc,list) else []
            except (urllib.error.HTTPError,RuntimeError) as e:
                # A revoked/expired cached token (memory + igdb-token.json, ~60 days)
                # answered 401 until expiry. Drop it, fetch a fresh token, retry once.
                unauthorized=getattr(e,'code',None)==401 or 'returned error: 401' in str(e)
                if attempt==0 and unauthorized:
                    self._token=None
                    try:self.token_path.unlink(missing_ok=True)
                    except OSError:pass
                    token=self._igdb_token();continue
                if isinstance(e,urllib.error.HTTPError):raise RuntimeError(_http_error_message(e,'IGDB')) from None
                raise

    def _igdb_probe_query(self):
        # Keep the settings probe intentionally minimal. A rich-field schema change must
        # not make valid Twitch credentials look invalid to the user.
        token=self._igdb_token()
        self._pace('igdb', 0.27)
        return self._igdb_request('search "Portal 2"; fields name; limit 2;',token=token)

    def _igdb_query(self, title):
        token = self._igdb_token()
        # external_game_source is the supported source identifier. Rich metadata may
        # evolve independently, so one 400 gets a reduced-field retry rather than
        # disabling IGDB entirely.
        body = (f'search "{_esc(title)}"; fields name,alternative_names.name,summary,first_release_date,genres.name,'
                'involved_companies.company.name,involved_companies.developer,involved_companies.publisher,'
                'platforms.abbreviation,game_modes.name,cover.image_id,artworks.image_id,screenshots.image_id,'
                'multiplayer_modes.campaigncoop,multiplayer_modes.lancoop,multiplayer_modes.offlinecoop,'
                'multiplayer_modes.onlinecoop,multiplayer_modes.offlinecoopmax,multiplayer_modes.onlinecoopmax,multiplayer_modes.offlinemax,multiplayer_modes.onlinemax,'
                'multiplayer_modes.splitscreen,multiplayer_modes.splitscreenonline,'
                'external_games.uid,external_games.external_game_source; limit 10;')
        self._pace('igdb', 0.27)  # IGDB documents 4 requests/second.
        try:
            return self._igdb_request(body,token=token)
        except RuntimeError as e:
            if 'IGDB HTTP 400' not in str(e): raise
            reduced=(f'search "{_esc(title)}"; fields name,alternative_names.name,summary,first_release_date,'
                     'genres.name,platforms.abbreviation,cover.image_id,external_games.uid,external_games.external_game_source; limit 10;')
            if self.logs:self.logs.add('warning',f'IGDB requête riche rejetée, repli champs stables: {e}')
            self._pace('igdb', 0.27)
            return self._igdb_request(reduced,token=token)

    def _igdb_slug_query(self, slug):
        token=self._igdb_token()
        safe=re.sub(r'[^a-z0-9-]+','',str(slug or '').strip().casefold())[:160]
        if not safe:return []
        body=(f'where slug = "{_esc(safe)}"; fields name,alternative_names.name,summary,first_release_date,genres.name,'
              'involved_companies.company.name,involved_companies.developer,involved_companies.publisher,'
              'platforms.abbreviation,game_modes.name,cover.image_id,artworks.image_id,screenshots.image_id,'
              'multiplayer_modes.campaigncoop,multiplayer_modes.lancoop,multiplayer_modes.offlinecoop,'
              'multiplayer_modes.onlinecoop,multiplayer_modes.offlinecoopmax,multiplayer_modes.onlinecoopmax,multiplayer_modes.offlinemax,multiplayer_modes.onlinemax,'
              'multiplayer_modes.splitscreen,multiplayer_modes.splitscreenonline,'
              'external_games.uid,external_games.external_game_source; limit 2;')
        self._pace('igdb',0.27)
        try:return self._igdb_request(body,token=token)
        except RuntimeError as e:
            if 'IGDB HTTP 400' not in str(e):raise
            reduced=(f'where slug = "{_esc(safe)}"; fields name,summary,first_release_date,genres.name,platforms.abbreviation,'
                     'cover.image_id,external_games.uid,external_games.external_game_source; limit 2;')
            self._pace('igdb',0.27);return self._igdb_request(reduced,token=token)

    def _igdb_id_query(self, igdb_id):
        from .external_metadata_igdb_id import fetch_by_igdb_id
        return fetch_by_igdb_id(self,igdb_id)
    @staticmethod
    def _igdb_pc_preference(row):
        """Tie-break equal title matches toward PC-capable IGDB records.

        IGDB can return several records with the exact same name (ports, editions,
        regional entries). GameDeck's catalogue is PC-focused, so equal textual
        matches should not randomly inherit metadata from a console-only record.
        This is only a tie-breaker; it never rescues a weak title match.
        """
        vals={str(p.get('abbreviation') or '').strip().casefold() for p in (row or {}).get('platforms') or [] if isinstance(p,dict)}
        return 2 if 'pc' in vals else (1 if vals & {'linux','mac'} else 0)

    def _igdb_result(self, row, score):
        img = lambda size, iid: IGDB_IMG.format(size=size, image_id=iid)
        companies = row.get('involved_companies') or []
        devs = [c['company']['name'] for c in companies if isinstance(c, dict) and c.get('developer') and isinstance(c.get('company'), dict) and c['company'].get('name')]
        pubs = [c['company']['name'] for c in companies if isinstance(c, dict) and c.get('publisher') and isinstance(c.get('company'), dict) and c['company'].get('name')]
        modes = {str(m.get('name') or '').lower() for m in row.get('game_modes') or [] if isinstance(m, dict)}
        mp = [m for m in row.get('multiplayer_modes') or [] if isinstance(m, dict)]
        # ``category == 1`` is accepted only for compatibility with old cached/test data;
        # new requests no longer ask for the removed field.
        steam = next((str(x.get('uid')) for x in row.get('external_games') or []
                      if isinstance(x, dict) and (x.get('external_game_source') == 1 or x.get('category') == 1)
                      and str(x.get('uid') or '').isdigit()), '')
        released = ''
        if isinstance(row.get('first_release_date'), (int, float)) and row['first_release_date'] > 0:
            released = time.strftime('%Y-%m-%d', time.gmtime(int(row['first_release_date'])))
        shots = [img('t_1080p', s['image_id']) for s in (row.get('screenshots') or []) if isinstance(s, dict) and s.get('image_id')][:8]
        arts = [img('t_1080p', a['image_id']) for a in (row.get('artworks') or []) if isinstance(a, dict) and a.get('image_id')]
        artwork = {}
        if isinstance(row.get('cover'), dict) and row['cover'].get('image_id'):
            artwork['cover'] = img('t_cover_big_2x', row['cover']['image_id'])
        if arts or shots:
            artwork['hero'] = (arts or shots)[0]
            artwork['header'] = (arts or shots)[0]
        meta = {
            'name': str(row.get('name') or ''),
            'description': str(row.get('summary') or '')[:4000],
            'developers': _clean_list(devs),
            'publishers': _clean_list(pubs),
            'genres': _clean_list([g.get('name') for g in row.get('genres') or [] if isinstance(g, dict)]),
            'platforms': _clean_list([p.get('abbreviation') for p in row.get('platforms') or [] if isinstance(p, dict) and p.get('abbreviation')]),
            'release_date': released,
            'screenshots': shots,
            'match_method': 'igdb',
            'match_score': round(float(score), 4),
            'matched_name': str(row.get('name') or ''),
            'igdb_id': row.get('id'),
        }
        if modes or mp:
            coop = ('co-operative' in modes) or any(bool(m.get('campaigncoop') or m.get('lancoop') or m.get('offlinecoop') or m.get('onlinecoop') or int(m.get('offlinecoopmax') or 0)>1 or int(m.get('onlinecoopmax') or 0)>1) for m in mp)
            multi = ('multiplayer' in modes or 'battle royale' in modes or 'massively multiplayer online (mmo)' in modes
                     or any(int(m.get('offlinemax') or 0) > 1 or int(m.get('onlinemax') or 0) > 1 or bool(m.get('splitscreen') or m.get('splitscreenonline')) for m in mp))
            meta['multiplayer'] = bool(multi)
            meta['coop'] = bool(coop)
        out = {'source': 'igdb', 'metadata': meta, 'artwork': artwork}
        if steam and score >= STEAM_APPID_SCORE:
            out['steam_appid'] = int(steam)
        return out
