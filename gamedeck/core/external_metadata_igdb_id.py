"""Fetch existing publisher-bound IGDB identity without fuzzy title discovery."""

def fetch_by_igdb_id(self,igdb_id):
    """GameSourceHub authoritative IGDB binding; query by numeric ID, no fuzzy search."""
    try:ident=int(igdb_id)
    except (TypeError,ValueError,OverflowError):return []
    if ident<=0 or ident>2147483647:return []
    token=self._igdb_token()
    fields=('name,summary,first_release_date,genres.name,platforms.abbreviation,'
            'involved_companies.company.name,involved_companies.developer,involved_companies.publisher,'
            'cover.image_id,screenshots.image_id,artworks.image_id,game_modes.name,'
            'external_games.uid,external_games.external_game_source')
    self._pace('igdb',.27)
    try:return self._igdb_request(f'where id = {ident}; fields {fields}; limit 1;',token=token)
    except RuntimeError as exc:
        if 'IGDB HTTP 400' not in str(exc):raise
        self._pace('igdb',.27)
        return self._igdb_request(f'where id = {ident}; fields name,summary,first_release_date,genres.name,platforms.abbreviation,cover.image_id; limit 1;',token=token)

