"""Per-extraction progress with bounded persistence and an owned elapsed heartbeat."""
import threading, time
from .extraction_telemetry import ExtractionTelemetry, format_eta
from .redaction import redact_text
from .i18n import tr


class ArchiveInstallProgress:
    INTERVAL = 1.0
    # A silence is three times the engine's pace, a minute at least (7-Zip gave 1 % every 9.5 s on Black Ops 4). A write
    # rewrites and fsyncs torrent-jobs.json, read by the screens every 0.9 to 2.5 s: once a second, the file read every fifth beat.
    STALE_PERCENT_SECONDS, STALE_PACE_FACTOR, EMIT_SECONDS, FILE_CHECK_BEATS = 60.0, 3.0, 1.0, 5

    def __init__(self, pipeline, job, archive):
        self.pipeline, self.jid, self.archive = pipeline, job['id'], archive
        self.started = time.time()
        self.last_pct, self.measured_pct, self.last_emit = None, None, 0.0
        self.done, self.total, self.rate, self.preparing = 0, 0, None, False
        self.samples, self.observed_at, self.first_observed_at = 0, 0.0, 0.0
        self.stop, self.lock = threading.Event(), threading.RLock()
        self.cancelled = False  # Seen by the heartbeat: nothing more is written on a cancelled line, and an in-process unpacking stops.

    def __enter__(self):
        self.pipeline._patch(self.jid, status='installing', extracting=True, error=None,
                             install_kind='archive', install_stage='extract', install_progress=0,
                             install_stage_progress=None, install_progress_indeterminate=True,
                             install_progress_source='archive-waiting', install_started_at=self.started,
                             install_progress_samples=0, install_progress_observed_at=0,
                             install_elapsed=0, install_speed=0, install_eta='', install_eta_seconds=0,
                             install_bytes_done=0, install_bytes_total=0,
                             install_message=tr(f'Extraction de {self.archive.name}…', f'Extracting {self.archive.name}…'))
        self.thread = threading.Thread(target=self._heartbeat, daemon=True, name='gamedeck-archive-progress-' + self.jid[:8])
        self.thread.start()
        return self

    def _heartbeat(self):
        beats = 0
        while not self.stop.wait(self.INTERVAL):
            try:
                beats += 1
                downloads = getattr(self.pipeline.installer, 'downloads', None)
                ending = self.stopped() or bool(downloads and downloads.shutdown_requested())
                if ending or beats % self.FILE_CHECK_BEATS == 0:
                    row = self.pipeline.get(self.jid, False) or {}
                    if ending or row.get('status') != 'installing':
                        self.cancelled = self.cancelled or row.get('status') == 'cancelled' or self.jid in getattr(self.pipeline, '_cancelling', ())
                        return
                self._emit(None, force=time.time() - self.last_emit >= .9 * self.INTERVAL)   # the elapsed time, unless a measure just wrote it
            except Exception as error:
                self.pipeline._log('warning', 'Extraction progress: ' + redact_text(error))
                return

    def prepare_tool(self, enabled):
        with self.lock:self.preparing=bool(enabled);self._emit(None,force=True)

    def stopped(self):  # The cancel, in memory at once, on the file by the heartbeat; kept once seen: the cancel lets go of its mark when done
        self.cancelled = self.cancelled or self.jid in getattr(self.pipeline, '_cancelling', ())
        return self.cancelled

    def on_bytes(self, done, total):
        if self.stopped():raise RuntimeError(tr('Extraction annulée', 'Extraction cancelled'))  # zip/tar unpacked in-process stop as 7-Zip does
        with self.lock:
            if self.rate is None and total:
                self.rate = ExtractionTelemetry(total, self.started)
            self.done, self.total = done, total
            self._emit(100.0 * done / total if total else 0.0)

    def __call__(self, pct):
        if self.stopped():raise RuntimeError(tr('Extraction annulée', 'Extraction cancelled'))
        self._emit(pct)

    def _emit(self, pct, force=False):
        with self.lock:
            if self.stop.is_set() or self.stopped():   # never « Décompression » over the « Annulé » the cancel writes
                return
            now = time.time()
            raw = max(self.measured_pct or 0.0, max(0.0, min(100.0, float(pct)))) if pct is not None else self.measured_pct
            self.measured_pct = raw
            first = self.last_pct is None and raw is not None
            final = raw == 100.0 and self.last_pct != 100.0
            if not (force or first or final or now-self.last_emit >= self.EMIT_SECONDS):
                return
            if raw is not None and raw != self.last_pct:
                self.samples += 1; self.observed_at = now
                if self.samples == 1: self.first_observed_at = now
            self.last_pct, self.last_emit = raw, now
            elapsed = max(0, int(now-self.started))
            fields = dict(install_elapsed=elapsed, install_progress_indeterminate=raw is None,
                          install_progress_samples=self.samples, install_progress_observed_at=self.observed_at)
            if raw is None:
                fields.update(install_stage='prepare' if self.preparing else 'extract',
                              install_message='Préparation automatique de 7-Zip · vérification de l’outil' if self.preparing else 'Décompression en cours · progression non fournie par le moteur')
            else:
                fields.update(install_stage_progress=raw, install_progress=min(95.0, raw*.95),
                              install_progress_source='archive-bytes' if self.rate else 'archive-percent',
                              install_message='Décompression terminée · vérification du contenu' if raw >= 100 else f'Décompression · {raw:.0f} %')
                if self.rate:
                    fields.update(install_bytes_done=self.done, install_bytes_total=self.total, **self.rate.sample(raw, now))
                elif raw > 0:
                    eta = max(0, int(elapsed*(100-raw)/raw))
                    fields.update(install_eta_seconds=eta, install_eta=format_eta(eta))
            silent = now-self.observed_at
            if raw is not None and raw < 100 and self.rate is None and silent >= self.stale_after():
                minutes = max(1, int(silent // 60))
                fields.update(install_progress_indeterminate=True, install_progress_source='archive-percent-stale',
                              install_eta='', install_eta_seconds=0,
                              install_message=tr(f'Décompression · plus de mesure depuis {minutes} min', f'Unpacking · no new measurement for {minutes} min'))
            self.pipeline._patch(self.jid, **fields)

    def stale_after(self):  # seconds of silence after which the engine's percentage is no longer shown as current
        return max(self.STALE_PERCENT_SECONDS, self.STALE_PACE_FACTOR*((self.observed_at-self.first_observed_at)/(self.samples-1) if self.samples > 1 else 0.0))

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join(timeout=2)
