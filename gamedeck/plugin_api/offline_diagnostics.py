"""Crash-safe diagnostics that work even when GameDeckApp is unavailable."""
import json
import time
from pathlib import Path
from ..core.redaction import redact_text
from ..core.i18n import tr


def persistent_log_tail(plugin, redact, limit=300):
    try:
        root=Path(plugin._decky_path('DECKY_PLUGIN_SETTINGS_DIR'));path=root/'logs'/'gamedeck.log'
        if not path.is_file():return []
        out=[]
        for line in path.read_text(encoding='utf-8',errors='replace').splitlines()[-max(1,min(int(limit),500)):]:
            try:
                row=json.loads(line)
                if isinstance(row,dict):out.append(redact(row))
            except Exception:continue
        return out
    except Exception:return []


def export_offline_diagnostic(plugin, version, redact, frontend=None):
    try:
        settings=Path(plugin._decky_path('DECKY_PLUGIN_SETTINGS_DIR'));home=Path(plugin._decky_path('DECKY_USER_HOME'))
        root=home/'Games'/'GameDeck'/'diagnostics';root.mkdir(parents=True,exist_ok=True);stamp=int(time.time())
        def load(name):
            try:return json.loads((settings/name).read_text(encoding='utf-8'))
            except Exception:return {}
        doc=redact({'version':version,'generated_at':stamp,'backend':dict(plugin._bootstrap),'runtime_health':load('runtime-health.json'),'catalog_jobs':load('catalog-jobs.json'),'logs':persistent_log_tail(plugin,redact,400),'frontend':frontend if isinstance(frontend,dict) else {}})
        path=root/f'backend-crash-{stamp}.json';path.write_text(json.dumps(doc,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
        return {'ok':True,'path':str(path),'report':str(path),'offline':True}
    except Exception as exc:return {'ok':False,'error':redact_text(tr(f'Export crash indisponible: {exc}', f'Crash export unavailable: {exc}'))}
