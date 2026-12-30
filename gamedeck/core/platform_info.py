"""Side-effect-free Linux platform detection for GameDeck diagnostics/UI policy."""
from __future__ import annotations

from pathlib import Path
from .i18n import tr


DEFAULT_OS_RELEASE = Path('/etc/os-release')
FALLBACK_OS_RELEASE = Path('/usr/lib/os-release')
FEDORA_ATOMIC_VARIANTS = {
    'silverblue', 'kinoite', 'sericea', 'onyx', 'sway-atomic', 'budgie-atomic',
}


def _read_os_release(path: Path = DEFAULT_OS_RELEASE) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        for raw in path.read_text(encoding='utf-8', errors='replace').splitlines():
            line = raw.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
                value = value[1:-1]
            out[key.strip()] = value
    except OSError:
        pass
    return out


def detect_platform(
    path: Path = DEFAULT_OS_RELEASE,
    fallback_path: Path = FALLBACK_OS_RELEASE,
    ostree_booted_path: Path = Path('/run/ostree-booted'),
) -> dict[str, object]:
    doc = _read_os_release(path)
    if not doc and Path(fallback_path) != Path(path):
        doc = _read_os_release(fallback_path)
    os_id = str(doc.get('ID') or '').lower()
    like = str(doc.get('ID_LIKE') or '').lower().split()
    variant = str(doc.get('VARIANT_ID') or '').lower()
    pretty = str(doc.get('PRETTY_NAME') or doc.get('NAME') or os_id or 'Linux')
    ostree_booted = Path(ostree_booted_path).exists()

    if os_id == 'steamos' or 'steamos' in like:
        family, immutable = 'steamos', True
    elif os_id == 'bazzite' or 'bazzite' in like:
        family, immutable = 'bazzite', True
    elif os_id == 'cachyos' or 'cachyos' in like:
        family, immutable = 'cachyos', False
    elif os_id in {'arch', 'archlinux'} or 'arch' in like:
        family, immutable = 'arch', False
    elif os_id == 'fedora' or 'fedora' in like:
        immutable = ostree_booted or variant in FEDORA_ATOMIC_VARIANTS
        family = 'fedora-atomic' if immutable else 'fedora'
    else:
        family, immutable = os_id or 'linux', ostree_booted

    if family == 'bazzite':
        hint = tr('Bazzite : préférer ujust, Flatpak, Homebrew ou un outil géré par le Catalogue. '
                  'Le layering rpm-ostree reste un dernier recours et le Catalogue ne le lance jamais automatiquement.',
                  'Bazzite: prefer ujust, Flatpak, Homebrew or a tool managed by the Catalog. '
                  'rpm-ostree layering stays a last resort and the Catalog never runs it automatically.')
    elif family == 'steamos':
        hint = tr('SteamOS : le Catalogue ne déverrouille pas le système et ne lance pas pacman automatiquement. '
                  'Préférer les outils gérés en espace utilisateur/Flatpak ; n’installer un paquet système à la main que si nécessaire.',
                  'SteamOS: the Catalog does not unlock the system and does not run pacman automatically. '
                  'Prefer tools managed in user space/Flatpak; install a system package by hand only if needed.')
    elif family in {'cachyos', 'arch'}:
        hint = tr('CachyOS / Arch : pour un composant réellement système, utiliser pacman depuis le mode Bureau, puis relancer le diagnostic. '
                  'GameDeck conserve ses propres outils dans l’espace utilisateur quand c’est possible.',
                  'CachyOS / Arch: for a truly system component, use pacman from Desktop mode, then run the check again. '
                  'GameDeck keeps its own tools in user space when it can.')
    elif family == 'fedora-atomic':
        hint = tr('Fedora Atomic : préférer Flatpak, Toolbx/Distrobox ou les outils gérés par le Catalogue. '
                  'Le layering rpm-ostree reste explicite et le Catalogue ne le lance jamais automatiquement.',
                  'Fedora Atomic: prefer Flatpak, Toolbx/Distrobox or the tools managed by the Catalog. '
                  'rpm-ostree layering stays explicit and the Catalog never runs it automatically.')
    elif family == 'fedora':
        hint = tr('Fedora : installer les composants système avec les outils de la distribution, puis relancer le diagnostic. '
                  'GameDeck ne lance pas de gestionnaire de paquets en root automatiquement.',
                  'Fedora: install system components with the distribution’s tools, then run the check again. '
                  'GameDeck never runs a package manager as root automatically.')
    else:
        hint = tr('Composant système : l’installer avec les outils de la distribution, puis relancer le diagnostic. '
                  'GameDeck ne modifie pas automatiquement le système hôte.',
                  'System component: install it with your distribution’s tools, then run the check again. '
                  'GameDeck does not change the host system automatically.')

    return {
        'id': os_id,
        'id_like': like,
        'variant_id': variant,
        'name': pretty,
        'family': family,
        'immutable_base': immutable,
        'ostree_booted': ostree_booted,
        # GameDeck intentionally avoids hidden host package-manager mutations.
        'host_package_mutation': False,
        'recommended_tooling': 'user-space',
        'system_install_hint': hint,
    }
