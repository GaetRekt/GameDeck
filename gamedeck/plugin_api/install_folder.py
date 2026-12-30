"""The folder a game will be installed into, and whether it exists — the preparation asks it to offer
« Écraser » or « Créer (2) » (core/install_folder_replace)."""
from .common import to_thread as _t
from ..core.i18n import tr


def _plan(app, title, install_root):
    """Reads only: a drive given here is checked, never created (the install itself creates it)."""
    from pathlib import Path
    from ..core.install_folder_replace import plan
    from ..core.safety import validate_install_root
    title = str(title or '')[:300].encode('utf-8', 'ignore').decode('utf-8')
    root = str(install_root or '').strip()
    if root:
        err = validate_install_root(root, app.home)
        base = Path(root).expanduser()
        if err or not base.is_dir():
            return {'ok': False, 'error': err or tr('Emplacement indisponible', 'Location unavailable')}
    else:
        try:
            base = app.installer._install_root(None)
        except Exception as exc:
            return {'ok': False, 'error': str(exc)[:200]}
    return plan(base, title, app.library.list(), app.home)


class InstallFolderRpcMixin:
    async def get_install_folder_plan(self, title: str, install_root: str = ''):
        if self.app is None:
            return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        return await _t(_plan, self.app, title, install_root)
