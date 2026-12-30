"""Read-only matching of installed GameDeck games to local community profiles."""
from pathlib import Path
from .community_profiles import regular_inside, client_identity
from .installation_presence import external_path_available
from .i18n import tr

def candidates(app, profile, games=None, entries=None):
    if not profile.get('configurable'): return []
    games=app.library.list() if games is None else games
    if entries is None: entries=app.catalog.get_many([g.get('catalog_id') for g in games])
    rows=[]
    for game in games:
        entry=entries.get(game.get('catalog_id')) or {}
        # Only an authoritative, reciprocal GameDeck binding supplies the Store identity.
        if not game.get('id') or entry.get('installed_game_id') != game['id']: continue
        try: appid=int(entry.get('store_appid') or 0)
        except (TypeError,ValueError): continue
        if appid not in profile['store_appids'] or entry.get('identity_unreliable'): continue
        reason='';root=Path(str(game.get('install_dir') or ''))
        if not game.get('install_dir') or not root.is_absolute(): reason=tr('Dossier du jeu introuvable', 'Game folder not found')
        elif not external_path_available(root,app.home): reason=tr('Support du jeu hors ligne', 'Game drive offline')
        elif root.is_symlink() or not all(regular_inside(root,p) for p in profile['markers']): reason=tr('Fichiers du jeu incompatibles ou absents', 'Game files incompatible or missing')
        elif game.get('runner') not in {'wine','proton','umu'}: reason=tr('Un runtime Windows compatible est requis', 'A compatible Windows runtime is required')
        else:
            exe=Path(str(game.get('executable') or ''))
            if not exe.is_absolute() or not exe.is_relative_to(root) or not regular_inside(root,str(exe.relative_to(root))): reason=tr('Exécutable du jeu invalide', 'Invalid game executable')
        identity=client_identity(root,profile) if not reason else ''
        if not reason and not identity: reason=tr('Client à installer dans le dossier du jeu', 'Client to install in the game folder')
        rows.append({'game_id':game['id'],'title':str(game.get('title') or profile['game'])[:200],
                     'game_version':str(game.get('version') or '')[:100], 'ready':not reason,'reason':reason})
    return rows
