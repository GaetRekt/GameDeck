"""Whether someone is looking at GameDeck's pages right now.

Some work makes every other request wait: writing the catalogue is 5 s on a console, 5 s more for its index.
When that work can wait, it waits for a moment nobody is turning pages.

The RPCs listed here are asked when a person does something: opens the Store, one of its tabs or filters, a view of
the panel, types a search, opens a game's sheet or its install dialog, looks at a shortcut GameDeck does not manage.
None is asked on a timer while nobody is there — measured on a console, three windows of 90 to 120 s
untouched (after a start, on the Store's page, on Steam's library): none of them was asked once, while
`get_library`, `get_catalog_jobs`, `get_torrent_jobs`, `get_downloads`, `get_controller_state` and a few others
were, all along. `get_operation_center` is left out: its view asks it every second while it is shown.

What this cannot see: a page the interface draws from what it already holds asks nothing, so it is not a page
turned here — and it waits for nothing either. A name missing from the list only means its page puts nothing off.
"""
from .boundary import since_asked

BROWSING = (
    # a page of the Store, a search, a sheet, an install dialog, an unmanaged shortcut
    'get_catalog_browse_page', 'get_catalog_browse_facets', 'get_catalog_browse_letters',
    'search_catalog', 'search_steam_catalog',
    'get_gsh_discovery', 'get_steam_localized_metadata', 'enrich_catalog_external', 'get_catalog_release_choices',
    'match_existing_shortcut', 'get_community_launchers', 'get_community_launcher_catalog',
    # what the interface asks together each time a page or a view of the panel is opened
    'get_status', 'get_catalog_info', 'get_catalog_overview', 'get_storage_roots',
)


def idle_for():
    """Seconds since a page was last turned; ``None`` when none was since the plugin started."""
    return since_asked(BROWSING)
