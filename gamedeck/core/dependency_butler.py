"""Transactional rootless installation of itch.io butler."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from .i18n import tr


class DependencyButlerMixin:
    def _install_butler(self):
        if platform.machine().lower() not in {'x86_64', 'amd64'}:
            return {'ok': False, 'error': tr('Butler géré actuellement limité à linux-amd64', 'Managed butler currently limited to linux-amd64')}

        dst = self.tools / 'butler'
        backup = self.tools / 'butler.backup'
        staging = self.tools / 'butler.new'
        had_old = dst.exists()
        tmp = Path(tempfile.mkdtemp(prefix='gamedeck-butler-'))
        arc, extracted, link = tmp / 'butler.zip', tmp / 'ex', self.bin / 'butler'
        old_target = ''
        try:
            try:
                old_target = str(link.resolve()) if link.exists() or link.is_symlink() else ''
            except OSError:
                old_target = ''
            self._download_https(
                'https://broth.itch.zone/butler/linux-amd64/LATEST/archive/default',
                arc,
                headers={'User-Agent': 'GameDeck/2.2'},
                timeout=60,
                max_bytes=128 * 1024 * 1024,
            )
            with zipfile.ZipFile(arc) as archive:
                self._safe_zip(archive, extracted)
            binary = next((p for p in extracted.rglob('butler') if p.is_file()), None)
            if not binary:
                raise RuntimeError(tr('Binaire butler absent de l’archive officielle', 'butler binary missing from the official archive'))

            shutil.rmtree(staging, ignore_errors=True)
            shutil.copytree(extracted, staging)
            candidate = next((p for p in staging.rglob('butler') if p.is_file()), None)
            if not candidate:
                raise RuntimeError(tr('Installation butler incomplète', 'Incomplete butler install'))
            candidate.chmod(candidate.stat().st_mode | 0o111)
            run = self.user.run if self.user else subprocess.run
            probe = run([str(candidate), 'version'], capture_output=True, text=True, timeout=15)
            if probe.returncode:
                raise RuntimeError((probe.stderr or probe.stdout or tr('butler ne démarre pas', 'butler does not start'))[-1200:])

            shutil.rmtree(backup, ignore_errors=True)
            if dst.exists():
                os.replace(dst, backup)
            os.replace(staging, dst)
            installed = next((p for p in dst.rglob('butler') if p.is_file()), None)
            if not installed:
                raise RuntimeError(tr('Binaire butler absent après commit', 'butler binary missing after commit'))
            if self.user:
                self.user.ensure_dir(self.bin)
            else:
                self.bin.mkdir(parents=True, exist_ok=True)
            link.unlink(missing_ok=True)
            link.symlink_to(installed)
            if self.user:
                self.user.own(dst, recursive=True)
                self.user.own(self.bin)
                self.user.own(link)
            shutil.rmtree(backup, ignore_errors=True)
            version = (probe.stdout or probe.stderr or '').strip().splitlines()[0][:160]
            return {'ok': True, 'path': str(installed), 'version': version}
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            if backup.exists():
                shutil.rmtree(dst, ignore_errors=True)
                os.replace(backup, dst)
            elif not had_old:
                shutil.rmtree(dst, ignore_errors=True)
            try:
                link.unlink(missing_ok=True)
                if old_target and Path(old_target).is_file():
                    link.symlink_to(old_target)
            except OSError:
                pass
            raise
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
