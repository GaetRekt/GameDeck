from .. import __version__ as GAMEDECK_VERSION

RESERVED_IDS = {'local', 'demo', 'manual', 'torrent'}
GSH_CLIENT_HEADERS = {
    'User-Agent': f'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 GameDeck/{GAMEDECK_VERSION}',
    'X-GameDeck-Client': 'GameDeck',
    'X-GameDeck-Version': GAMEDECK_VERSION,
}
SOURCE_HTTP_HEADERS = {
    **GSH_CLIENT_HEADERS,
    'Accept': 'application/json, text/plain, */*',
    'Accept-Encoding': 'identity',
}
REMOTE_TYPES = {'manifest', 'hydra', 'gitea', 'github'}
CONFIG_TYPES = REMOTE_TYPES | {'gsh-store', 'flathub', 'localfolder', 'itch', 'gog', 'plugin'}
MAX_IMPORT_BYTES = 4 * 1024 * 1024
MAX_IMPORT_PROVIDERS = 512

# Remote game catalogues can legitimately be tens of MiB once they carry artwork,
# release variants, DLC/language/transport metadata and mirrors. Keep a hard safety
# ceiling, but size it for real GameSourceHub/Hydra feeds instead of tiny manifests.
# 256 MiB refused real 450 MiB GameSourceHub catalogues.  Downloads are spooled to
# disk and stream-parsed, so the ceiling only guards against a runaway response.
REMOTE_CATALOG_MAX_BYTES = 2 * 1024 * 1024 * 1024
REMOTE_CATALOG_TIMEOUT = 240
# urllib applies the timeout per socket operation (a slow but alive transfer is fine);
# a missing companion index answers 404 at once.
INDEX_PROBE_TIMEOUT = 60
SOURCE_PROBE_TIMEOUT = 180
