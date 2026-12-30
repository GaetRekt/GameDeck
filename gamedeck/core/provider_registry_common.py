"""Validation/canonicalization shared by the signed provider registry."""
import json
import re
from gamedeck_update import semver_key

from .. import __version__ as GAMEDECK_VERSION
from .i18n import tr


class ProviderRegistryCommonMixin:
    @staticmethod
    def _version_key(value):
        text = str(value or '').strip().lower()
        if not re.fullmatch(r'\d+\.\d+\.\d+(?:-rc\d+(?:-dev\.\d+)?)?',text):return None
        return semver_key(text)

    @classmethod
    def _compatibility(cls, item):
        current = cls._version_key(GAMEDECK_VERSION)
        if current is None:return False, tr('Version du Catalogue non reconnue ; compatibilité non vérifiable', 'Catalog version not recognised; compatibility cannot be checked')
        minimum = str(item.get('gamedeck_min') or '').strip()
        maximum = str(item.get('gamedeck_max') or '').strip()
        key_min = cls._version_key(minimum) if minimum else None
        key_max = cls._version_key(maximum) if maximum else None
        if minimum and key_min is None:
            return False, tr(f'Contrainte gamedeck_min invalide : {minimum}', f'Invalid gamedeck_min constraint: {minimum}')
        if maximum and key_max is None:
            return False, tr(f'Contrainte gamedeck_max invalide : {maximum}', f'Invalid gamedeck_max constraint: {maximum}')
        if current and key_min and current < key_min:
            return False, tr(f'Requiert la version du plugin ≥ {minimum}', f'Needs the plugin’s version ≥ {minimum}')
        if current and key_max and current > key_max:
            return False, tr(f'Requiert la version du plugin ≤ {maximum}', f'Needs the plugin’s version ≤ {maximum}')
        return True, ''

    @staticmethod
    def _canonical(doc):
        body = {key: value for key, value in doc.items() if key != 'signature'}
        return json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8','backslashreplace')
