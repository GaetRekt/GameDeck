"""Display sizes scoped to a single selected file, without changing transfer budgets."""
import re


def size_metadata(raw):
    if raw.get('size_evidence_invalid') is True:return {'size_evidence_invalid':True}
    if 'sizeEvidence' not in raw:return {}
    e=raw['sizeEvidence'];n=e.get('downloadBytes') if isinstance(e,dict) else None
    if (not isinstance(e,dict) or type(n) is not int or not 0<n<64*1024**4
            or e.get('precision')!='approximate' or e.get('provenance')!='appnetica_file_size_field'
            or e.get('verified') is not False or e.get('usableAsVerifiedDiskBudget') is not False
            or not isinstance(e.get('sourceText'),str) or len(e['sourceText'])>48 or re.search(r'[\x00-\x1f\x7f]',e['sourceText'])):
        return {'size_evidence_invalid':True}
    return {'sizeEvidence':{k:e[k] for k in ('downloadBytes','sourceText','precision','provenance','verified','usableAsVerifiedDiskBudget')}}


def with_method_sizes(methods):
    for method in methods:
        method.pop('method_size_evidence',None)
        if type(method.get('method_file_count')) is not int or method['method_file_count']!=1:continue
        parts=method.get('resolver_parts')
        if isinstance(parts,list):
            if len(parts)!=1 or not isinstance(parts[0],dict):continue
            uris=parts[0].get('uris')
            primary=uris[0] if isinstance(uris,list) and uris else None
        else:
            uris=method.get('download_uris');primary=uris[0] if isinstance(uris,list) and len(uris)==1 else None
        if not isinstance(primary,dict) or primary.get('size_evidence_invalid'):continue
        n=primary.get('size_bytes');e=primary.get('sizeEvidence')
        if type(n) is not int or not 0<n<64*1024**4:continue
        if e is not None and (size_metadata(primary).get('size_evidence_invalid') or e.get('downloadBytes')!=n):continue
        method['method_size_evidence']={'download_bytes':n,'precision':'approximate' if e else 'declared',
            'verified':False,'usable_as_verified_disk_budget':False}
    return methods
