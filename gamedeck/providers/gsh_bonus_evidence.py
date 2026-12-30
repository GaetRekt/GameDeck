"""Bounded source bonus announcements, never an attested payload inventory."""
import re


def bonus_evidence(item):
    if 'bonusEvidence' not in item:return {}
    raw=item.get('bonusEvidence');raw=raw if isinstance(raw,dict) else {}
    supported=type(raw.get('contractVersion')) is int and raw['contractVersion']==1 and raw.get('scope')=='release'
    announced=True if supported and raw.get('announced') is True else None
    claims=[];seen=set()
    values=raw.get('announcements');values=values if isinstance(values,list) and announced else []
    for claim in values[:32]:
        if not isinstance(claim,dict):continue
        label=claim.get('label');kind=claim.get('kind');provenance=claim.get('provenance')
        if (kind not in ('source_label','soundtrack','guide','bonus_content') or provenance not in ('source_metadata','release_title')
                or not isinstance(label,str) or not 0<len(label)<=160 or not label.strip() or re.search(r'[\x00-\x1f\x7f]',label)):continue
        key=(kind,label.strip().casefold(),provenance)
        if key not in seen:claims.append({'kind':kind,'label':label.strip(),'provenance':provenance});seen.add(key)
    flag=raw.get('sourceReportedHasBonus');count=raw.get('sourceReportedBonusCount')
    return {'bonus_evidence':{'contract_version':1,'source_contract_supported':supported,'announced':announced,
        'announcements':claims,'source_reported_has_bonus':flag if supported and isinstance(flag,bool) else None,
        'source_reported_bonus_count':count if supported and type(count) is int and 0<=count<=10000 else None,
        'source_declaration_conflict':supported and raw.get('sourceDeclarationConflict') is True,
        'observed_presence':None,'observed_count':None,'payload_inventory_verified':False,'absence_verified':False}}
