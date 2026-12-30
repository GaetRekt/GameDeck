import importlib.util
import json
import re
from pathlib import Path

from ..core.provider_integrity import tree_sha256
from ..core.atomic_io import atomic_read_text
from ..core.i18n import tr


class ProviderPluginMixin:
    def _registry_row(self,pid):
        try:
            s=json.loads(atomic_read_text(self.settings_dir/'provider-packages-state.json',encoding='utf-8',max_bytes=4*1024*1024))
        except Exception:
            return None
        row=s.get(str(pid)) if isinstance(s,dict) else None
        return row if isinstance(row,dict) else None

    def _build_plugin(self,cfg,expected_tree=None):
        """Load a registry package. Integrity is anchored in the registry state written at
        install time, never in providers.json: an earlier version skipped the tree check whenever the
        source row had an empty ``tree_sha256`` (editable via update/import/test RPCs),
        which loaded unverified Python. ``expected_tree`` is only passed in-process by
        the registry itself (pre-commit probe / rollback probe)."""
        root=(self.settings_dir/'provider-packages').resolve()
        package=Path(str(cfg.get('package_path') or '')).expanduser()
        try:package=package.resolve()
        except OSError:raise ValueError(tr('Package provider introuvable', 'Provider package not found'))
        if package==root or root not in package.parents:raise ValueError(tr('Package provider hors registre du Catalogue', 'Provider package outside the Catalog registry'))
        if expected_tree is None:
            reg=self._registry_row(cfg.get('id'))
            if not reg:raise ValueError(tr('Provider absent du registre installé : chargement refusé', 'Provider missing from the installed registry: loading refused'))
            try:reg_path=Path(str(reg.get('path') or '')).resolve()
            except OSError:reg_path=None
            if reg_path!=package:raise ValueError(tr('Chemin du provider différent de celui installé par le registre', 'Provider path differs from the one installed by the registry'))
            expected_tree=str(reg.get('tree_sha256') or '')
            cfg={**cfg,'entrypoint':reg.get('entrypoint') or 'provider.py','class':reg.get('class') or 'Provider'}
        if not re.fullmatch(r'[0-9a-fA-F]{64}',str(expected_tree or '')):raise ValueError(tr('Empreinte d’intégrité du provider manquante', 'Provider integrity fingerprint missing'))
        entry=str(cfg.get('entrypoint') or 'provider.py')
        if not re.fullmatch(r'[A-Za-z0-9_.-]+\.py',entry):raise ValueError(tr('Entrypoint plugin invalide', 'Invalid plugin entrypoint'))
        code=package/entry
        if not code.is_file():raise ValueError(tr('Entrypoint plugin introuvable', 'Plugin entrypoint not found'))
        if tree_sha256(package).lower()!=str(expected_tree).lower():raise ValueError(tr('Intégrité du provider modifiée depuis son installation', 'Provider integrity changed since its install'))
        modname='gamedeck_provider_'+re.sub(r'[^A-Za-z0-9_]','_',str(cfg.get('id') or 'plugin'))
        spec=importlib.util.spec_from_file_location(modname,code)
        if not spec or not spec.loader:raise ValueError(tr('Impossible de charger le provider', 'Could not load the provider'))
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        cls=getattr(module,str(cfg.get('class') or 'Provider'),None)
        if cls is None:raise ValueError(tr('Classe Provider introuvable', 'Provider class not found'))
        try:obj=cls(dict(cfg))
        except TypeError:obj=cls()
        obj.id=str(cfg.get('id'));obj.name=str(cfg.get('name') or getattr(obj,'name',obj.id));obj.enabled=bool(cfg.get('enabled',True))
        for method in ('search','resolve'):
            if not callable(getattr(obj,method,None)):raise ValueError(tr(f'Provider plugin: méthode {method} manquante', f'Provider plugin: method {method} missing'))
        return obj

    def install_plugin_config(self,row):
        cfg={'id':str(row['id']),'name':str(row.get('name') or row['id']),'enabled':True,'type':'plugin',
             'package_path':str(row['path']),'entrypoint':str(row.get('entrypoint') or 'provider.py'),'class':str(row.get('class') or 'Provider'),
             'version':str(row.get('version') or ''),'capabilities':row.get('capabilities') or [],'permissions':row.get('permissions') or [],
             'tree_sha256':str(row.get('tree_sha256') or ''),'gamedeck_min':str(row.get('gamedeck_min') or ''),'gamedeck_max':str(row.get('gamedeck_max') or '')}
        rows=[r for r in self._rows() if r.get('id')!=cfg['id']];rows.append(cfg);self._save(rows)
        return {'ok':True,'config':cfg}
