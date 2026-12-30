"""Locally reviewed Inno component policies, bound to the actual setup bytes.

Unknown installers retain their own defaults. Provider hints and task state never
provide arguments here. This policy selects game files, not runtime readiness.
"""
import hashlib
import os
import stat

MAX_SETUP_BYTES = 32 * 1024 * 1024
from .inno_component_profiles import PROFILES
from .i18n import tr


def component_policy(path):
    """Bounded, no-follow fingerprint; never trust a saved job's profile claim."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= MAX_SETUP_BYTES:
                return None
            data = stream.read(before.st_size + 1)
            after = os.fstat(stream.fileno())
            if len(data) != before.st_size or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                return None
        profile = PROFILES.get(hashlib.sha256(data).hexdigest())
        if profile:
            return dict(profile)
        # No reviewed bytes: at most a family, which only arms recognition of its own artwork.
        from .inno_family import family_policy
        return family_policy(data)
    except OSError:
        return None


def installer_arguments(game, logfile):
    from .inno_installer import inno_arguments
    policy = component_policy(game['executable'])
    if policy != game.get('inno_component_policy'):
        raise RuntimeError(tr('L’installeur a changé depuis la préparation ; relancer l’analyse', 'The installer changed since it was prepared; run the analysis again'))
    args = inno_arguments(game['install_dir'], logfile)
    if policy and policy.get('components'):
        args.append('/COMPONENTS=' + policy['components'])
    return args
