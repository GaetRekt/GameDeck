"""Published source identity, scoped to the client's configured catalogue; no inference."""
import hashlib
import re
from urllib.parse import urlsplit
from .i18n import tr


def published_id(value):
    return value if isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}', value) else None


def normalized_identity(value):
    raw = value if isinstance(value, dict) else {}
    scope = raw.get('configured_origin')
    scope = scope if isinstance(scope, str) and re.fullmatch(r'[a-f0-9]{64}', scope) else None
    sid = published_id(raw.get('published_source_id'))
    state = raw.get('state') if raw.get('state') in ('known','unknown','conflict') else 'unknown'
    if type(raw.get('contract_version')) is not int or raw.get('contract_version') != 1 or not scope or not sid:state = 'unknown' if state != 'conflict' else state
    return {'contract_version':1,'state':state,'configured_origin':scope,'published_source_id':sid if state=='known' else None}


def known_identity(value):
    return normalized_identity(value)['state'] == 'known'


def same_identity(left, right):
    a, b = normalized_identity(left), normalized_identity(right)
    return a['state'] == b['state'] == 'known' and (a['configured_origin'],a['published_source_id']) == (b['configured_origin'],b['published_source_id'])


def project_identity(provider, document, contract=None):
    if contract is None:contract = document.get('sourceIdentityContractVersion', getattr(provider, '_gsh_source_identity_contract', None))
    if contract is None and 'sourceIdentity' not in document:return None
    configured = str(getattr(provider, 'url', '') or '')
    scope = None
    try:
        p = urlsplit(configured)
        if p.scheme == 'https' and p.hostname and p.username is None and p.password is None and not any(ord(c)<=32 or ord(c)==127 for c in configured):
            service = str(getattr(provider, '_gsh_verified_service_origin', '') or '')
            origin = urlsplit(service)
            if origin.scheme == 'https' and origin.hostname and origin.username is None and origin.password is None and not any(ord(c)<=32 or ord(c)==127 for c in service):
                scope = hashlib.sha256((configured+'\n'+service).encode()).hexdigest()
    except ValueError:pass
    raw = document.get('sourceIdentity');raw = raw if isinstance(raw, dict) else {}
    state = 'unknown';sid = published_id(document.get('source_id'))
    valid = (type(contract) is int and contract == 1 and raw.get('inferred') is False
             and raw.get('scope') == 'configured_catalog' and raw.get('requiresConfiguredOrigin') is True
             and raw.get('automaticSourceSwitchAllowed') is False)
    if valid:
        if raw.get('state') == 'conflict':state = 'conflict'
        elif raw.get('state') == 'known' and sid and published_id(raw.get('id')):
            if sid != raw['id']:state = 'conflict'
            elif scope and raw.get('provenance') == 'published_source_id':state = 'known'
    return {'contract_version':1,'state':state,'configured_origin':scope,'published_source_id':sid if state=='known' else None}


def identity_fields(provider, document, contract=None):
    value = project_identity(provider, document, contract)
    if value is None:return {}
    return {'source_identity':value,'source_id':value['published_source_id'] or ''}


def apply_installed_identity(row, game):
    value = (game or {}).get('source_identity')
    if value is None:row.pop('installed_source_identity', None)
    else:row['installed_source_identity'] = normalized_identity(value)


def resolved_identity_error(expected, actual):
    if (expected or {}).get('state') == 'conflict' or (actual or {}).get('state') == 'conflict' or (known_identity(expected) and not same_identity(expected, actual)):
        return {'ok':False,'error':tr('La provenance de la source a changé ; actualiser les versions.', 'The origin of the source changed; refresh the versions.'),'code':'release_source_mismatch','selection_rejected':True,'refreshRequired':True,'retryable':False}
    return None
