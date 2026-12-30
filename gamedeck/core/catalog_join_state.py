"""What an entry of the catalogue keeps of the ones it is joined with (catalog_metadata_coalesce)."""


def _number(value):
    try:return int(value or 0)
    except (TypeError, ValueError):return 0


def carry_played(best, rows):
    """The game keeps the shortcut the player starts it with — the installed row's before the kept row's — and what was
    played: an installed game joined with an entry of the Catalogue lost its tile and its hours."""
    before = best.get('steam_appid')
    mine = next((row for row in rows if row.get('installed') and row.get('steam_appid')), None)
    shortcut = mine['steam_appid'] if mine else before or next((row['steam_appid'] for row in rows if row.get('steam_appid')), None)
    if shortcut and shortcut != before:
        best['steam_appid'] = shortcut
        if before:best['retired_steam_appids'] = [*(best.get('retired_steam_appids') or []), before]
    for name in ('playtime_seconds', 'last_played'):
        most = max(_number(row.get(name)) for row in rows)
        if most:best[name] = most
