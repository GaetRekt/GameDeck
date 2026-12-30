"""Shared limits for Steam-like save synchronization."""
MAX_FILES = 20000
MAX_BYTES = 2 * 1024 ** 3
KEEP = 10

def runtime_limit(name, default):
    """Resolve legacy facade constants at call time (tests/extensions may monkeypatch them)."""
    import sys
    facade = sys.modules.get("gamedeck.core.save_sync")
    return getattr(facade, name, default) if facade is not None else default
