"""Only the bases of cfg.CONFIGURABLE are configurable; client preparation requires an action."""
from .community_profiles import pair_id
from .community_cb_config import VERSION,CONFIGURABLE,ONLINE_ONLY,BASES,base_key
from .community_cb_recipe import base_plan
from .i18n import tr


def candidates(service,games,entries):
    rows=[]
    for game in games:
        entry=entries.get(game.get('catalog_id')) or {}
        key=base_key(entry)
        if key not in CONFIGURABLE or entry.get('installed_game_id')!=game.get('id'):continue
        reason='';associated=False
        try:base_plan(game,entry)
        except (ValueError,OSError):reason=tr('Fichiers Solo/Multijoueur du jeu ou runtime compatibles absents ; vérifier cette installation.', 'Single-player/multiplayer game files or compatible runtime missing; check this installation.')
        if not reason:
            try:service.runtime_game(pair_id('cb-launcher',game['id']),verify_runtime=False);associated=True
            except (ValueError,OSError,TypeError,KeyError):pass
        rows.append({'game_id':game['id'],'pair_id':pair_id('cb-launcher',game['id']),'input_recipe':None if key in ONLINE_ONLY else 'cb-cod2-kbm-v1','title':str(game.get('title') or 'Call of Duty')[:200],
                     'game_version':str(game.get('version') or '')[:100],'ready':not reason,'reason':reason,'associated':associated,
                     'client_version':VERSION if associated else None,'target_client_version':VERSION,
                     'join':associated and BASES[key][1] in ('cod2x','cod4x','iw4x'),  # games listed by community_join_cb
                     'ready_reason':tr('Association configurée ; fichiers contrôlés au lancement.', 'Association set up; files checked at launch.') if associated else tr('Le client officiel sera préparé séparément, sans remplacer le jeu de base.', 'The official client will be prepared separately, without replacing the base game.')})
    return rows
