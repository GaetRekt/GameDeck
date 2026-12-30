"""One conservative source identity for update proposals and their execution."""
from .extras import CatalogExtras
from .catalog_common import release_matches_game
from .source_identity import known_identity
from .update_platform import installed_platforms, same_platform
from .update_decline import beyond_declined, declined_version
from .i18n import tr


def known_channel(channel):
    if channel and channel.get('source_identity') is not None:return bool(channel.get('provider') and known_identity(channel['source_identity']))
    return bool(channel and channel.get('provider') and any(channel.get(k) for k in ('source_id', 'source_family', 'origin_source', 'release_id')))


def installed_channel(entry):
    provider = str(entry.get('installed_source') or '').strip()
    sid = str(entry.get('installed_source_id') or '').strip()
    origin = str(entry.get('installed_origin_source') or '').strip()
    # Historical adoption guessed a release from version/title; that is not provenance.
    if (entry.get('adopted_shortcut') or entry.get('steam_native_link')) and not origin:
        return {}
    if entry.get('installed_source_identity') is not None:
        return CatalogExtras.source_channel({'provider':provider,'origin_source':origin,'source_identity':entry['installed_source_identity']})
    recorded = CatalogExtras.source_channel({'provider': provider, 'id': sid, 'origin_source': origin})
    exact = [s for s in entry.get('sources') or [] if isinstance(s, dict) and s.get('provider') == provider
             and sid and sid in {str(s.get('id') or ''), *map(str, s.get('alias_source_ids') or [])}]
    if any(s.get('source_identity') is not None for s in exact):return recorded if known_channel(recorded) else {}
    channels = [CatalogExtras.source_channel(s) for s in exact]
    # An exact old release can supply a stable GameSourceHub source_id. Never infer
    # an ecosystem from the other releases of the same provider/title.
    if channels and all(c == channels[0] for c in channels):
        channel = channels[0]
        if not origin or CatalogExtras.channel_matches(exact[0], recorded):
            return channel if known_channel(channel) else {'provider':provider,'release_id':sid,'label':provider}
    if exact:
        return {}  # conflicting provenance / ambiguous alias, never guess
    return recorded if known_channel(recorded) else {}


def update_sources(entry, channel=None):
    channel = installed_channel(entry) if channel is None else channel
    if not known_channel(channel):
        return []
    platforms = installed_platforms(entry)  # The Windows release is not the update of the Linux one.
    # A version the player set aside (a cancelled update transfer) and older ones are not offered
    return beyond_declined([s for s in entry.get('sources') or [] if isinstance(s, dict)
            and str(s.get('kind') or '') != 'metadata' and release_matches_game(entry, s) and same_platform(s, platforms)
            and (CatalogExtras.channel_matches(s, channel) or _listed_without_identity(s, channel))], declined_version(entry))


def _listed_without_identity(source, channel):
    """A catalogue release that carries no source identity, from the installed game's provider and published source.

    Measured on a console: the catalogue lists its 51,196 releases without their source identity — only
    the list of a game's versions, asked when installing, carries it. An installed game that has one (every game
    installed since the identity exists) therefore matched no release at all, and no update was ever offered for it:
    Dune: Imperium · FitGirl 2.17 installed, FitGirl 4.0 in the catalogue, « à jour ». The same provider's same
    published source is that game's source. This only *offers* the update: asking for it reads the release's own
    identity and refuses another source's as before (`source_confirmation`, `resolved_identity_error`)."""
    identity = channel.get('source_identity')
    if identity is None or source.get('source_identity') is not None or not known_identity(identity):
        return False
    published = str(identity.get('published_source_id') or '').casefold()
    return bool(published and channel.get('provider') and str(source.get('provider') or '') == str(channel['provider'])
                and str(source.get('source_id') or '').casefold() == published)


def source_confirmation(entry, source):
    channel = installed_channel(entry)
    if known_channel(channel) and CatalogExtras.channel_matches(source, channel):
        return None
    previous = str(channel.get('label') or channel.get('origin_source') or tr('source précédente inconnue', 'unknown previous source'))
    selected = CatalogExtras.source_channel(source).get('label') or tr('source inconnue', 'unknown source')
    return {'ok': False, 'requires_confirmation': 'source_change', 'previous_source': previous,
            'selected_source': selected, 'error': tr(f'Source précédente : {previous}. La version choisie utilise {selected}. Changer de source peut rendre le jeu incompatible. Confirmer explicitement ce choix.',
                                          f'Previous source: {previous}. The chosen version uses {selected}. Changing source may make the game incompatible. Confirm this choice explicitly.')}
