"""GameSourceHub 0.1.181 Hypervisor release contract projection."""
from __future__ import annotations

import urllib.parse


def _text(value, limit=256):
    return str(value or '').strip()[:limit]


def _bool(*values):
    for value in values:
        if isinstance(value, bool):
            return value
    return None


def _https(value):
    raw=_text(value,2048)
    if not raw:return ''
    try:p=urllib.parse.urlsplit(raw)
    except ValueError:return ''
    return raw if p.scheme.casefold()=='https' and p.hostname and p.username is None and p.password is None else ''


def _cpu_support(*values):
    out=[]
    for value in values:
        rows=value if isinstance(value,list) else ([value] if isinstance(value,str) else [])
        for row in rows:
            name=_text(row,32)
            if name and name.casefold() not in {x.casefold() for x in out}:out.append(name)
    return out[:8]


def hypervisor_metadata(item, extra):
    """Return the sparse, non-secret Hypervisor contract consumed by GameDeck."""
    item=item if isinstance(item,dict) else {};extra=extra if isinstance(extra,dict) else {}
    launch=item.get('launch_requirements') if isinstance(item.get('launch_requirements'),dict) else extra.get('launch_requirements')
    launch=launch if isinstance(launch,dict) else {}
    bypass=launch.get('hypervisor_bypass') if isinstance(launch.get('hypervisor_bypass'),dict) else {}
    variant=_text(item.get('release_variant') or extra.get('release_variant'),32).casefold()
    provider=_text(item.get('hypervisor_provider') or extra.get('hypervisor_provider') or bypass.get('provider'),96)
    cpus=_cpu_support(item.get('hypervisor_cpu_support'),extra.get('hypervisor_cpu_support'),bypass.get('cpu_support'),bypass.get('cpu'))
    guide=_https(item.get('hypervisor_guide_url') or extra.get('hypervisor_guide_url') or bypass.get('guide_url') or bypass.get('guide'))
    required=_bool(item.get('hypervisor_required'),extra.get('hypervisor_required'),bypass.get('required'))
    bypass_flag=_bool(item.get('hypervisor_bypass'),extra.get('hypervisor_bypass'))
    if bypass and bypass_flag is None:bypass_flag=True
    if variant not in {'standard','hypervisor'}:
        variant='hypervisor' if required is True or bypass_flag is True or bypass else ''
    if variant=='hypervisor' and required is None:required=True
    nested={}
    for key,value in (
        ('provider',provider),('cpu_support',cpus),('guide_url',guide),
        ('requires_virtualization',_bool(item.get('hypervisor_requires_virtualization'),extra.get('hypervisor_requires_virtualization'),bypass.get('requires_virtualization'))),
        ('requires_reboot',_bool(item.get('hypervisor_requires_reboot'),extra.get('hypervisor_requires_reboot'),bypass.get('requires_reboot'))),
        ('requires_test_signing',_bool(item.get('hypervisor_requires_test_signing'),extra.get('hypervisor_requires_test_signing'),bypass.get('requires_test_signing'))),
    ):
        if variant=='hypervisor' and value not in ('',[],None):nested[key]=value
    out={}
    if variant:out['release_variant']=variant
    if bypass_flag is True or (variant=='hypervisor' and bypass_flag is not None):out['hypervisor_bypass']=bypass_flag
    if required is True or (variant=='hypervisor' and required is not None):out['hypervisor_required']=required
    if variant=='hypervisor' and provider:out['hypervisor_provider']=provider
    if variant=='hypervisor' and cpus:out['hypervisor_cpu_support']=cpus
    if variant=='hypervisor' and guide:out['hypervisor_guide_url']=guide
    for root,key in (('hypervisor_requires_virtualization','requires_virtualization'),('hypervisor_requires_reboot','requires_reboot'),('hypervisor_requires_test_signing','requires_test_signing')):
        if key in nested:out[root]=nested[key]
    if nested:out['launch_requirements']={'hypervisor_bypass':nested}
    return out


__all__=['hypervisor_metadata']
