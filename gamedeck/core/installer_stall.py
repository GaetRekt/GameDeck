"""Tell the user when a silent installer has stopped working.

An unreviewed repack can wait for a key or a click behind ``/VERYSILENT`` (A DODI splash held "installing" for 18 minutes without a word).
No progress is invented: only measured disk inactivity of the owned process tree.
"""
import time
from .i18n import tr

STALL_AFTER_S = 240.0
STALL_MESSAGE = ('L’installateur ne lit ni n’écrit plus rien depuis plusieurs minutes : il attend peut-être une action '
                 'que GameDeck ne sait pas encore faire pour ce repack. Il est possible de patienter, ou d’annuler et de choisir une autre version.')
RESUMED_MESSAGE = 'Installation en cours · l’installateur travaille de nouveau'
STALL_MESSAGE_EN = ('The installer has read and written nothing for several minutes: it may be waiting for an action '
                    'GameDeck cannot do yet for this repack. You can wait, or cancel and choose another version.')
RESUMED_MESSAGE_EN = 'Installing · the installer is working again'


class StallWatch:
    def __init__(self, threshold=STALL_AFTER_S, clock=time.monotonic):
        self.threshold, self.clock, self.quiet_since, self.stalled = threshold, clock, None, False

    def update(self, sample):
        """Return 'stalled', 'resumed' or '' for one activity sample."""
        if not isinstance(sample, dict) or not sample.get('available') or sample.get('truncated'):
            return ''
        busy = any(int(sample.get(key) or 0) > 0 for key in ('read_bytes', 'write_bytes'))
        if busy:
            self.quiet_since = None
            if self.stalled:
                self.stalled = False
                return 'resumed'
            return ''
        now = self.clock()
        if self.quiet_since is None:
            self.quiet_since = now
        if not self.stalled and now - self.quiet_since >= self.threshold:
            self.stalled = True
            return 'stalled'
        return ''


def stall_fields(run, sample):
    """Job fields for one heartbeat: the measured activity, plus a message on a state change."""
    fields = {'install_activity': sample}
    change = run.setdefault('stall', StallWatch()).update(sample)
    if change:
        fields.update(install_stalled=change == 'stalled', install_message=tr(STALL_MESSAGE, STALL_MESSAGE_EN) if change == 'stalled' else tr(RESUMED_MESSAGE, RESUMED_MESSAGE_EN))
    return fields
