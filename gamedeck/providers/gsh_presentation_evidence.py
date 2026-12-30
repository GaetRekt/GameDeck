"""Bounded source claims for display, never installation identity or patch chronology."""
from datetime import datetime
import re
from .gsh_bonus_evidence import bonus_evidence

DATE_FIELDS = {'release_date':'game_release', 'published_at':'source_publication',
               'upload_date':'source_upload', 'updated_at':'source_update',
               'source_added_at':'catalog_first_seen', 'package_published_at':'package_publication'}


def text(value, limit=512):
    return value.strip() if isinstance(value,str) and len(value)<=limit and not re.search(r'[\x00-\x1f\x7f]',value) else ''


def date_value(value):
    value=text(value,64)
    if not re.fullmatch(r'\d{4}-\d\d-\d\d(?:[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-]\d\d:\d\d)?)?',value):return None
    try:return value if 1800<=datetime.fromisoformat(value.replace('Z','+00:00')).year<=2100 else None
    except ValueError:return None


def presentation_evidence(item):
    out=bonus_evidence(item);info=item.get('versionInfo');raw=text(item.get('version'))
    if isinstance(info,dict) and raw and text(info.get('raw'))==raw:
        label=text(info.get('displayLabel'),256);provenance=info.get('displayProvenance')
        if label and provenance in ('source_label','parsed_source_label'):
            out['version_display']={'raw':raw,'label':label,'provenance':provenance,
                'version_number':text(info.get('versionNumber'),64), 'source_build':text(info.get('sourceBuild'),32),
                'annotations':text(info.get('annotations'))}
    evidence=item.get('dateEvidence')
    if isinstance(evidence,dict) and type(evidence.get('contractVersion')) is int and evidence['contractVersion']==1:
        dates=evidence.get('dates')
        if isinstance(dates,dict):
            values={}
            for field,kind in DATE_FIELDS.items():
                row=dates.get(field);row=row if isinstance(row,dict) else {}
                value=date_value(row.get('value')) if row.get('kind')==kind and row.get('provenance')=='catalogue.'+field else None
                values[field]={'kind':kind,'value':value,'provenance':'catalogue.'+field if value else None,'verified':False}
            out['date_evidence']={'contract_version':1,'dates':values}
    return out


def preserve_presentation(hint, document, row):
    for wire,key in (('versionInfo','version_display'),('dateEvidence','date_evidence'),('bonusEvidence','bonus_evidence')):
        if wire not in document and isinstance(hint.get(key),dict):
            if key!='version_display' or hint[key].get('raw')==row.get('version'):row[key]=hint[key]
