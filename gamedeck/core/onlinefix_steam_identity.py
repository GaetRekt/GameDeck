"""Separate Steamworks compatibility AppID from the owning Steam shortcut."""


def gameid_export(appid):
    # SteamGameId identifies the shortcut for Gamescope/Steam Input. A standalone
    # launch without inherited identity retains the historical AppID fallback.
    return f'export SteamGameId="${{SteamGameId:-{int(appid)}}}"'


def compatible_launcher(text, appid):
    return ('GameDeck Online-Fix compatibility' in text and
            (not appid or (f'export SteamAppId={int(appid)}' in text and gameid_export(appid) in text)))
