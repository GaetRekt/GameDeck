"""Diagnostic bookkeeping shared by the direct multipart worker."""
from .download_diagnostics import diagnostic_log_line, safe_download_url, sanitize_download_text
from .i18n import tr

FIELDS=(
    'transport_engine','transport_fallback','transport_fallback_reason','attempt_url','resolved_url',
    'http_status','content_type','content_length','aria_exit_code','aria_exit_reason','aria_output_tail',
    'failure_kind','failure_stage','failure_detail','network_host','os_errno','diagnostic_stage','hoster_refusal',
)


def emit_log(pipe,level,message):
    log=getattr(pipe,'_log',None)
    if callable(log):log(level,message)


def child_diagnostic(downloads,child_id):
    row=downloads.get(str(child_id or '')) if child_id else {}
    return {k:row.get(k) for k in FIELDS if row and row.get(k) not in (None,'')}


def begin_attempt(pipe,jid,url,idx,total,attempt,count):
    safe=safe_download_url(url)
    pipe._patch(jid,attempt_url=safe,direct_mirror_attempt=attempt,direct_mirror_count=count,
                failure_kind='',failure_detail='',failure_stage='direct-download')
    emit_log(pipe,'info',diagnostic_log_line(f'direct payload {jid} volume {idx+1}/{total} tentative {attempt}/{count}',
                                        {'attempt_url':safe,'failure_stage':'direct-download'}))
    return safe


def record_attempt_failure(pipe,jid,safe_url,idx,total,attempt,count,exc):
    current=pipe.get(jid,False) or {};diag=child_diagnostic(pipe.installer.downloads,current.get('current_download_id'))
    if diag:pipe._patch(jid,**diag)
    failure={**diag,'attempt_url':diag.get('attempt_url') or safe_url,
             'failure_detail':diag.get('failure_detail') or sanitize_download_text(exc,900)}
    emit_log(pipe,'warning' if attempt<count else 'error',diagnostic_log_line(
        f'direct payload {jid} volume {idx+1}/{total} miroir {attempt}/{count} échec',failure))
    return diag


def final_failure(pipe,jid,latest,exc):
    diag=child_diagnostic(pipe.installer.downloads,latest.get('current_download_id'))
    patch={**diag,'status':'error','error':tr('Téléchargement direct : ', 'Direct download: ')+sanitize_download_text(exc,900),'state':'error','current_download_id':''}
    from .direct_dns_failure import failure_fields;patch.update(failure_fields(exc))   # The hosts the DNS did not resolve
    from .direct_link_expired import expired_after_bytes,marked   # An expired link keeps its job and is asked again
    from .hoster_quota import patched as quota_patch,probe   # A quota is not an expired link (SplitDeck, pixeldrain)
    status=int(diag.get('http_status') or 0);url=diag.get('attempt_url') or latest.get('attempt_url') or ''
    refusal=diag.get('hoster_refusal') or (probe(url) if status==403 else '')
    if refusal:patch=quota_patch(patch,refusal,url)
    else:
        patch['hoster_quota']=False
        if expired_after_bytes(latest,diag):patch=marked(patch)
    pipe._patch(jid,**patch)
    emit_log(pipe,'error',diagnostic_log_line(f'direct payload {jid} échec final',{
        **diag,'attempt_url':diag.get('attempt_url') or latest.get('attempt_url'),
        'failure_detail':diag.get('failure_detail') or sanitize_download_text(exc,900),
    }))
    asked=getattr(pipe,'method_failed_cb',None)   # the next way to download is tried by itself (domains/install_next_method)
    if callable(asked):
        try:asked(jid)
        except Exception:pass


__all__=['begin_attempt','record_attempt_failure','final_failure','child_diagnostic','emit_log','FIELDS']
