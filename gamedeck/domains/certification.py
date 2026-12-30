"""Persistent on-device certification orchestration."""
from __future__ import annotations

import asyncio
from pathlib import Path
import time

from ..core.redaction import redact_text
from ..services.target_smoke_run import run_target_smoke as run_target_smoke_service


class CertificationDomain:
    def _cert_runtime_evidence(self):
        rows=[]; traces=[]
        try: rows=list(self.torrent_pipeline.list(False) or [])[-40:]
        except Exception: rows=[]
        trace_for=getattr(self.torrent_pipeline,'install_trace_for',None)
        if callable(trace_for):
            for row in rows[-16:]:
                try:
                    tr=trace_for(row.get('id'),40,row)
                except Exception:
                    tr=[]
                if tr: traces.append({'id':row.get('id'),'title':row.get('title'),'status':row.get('status'),'trace':tr})
        direct=[]
        try: direct=list(self.downloads.list() or [])[-40:]
        except Exception: pass
        path=getattr(getattr(self.catalog,'store',None),'path',None)
        try: catalog_bytes=Path(path).stat().st_size if path else 0
        except OSError: catalog_bytes=0
        # Certification used to call catalog.list() here, which materialised/copyed the
        # whole 100+ MiB catalogue just to count rows. On a console that could itself
        # create the hitch the large-catalog scenario was supposed to observe. Use the
        # SQLite-backed info() counter and record probe latency/RSS instead.
        started=time.perf_counter(); catalog_info={}
        try: catalog_info=dict(self.catalog.info() or {})
        except Exception as exc: catalog_info={'error':redact_text(exc)}
        catalog_probe_ms=round((time.perf_counter()-started)*1000,2)
        try: catalog_count=int(catalog_info.get('count') or 0)
        except Exception: catalog_count=0
        rss_kib=hwm_kib=0
        try:
            for line in Path('/proc/self/status').read_text(encoding='utf-8',errors='replace').splitlines():
                if line.startswith('VmRSS:'): rss_kib=int(line.split()[1])
                elif line.startswith('VmHWM:'): hwm_kib=int(line.split()[1])
        except (OSError,ValueError,IndexError): pass
        return {
            'catalog_bytes':catalog_bytes,'catalog_count':catalog_count,'catalog_info':catalog_info,
            'catalog_probe_ms':catalog_probe_ms,'backend_rss_kib':rss_kib,'backend_hwm_kib':hwm_kib,
            'recent_install_traces':traces,'transfers':rows+direct,
        }

    def _cert_failure_frontend(self, frontend=None):
        fe=frontend if isinstance(frontend,dict) else {}
        def safe(fn,default):
            try:return fn()
            except Exception as exc:return {'error':redact_text(exc)} if isinstance(default,dict) else default
        return {**fe,'cert_backend_snapshot':{
            'status':safe(self.status,{}),
            'controller':safe(self.controller_state,{}),
            'operations':safe(self.operation_center,{}),
            'maintenance':safe(self.maintenance_status,{}),
            'runtime':self._cert_runtime_evidence(),
        }}

    async def certification_start(self, frontend=None):
        fe=frontend if isinstance(frontend,dict) else {}
        # Persist the run *before* long target probes: even if a provider/Steam check
        # stalls or Decky reloads, the user sees that a campaign was started and the
        # journal keeps the correlation id.
        # Evidence collection and the journal writes are file/SQLite I/O — off the loop.
        run=await asyncio.to_thread(lambda:self.certification.start(None,fe,self._cert_runtime_evidence()))
        try:
            smoke=await run_target_smoke_service(self)
        except Exception as exc:
            smoke={'checks':[{'id':'certification-smoke','label':'Tests automatiques','ok':False,'severity':'fail','detail':redact_text(exc)}]}
        return await asyncio.to_thread(lambda:self.certification.refresh_auto(run.get('run_id') or '',smoke,fe,self._cert_runtime_evidence()))

    async def certification_refresh_auto(self, frontend=None, run_id=''):
        fe=frontend if isinstance(frontend,dict) else {}
        try:
            smoke=await run_target_smoke_service(self)
        except Exception as exc:
            smoke={'checks':[{'id':'certification-smoke','label':'Tests automatiques','ok':False,'severity':'fail','detail':redact_text(exc)}]}
        return await asyncio.to_thread(lambda:self.certification.refresh_auto(run_id,smoke,fe,self._cert_runtime_evidence()))

    def certification_status(self, run_id=''):
        return self.certification.get(run_id)

    def certification_authorize(self, step_id, run_id=''):
        return self.certification.authorize(str(step_id or ''),run_id)

    def certification_validate(self, step_id, result, frontend=None, run_id=''):
        fe=self._cert_failure_frontend(frontend) if str(result or '').lower()=='fail' else (frontend if isinstance(frontend,dict) else {})
        return self.certification.validate(str(step_id or ''),str(result or ''),fe,self.logs.list(),run_id)

    def certification_retest(self, step_id, run_id=''):
        return self.certification.reset_step(str(step_id or ''),run_id)
