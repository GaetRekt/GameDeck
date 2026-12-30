#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
test -f "$ROOT/dist/index.js" || { echo "ERROR: dist/index.js missing. Run pnpm build first."; exit 1; }
# Options: --no-restart     keep Decky running (reload it yourself)
#          --install-decky  run the official Decky Loader installer when Decky is absent
RESTART=1; INSTALL_DECKY=0
for arg in "$@"; do case "$arg" in --no-restart) RESTART=0 ;; --install-decky) INSTALL_DECKY=1 ;; *) echo "Unknown option: $arg"; exit 2 ;; esac; done

TARGET_USER="${SUDO_USER:-${USER:-$(id -un)}}"
TARGET_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
test -n "$TARGET_HOME" || { echo "ERROR: cannot resolve home for $TARGET_USER"; exit 1; }
DEST="$TARGET_HOME/homebrew/plugins/GameDeck"
DECKY_UNIT_PRESENT=0
if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files plugin_loader.service >/dev/null 2>&1 \
   && systemctl list-unit-files plugin_loader.service | grep -q plugin_loader; then DECKY_UNIT_PRESENT=1; fi

if [ "$(id -u)" -ne 0 ]; then
  echo "ERROR: Decky plugin deployment on this host requires root copy permissions."
  echo "Run: sudo bash scripts/install.sh"
  exit 1
fi

# When plugin.json carries the "root" flag, the backend runs as root. Code and
# Decky state (which holds the Ed25519 trust file) must then be root-owned and not writable by
# the user, so no user process (a game, a mod) can rewrite root-executed code. Game data in the
# user's home stays user-owned. Without the flag, the plugin is deployed in user mode.
ROOT_FLAG="$(python3 -c 'import json,sys; print("1" if "root" in (json.load(open(sys.argv[1])).get("flags") or []) else "")' "$ROOT/plugin.json" 2>/dev/null || true)"

# Decky Loader detection (idempotent). The official installer only runs on request.
if [ ! -d "$TARGET_HOME/homebrew/services" ] && [ "$DECKY_UNIT_PRESENT" -eq 0 ]; then
  if [ "$INSTALL_DECKY" -eq 1 ]; then
    echo "Decky Loader absent: running the official installer (SteamDeckHomebrew/decky-installer)…"
    curl -fsSL https://github.com/SteamDeckHomebrew/decky-installer/releases/latest/download/install_release.sh | sh
  else
    echo "WARNING: Decky Loader not detected (no ~/homebrew/services, no plugin_loader.service)."
    echo "         Install it first, or re-run with --install-decky to use the official installer."
  fi
fi

# The previous build is kept so that a broken install rolls back automatically.
BACKUP=""
if [ -f "$DEST/plugin.json" ]; then
  BACKUP="$TARGET_HOME/homebrew/plugins/.GameDeck-previous"
  rm -rf "$BACKUP"; cp -a "$DEST" "$BACKUP"
  echo "Previous build saved: $BACKUP"
fi
rollback() {
  echo "ERROR: $1"
  if [ -n "$BACKUP" ] && [ -d "$BACKUP" ]; then
    rm -rf "$DEST"; cp -a "$BACKUP" "$DEST"; echo "Rolled back to the previous GameDeck build."
  fi
  exit 1
}

echo "Installing GameDeck for $TARGET_USER -> $DEST"
if [ -n "$ROOT_FLAG" ]; then
  install -d "$DEST"
else
  install -d -o "$TARGET_USER" -g "$TARGET_USER" "$DEST"
fi
# Ship only runtime files (no node_modules, tests, sources or VCS data).
rsync -a --delete \
  --exclude '__pycache__/' --exclude '*.pyc' --exclude '*.map' --filter 'P .gd-update/' \
  --include 'main.py' --include 'gamedeck_update.py' --include 'gamedeck_launch.py' --include 'plugin.json' --include 'package.json' --include 'LICENSE' --include 'README.md' \
  --include 'dist/***' --include 'gamedeck/***' --include 'THIRD_PARTY_NOTICES.md' \
  --exclude '*' \
  "$ROOT/" "$DEST/"
# Excluded caches are not removed by rsync --delete; remove them explicitly so an old
# Python bytecode tree can never survive a backend upgrade.
find "$DEST" -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
find "$DEST" -type f -name '*.pyc' -delete 2>/dev/null || true
if [ -n "$ROOT_FLAG" ]; then
  chown -R root:root "$DEST"
  chmod -R go-w "$DEST"
else
  chown -R "$TARGET_USER:$TARGET_USER" "$DEST"
fi

# Backend state directories (settings holds plugin-update.json with the Ed25519 public key).
for d in settings data logs; do
  if [ -n "$ROOT_FLAG" ]; then
    install -d "$TARGET_HOME/homebrew/$d/GameDeck"
    chown -R root:root "$TARGET_HOME/homebrew/$d/GameDeck"
    chmod -R go-w "$TARGET_HOME/homebrew/$d/GameDeck"
  else
    install -d -o "$TARGET_USER" -g "$TARGET_USER" "$TARGET_HOME/homebrew/$d/GameDeck"
  fi
done

# Game data and user state always belong to the user (installs land in the user's home).
# In user mode, also hand back state dirs that an older root install may have left behind.
USER_OWNED=("$TARGET_HOME/Games/GameDeck" "$TARGET_HOME/.local/share/gamedeck" "$TARGET_HOME/.local/state/gamedeck")
if [ -z "$ROOT_FLAG" ]; then
  USER_OWNED+=("$TARGET_HOME/homebrew/settings/GameDeck" "$TARGET_HOME/homebrew/data/GameDeck" "$TARGET_HOME/homebrew/logs/GameDeck")
fi
for d in "${USER_OWNED[@]}"; do
  if [ -e "$d" ]; then chown -R "$TARGET_USER:$TARGET_USER" "$d"; fi
done
find "$TARGET_HOME/.local/share/applications" -maxdepth 1 -name 'gamedeck-*.desktop' \
  -exec chown "$TARGET_USER:$TARGET_USER" {} + 2>/dev/null || true

# Deployment sanity: frontend, plugin manifest and backend must all come from this tree.
MANIFEST_VERSION="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$DEST/plugin.json")"
BACKEND_VERSION="$(grep -Eo 'BACKEND_VERSION = "[^"]+"' "$DEST/main.py" | head -1 | cut -d'"' -f2 || true)"
if [ -z "$BACKEND_VERSION" ]; then
  BACKEND_VERSION="$(grep -Eo 'VERSION = "[^"]+"' "$DEST/gamedeck/app.py" | head -1 | cut -d'"' -f2 || true)"
fi
python3 -m compileall -q "$DEST/main.py" "$DEST/gamedeck_launch.py" "$DEST/gamedeck" || rollback "backend does not compile"
find "$DEST" -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
for f in main.py gamedeck_update.py gamedeck_launch.py plugin.json dist/index.js; do
  [ -f "$DEST/$f" ] || rollback "missing $f after copy"
done

# Duplicate GameDeck plugin folders can produce a frontend/backend split depending on
# which copy Decky enumerates first.  Do not delete user data automatically: warn loudly.
DUPES=()
while IFS= read -r pj; do
  [ "$pj" = "$DEST/plugin.json" ] && continue
  name="$(python3 -c 'import json,sys;
try: print(json.load(open(sys.argv[1])).get("name", ""))
except Exception: print("")' "$pj" 2>/dev/null || true)"
  [ "$name" = "GameDeck" ] && DUPES+=("$(dirname "$pj")")
done < <(find "$TARGET_HOME/homebrew/plugins" -mindepth 2 -maxdepth 2 -name plugin.json -print 2>/dev/null || true)


# Advisory-only port diagnostics. Steam commonly owns 127.0.0.1:8080 and Decky
# plugin_loader commonly owns :1337; neither is an installation failure.
diagnose_expected_ports() {
  command -v ss >/dev/null 2>&1 || return 0
  local port line
  for port in 1337 8080; do
    line="$(ss -ltnp 2>/dev/null | awk -v p=":$port" '$4 ~ (p "$") {print; exit}' || true)"
    [ -n "$line" ] || continue
    case "$line" in
      *plugin_loader*|*PluginLoader*) echo "INFO: port $port used by Decky/plugin_loader (expected): $line" ;;
      *steamwebhelper*) echo "INFO: port $port used by steamwebhelper (expected): $line" ;;
      *) echo "WARNING: port $port already listening (diagnostic only, install continues): $line" ;;
    esac
  done
}
diagnose_expected_ports || true

echo "Installed: $DEST"
echo "Manifest version: ${MANIFEST_VERSION:-unknown}"
echo "Backend version:  ${BACKEND_VERSION:-unknown}"
if [ "${MANIFEST_VERSION:-}" != "${BACKEND_VERSION:-}" ]; then
  echo "WARNING: manifest/backend version mismatch"
fi
if [ "${#DUPES[@]}" -gt 0 ]; then
  echo "WARNING: duplicate GameDeck plugin folder(s) detected:"
  printf '  - %s\n' "${DUPES[@]}"
  echo "Move/remove old duplicate plugin folders before troubleshooting Decky RPCs."
fi
if [ "$RESTART" -eq 1 ] && [ "$DECKY_UNIT_PRESENT" -eq 1 ]; then
  echo "Reloading Decky Loader (plugin_loader only, no reboot)…"
  systemctl restart plugin_loader && echo "Decky reloaded." || echo "WARNING: reload failed: sudo systemctl restart plugin_loader"
else
  echo "Reload Decky: sudo systemctl restart plugin_loader"
fi
