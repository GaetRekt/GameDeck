"""Lazy Decky context/path and bootstrap diagnostic helpers."""
import sys
from pathlib import Path
from .core.redaction import redact_text
import decky
from .core.i18n import tr

class PluginDeckyContextMixin:
    @staticmethod
    def _decky_module():
        # Decky hot-reload/tests may replace the module object. Resolve lazily so a
        # surviving mixin never pins a stale user home/settings/runtime directory.
        return sys.modules.get('decky') or decky

    @classmethod
    def _decky_path(cls, name, fallback=''):
        value = getattr(cls._decky_module(), name, None)
        if value:
            return Path(value)
        if fallback:
            return Path(fallback).expanduser()
        raise RuntimeError(tr(f"Decky ne fournit pas {name}", f"Decky does not provide {name}"))

    def _diag(self):
        out = dict(self._bootstrap)
        try:
            import json as _json
            plugin_json_version = str(
                _json.loads((self.PLUGIN_ROOT / 'plugin.json').read_text(encoding='utf-8')).get('version') or ''
            )
        except Exception:
            plugin_json_version = ''
        out.update({
            'ok': True,
            'backend_version': self.BACKEND_VERSION,
            'plugin_json_version': plugin_json_version,
            'app_constructed': self.app is not None,
            'python': sys.version.split()[0],
            'plugin_root': redact_text(str(self.PLUGIN_ROOT)),
        })
        for key in ('DECKY_PLUGIN_SETTINGS_DIR', 'DECKY_PLUGIN_RUNTIME_DIR', 'DECKY_USER_HOME'):
            try:
                out[key.lower()] = redact_text(str(getattr(self._decky_module(), key, '')))
            except Exception:
                out[key.lower()] = ''
        for key in ('error','stage'):
            if key in out:
                out[key] = redact_text(out.get(key))
        if out.get('traceback'):
            out['traceback'] = redact_text(out['traceback'])[-6000:]
        return out
