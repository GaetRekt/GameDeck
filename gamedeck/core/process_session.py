"""Bounded execution of a child that leads its own session."""
import os
import signal
import subprocess


def run_session_bounded(cmd, timeout, **kwargs):
    """``subprocess.run`` in a new session; on timeout the *whole* session is stopped.

    ``subprocess.run(timeout=…)`` only kills its direct child.  For a Windows prerequisite
    that child is the Proton/Wine wrapper: the hung installer and its Wine processes kept
    running (and holding the prefix) after GameDeck reported the timeout.  The child
    leads its own session, so its whole process group is signalled (TERM, then KILL).
    """
    proc = subprocess.Popen(cmd, start_new_session=True, **kwargs)
    try:
        return subprocess.CompletedProcess(cmd, proc.wait(timeout=timeout))
    except subprocess.TimeoutExpired:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except (ProcessLookupError, PermissionError, OSError):
                pass
            try:
                proc.wait(timeout=5)
                break
            except subprocess.TimeoutExpired:
                continue
        raise


__all__ = ['run_session_bounded']
