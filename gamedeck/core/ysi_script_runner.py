"""Run a YSI script while keeping progress observable under Decky's pipes."""
from __future__ import annotations

import os
import select
import subprocess
import time
from pathlib import Path

from .process_priority import background_command
from .redaction import redact_text
from .ysi import parse_progress_text
from .ysi_script_progress import YsiScriptProgressProbe
from .i18n import tr

PROBE_WALK_S, PROBE_KNOWN_S = 0.5, 0.25   # tree walk vs single io-file read


def run_ysi_script(selected, work_base, info, *, home, popen=subprocess.Popen, register=None, update=None, trace=None, started_at=None):
    env = os.environ.copy(); env['HOME'] = str(home)
    cmd = background_command(['bash', str(selected), '-e'])
    proc = popen(cmd, cwd=str(Path(selected).parent), env=env, stdin=subprocess.PIPE,
                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True, bufsize=0)
    if register: register(proc)
    proc.stdin.write((str(work_base) + '\n').encode('utf-8')); proc.stdin.flush(); proc.stdin.close()
    if proc.stdout:
        try: os.set_blocking(proc.stdout.fileno(), False)
        except (AttributeError, OSError): pass
    probe = YsiScriptProgressProbe(proc.pid, int(info.get('archive_size') or 0))
    buf, last_progress, last_patch, progress_source, last_probe = '', -1.0, 0.0, '', 0.0
    started = float(started_at or time.time())
    eof = False  # never select() on a closed pipe: it is always « readable » (busy loop)
    while True:
        # Drain everything available. Reading a single 4 KiB chunk per 100 ms capped
        # the script at ~40 KiB/s of output: a verbose installer (tar -v) then filled the pipe
        # and stalled the extraction itself.
        chunk = b''
        if proc.stdout and not eof:
            for _ in range(256):
                try: part = proc.stdout.read(65536)
                except (BlockingIOError, OSError): part = None
                if part == b'': eof = True                 # script closed its output
                if not part: break
                chunk = (chunk + part)[-65536:]
        parsed = {}
        if chunk:
            buf = (buf + chunk.decode('utf-8', errors='replace'))[-16384:]
            parsed = parse_progress_text(buf, numeric=info.get('progress_protocol') == 'pv-numeric')
        measured = None; source = ''
        if 'progress' in parsed:
            measured, source = float(parsed['progress']), 'ysi-output'
        elif time.time() - last_probe >= (PROBE_KNOWN_S if probe.known else PROBE_WALK_S):
            # The /proc walk (every process' stat when task/children is hidden) ran at
            # 10 Hz for the whole multi-minute extraction, possibly while a game runs. Now:
            # ≤ 2 walks/s until the reader is known, then one io-file read every 0.25 s.
            last_probe = time.time()
            sampled = probe.sample()
            if sampled: measured, source = float(sampled['progress']), str(sampled['source'])
        now = time.time()
        if measured is not None:
            raw = max(last_progress, max(0.0, min(100.0, measured)))
            if source != progress_source:
                progress_source = source
                if trace: trace('ysi-progress-source', 'Source de progression YSI détectée', source=source, protocol=info.get('progress_protocol') or 'unknown')
            if (raw-last_progress >= .25 and now-last_patch >= .25) or now-last_patch >= 1.0:
                last_progress, last_patch = raw, now
                if update:
                    update(raw, source, redact_text(parsed.get('message') or tr(f'Extraction LinuxRuleZ · {raw:.1f} %', f'LinuxRuleZ extraction · {raw:.1f} %')), parsed.get('eta_text') or '', int(now-started))
        elif now-last_patch >= 1.0:
            last_patch = now
            if update: update(None, 'waiting-pipeline', tr('Extraction LinuxRuleZ en cours…', 'LinuxRuleZ extraction under way…'), '', int(now-started))
        if proc.poll() is not None: break
        # Wake as soon as output arrives (a full 64 KiB pipe would block the installer),
        # at the latest after 100 ms for the progress / elapsed-time updates.
        if proc.stdout and not eof:
            try: select.select([proc.stdout], [], [], .10)
            except (OSError, ValueError): time.sleep(.10)
        else:
            time.sleep(.10)
    return proc.wait()


__all__ = ['run_ysi_script']
