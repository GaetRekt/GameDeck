import json
import socket
import subprocess
import threading
import time
from pathlib import Path

from .butlerd_common import ButlerdError
from .butlerd_paths import _loopback_endpoint
from ..core.i18n import tr


class ButlerdSession:
    """Minimal newline JSON-RPC 2.0 client for butlerd's documented TCP transport."""
    def __init__(self, butler_path, db_path, user_agent='GameDeck/1.5', timeout=30, user_context=None):
        self.butler_path = str(butler_path); self.db_path = Path(db_path); self.user_agent = user_agent; self.timeout = timeout
        self.proc = None; self.sock = None; self.rf = None; self.wf = None; self._id = 0; self.notifications = []; self.user = user_context

    def __enter__(self):
        if not self.butler_path or not Path(self.butler_path).is_file():
            raise ButlerdError(tr('butler introuvable', 'butler not found'))
        if self.user: self.user.ensure_dir(self.db_path.parent)
        else: self.db_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [self.butler_path, 'daemon', '--json', '--transport', 'tcp', '--keep-alive', '--dbpath', str(self.db_path), '--address', 'https://itch.io', '--user-agent', self.user_agent]
        self.proc = (self.user.popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1) if self.user else subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1))
        found = threading.Event(); box = {}
        def pump(stream):
            try:
                for line in stream:
                    if found.is_set(): continue
                    try: o = json.loads(line)
                    except Exception: continue
                    if isinstance(o, dict) and o.get('type') == 'butlerd/listen-notification': box['n'] = o; found.set()
            except Exception as exc:
                box['pump_error'] = str(exc); found.set()
        threading.Thread(target=pump, args=(self.proc.stdout,), daemon=True, name='butlerd-stdout').start()
        deadline = time.time() + 10
        while not found.wait(0.1) and time.time() < deadline:
            if self.proc.poll() is not None: found.wait(0.3); break
        notice = box.get('n')
        if not notice:
            pump_error = box.get('pump_error'); self.close()
            if pump_error: raise ButlerdError(tr(f'Lecture de butler impossible : {pump_error}', f'Could not read butler: {pump_error}'))
            raise ButlerdError(tr('butlerd ne fournit pas de listen-notification', 'butlerd gives no listen-notification'))
        address = ((notice.get('tcp') or {}).get('address') or '')
        try:
            host, port = _loopback_endpoint(address)
            self.sock = socket.create_connection((host, port), timeout=self.timeout); self.sock.settimeout(self.timeout)
            self.rf = self.sock.makefile('r', encoding='utf-8'); self.wf = self.sock.makefile('w', encoding='utf-8')
            r = self.call('Meta.Authenticate', {'secret': notice.get('secret', '')})
            if not isinstance(r, dict) or not r.get('ok'): raise ButlerdError(tr('Échec authentification butlerd', 'butlerd authentication failed'))
        except ButlerdError:
            self.close(); raise
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            self.close(); raise ButlerdError(tr(f'Connexion butlerd impossible: {exc}', f'butlerd connection failed: {exc}')) from exc
        return self

    def _send(self, obj):
        if self.wf is None: raise ButlerdError(tr('Connexion butlerd indisponible', 'butlerd connection unavailable'))
        try:
            self.wf.write(json.dumps(obj, separators=(',', ':')) + '\n'); self.wf.flush()
        except (OSError, ValueError, TypeError) as exc:
            raise ButlerdError(tr(f'Écriture butlerd impossible: {exc}', f'Could not write to butlerd: {exc}')) from exc

    def call(self, method, params=None, timeout=None, request_handler=None):
        self._id += 1; rid = self._id; old = self.sock.gettimeout() if self.sock else None
        if timeout and self.sock: self.sock.settimeout(timeout)
        self._send({'jsonrpc': '2.0', 'id': rid, 'method': method, 'params': params or {}})
        try:
            while True:
                line = self.rf.readline()
                if not line: raise ButlerdError(tr(f'butlerd fermé pendant {method}', f'butlerd closed during {method}'))
                try: obj = json.loads(line)
                except json.JSONDecodeError as exc: raise ButlerdError(tr(f'Réponse de butler illisible pendant {method}', f'Unreadable answer from butler during {method}')) from exc
                if not isinstance(obj, dict): raise ButlerdError(tr(f'Réponse butlerd invalide pendant {method}', f'Invalid butlerd answer during {method}'))
                if obj.get('id') == rid and ('result' in obj or 'error' in obj):
                    if 'error' in obj:
                        err = obj['error']; data = err.get('data') if isinstance(err, dict) else None
                        api = (data or {}).get('apiError') if isinstance(data, dict) else None
                        msgs = (api or {}).get('messages') if isinstance(api, dict) else None
                        raise ButlerdError('; '.join(msgs) if msgs else str(err))
                    return obj.get('result') or {}
                if 'method' in obj and 'id' not in obj: self.notifications.append(obj); continue
                if 'method' in obj and 'id' in obj:
                    if request_handler:
                        try: result = request_handler(obj['method'], obj.get('params') or {})
                        except Exception as e:
                            self._send({'jsonrpc': '2.0', 'id': obj['id'], 'error': {'code': -32000, 'message': str(e)}}); continue
                        self._send({'jsonrpc': '2.0', 'id': obj['id'], 'result': result}); continue
                    self._send({'jsonrpc': '2.0', 'id': obj['id'], 'error': {'code': -32601, 'message': 'Interactive request not supported by GameDeck yet'}})
        finally:
            if timeout and self.sock: self.sock.settimeout(old)

    def close(self):
        for x in (self.rf, self.wf, self.sock):
            try:
                if x: x.close()
            except Exception: pass
        if self.proc:
            try: self.proc.terminate(); self.proc.wait(timeout=2)
            except Exception:
                try: self.proc.kill()
                except Exception: pass
        self.proc = self.sock = self.rf = self.wf = None

    def __exit__(self, *_):
        self.close()
