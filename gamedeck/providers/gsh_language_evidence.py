"""Bounded release declarations; canonical languages never certify delivered files."""
import re

_REQUIREMENT = re.compile(r'(?i)(?:\brequires?\s+(?:windows(?=\s|\d|$)|linux\b|mac\s*os\b|macos\b|(?:32|64)[- ]?bit\b)|\b(?:system|minimum)\s+requirements?\s*:|\b(?:os|operating\s+system)\s*:)')
_MULTI = re.compile(r'(?i)\bMULTI(?:\s*[-:]?\s*\d{1,3})?\b')


def _texts(values, limit=64):
    out, seen = [], set()
    for value in values[:64] if isinstance(values, list) else []:
        if not isinstance(value, str) or len(value) > 256 or any(ord(c) < 32 or ord(c) == 127 for c in value):continue
        text = value.strip()
        if text and text.casefold() not in seen:
            out.append(text); seen.add(text.casefold())
        if len(out) >= limit:break
    return out


def _count(value):
    return value if type(value) is int and 1 <= value <= 200 else None


def language_projection(document):
    """Explicit null/invalid claims remain unknown, even beside a stale catalogue hint."""
    metadata = document.get('releaseMetadata')
    metadata = metadata if isinstance(metadata, dict) else {}
    has_evidence = 'languageEvidence' in document or 'languageEvidenceContractVersion' in document
    if not has_evidence and not any(k in metadata for k in ('languages', 'languageLabels', 'systemRequirements')):return {}
    raw = document.get('languageEvidence')
    version = document.get('languageEvidenceContractVersion', 1)
    valid = (isinstance(raw, dict) and raw.get('scope') == 'release'
             and raw.get('provenance') == 'source_metadata' and raw.get('verified') is False
             and type(version) is int and version == 1)
    if has_evidence:
        facts = raw if valid else {}
    else:
        facts = dict(namedLanguages=metadata.get('languages'), languageLabels=metadata.get('languageLabels'),
                     systemRequirements=metadata.get('systemRequirements'), declaredLanguageCount=document.get('language_count'),
                     catalogLanguageCount=document.get('language_count'), declaredCountProvenance='catalogue_field',
                     multiLanguage=document.get('multi_language'))
    requirements = _texts(facts.get('systemRequirements'), 32)
    names = []
    for text in _texts(facts.get('namedLanguages')):
        match = _REQUIREMENT.search(text)
        if match:
            requirements.append(text[match.start():]); text = text[:match.start()].strip(' ,;|/–-')
        text = _MULTI.sub('', text).strip(' []()')
        if text:names.append(text)
    names = _texts(names)
    declared = _count(facts.get('declaredLanguageCount'))
    provenance = facts.get('declaredCountProvenance')
    if provenance not in ('catalogue_field', 'source_multi_label', 'title_multi_tag') or declared is None:provenance = None
    multi = facts.get('multiLanguage')
    if not isinstance(multi, bool):multi = None
    evidence = dict(namedLanguages=names, namedLanguageCount=len(names), declaredLanguageCount=declared,
                    declaredCountProvenance=provenance, catalogLanguageCount=_count(facts.get('catalogLanguageCount')),
                    languageLabels=_texts(facts.get('languageLabels')), systemRequirements=_texts(requirements, 32),
                    multiLanguage=multi, deliveredLanguages=None, deliveredLanguageCount=None,
                    verified=False, scope='release', provenance='source_metadata')
    return {'language_evidence':evidence, 'languages':names, 'language_count':declared,
            'multi_language':multi, 'catalog_language_count':evidence['catalogLanguageCount']}
