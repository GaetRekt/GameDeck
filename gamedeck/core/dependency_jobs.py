"""Async dependency install jobs and public dispatcher."""
import threading
from .operation_lock import OperationLock
from .redaction import redact_text
from .i18n import tr

class DependencyJobMixin:
    def start(self,dep_id,action='install'):
        """Start long rootless installs without holding the Decky RPC open.

        qBittorrent and aria2 already expose their own background jobs, so their
        existing fast ``install`` entry point is preserved. Butler/GE-Proton/UMU/
        GOGDL can legitimately take several minutes and must never outlive a 60 s UI
        RPC invisibly.
        """
        dep_id=str(dep_id or '')
        if getattr(self,'_stop',None) is not None and self._stop.is_set():return {'ok':False,'cancelled':True,'error':tr('Le Catalogue s’arrête', 'The Catalog is stopping')}
        if dep_id in {'qbittorrent','aria2c'}:
            return self.install(dep_id)
        if dep_id not in {'butler','proton-ge','proton-ge-10','proton-umu-10','umu','gogdl','wine','flatpak','proton-cachyos','7zip','python3','bubblewrap','xvfb'}:
            return {'ok':False,'error':tr('Dépendance inconnue', 'Unknown component')}
        if dep_id in {'wine','flatpak','proton-cachyos'}:
            return self.install(dep_id)
        with self._job_lock:
            current=self._jobs.get(dep_id) or {}
            if current.get('phase') in {'starting','installing'}:
                return {'ok':False,'error':tr(f'Opération {dep_id} déjà en cours', f'Operation {dep_id} already under way'),'job':dict(current)}
            self._jobs[dep_id]={'phase':'starting','progress':None,'error':'','action':str(action or 'install')}
        lock_path=self.tools/f'.{dep_id}.operation.lock'
        try:lease=OperationLock.try_acquire(lock_path,metadata=f'dependency={dep_id}')
        except Exception as exc:
            with self._job_lock:self._jobs[dep_id].update({'phase':'error','progress':0,'error':redact_text(exc)})
            return {'ok':False,'error':redact_text(exc)}
        if lease is None:
            with self._job_lock:self._jobs[dep_id].update({'phase':'busy','progress':0,'error':''})
            return {'ok':False,'error':tr(f'Opération {dep_id} déjà en cours dans une autre instance du Catalogue', f'Operation {dep_id} already under way in another Catalog instance'),'busy':True}
        def worker():
            try:
                with self._job_lock:self._jobs[dep_id].update({'phase':'installing','progress':None})
                try:
                    result=self.install(dep_id)
                except Exception as exc:
                    result={'ok':False,'error':redact_text(exc)}
                with self._job_lock:
                    if result.get('ok'):
                        self._jobs[dep_id]={**self._jobs.get(dep_id,{}),'phase':'done','progress':100,'error':'','result':{k:v for k,v in result.items() if k in {'version','path','steam_restart_required','already'}}}
                    else:
                        self._jobs[dep_id]={**self._jobs.get(dep_id,{}),'phase':'error','progress':0,'error':redact_text(result.get('error') or tr('Échec', 'Failed'))}
                told=getattr(self,'after_install_cb',None)   # e.g. the launchers that wait for this tool are rewritten
                if callable(told):
                    try:told(dep_id,result)
                    except Exception:pass
            finally:
                lease.release()
        threading.Thread(target=worker,daemon=True,name=f'gamedeck-dependency-{dep_id}').start()
        return {'ok':True,'started':True,'job':{'phase':'starting','action':str(action or 'install')}}
    def install(self,dep_id):
        dep_id=str(dep_id or '')
        try:
            self._check_running()
            if dep_id=='qbittorrent':return self.qbit.install('auto')
            if dep_id=='aria2c':return self.aria.install()
            if dep_id=='butler':return self._install_butler()
            if dep_id=='proton-ge':return self._install_proton_ge()
            if dep_id=='proton-ge-10':return self._install_proton_ge(10)
            if dep_id=='proton-umu-10':return self._install_proton_ge(measured=True)   # the build a recent 32-bit fix was seen to start with
            if dep_id=='umu':return self._install_umu()
            if dep_id=='gogdl':return self._install_gogdl()
            if dep_id=='bubblewrap':return self.ensure_bubblewrap()
            if dep_id=='xvfb':return self.ensure_private_display()
            if dep_id=='python3':return self._request_python()
            if dep_id=='7zip':return self._install_seven_zip()
            if dep_id in {'wine','flatpak','proton-cachyos'}:return {'ok':False,'error':tr(f'{dep_id} est un composant système : installation rootless automatique volontairement désactivée', f'{dep_id} is a system component: automatic rootless install deliberately disabled'),'requires_system_package':True}
            return {'ok':False,'error':tr('Dépendance inconnue', 'Unknown component')}
        except Exception as e:return {'ok':False,'error':redact_text(e)}
    def update(self,dep_id):return self.install(dep_id)
