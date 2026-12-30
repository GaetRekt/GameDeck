"""An unattended request must never open an unsupported interactive wizard."""
from .inno_components import component_policy


def automatic_installer_supported(selected, info, update):
    return bool(info and info.get('silent_supported') and not update
                and (component_policy(selected) or {}).get('private_startup_gate') in (None,'','dodi-up-v1'))
