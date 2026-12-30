"""Observed caption progress from the exact owned setup, never elapsed-time guesses."""
import json
import re
import time

PREFIX='GD_PRIVATE_PROGRESS '
# FitGirl's unpacker writes « 77.3% 00:24:05 » (elapsed time) in the same hidden caption.
_PATTERN=re.compile(r'^(\d{1,3}(?:\.\d{1,2})?)%(?:  Wait \d{1,5} min ?| \d{2}:\d{2}:\d{2})$')


def caption_progress(title):
    match=_PATTERN.fullmatch(title) if isinstance(title,str) and len(title)<80 else None
    if not match:return None
    value=float(match[1])
    return value if 0<=value<=100 else None


def tick_progress(gate):
    if not getattr(gate,'title_progress',False) or not getattr(gate,'seen',None):return
    now=time.monotonic()
    if now<getattr(gate,'progress_after',0):return
    gate.progress_after=now+1
    if gate.server.poll() is not None:return
    # Same private server and same verified Setup.tmp PID, including hidden 1x1 form.
    import os
    from .inno_private_gate import eligible_window
    rows=gate._windows()
    if not any((r['window'],r['pid'])==gate.seen and eligible_window(r,gate.setup,os.getuid()) for r in rows):return
    values=[v for r in rows if r['pid']==gate.seen[1] and r['size']==(1,1)
            and (v:=caption_progress(r['name'])) is not None]
    if len(values)!=1 or values[0]==getattr(gate,'last_title_progress',None):return
    gate.last_title_progress=values[0]
    print(PREFIX+json.dumps({'kind':'extract','source':'private-setup-caption','percent':values[0]}),flush=True)
