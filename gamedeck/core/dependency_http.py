"""Owned prerequisite header waits; body/curl deadlines stay unchanged."""
from .cancellable_https import RequestCancelled
from .runtime_metrics import span
from .i18n import tr


def request(manager,transport,metric,*args,**kwargs):
    manager._check_running();kwargs['cancel_scope']=manager._download_scope
    try:
        with span(metric):result=transport(*args,**kwargs)
        manager._check_running()
        return result
    except RequestCancelled:
        # Existing dependency callers/jobs expect a normal controlled stop result.
        raise RuntimeError(tr('Installation de dépendance interrompue par arrêt du Catalogue', 'Component install interrupted: the Catalog is shutting down')) from None


def download(manager,transport,*args,**kwargs):
    original=kwargs.get('progress')
    def progress(done,total):
        manager._check_running()
        if original:original(done,total)
    kwargs['progress']=progress
    return request(manager,transport,'dependency.download.http',*args,**kwargs)
