"""One shared association service, using the plugin's actual game-mutation lock."""
import re; from .i18n import tr

EXTRA=('orphans','spaces','delete_space','servers','pings','pictures','join','listed','refresh','plays','offers','shortcuts','fit_targets','shortcut_icon')


def service_for(app,lock=None):
    lock=lock if lock is not None else getattr(app,'_community_mutation_lock',None)
    if lock is None:raise ValueError(tr('Service des associations indisponible', 'Association service unavailable'))
    with lock:
        app._community_mutation_lock=lock
        if not hasattr(app,'community_launchers'):
            from .community_launchers import CommunityLaunchers
            app.community_launchers=CommunityLaunchers(app,mutation_lock=lock)
        return app.community_launchers


def mode_game(app,game_id):
    game=app.library.get(game_id)
    if game is not None:return game
    if not isinstance(game_id,str) or not re.fullmatch(r'community-[0-9a-f]{24}',game_id):return None
    for owner in ('cb','plutonium','standalone'):
        try:return getattr(service_for(app),owner).runtime_game(game_id)
        except (ValueError,OSError,TypeError,KeyError):continue
    return None


def call(app,lock,method,*args):
    if app is None:return {'ok':False,'error':tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
    try:
        service=service_for(app,lock)
        if method=='configure' and args and args[0] in ('cb-launcher','plutonium'):return service.configure(*args)
        if method in EXTRA:  # Small features kept out of the association service itself.
            from . import artwork_fit,community_join,community_join_listed,community_orphans,community_plays,community_refresh,community_spaces
            fn={'orphans':community_orphans.pending,'spaces':community_spaces.spaces,'delete_space':community_spaces.delete,
                'servers':community_join.servers,'pings':community_join.pings,'pictures':community_join.pictures,'join':community_join.join,'listed':community_join_listed.listed,'refresh':community_refresh.refresh,'plays':community_plays.plays,'shortcuts':community_plays.shortcuts,'offers':community_plays.offers,'fit_targets':artwork_fit.targets,'shortcut_icon':artwork_fit.shortcut_icon}[method]
            if method=='orphans':
                with lock:return fn(service)
            return fn(service,*args)
        with lock:return getattr(service,method)(*args)
    except ValueError as exc:
        from .redaction import redact_text
        return {'ok':False,'error':redact_text(exc)}
    except (OSError,TypeError,KeyError,RuntimeError):
        return {'ok':False,'error':tr('Association impossible : jeu, client ou compte non valide. Actualiser la liste et vérifier les prérequis.', 'Association impossible: invalid game, client or account. Refresh the list and check the requirements.')}
