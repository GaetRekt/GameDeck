"""Reported installer evidence, never a recipe, command or installation permission."""
from ..core.transport_uri import torrent_btih
from .gsh_method_size import with_method_sizes

FORMATS={'inno_setup','gog_mojosetup_makeself','ysi','linuxrulez_ysi'}


def normalize_hints(document):
    raw=document.get('installerHints')
    if not isinstance(raw,dict) or raw.get('schema')!='gamesourcehub-installer-hints-v1' or raw.get('contractVersion')!=1:return {}
    if raw.get('format') not in FORMATS or raw.get('provenance')!='client_runtime_feedback' or raw.get('confidence')!='reported':return {}
    app=raw.get('applicability')
    if not isinstance(app,dict) or app.get('verifyPayloadRequired') is not True:return {}
    for key,source in [('release_id','release_id'),('canonical_game_id','canonical_game_id'),('source','source'),('version','version')]:
        if app.get(key)!=document.get(source):return {}
        if key!='version' and (not isinstance(app.get(key),str) or not app[key] or len(app[key])>256):return {}
    binding=app.get('binding')
    if binding not in {'installer_sha256','torrent_infohash'}:return {}
    text=lambda value,limit=256:value[:limit] if isinstance(value,str) else None
    applicability={k:text(app.get(k)) for k in ('release_id','canonical_game_id','source','version','installerSha256','installerName')}
    ids=[x[:256] for x in app.get('uriIds') or [] if isinstance(x,str) and len(x)<=256][:16] if isinstance(app.get('uriIds'),list) else []
    applicability.update(uriIds=ids or None,verifyPayloadRequired=True,binding=binding)
    sizes=raw.get('sizes') if isinstance(raw.get('sizes'),dict) else {}
    provenance=text(sizes.get('unpackedProvenance'),64)
    sizes={k:sizes.get(k) if isinstance(sizes.get(k),int) and not isinstance(sizes.get(k),bool) and 0<=sizes[k]<=64*1024**4 else None for k in ('unpackedBytes','installedBytes','temporaryBytes','archiveEntries')}
    sizes.update(unit='bytes',verified=False,unpackedProvenance=provenance)
    return {'schema':raw['schema'],'contractVersion':1,'format':raw['format'],
            'formatVersion':text(raw.get('formatVersion'),64),'formatVersionKind':text(raw.get('formatVersionKind'),64),
            'verified':False,'provenance':'client_runtime_feedback','confidence':'reported',
            'applicability':applicability,'capabilities':{'silentInstall':None,'progress':None,'launcher':None,'unattendedVerified':False,'recipeProvided':False},
            'components':{'required':None,'optional':None,'redistributablePolicy':None},'sizes':sizes}


def with_method_hints(row, methods):
    methods=with_method_sizes(methods)
    hint=row.get('installer_hints')
    if not isinstance(hint,dict):return methods
    claimed=set((hint.get('applicability') or {}).get('uriIds') or [])
    for method in methods:
        method.pop('installer_hints',None)
        uris=[method.get('uri'),*[(u.get('url') or '') for u in method.get('download_uris') or [] if isinstance(u,dict)]]
        actual={'btih:'+h for uri in uris if (h:=torrent_btih(uri))}
        if claimed and actual&claimed:method['installer_hints']={**hint,'scope':'method','binding_state':'transport_matched'}
        elif not claimed and (hint.get('applicability') or {}).get('installerSha256'):
            method['release_installer_hints']={**hint,'scope':'release','binding_state':'payload_pending'}
    return methods
