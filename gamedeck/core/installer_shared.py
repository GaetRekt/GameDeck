SKIP_NAMES = ('unins', 'uninstall', 'redist', 'vc_redist', 'vcredist', 'dxsetup', 'directx', 'crashpad', 'crashhandler',
              'unitycrashhandler', 'setup.exe', 'dotnet', 'physx', 'oalinst', 'ue4prereq',
              'texmod', 'reshade')   # « TexMod/Texmod.exe » was NFS Underground 2's program
SCRIPT_EXT = {'.exe', '.appimage', '.sh', '.run', '.x86_64', '.x86'}
# By whole words — « Dispatch » held « patch », « Observer » « server », « Crash
# Bandicoot » « crash ». The installer's sort asks start_menu_links.tool_program (the words of the name, « REDprelauncher »
# too); this pattern stays for older readers, its words whole.
HELPER_EXE_RE = (r'(?<![a-z0-9])(update|updater|patch|patcher|crash ?(?:handler|reporter|report)|crashhandler\d*|crashreporter|report|'
                 r'config|settings|setup|install|prelaunch|prelauncher|\w*prelauncher|launcherhelper|benchmark|dedicated|'
                 r'server|dedicatedserver|\w*updater|editor|modtool|cefprocess|helper|notification|anticheat|easyanticheat|battleye|vc_redist|'
                 r'dxwebsetup|dxweb|redist|unitycrashhandler\d*)(?![a-z])')
MAX_SCAN = 8000
