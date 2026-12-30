"""Payload platform evidence is distinct from a canonical game's catalogue platforms."""
def apply_payload_platforms(row, document):
    for key in ('releaseMetadata', 'versionInfo'):
        block = document.get(key)
        if not isinstance(block, dict) or 'platforms' not in block:
            continue
        # An explicit unknown/empty payload declaration must not inherit IGDB platforms.
        values = block['platforms']
        names, seen = [], set()
        for value in values[:128] if isinstance(values, list) else []:
            if not isinstance(value, str):continue
            name = value.strip()[:64]
            if not name or any(ord(c) < 32 or ord(c) == 127 for c in name):continue
            if name.casefold() in seen:continue
            names.append(name);seen.add(name.casefold())
            if len(names) == 16:break
        row['platforms'] = names
        row['payload_platforms'] = list(names) # Explicit release evidence, never canonical game platforms.
        break
    return row
