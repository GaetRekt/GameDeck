import copy
from urllib.parse import urlsplit, urlunsplit
from .store import JsonStore
from .i18n import tr

MASK = "********"


class Settings:
    DEFAULT = {
        "qbittorrent": {"url": "http://127.0.0.1:8080", "username": "", "password": ""},
        "install_root": "",
        # « Nettoyage des restes » in Stockage — leftovers of uninstalled games and abandoned downloads (core/leftovers.py).
        "storage_leftovers": True,
        "preferred_runner": "auto",
        "preferred_compat": "auto",
        "crash_assist_managed": True,
        "crash_assist_external": False,
        # A game that closes within 15 s — the causes its logs tell (core/launch_causes.py).
        "launch_diagnostic": True,
        "steam_catalog_mode": False,
        "steam_collections": False,
        "catalog_auto_sync": False,
        "gsh_discovery_url": "",
        "auto_updates": False,
        "update_overwrite": True,
        "update_backup": False,
        "update_remove_old_files": True,
        "catalog_artwork": True,
        "catalog_details_patch": True,
        "steam_native_tabs": False,
        "experimental_steam_store_menu": False,
        "quick_access_tab": True,
        "steam_tile_badges": True,
        "steam_downloads_integration": True,
        "steam_native_v2": True,
        # One switch above every integration into Steam's own pages; each keeps its own setting.
        "steam_integrations": True,
        "catalog_store_enrichment": True,
        # « N joueurs en ligne » on a game's page (Steam's public count), see core/steam_players_online.py.
        "game_players_online": True,
        # Steam's trailer over the art of a game's page after 3 s, read in Steam's own cache (src/core/gameTrailer.tsx).
        "game_trailer": False,
        # Adult content (by its data, core/adult_content.py) stays out of the Catalogue's
        # Sélection, « Tous les jeux » and search unless the player shows it (src/core/adultFilter.ts).
        "catalog_show_adult": False,
        "steamgriddb_enabled": True,
        "steamgriddb_api_key": "",
        # Optional Steam Web API key: Valve's supported app list for instant exact matching.
        "steam_web_api_key": "",
        # Information for games absent from Steam (IGDB with a Twitch app, or
        # PCGamingWiki without any key).
        "external_metadata": True,
        "igdb_client_id": "",
        "igdb_client_secret": "",
        "torrent_keep_seeding": False,
        # Controller Experience: normal living-room flow should not require a keyboard.
        "controller_wizard_completed": False,
        "toast_notifications": True,
        "dnd_while_playing": True,
        "pause_downloads_while_playing": False,
        # MB/s while a game runs (0 = no limit; 2, 5 or 10), see play_rate_limit.py.
        "download_limit_while_playing": 0,
        # An automatic installation waits for the end of the game (else it runs behind it), see requested_install.py;
        # the catalogue's update goes on during a game (else it stops and is taken up again after), see play_policy.py.
        "hold_installs_while_playing": False,
        "catalog_sync_while_playing": False,
        "games_auto_install": True,
        # Preferred language of installed games (Steam API name, '' = none): language archives of a selective
        # repack and the game's own language setting follow it when GameDeck recognises them.
        "games_language": "",
        "controller_advanced_manual": False,
        # Steam-like download behaviour.
        "one_download_at_a_time": True,
        "update_window": "",
        # Steam Cloud-like save snapshots and Steam-like first-launch prerequisites.
        "saves_auto_backup": True,
        "saves_sync_dir": "",
        # A copy of a game's saves just before it starts and just after it ends, the N latest kept (1, 3, 5 or
        # 10), see core/session_saves.py.
        "saves_session_backup": False,
        "saves_session_keep": 3,
        # The prefixes and saves folders of GameDeck's games in Ludusavi's configuration (no effect
        # without Ludusavi), see core/ludusavi_bridge.py.
        "saves_ludusavi": True,
        "windows_deps_auto": True,
        # The name the player has in the games that keep one ('' = one word drawn from the name Steam shows).
        "player_name": "",
    }
    BOOL_KEYS = {k for k, v in DEFAULT.items() if isinstance(v, bool)}
    INT_KEYS = {k for k, v in DEFAULT.items() if isinstance(v, int) and not isinstance(v, bool)}

    @staticmethod
    def _int(key, value):
        """A value outside its choices is « no limit »; The number of session copies kept, else 3."""
        if key == "saves_session_keep":
            from .session_saves import keep_choice
            return keep_choice(value)
        from .play_rate_limit import choice
        return choice(value) if key == "download_limit_while_playing" else 0

    def __init__(self, path, validator=None):
        self.store = JsonStore(path, {})
        # Optional callable(key, value) -> error string; used for install_root.
        self.validator = validator

    @staticmethod
    def _bool(value, default=False):
        """Normalize legacy/string booleans instead of treating "false" as True."""
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            v = value.strip().casefold()
            if v in {"1", "true", "yes", "on", "oui"}:
                return True
            if v in {"0", "false", "no", "off", "non", ""}:
                return False
        return bool(default)

    def get(self):
        x = copy.deepcopy(self.DEFAULT)
        stored = self.store.load()
        if not isinstance(stored, dict):
            return x
        for k, v in stored.items():
            # Ignore stale/foreign keys from old builds instead of leaking them back to UI.
            if k not in self.DEFAULT:
                continue
            if k == "qbittorrent":
                if not isinstance(v, dict):
                    continue  # A non-object value broke public()/get_settings and the diagnostic
                # qBittorrent manager keeps integrity/runtime metadata in this nested
                # object too (managed_version, verified digest, service mode, …).
                # Preserve it while normalizing only the user-editable string fields.
                x["qbittorrent"].update(v)
                for qk in ("url", "username", "password"):
                    if qk in x["qbittorrent"]:
                        x["qbittorrent"][qk] = str(x["qbittorrent"].get(qk) or "")
            elif k in self.BOOL_KEYS:
                x[k] = self._bool(v, self.DEFAULT[k])
            elif k in self.INT_KEYS:
                x[k] = self._int(k, v)
            elif isinstance(self.DEFAULT[k], str):
                # Legacy/corrupted JSON should not leak numbers/lists into text fields.
                # All persisted scalar settings are strings at the UI/RPC boundary.
                x[k] = str(v or "")
            else:
                x[k] = v
        return x

    @staticmethod
    def _validate_qbit_url(value):
        raw=str(value or '').strip().rstrip('/')
        if not raw:
            return '', tr('Adresse du téléchargeur vide', 'Empty downloader address')
        try:
            parsed=urlsplit(raw)
        except ValueError:
            return '', tr('Adresse du téléchargeur invalide', 'Invalid downloader address')
        if parsed.scheme not in {'http','https'} or not parsed.hostname:
            return '', tr('Adresse du téléchargeur invalide (http:// ou https:// nécessaire)', 'Invalid downloader address (http:// or https:// needed)')
        if parsed.username is not None or parsed.password is not None:
            return '', tr('Adresse du téléchargeur invalide : jamais d’identifiants dans l’adresse', 'Invalid downloader address: never credentials in the address')
        return raw, ''

    @staticmethod
    def _public_qbit_url(value):
        raw=str(value or '').strip()
        try:
            parsed=urlsplit(raw)
            if parsed.scheme not in {'http','https'} or not parsed.hostname:
                return raw
            host=parsed.hostname
            if ':' in host and not host.startswith('['):
                host=f'[{host}]'
            if parsed.port is not None:
                host=f'{host}:{parsed.port}'
            return urlunsplit((parsed.scheme,host,parsed.path,parsed.query,parsed.fragment))
        except (ValueError,TypeError):
            return ''

    def audit(self):
        """Read-only schema/type audit used by the on-device Gaming Mode diagnostic."""
        raw = self.store.load()
        raw = raw if isinstance(raw, dict) else {}
        unknown = sorted(str(k) for k in raw if k not in self.DEFAULT)
        issues = []
        for k in self.BOOL_KEYS:
            if k not in raw:
                continue
            v = raw[k]
            if not isinstance(v, (bool, int, float, str)):
                issues.append(f"{k}: type booléen invalide")
        q = raw.get("qbittorrent")
        if q is not None and not isinstance(q, dict):
            issues.append("qbittorrent: objet attendu")
        cfg = self.get()
        runner = str(cfg.get("preferred_runner") or "auto")
        if runner not in {"auto", "native", "wine", "proton", "umu"}:
            issues.append("preferred_runner: valeur invalide")
        window = str(cfg.get("update_window") or "")
        if window:
            try:
                a, b = (int(x) for x in window.split("-", 1))
                if not (0 <= a <= 23 and 0 <= b <= 24) or a == b:
                    raise ValueError
            except Exception:
                issues.append("update_window: plage invalide")
        return {
            "ok": not issues,
            "checked": len(self.DEFAULT),
            "issues": issues,
            "unknown": unknown,
            "normalized_boolean_count": len(self.BOOL_KEYS),
            "normalized_string_count": sum(1 for v in self.DEFAULT.values() if isinstance(v, str)),
        }

    def update(self, patch):
        if not isinstance(patch, dict):
            return {"ok": False, "error": "patch must be an object", **self.public()}
        errors = []

        def apply(data):
            for k, v in patch.items():
                if k not in self.DEFAULT:
                    continue  # ignore unknown keys instead of persisting junk
                if k == "qbittorrent":
                    if not isinstance(v, dict):
                        continue
                    q = dict(data.get("qbittorrent") or {})
                    for qk in ("url", "username", "password"):
                        if qk not in v:
                            continue
                        val = str(v[qk] or "")
                        # The UI only ever sees the mask: never persist it as the real password.
                        if qk == "password" and val == MASK:
                            continue
                        if qk == "url":
                            val, err = self._validate_qbit_url(val)
                            if err:
                                errors.append(err)
                                continue
                        q[qk] = val
                    data["qbittorrent"] = q
                elif k in self.BOOL_KEYS:
                    data[k] = self._bool(v, self.DEFAULT[k])
                elif k in self.INT_KEYS:
                    data[k] = self._int(k, v)
                else:
                    val = str(v or "").strip()
                    if k in ('steamgriddb_api_key', 'steam_web_api_key', 'igdb_client_secret') and val == MASK:
                        continue
                    if k == 'games_language' and val:
                        from .game_language import NAMES
                        if val not in NAMES:
                            errors.append(tr('Langue des jeux inconnue', 'Unknown game language'))
                            continue
                    if k == 'gsh_discovery_url' and val:
                        try:
                            parsed=urlsplit(val)
                            valid=parsed.scheme=='https' and bool(parsed.hostname) and parsed.username is None and parsed.password is None and not parsed.query and not parsed.fragment and len(val)<=2048 and all(ord(ch)>32 and ord(ch)!=127 for ch in val)
                            parsed.port
                        except ValueError:valid=False
                        if not valid:
                            errors.append(tr('Adresse du catalogue en ligne : HTTPS, sans identifiants ni paramètres', 'Online catalog address: HTTPS, without credentials or parameters'))
                            continue
                    if k == 'player_name' and val:
                        from .player_profiles import SAID, SAID_EN, clean
                        if not clean(val):
                            errors.append(tr(SAID, SAID_EN))
                            continue
                    if k == 'preferred_runner' and val not in ('auto', 'native', 'wine', 'proton', 'umu'):
                        errors.append(tr('Runner préféré invalide', 'Invalid preferred runner'))
                        continue
                    if k == 'preferred_compat' and val and val != 'auto' and not val.startswith('/'):
                        errors.append(tr('Outil de compatibilité préféré invalide', 'Invalid preferred compatibility tool'))
                        continue
                    if k == 'update_window' and val:
                        import re as _re
                        m = _re.fullmatch(r'(\d{1,2})-(\d{1,2})', val)
                        if not m or not (0 <= int(m.group(1)) <= 23 and 0 <= int(m.group(2)) <= 24) or int(m.group(1)) == int(m.group(2)):
                            errors.append(tr('Plage horaire invalide (ex. 2-6)', 'Invalid time range (e.g. 2-6)'))
                            continue
                    err = self.validator(k, val) if self.validator else ""
                    if err:
                        errors.append(err)
                        continue
                    data[k] = val

        self.store.mutate(apply)
        out = self.public()
        if errors:
            out["error"] = "; ".join(errors)
        return out

    def public(self, x=None):
        x = copy.deepcopy(x or self.get())
        q = x.get("qbittorrent", {})
        if q.get("url"):
            q["url"] = self._public_qbit_url(q.get("url"))
        if q.get("password"):
            q["password"] = MASK
        x["qbittorrent"] = q
        if x.get('steamgriddb_api_key'):
            x['steamgriddb_api_key'] = MASK
        if x.get('steam_web_api_key'):
            x['steam_web_api_key'] = MASK
        if x.get('igdb_client_secret'):
            x['igdb_client_secret'] = MASK
        return x
