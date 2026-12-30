import platform

from .runners import RunnerManager, find_executable

TOOLS = [
    ("steam", "Steam", ("steam",)),
    ("gamescope", "Gamescope", ("gamescope",)),
    ("aria2c", "aria2c", ("aria2c",)),
    ("wine", "Wine", ("wine",)),
    ("lutris", "Lutris", ("lutris",)),
    ("flatpak", "Flatpak", ("flatpak",)),
    ("qbittorrent", "qBittorrent", ("qbittorrent-nox", "qbittorrent")),
]


class FirstRun:
    def __init__(self, app=None):
        self.app = app

    def _home(self):
        return getattr(self.app, 'home', None) if self.app else None

    def _find_any(self, binaries):
        home = self._home()
        for binary in binaries:
            path = find_executable(binary, home)
            if path:
                return path
        return None

    def run(self):
        tools = []
        for tid, label, binaries in TOOLS:
            path = self._find_any(binaries)
            managed = False
            if tid == 'aria2c' and self.app and getattr(self.app, 'aria2_manager', None):
                try:
                    st = self.app.aria2_manager.status() or {}
                    path = path or st.get('binary')
                    managed = st.get('source') == 'managed'
                except Exception:
                    # A broken optional manager must not make the complete first-run
                    # diagnostic disappear; the tool simply stays unavailable here.
                    pass
            if tid == 'qbittorrent' and self.app and getattr(self.app, 'qbit_manager', None):
                try:
                    st = self.app.qbit_manager.status() or {}
                    path = path or st.get('binary') or st.get('managed_binary')
                    managed = bool(st.get('managed'))
                except Exception:
                    pass
            tools.append({"id": tid, "label": label, "available": bool(path), "path": path or "", "managed": managed})

        compat = getattr(self.app, 'compat', None) if self.app else None
        runners = getattr(self.app, 'runners', None) if self.app else None
        if not isinstance(runners, RunnerManager):
            runners = RunnerManager(self._home(), compat)
        recommended = runners.recommended(compat)
        return {
            "platform": platform.platform(),
            "tools": tools,
            "recommended_runner": recommended,
            "checks": {x["id"]: x["available"] for x in tools},
            "missing": [x["id"] for x in tools if not x["available"]],
        }
