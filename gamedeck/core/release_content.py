"""Canonical release payload semantics (full game vs update-only).

GameDeck treats this as an installation-safety fact, not as a version label.
Structured provider metadata always wins. Text inference is intentionally
conservative because some providers (notably LinuxRuleZ) publish a *complete*
game again when they call a release an update.
"""
from __future__ import annotations

import re

_CONTENT_ALIASES = {
    'full': 'full', 'full-game': 'full', 'full_game': 'full', 'game': 'full',
    'complete': 'full', 'complete-game': 'full', 'base-game': 'full', 'bundle': 'full',
    'update': 'update', 'update-only': 'update', 'update_only': 'update',
    'patch': 'update', 'patch-only': 'update', 'patch_only': 'update',
    'delta': 'update', 'hotfix': 'update',
    'unknown': 'unknown', 'unspecified': 'unknown', 'metadata': 'unknown',
}


def normalize_content_kind(value):
    """Return ``full``, ``update`` or ``unknown`` for a structured value."""
    if isinstance(value, bool):
        return 'full' if value else 'unknown'
    text = str(value or '').strip().casefold().replace(' ', '-').replace('_', '-')
    return _CONTENT_ALIASES.get(text, 'unknown')


def extract_content_kind(raw, *metadata):
    """Infer payload semantics conservatively from structured metadata + title.

    Recognised structured aliases are intentionally broad because GameSourceHub
    plugins evolved independently. ``update_only`` / ``full_game`` booleans are
    also accepted. LinuxRuleZ is explicitly treated as full-game when a feed does
    not provide a stronger structured value: its "updates" are complete releases.
    """
    docs = [x for x in metadata if isinstance(x, dict)]

    for d in docs:
        for key in ('content_kind', 'package_kind', 'release_type', 'content_type', 'install_scope'):
            if d.get(key) not in (None, ''):
                kind = normalize_content_kind(d.get(key))
                if kind != 'unknown':
                    return kind
        if isinstance(d.get('update_only'), bool) and d.get('update_only'):
            return 'update'
        if isinstance(d.get('full_game'), bool) and d.get('full_game'):
            return 'full'
        if isinstance(d.get('is_full_game'), bool) and d.get('is_full_game'):
            return 'full'

    source_hint = ' '.join(str(d.get(k) or '') for d in docs for k in (
        'source', 'origin_source', 'source_name', 'provider_name', 'release_store'
    )).casefold()
    if 'linuxrulez' in source_hint or 'linux rulez' in source_hint:
        return 'full'

    text = str(raw or '')
    # Only explicit "only" / patch-only wording is safe across generic feeds.
    if re.search(r'(?i)(?:\bupdate[ -]?only\b|\bpatch[ -]?only\b|\bonly\s+(?:an?\s+)?update\b|\bonly\s+(?:a\s+)?patch\b)', text):
        return 'update'
    if re.search(r'(?i)(?:\bfull[ -]?game\b|\bcomplete[ -]?game\b|\bbase\s*game\s*included\b)', text):
        return 'full'
    return 'unknown'


def is_update_only(item):
    """Compatibility-safe predicate for provider/catalog rows."""
    if not isinstance(item, dict):
        return False
    kind = normalize_content_kind(item.get('content_kind'))
    if kind == 'unknown':
        kind = extract_content_kind(item.get('release_title') or item.get('title') or '', item)
    return kind == 'update'
