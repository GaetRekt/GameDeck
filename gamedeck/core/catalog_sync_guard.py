"""Safety guard for suspiciously truncated provider refreshes."""
from .i18n import tr


def rows_for_provider(doc,pid):
    out=[]
    for game in (doc or {}).get('games') or []:
        for src in game.get('sources') or []:
            if str(src.get('provider') or '')==str(pid):
                out.append(dict(src))
    return out


def count_rows_for_provider(doc,pid):
    """Same count as ``len(rows_for_provider())`` without copying every row."""
    wanted=str(pid);count=0
    for game in (doc or {}).get('games') or []:
        for src in game.get('sources') or []:
            if str(src.get('provider') or '')==wanted:count+=1
    return count


def suspicious_provider_shrink(previous_count,fresh_count):
    """Flag catastrophic shrinkage while allowing normal source churn."""
    try:
        previous=max(0,int(previous_count or 0));fresh=max(0,int(fresh_count or 0))
    except (TypeError,ValueError):
        return False
    return previous>=200 and fresh*100 < previous*55


def shrink_error(pid,previous_count,fresh_count):
    return (tr(f"Rafraîchissement suspect de {pid}: {fresh_count} entrée(s) reçue(s) "
            f"contre {previous_count} auparavant. Catalogue précédent conservé.", f'Suspicious refresh of {pid}: {fresh_count} entry(ies) received against {previous_count} before. Previous catalog kept.'))

def _retain_local_game(game):
    state=str((game or {}).get('installation_state') or '').strip().casefold()
    return bool((game or {}).get('installed') or (game or {}).get('install_present')
                or (game or {}).get('adopted_shortcut') or (game or {}).get('adopted_external')
                or state in {'installed','installing','updating','repairing','moving'})


def prune_absent_games(doc):
    """Remove source-absent games unless local state still needs their catalog identity."""
    kept=[];removed=[];local_only=[]
    for game in (doc or {}).get('games') or []:
        if not game.get('stale'):
            kept.append(game);continue   # Unchanged games are not copied (130k dict copies)
        gid=str(game.get('id') or '')
        if _retain_local_game(game):
            game=dict(game);game['sources']=[];game['source_count']=0;game['source_missing']=True
            kept.append(game);local_only.append(gid);continue
        removed.append(gid)
    out=dict(doc or {});out['games']=kept
    stats=dict(out.get('stats') or {});stats['games']=len(kept);out['stats']=stats
    return out,removed,local_only

