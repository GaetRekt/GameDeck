"""Lightweight extraction throughput/ETA estimator from monotonic byte progress."""
from __future__ import annotations

import time


def format_eta(seconds):
    try:
        sec=max(0,int(float(seconds or 0)))
    except (TypeError,ValueError,OverflowError):
        return ''
    if sec <= 0:return ''
    if sec < 60:return f'{sec} s'
    if sec < 3600:return f'{(sec+59)//60} min'
    h=sec//3600;m=(sec%3600+59)//60
    return f'{h} h {m} min' if m else f'{h} h'


class ExtractionTelemetry:
    """Estimate throughput and remaining duration from the caller's byte basis.

    YSI progress is measured against the embedded archive size, so the reported rate is
    intentionally the archive read rate. ZIP/TAR use decoded file bytes instead.
    Neither rate measures output-disk write bandwidth.
    A small EMA damps bursty 4 MiB reads and procfs sampling jitter.
    """
    def __init__(self,total_bytes,started_at=None):
        try:self.total=max(0,int(total_bytes or 0))
        except (TypeError,ValueError,OverflowError):self.total=0
        self.started=float(started_at or time.time());self.last_at=None;self.last_done=0.0;self.speed=0.0

    def sample(self,pct,now=None):
        if self.total <= 0:return {}
        now=float(now or time.time());raw=max(0.0,min(100.0,float(pct or 0)))
        done=self.total*raw/100.0
        if self.last_at is not None and now>self.last_at and done>=self.last_done:
            instant=(done-self.last_done)/(now-self.last_at)
            if instant>0:self.speed=instant if self.speed<=0 else self.speed*.68+instant*.32
        elif self.speed<=0 and done>0 and now>self.started:
            self.speed=done/(now-self.started)
        self.last_at,self.last_done=now,done
        eta=(self.total-done)/self.speed if self.speed>0 and done<self.total else 0
        return {'install_speed':int(self.speed),'install_eta_seconds':int(eta),'install_eta':format_eta(eta)}

    def stable_sample(self,pct,now=None,fallback_eta=''):
        """Return only meaningful fields so transient heartbeats cannot clear the UI."""
        m=self.sample(pct,now);out={}
        if int(m.get('install_speed') or 0)>0:out['install_speed']=m['install_speed']
        if int(m.get('install_eta_seconds') or 0)>0:out.update(install_eta_seconds=m['install_eta_seconds'],install_eta=m.get('install_eta') or fallback_eta or '')
        elif fallback_eta:out['install_eta']=fallback_eta
        return out
