"""Where a launcher association's Steam shortcut takes its pictures: its base game's catalogue entry."""
PICTURES=('cover','hero','logo','header')


def artwork_from(service,saved):
    """Every association showed a grey tile with only its name in Steam; the frontend now sets
    the pictures that shortcut is missing, from this entry. Nothing when the base game has no catalogue entry."""
    try:
        game=service.app.library.get(saved.get('game_id'))
    except Exception:
        return {}
    game=game if isinstance(game,dict) else {}
    catalog_id,art=str(game.get('catalog_id') or ''),game.get('artwork') if isinstance(game.get('artwork'),dict) else {}
    kinds=[kind for kind in PICTURES if art.get(kind)]
    if not catalog_id or len(catalog_id)>200 or not kinds:
        return {}
    return {'artwork_from':{'catalog_id':catalog_id,'title':str(game.get('title') or '')[:200],'kinds':kinds}}
