"""Verified managed qBittorrent binary acquisition."""
import hashlib
import os
import re
import tempfile
from .qbit_shared import MAX_BINARY, STATIC_BUILDS
from .i18n import tr


class QbitInstallBinaryMixin:
    @staticmethod
    def _github_release_digest(build):
        """Return the SHA-256 published by GitHub for this exact release asset.

        userdocs may rebuild an existing release tag when Qt/OpenSSL/Boost changes. A
        hard-coded digest can therefore become stale while the release/version remain
        legitimate. We keep the pinned digest as the first trust anchor and only accept
        a changed asset when GitHub's release API publishes a digest for the exact tag
        and exact asset name.
        """
        api=str(build.get('api') or '')
        asset_name=str(build.get('asset') or '')
        if not api.startswith('https://api.github.com/') or not asset_name:
            return ''
        from . import qbit_manager as _qbit_api
        doc,_=_qbit_api.fetch_json(api,headers={'User-Agent':'GameDeck/2.2','Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2026-03-10'},timeout=15,max_bytes=4*1024*1024)
        if not isinstance(doc,dict) or str(doc.get('tag_name') or '')!=str(build.get('release_tag') or ''):
            return ''
        for asset in doc.get('assets') or []:
            if not isinstance(asset,dict) or str(asset.get('name') or '')!=asset_name:
                continue
            digest=str(asset.get('digest') or '')
            if re.fullmatch(r'sha256:[0-9a-fA-F]{64}',digest):
                return digest.split(':',1)[1].lower()
        return ''

    def _download_static(self):
        build = STATIC_BUILDS.get(self._arch_key())
        if not build:
            raise RuntimeError(tr(f"Pas de binaire statique pour l'architecture {self._arch_key()} : installer qbittorrent-nox avec les outils de la distribution", f'No static binary for the {self._arch_key()} architecture: install qbittorrent-nox from your distribution'))
        self._ensure_dir(self.base, 0o700)
        # Download into a root-owned sticky temporary location. The user owns self.base,
        # so putting the verification temp there would allow an unlink/symlink race.
        fd, tmp = tempfile.mkstemp(prefix='gamedeck-qbittorrent-')
        h = hashlib.sha256()
        try:
            os.close(fd)
            def prog(n, total):
                self._set(progress=min(98, int(n * 98 / total)) if total else 1)
            from . import qbit_manager as _qbit_api
            meta = _qbit_api.download_https(
                build['url'], tmp,
                headers={'User-Agent': 'GameDeck/2.2'},
                timeout=180, max_bytes=MAX_BINARY, progress=prog
            )
            self._set(download_backend=meta.get('backend', ''))
            with open(tmp, 'rb') as inp:
                for chunk in iter(lambda: inp.read(1024 * 1024), b''):
                    h.update(chunk)
            got=h.hexdigest().lower();pinned=str(build.get('sha256') or '').lower();verified_by='pinned-sha256'
            if got != pinned:
                # Existing release assets can be rebuilt upstream. Never accept the new
                # bytes merely because the URL/version match: require GitHub's digest.
                published=self._github_release_digest(build)
                if not published or got != published:
                    raise RuntimeError(tr('qBittorrent téléchargé ne correspond pas à la version attendue : fichier refusé', 'The downloaded qBittorrent is not the expected version: file refused'))
                verified_by='github-release-digest'
                self._log('warning',f'asset amont reconstruit : digest GitHub vérifié ({got[:12]}…)')
            self._set(verified_by=verified_by,sha256=got)
            os.chmod(tmp, 0o700)
            if self.user:
                self.user.copy_file(tmp, self.managed_bin, 0o755)
            else:
                os.replace(tmp, self.managed_bin); tmp = None
                os.chmod(self.managed_bin, 0o755)
            actual = self._version(self.managed_bin)
            if actual != build['version']:
                try:
                    self.managed_bin.unlink()
                except OSError:
                    pass
                raise RuntimeError(tr(f"Version qBittorrent inattendue ({actual or 'inconnue'}), binaire rejeté", f"Unexpected qBittorrent version ({actual or 'unknown'}), binary rejected"))
        except BaseException:
            try:
                if tmp is not None: os.unlink(tmp)
            except OSError:
                pass
            raise
        finally:
            try:
                if tmp is not None: os.unlink(tmp)
            except OSError:
                pass
        return build['version']

