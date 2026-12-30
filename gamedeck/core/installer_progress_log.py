"""Bounded current-attempt progress log reader; no retained descriptors or threads."""
import json
import math
import os
import stat
from .private_title_progress import PREFIX
from .i18n import tr


def decode_progress(line):
    if not line.startswith(PREFIX) or len(line)>256:return None
    try:
        data=json.loads(line[len(PREFIX):])
        value=data.get('percent')
        if (data.get('kind')!='extract' or data.get('source')!='private-setup-caption'
                or isinstance(value,bool) or not isinstance(value,(float,int))
                or not math.isfinite(value) or not 0<=value<=100):return None
        return float(value)
    except (ValueError,TypeError,AttributeError):return None


def bind_progress(heartbeat,path,start,identity,uid,callback):
    if callback is None:return heartbeat
    offset=start;pending=b'';last=None
    def poll(elapsed):
        nonlocal offset,pending,last
        heartbeat(elapsed)
        try:
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with os.fdopen(fd,'rb') as stream:
                info=os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_uid!=uid or (info.st_dev,info.st_ino)!=identity or info.st_size<offset:return
                # Bound work to 64KiB per tick. A large gap drops old intermediate
                # captions, never replays a prior attempt or invents a percentage.
                previous=offset
                begin=max(offset,info.st_size-65536)
                stream.seek(begin);data=stream.read(65536);offset=stream.tell()
            skipped=begin>previous
            if skipped:pending=b''
            lines=(pending+data).split(b'\n');pending=lines.pop()[-256:]
            if skipped:lines=lines[1:]
            for line in lines:
                value=decode_progress(line.decode('ascii',errors='replace'))
                if value is not None and (last is None or value>=last) and value!=last:
                    try:callback(value);last=value
                    except Exception:return
        except (OSError,ValueError,TypeError):return
    return poll


def job_progress(pipeline,jid,cancelled):
    def update(value):
        if cancelled():return
        pipeline._patch(jid,install_stage='extract',install_progress=value,install_stage_progress=value,
                        install_progress_indeterminate=False,install_progress_source='private-setup-caption',
                        install_message=tr('Décompression · progression fournie par l’installeur', 'Unpacking · progress reported by the installer'))
    return update
