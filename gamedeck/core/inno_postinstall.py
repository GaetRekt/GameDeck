"""Close a known post-install check only after all pinned payload hashes pass."""
import hashlib
import json
import os
from pathlib import Path
import signal
import time

from .inno_components import component_policy
from .inno_manifest_verify import FAMILY_MANIFEST_MAX, ManifestVerifier, read_small
from .inno_postinstall_process import owned_verifiers, process_row
from .runtime_metrics import observed
from .i18n import tr


FAMILY_VERIFIER = 'quicksfv-md5-family-v1'


class VerifiedPostInstall:
    def __init__(self, game, proc, uid, profile, cancelled, progress):
        self.proc, self.uid, self.profile = proc, uid, profile
        self.cancelled, self.progress = cancelled, progress or (lambda *_: None)
        self.prefix = Path(game['prefix']) / 'pfx' if game['runner'] == 'proton' else Path(game['prefix'])
        self.last, self.signalled, self.verifier = 0, False, None
        self.foreign = tuple(game.get('foreign_languages') or ())  # Codes of the languages deliberately left out of a selective repack.
        self.fd = os.open(game['install_dir'], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            if os.fstat(self.fd).st_uid != uid:raise ValueError(tr('Installation non détenue par l’utilisateur cible', 'Installation not owned by the target user'))
            marker = json.loads(read_small(self.fd, '.gamedeck-inno-job.json', uid, 4096))
            if marker != {'schema':1, 'job_id':game['installer_job_id']}:raise ValueError(tr('Installation non liée à cet essai', 'Installation not tied to this attempt'))
        except Exception:
            self.close();raise

    @observed('install.postinstall_verification')
    def tick(self):
        now = time.monotonic()
        if self.signalled or self.cancelled() or now-self.last < 3:return
        self.last = now
        targets = owned_verifiers(self.proc, self.uid, self.prefix)
        if not targets:return
        family = self.profile.get('postinstall_verifier') == FAMILY_VERIFIER
        exe = read_small(self.fd, '_Redist/QuickSFV.EXE', self.uid, 1024**2)
        if not family and hashlib.sha256(exe).hexdigest() != self.profile['verifier_sha256']:
            raise ValueError(tr('Vérificateur différent du profil relu', 'Verifier differs from the reviewed profile'))
        if self.verifier is None:
            raw = read_small(self.fd, '_Redist/fitgirl.md5', self.uid, FAMILY_MANIFEST_MAX if family else 1024**2)
            # Unreviewed family setup: GameDeck still hashes every listed file itself before closing the window.
            self.verifier = (ManifestVerifier(raw, hashlib.sha256(raw).hexdigest(), None, budget=256 * 1024**3, comments=True) if family
                             else ManifestVerifier(raw, self.profile['manifest_sha256'], self.profile['manifest_files'],
                                                   (self.profile.get('manifest_ignored_line_sha256'),)))
        if not self.verifier.verify(self.fd, self.uid, self.cancelled, self.progress, self.foreign):return
        if self.cancelled() or self.proc.poll() is not None:return
        sent = False
        for row in targets:
            # Recheck process identity/ownership/prefix after the potentially long file scan.
            if row not in owned_verifiers(self.proc, self.uid, self.prefix) or process_row(row['pid']) != row:continue
            try:os.kill(row['pid'], signal.SIGTERM);sent = True
            except ProcessLookupError:continue
        self.signalled = sent  # no retry loop, no SIGKILL and no success inferred from this signal

    def close(self):
        if self.fd is not None:os.close(self.fd);self.fd = None


def completion_monitor(game, proc, uid, cancelled, progress=None):
    profile = component_policy(game['executable'])
    if not profile or profile.get('postinstall_verifier') not in ('quicksfv-md5-v1', FAMILY_VERIFIER):return None
    if game.get('runner') not in {'wine', 'proton', 'umu'}:return None
    return VerifiedPostInstall(game, proc, uid, profile, cancelled, progress)
