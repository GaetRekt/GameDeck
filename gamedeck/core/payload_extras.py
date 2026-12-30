"""What a payload carried beside the installer GameDeck ran, said and kept before the payload is cleaned.

SYNTHETIK's torrent held « Fix Repair/SLR_Fix_Repair_GOG_Generic.rar »
beside its installer. GameDeck ran the installer, then cleaned the payload; its trace said nothing of the fix, applied or
not. Now, before that cleanup, the payload's side items — an archive or a folder named as a fix, crack, repair, patch,
update or DLC, that the installer run does not lie in — are written on the job and in the installation trace, and copied
into the game folder (« GameDeck - éléments annexes ») when they weigh little. GameDeck does not apply them: whether a fix
suits the installed build is not something it can know.
"""
import re
import shutil
from pathlib import Path

SIDE = re.compile(r'(?i)(?<![a-z])(fix|crack|repair|patch|update|hotfix|online\W?fix|dlc|unlocker)(?![a-z])')
ARCHIVES = ('.rar', '.zip', '.7z')
KEEP_LIMIT = 256 * 1024 ** 2
FOLDER = 'GameDeck - éléments annexes'
DEPTH = 3


def _size(path):
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob('*') if p.is_file() and not p.is_symlink())


def side_items(root, installer):
    """[(relative path, bytes)] of the side items of ``root``, shallowest first; nothing is looked at below a side folder."""
    root, installer = Path(root), Path(installer)
    if not root.is_dir() or root.is_symlink():
        return []
    found, level = [], [root]
    for _ in range(DEPTH):
        below = []
        for folder in level:
            try:
                entries = sorted(folder.iterdir(), key=lambda p: p.name.casefold())
            except OSError:
                continue
            for path in entries:
                if path.is_symlink() or path == installer:
                    continue
                if path in installer.parents:  # the folders the installer lies in are the payload itself
                    below.append(path)
                    continue
                rel = path.relative_to(root)
                if path.is_dir():
                    (found.append((rel.as_posix(), _size(path))) if SIDE.search(path.name) else below.append(path))
                elif path.suffix.lower() in ARCHIVES and any(SIDE.search(p) for p in (*rel.parts[:-1], path.stem)):
                    found.append((rel.as_posix(), _size(path)))
        level = below
    return found


def keep(root, items, game_dir):
    """Copies the side items into the game folder when they weigh little; returns that folder, or '' when nothing was kept."""
    game = Path(game_dir) if game_dir else None
    if not items or not game or not game.is_dir() or sum(n for _, n in items) > KEEP_LIMIT:
        return ''
    target = game / FOLDER
    for rel, _ in items:
        source, dest = Path(root) / rel, target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, dest, symlinks=True, dirs_exist_ok=True)
        else:
            shutil.copy2(source, dest)
    return str(target)


def _mb(n):
    return f'{n / 1024 ** 2:.1f} Mo'.replace('.', ',')


def report(pipe, job, installer=''):
    """Before the payload of ``job`` is cleaned: its side items on the job and in its trace, kept when small. Never raises."""
    job = job or {}
    jid, root = str(job.get('id') or ''), str(job.get('save_path') or '')
    installer = installer or job.get('installer_candidate') or ''
    if not jid or not root or not installer:
        return []
    try:
        items = side_items(root, installer)
        if not items:
            return []
        game = next((d for d in (job.get('install_destination'), job.get('install_dir'), job.get('extracted_root')) if d and Path(d).is_dir()), '')
        try:
            kept = keep(root, items, game)
        except OSError:
            kept = ''
        listed = ', '.join(f'{rel} ({_mb(n)})' for rel, n in items[:6]) + (f' et {len(items) - 6} autres' if len(items) > 6 else '')
        total = sum(n for _, n in items)
        where = (f' ; copiés dans « {FOLDER} » du dossier du jeu' if kept else
                 f' ; trop lourds pour être gardés ({_mb(total)}) : retirés avec le paquet' if total > KEEP_LIMIT else
                 ' ; pas de dossier de jeu où les garder : retirés avec le paquet')
        pipe._patch(jid, payload_extras=[{'path': rel, 'bytes': n} for rel, n in items], payload_extras_kept=kept)
        pipe._trace_install(jid, 'payload-extras', f'Éléments annexes du paquet, non appliqués par GameDeck : {listed}{where}',
                            items=[rel for rel, _ in items], kept=kept)
        return items
    except Exception as exc:  # the installed game and the cleanup come first
        pipe._log('warning', f'payload extras {jid}: {exc}')
        return []
