"""Language of the messages the backend writes for the screen (step 6).

The interface follows the language of Steam (`src/core/i18n.ts`) and tells the backend at load (`set_ui_language`).
Until it does — the backend starts before the interface, and the tests never call it — messages stay in French, the
language they were written in. The choice is kept in the plugin's settings folder, so that a job finishing after a
restart of Decky, before the interface is back, speaks the language last seen.

Only what reaches the screen goes through `tr`: logs, history records and values another part of GameDeck compares
stay as they are. A message stored with a job keeps the language it was written in: `shown` gives it in the current
language when it is sent to the screen, from the pairs `tr` has seen and those of `i18n_known_text`.
"""
import os
import re
import threading
from pathlib import Path

_FILE = 'ui-language'
_state = {'lang': None}


def _path():
    folder = os.environ.get('DECKY_PLUGIN_SETTINGS_DIR', '')
    return Path(folder) / _FILE if folder else None


def _normal(code):
    return 'fr' if str(code or 'fr').strip().lower().startswith('fr') else 'en'


def language():
    """'fr' or 'en'."""
    if _state['lang'] is None:
        lang = 'fr'
        path = _path()
        try:
            if path and path.is_file(): lang = _normal(path.read_text(encoding='utf-8')[:16])
        except OSError: pass
        _state['lang'] = lang
    return _state['lang']


def set_language(code):
    """Sets the language from Steam's locale (« fr-FR », « french », « en-US »…); returns 'fr' or 'en'."""
    lang = _normal(code)
    changed = lang != _state['lang']
    _state['lang'] = lang
    path = _path()
    if changed and path:
        try: path.write_text(lang, encoding='utf-8')
        except OSError: pass
    return lang


def is_french():
    return language() == 'fr'


def tr(fr, en):
    """The French text, or its English one: `tr('Jeu introuvable', 'Game not found')`."""
    _learn(fr, en)
    return fr if language() == 'fr' else en


# What a job, a transfer or the history keeps stays in the language it was written in; the
# screen gets it in the current one. Pairs are kept with their digits free (« volume 3/9 » stands for every volume), in a
# bounded registry: the oldest learnt pairs go first, the known ones (`i18n_known_text`) stay.
_DIGITS = re.compile(r'\d+')
_CODE = re.compile(r'^[a-z0-9][A-Za-z0-9_.:/-]*$')   # « stalledDL », « cancelled »: values the screen compares
_SEP = ' · '
_LIMIT, _MAX_TEXT = 3000, 300
_pairs = {'en': {}, 'fr': {}}   # target language → {pattern in the other language: pattern in the target}
_known = {'en': {}, 'fr': {}}
_lock = threading.Lock()
_loaded = []


def _pattern(text):
    return _DIGITS.sub('\x01', text)


def _put(store, fr, en):
    pf, pe = _pattern(fr), _pattern(en)
    if pf == pe or pf.count('\x01') != pe.count('\x01'): return
    store['en'][pf] = pe; store['fr'][pe] = pf


def _learn(fr, en, store=None):
    if not (isinstance(fr, str) and isinstance(en, str)) or fr == en or not fr or not en: return
    if len(fr) > _MAX_TEXT or len(en) > _MAX_TEXT: return
    with _lock:
        target = store if store is not None else _pairs
        _put(target, fr, en)
        parts_fr, parts_en = fr.split(_SEP), en.split(_SEP)
        if len(parts_fr) > 1 and len(parts_fr) == len(parts_en):
            for a, b in zip(parts_fr, parts_en): _put(target, a.strip(), b.strip())
        if store is None and len(_pairs['en']) > _LIMIT:
            for lang in ('en', 'fr'):
                for key in list(_pairs[lang])[:len(_pairs[lang]) - _LIMIT + 500]: del _pairs[lang][key]


def _load_known():
    if _loaded: return
    from .i18n_known_text import PAIRS, constant_pairs
    for fr, en in (*PAIRS, *constant_pairs()): _learn(fr, en, _known)
    from .inno_policy_text import _EN as POLICY   # The stored line of an installer policy (installer_component_policy.message)
    for fr, en in POLICY.items(): _learn(fr, en, _known)
    _loaded.append(True)


def _swap(text, lang):
    """`text` in `lang` when it is a whole known message, else None."""
    key = _pattern(text.strip())
    other = 'fr' if lang == 'en' else 'en'
    if key in _known[other] or key in _pairs[other]: return None   # already a known message of `lang`
    found = _known[lang].get(key) or _pairs[lang].get(key)
    if found is None: return None
    digits = iter(_DIGITS.findall(text))
    return re.sub('\x01', lambda _m: next(digits, ''), found)


def shown(text):
    """A stored message in the language of the screen: `shown('Installation terminée')` → 'Install complete' in English.
    An unknown message, a value compared by the frontend (« cancelled », « stalledDL ») and the French of a French
    screen come back unchanged."""
    if not isinstance(text, str) or not text.strip() or _CODE.match(text) or len(text) > 2000: return text
    try:
        _load_known()
    except Exception:
        return text
    lang = language()
    whole = _swap(text, lang)
    if whole is not None: return whole
    out = text
    if _SEP in text:
        parts = text.split(_SEP)
        swapped = [_swap(p, lang) if p.strip() else None for p in parts]
        if any(x is not None for x in swapped):
            out = _SEP.join(x if x is not None else p for p, x in zip(parts, swapped))
    from .i18n_known_text import FRAGMENTS
    for fr, en in FRAGMENTS:
        old, new = (fr, en) if lang == 'en' else (en, fr)
        if old in out: out = out.replace(old, new)
    return out


SHOWN_FIELDS = frozenset(('message', 'error', 'install_message', 'detail', 'state', 'last_error', 'warning'))


def shown_rows(value, depth=0):
    """`value` (a job, a feed, a history page) with its message fields given by `shown`; the stored rows are never
    changed: a row that changes is a copy."""
    if depth > 6: return value
    if isinstance(value, list):
        rows = [shown_rows(v, depth + 1) for v in value]
        return rows if any(a is not b for a, b in zip(rows, value)) else value
    if not isinstance(value, dict): return value
    out = None
    for key, item in value.items():
        new = shown(item) if key in SHOWN_FIELDS and isinstance(item, str) else (shown_rows(item, depth + 1) if isinstance(item, (dict, list)) else item)
        if new is not item:
            if out is None: out = dict(value)
            out[key] = new
    return value if out is None else out


def reset_for_tests(lang=None):
    _state['lang'] = lang
