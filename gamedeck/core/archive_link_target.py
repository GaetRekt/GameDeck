"""Inspect an opaque 7-Zip symlink payload without creating the link on disk."""
import os,re,subprocess,tempfile
from .i18n import tr


def opaque_symbolic_link(entry):
    return bool(re.search(r'(?:^|[ _])l[rwxstST-]{9}(?:$|[ ])',str(entry.get('Attributes') or ''))
                and not any(entry.get(key) for key in ('Symbolic Link','Link')))


def validate_opaque_link(seven,archive,entry,runner=None,password=''):
    try:size=int(entry.get('Size') or 0)
    except (ValueError,TypeError):size=0
    if not 0<size<=4096:raise RuntimeError(tr('Cible de lien d’archive non vérifiable', 'Archive link target cannot be checked'))
    command=[seven,'x','-so','-spd',('-p'+password) if password else '-p','--',str(archive),entry['Path']]
    # Keep the bounded declared link payload out of memory even if the engine rejects it.
    with tempfile.TemporaryFile() as output:
        options=dict(stdout=output,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL,timeout=600)
        result=(runner(command,**options) if runner else subprocess.run(command,**options))
        output.flush()
        if result.returncode or os.fstat(output.fileno()).st_size!=size:raise RuntimeError(tr('Cible de lien d’archive non vérifiable', 'Archive link target cannot be checked'))
        output.seek(0)
        try:target=output.read(4097).decode('utf-8').replace('\\','/')
        except UnicodeError:raise RuntimeError(tr('Cible de lien d’archive invalide', 'Invalid archive link target')) from None
    if (not target or any(ord(c)<32 for c in target) or target.startswith('/')
            or re.match(r'^[A-Za-z]:',target) or '..' in target.split('/')):
        raise RuntimeError(tr('Lien d’archive hors destination refusé', 'Archive link pointing outside the destination refused'))
