"""Streaming 7-Zip extraction progress without exposing archive secrets.

7-Zip prints progress into a pipe only with ``-bsp1``, redrawn with backspaces, never a newline:
the pipe is read in chunks and every redraw is parsed.
"""
import os,re,select,subprocess,threading

_SEGMENT_PCT=re.compile(r'^\s*(\d{1,3})%')
_OPENING=re.compile(r'^\s*\d{1,3}%(?:\s+\d+)?\s+Open\b')  # « 90% 256 Open »: opening, not unpacking
_UNSETTLED=re.compile(r'^\s*\d{1,3}%(?:\s+\d+)?\s*(?:O(?:p(?:e(?:n)?)?)?)?$')  # may still end in « Open »
_SEPARATORS=re.compile(r'[\b\r\n]')
_TAIL_CHARS=16384
_QUIET=0.5


def _pieces(stream):
    """Text as soon as the process writes it (a real pipe) or the items of an iterable; '' when the writer pauses."""
    try:fd=stream.fileno()
    except (AttributeError,OSError,ValueError):fd=None
    if fd is None:
        for item in stream:yield item if isinstance(item,str) else bytes(item).decode('utf-8','replace');yield ''
        return
    while True:
        if not select.select([fd],[],[],_QUIET)[0]:yield '';continue
        try:data=os.read(fd,65536)
        except InterruptedError:continue
        if not data:return
        yield data.decode('utf-8','replace')


def run_7z_progress(cmd, *, popen=subprocess.Popen, progress=None, timeout=6*3600):
    proc=popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,text=True,bufsize=1)
    timer=threading.Timer(timeout,lambda: proc.kill() if proc.poll() is None else None);timer.daemon=True;timer.start()
    tail='';pending='';last=-1

    def parse(segment):
        nonlocal last
        m=_SEGMENT_PCT.match(segment)
        if m and progress and not _OPENING.match(segment):
            pct=max(0,min(100,int(m.group(1))))
            if pct!=last:
                last=pct;progress(pct)
    try:
        stream=proc.stdout
        if stream is not None:
            for piece in _pieces(stream):
                tail=(tail+piece.replace('\b',''))[-_TAIL_CHARS:]
                parts=_SEPARATORS.split(pending+piece)
                pending=parts.pop()
                for segment in parts:parse(segment)
                # A token now, before the next redraw; a bare « 90% » once the rest of « 90% 256 Open » could no longer come.
                if not piece or not _UNSETTLED.match(pending):parse(pending)
            parse(pending)
        rc=proc.wait()
    finally:
        timer.cancel();(proc.kill() if proc.poll() is None else None)  # Left by an error or a cancel: the tool never outlives its reader.
    lines=[x for x in re.split(r'[\r\n]+',tail) if x.strip()]
    return rc,'\n'.join(lines[-80:])+('\n' if lines else '')
