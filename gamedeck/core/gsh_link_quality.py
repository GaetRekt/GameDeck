"""Public link-health evidence only; never identities, URLs or payload certification."""
import re


def capabilities(doc):
    version = doc.get('linkQualityContractVersion')
    if type(version) is not int or version != 1:
        return {}
    revision = doc.get('linkQualityRevision')
    out = {'linkQualityContractVersion': 1, 'linkQualityIsPayloadCertification': False}
    if isinstance(revision, str) and re.fullmatch(r'[0-9]{1,64}', revision):
        out['linkQualityRevision'] = revision
    for key in ('knownUnusableLinksSuppressed', 'unknownLinksRetained', 'multipartCompletenessPreserved'):
        out[key] = doc.get(key) is True
    return out


def summary(document):
    raw = document.get('linkQuality')
    if not isinstance(raw, dict) or type(raw.get('contractVersion')) is not int or raw['contractVersion'] != 1:
        return None
    count = raw.get('suppressedUriCount')
    if type(count) is not int or not 0 <= count <= 1000:
        return None
    # The count covers the release, not a claim about each surviving method.
    return {'contractVersion': 1, 'suppressedUriCount': count, 'payloadCertified': False}


def unavailable(document):
    value = document.get('availability')
    return isinstance(value, dict) and value.get('state') == 'unavailable' and value.get('reason') == 'known_unusable_links'
