"""Which GE-Proton publication is installed: the latest, or the newest of one generation.

A game whose
32-bit multiplayer fix stops with Proton 11 needs a Proton of generation 10 (see `proton_generation`), and the latest
GE-Proton is of generation 11. Read on GitHub: a hundred publications listed, the newest of generation 10
is GE-Proton10-34, and its archive is named `GE-Proton10-34.tar.gz` — the `-x86_64` suffix only exists since
generation 11 (`GE-Proton11-12-x86_64.tar.gz`).
"""
import re

LATEST = 'https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases/latest'
# Measured on a console: this build starts Terraria 1.4.5.3, Castle Crashers 3.0 and Duck Game,
# whose 32-bit fix stops with Proton 11 — and with GE-Proton10-34, the newest GE-Proton of generation 10, too.
MEASURED_UMU = ('Open-Wine-Components/umu-proton', 'UMU-Proton-10.0-4')
LISTED = 'https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases?per_page=100'
HEADERS = {'User-Agent': 'GameDeck/2.2', 'Accept': 'application/vnd.github+json'}


def release(fetch_json, generation=0):
    """The publication to install, as GitHub describes it; {} when there is none of that generation."""
    if not generation:
        doc, _ = fetch_json(LATEST, headers=HEADERS, timeout=20, max_bytes=4 * 1024 * 1024)
        return doc if isinstance(doc, dict) else {}
    rows, _ = fetch_json(LISTED, headers=HEADERS, timeout=30, max_bytes=8 * 1024 * 1024)
    tag = re.compile(rf'GE-Proton{int(generation)}-(\d{{1,4}})')
    found = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or row.get('draft') or row.get('prerelease'):
            continue
        named = tag.fullmatch(str(row.get('tag_name') or ''))
        if named:
            found.append((int(named.group(1)), row))
    return max(found, key=lambda pair: pair[0])[1] if found else {}


def pinned(fetch_json, repository, tag):
    """One named publication of another builder — the very build measured to start a game (see MEASURED_UMU)."""
    doc, _ = fetch_json(f'https://api.github.com/repos/{repository}/releases/tags/{tag}', headers=HEADERS, timeout=20, max_bytes=4 * 1024 * 1024)
    return doc if isinstance(doc, dict) and str(doc.get('tag_name') or '') == tag else {}


def archive_asset(assets, suffix, tag=''):
    """The archive of this machine among a publication's files: named with the architecture since GE-Proton 11,
    `<tag>.tar.gz` before and for UMU-Proton — and then for x86_64 only."""
    assets = [x for x in assets if isinstance(x, dict)] if isinstance(assets, list) else []
    named = next((x for x in assets if str(x.get('name') or '').endswith(suffix + '.tar.gz')), None)
    if named or suffix != '-x86_64':
        return named
    plain = re.compile(re.escape(tag) + r'\.tar\.gz' if tag else r'GE-Proton\d{1,2}-\d{1,4}\.tar\.gz')
    return next((x for x in assets if plain.fullmatch(str(x.get('name') or ''))), None)
