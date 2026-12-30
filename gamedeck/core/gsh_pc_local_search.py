"""Qualify only bounded GSH search hits; never migrate or delete a local game."""
from .gsh_execution_context import scope_supported
from .gsh_metadata_batch import alias_for_entry
from .catalog_match import _title_compatible


def gsh_hit(row):
    return any(isinstance(s,dict) and str(s.get('canonical_game_id') or '').startswith('pc:')
               and str(s.get('release_id') or '').startswith('rel:') for s in row.get('sources') or [])


def qualify_local(app,rows,query):
    pending=[row for row in rows[:36] if gsh_hit(row)]
    if not pending:return rows
    independent=[row for row in rows if not gsh_hit(row)]
    try:
        caps=query(app,'capabilities',{})
        if not caps.get('ok'):return independent
        if not scope_supported(caps):return rows  # Explicitly legacy, not certified by this contract.
        aliases={row['id']:alias_for_entry(row) for row in pending}
        ids=list(dict.fromkeys(v for v in aliases.values() if v))
        if not ids:return independent
        result=query(app,'metadata',{'ids':ids})
        if not result.get('ok'):return independent
        proofs={row.get('requested_id'):row.get('presentation') for row in result.get('items') or [] if isinstance(row,dict)}
        out=[]
        for row in rows:
            if not gsh_hit(row):out.append(row);continue
            proof=proofs.get(aliases.get(row.get('id')))
            if not isinstance(proof,dict):continue
            if row.get('store_appid') and proof.get('store_appid') and row['store_appid']!=proof['store_appid']:continue
            # The proof was asked for by this card's own identity, and may carry its store AppID: a card the
            # store names in another script than the service is the same game, and was dropped from the
            # suggestions. A title with words of its own is still another game.
            same=bool(row.get('store_appid') and proof.get('store_appid'))
            if not _title_compatible(row.get('title'),proof.get('title'),same,True):continue
            info=proof.get('execution_context') or {};total=info.get('pc_release_count')
            if (info.get('contract_version')==1 and info.get('family') in ('pc','mixed')
                    and type(total) is int and total>0):
                out.append({**row,'execution_context':dict(info),'source_count':total})
        return out
    except Exception:
        return independent  # Failure cannot re-advertise an unqualified GSH release.
