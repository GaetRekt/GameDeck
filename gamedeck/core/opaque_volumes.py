"""RAR volumes saved under names that are not volume names.

Sons of the Forest (Online-Fix, three RAR volumes on PixelDrain, 12 315 890 502 bytes): the volumes were saved under
their PixelDrain ids. 7-Zip opens the first and looks for the next one by name (« …part2.rar »): it found none, and the
installation stopped with the bytes intact. Hard links named ``gamedeck-volumes.partN.rar``, in the order the volumes
were downloaded, let 7-Zip follow them (checked it by hand: listing 0, volumes 3).

The links are made only when every downloaded file of the job is a RAR file and none has an archive name; they take no
space, are made beside the files and removed after the extraction, whatever happens. The downloaded files themselves
are never renamed: the job keeps finding them.
"""
import os
import re
from pathlib import Path

from .archive_signature import archive_format

ARCHIVE_NAME = re.compile(r'\.(?:rar|zip|7z|r\d{2,3}|z\d{2,3}|\d{3}|iso|tar|gz|xz|zst)$', re.I)
STEM = 'gamedeck-volumes'


def aliases(job, selected):
    """``(archive to open, links made)``: the first link and every link, or ``(selected, [])`` when nothing applies."""
    names = [str(name) for name in (job or {}).get('part_files') or [] if isinstance(name, str)]
    selected = Path(str(selected))
    if len(names) < 2 or selected.name not in names or any(ARCHIVE_NAME.search(name) for name in names):
        return selected, []
    paths = [selected.parent / name for name in names]
    if not all(path.is_file() and not path.is_symlink() and archive_format(str(path)) == 'rar' for path in paths):
        return selected, []
    width, links = len(str(len(paths))), []
    try:
        for index, path in enumerate(paths, 1):
            link = selected.parent / f'{STEM}.part{index:0{width}d}.rar'
            if link.is_symlink() or link.exists():
                link.unlink()
            os.link(path, link)
            links.append(link)
    except OSError:
        remove(links)
        return selected, []
    return links[0], links


def remove(links):
    for link in links or ():
        try:
            Path(link).unlink()
        except OSError:
            pass


def extracted(pipeline, job, selected, extract):
    """Runs ``extract(archive)`` on the first link when the job's volumes need names, else on ``selected``."""
    archive, links = aliases(job, selected)
    if links:
        pipeline._trace_install(job.get('id'), 'archive-volume-aliases', 'Volumes RAR nommés pour 7-Zip', archive=str(archive), volumes=len(links))
    try:
        return extract(str(archive) if links else selected)
    finally:
        remove(links)
