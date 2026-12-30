"""Transport predicate for already backend-resolved download variants."""
def is_resolved_variant(item):
    """True only when a provider variant already carries an installable transport.

    Some legacy providers expose variants as lightweight IDs and require resolve(id)
    afterwards. GameSourceHub method variants already contain magnet/URL/parts and can
    safely skip that second lookup.
    """
    if not isinstance(item,dict):return False
    if str(item.get('uri') or item.get('url') or '').strip():return True
    return bool(item.get('parts'))
