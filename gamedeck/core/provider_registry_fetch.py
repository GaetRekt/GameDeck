"""Signed registry configuration/fetch behavior."""
import hashlib
import re

from .ed25519_verify import verify as ed25519_verify
from .redaction import redact_text
from .i18n import tr


class ProviderRegistryFetchMixin:
    def configure(self, url, key_id, public_key_hex, enabled=True):
        url = str(url or '').strip()
        key_id = str(key_id or '').strip()
        public_key = str(public_key_hex or '').strip().lower()
        if url and not url.startswith('https://'):
            return {'ok': False, 'error': tr('Le registre doit utiliser HTTPS', 'The registry must use HTTPS')}
        if public_key and not re.fullmatch(r'[0-9a-f]{64}', public_key):
            return {'ok': False, 'error': tr('Clé Ed25519 invalide (32 octets hex)', 'Invalid Ed25519 key (32 hex bytes)')}
        old = self.config.load() or {}
        same = old.get('url') == url and old.get('public_key') == public_key
        self.config.save({
            'url': url, 'key_id': key_id, 'public_key': public_key, 'enabled': bool(enabled),
            'last_generated_at': old.get('last_generated_at', 0) if same else 0,
            'last_registry_sha256': old.get('last_registry_sha256', '') if same else '',
        })
        return {'ok': True, **self.status()}

    def status(self):
        config = self.config.load()
        state = self.state.load()
        return {
            'configured': bool(config.get('url') and config.get('public_key')),
            'enabled': bool(config.get('enabled')), 'url': config.get('url', ''),
            'key_id': config.get('key_id', ''), 'public_key': config.get('public_key', ''),
            'installed': list(state.values()) if isinstance(state, dict) else [],
        }

    def fetch(self):
        from . import provider_registry as facade

        config = self.config.load()
        if not config.get('enabled'):
            return {'ok': False, 'error': tr('Registre désactivé', 'Registry disabled')}
        if not config.get('url') or not config.get('public_key'):
            return {'ok': False, 'error': tr('Registre non configuré', 'Registry not configured')}
        try:
            doc, _ = facade.fetch_json(
                config['url'], headers={'User-Agent': 'GameDeck/2.2', 'Accept': 'application/json'},
                timeout=20, max_bytes=4 * 1024 * 1024,
            )
        except Exception as exc:
            return {'ok': False, 'error': redact_text(exc)}
        if not isinstance(doc, dict) or doc.get('schema') != 1 or not isinstance(doc.get('providers'), list):
            return {'ok': False, 'error': tr('Format de registre invalide', 'Invalid registry format')}
        signature = doc.get('signature') or {}
        if str(signature.get('key_id') or '') != str(config.get('key_id') or ''):
            return {'ok': False, 'error': tr('Identité de clé du registre inattendue', 'Unexpected registry key identity')}
        try:
            raw_signature = bytes.fromhex(str(signature.get('sig') or ''))
            public_key = bytes.fromhex(config['public_key'])
        except Exception:
            return {'ok': False, 'error': tr('Signature du registre invalide', 'Invalid registry signature')}
        if not ed25519_verify(public_key, self._canonical(doc), raw_signature):
            return {'ok': False, 'error': tr('Signature Ed25519 du registre invalide', 'Invalid Ed25519 registry signature')}

        generated = doc.get('generated_at')
        if generated is None:
            generated_n = None
        elif isinstance(generated, int) and not isinstance(generated, bool) and generated >= 0:
            generated_n = generated
        else:
            return {'ok': False, 'error': tr('generated_at du registre signé doit être un entier positif ou nul', 'generated_at of the signed registry must be a non-negative integer')}
        try:
            seen = int(config.get('last_generated_at') or 0)
        except (TypeError, ValueError):
            seen = 0
        body_sha = hashlib.sha256(self._canonical(doc)).hexdigest()
        seen_sha = str(config.get('last_registry_sha256') or '').lower()
        if generated_n is None:
            if seen or seen_sha:
                return {'ok': False, 'error': tr('Registre signé sans generated_at alors qu’une version horodatée a déjà été vue', 'Signed registry without generated_at while a timestamped version was already seen')}
        elif generated_n < seen:
            return {'ok': False, 'error': tr('Registre signé plus ancien que le dernier vu : rejeu refusé', 'Signed registry older than the last one seen: replay refused')}
        elif generated_n == seen and seen_sha and body_sha != seen_sha:
            return {'ok': False, 'error': tr('Registre signé différent avec le même generated_at : rejeu/équivoque refusé', 'Different signed registry with the same generated_at: replay/equivocation refused')}
        if generated_n is not None and (generated_n > seen or not seen_sha):
            def bump(data):
                if not isinstance(data, dict):
                    return
                current = int(data.get('last_generated_at') or 0)
                if generated_n >= current:
                    data['last_generated_at'] = generated_n
                    data['last_registry_sha256'] = body_sha
            self.config.mutate(bump)

        items = []
        for provider in doc['providers']:
            if not isinstance(provider, dict):
                continue
            pid = str(provider.get('id') or '')
            version = str(provider.get('version') or '')
            if not re.fullmatch(r'[A-Za-z0-9_.-]{2,64}', pid) or pid in {'.', '..'}:
                continue
            if not str(provider.get('url') or '').startswith('https://'):
                continue
            if not re.fullmatch(r'[0-9a-fA-F]{64}', str(provider.get('sha256') or '')):
                continue
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,79}', version) or '..' in version:
                continue
            capabilities = provider.get('capabilities') or []
            permissions = provider.get('permissions') or []
            if not isinstance(capabilities, list) or not all(isinstance(x, str) for x in capabilities):
                continue
            if not isinstance(permissions, list) or not all(isinstance(x, str) for x in permissions):
                continue
            compatible, reason = self._compatibility(provider)
            items.append({
                **provider, 'capabilities': capabilities[:32], 'permissions': permissions[:32],
                'gamedeck_min': str(provider.get('gamedeck_min') or ''),
                'gamedeck_max': str(provider.get('gamedeck_max') or ''),
                'compatible': compatible, 'compatibility_error': reason,
                'installed': self._installed_version(pid),
            })
        return {'ok': True, 'providers': items, 'generated_at': generated, 'key_id': signature.get('key_id')}

    def _installed_version(self, pid):
        state = self.state.load()
        return str((state.get(pid) or {}).get('version') or '') if isinstance(state, dict) else ''
