"""OldUnreal: Unreal Tournament GOTY with patch 469e, Unreal Tournament 2004 with patch 3374.

GameDeck never runs `install-ut99.sh` / `install-ut2004.sh` (1.3.2): it redoes their steps here, on files pinned by size
and SHA-256 (the image, the patch, Bonus Pack 4, `unshield` for UT2004's CABs). Epic Games set its terms of service as
the condition of this free distribution; the user accepted them for the console, so « Installer » answers
yes for them, and the card says so with the link. The work runs as the console's user (`python3 -I` this file), so every
file it makes is the user's: 7-Zip, tar, unshield and the game's own `ucc` do the unpacking, nothing else is executed.
The game keeps its settings in `~/.utpg` or `~/.ut2004`; `release` removes such a folder only when GameDeck made it.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TERMS = 'https://legal.epicgames.com/en-US/epicgames/tos'
_OU, _GH = 'https://files.oldunreal.net/', 'https://github.com/OldUnreal/'
UT99_SKIP = ('System/UnrealTournament.ini', 'System/User.ini', 'System/*.bat', 'System/*.dll', 'System/*.exe', 'Autorun.inf', 'Setup.exe',
             'DirectX7', 'GameSpy', 'Microsoft', 'NetGamesUSA.com', 'System400',
             *('System/*.' + lang for lang in ('ctt', 'det', 'elt', 'est', 'frt', 'int', 'itt', 'nlt', 'ptt', 'rut')))
UT2004_SKIP = ('AutoRunData', 'Disk1/layout.bin', 'Disk1/Setup.*', 'Disk1/setup.*', 'SoNow', '*.*')
UT2004_FOLDERS = (('All_Animations', 'Animations'), ('All_Benchmark', 'Benchmark'), ('All_ForceFeedback', 'ForceFeedback'), ('All_Help', 'Help'),
                  ('All_KarmaData', 'KarmaData'), ('All_Maps', 'Maps'), ('All_Music', 'Music'), ('All_StaticMeshes', 'StaticMeshes'),
                  ('All_Textures', 'Textures'), ('All_Web', 'Web'), ('All_UT2004.EXE', 'System'), ('English_Manual', 'Manual'),
                  ('English_Sounds_Speech_System_Help', ''), ('US_License.int', 'System'))
WRONG_CASE = ('Bonuspack.u', 'Gui2K4.u', 'Gameplay.u', 'Ipdrv.u', 'Skaarjpack.u', 'StreamLineFX.u', 'UT2K4Assault.u', 'UT2K4AssaultFull.u', 'XVoting.u', 'xWebAdmin.u')
DONE = 'game/.gamedeck-installed'


def _recipe(game, title, file, url, size, sha256, extras, binary, join, homes, peak):
    return {'launcher': 'oldunreal', 'title': title, 'kind': 'oldunreal', 'game': game, 'file': file, 'url': url, 'size': size, 'sha256': sha256,
            'extras': extras, 'marker': DONE, 'binary': binary, 'join': join, 'directory': 'oldunreal', 'lister': game,
            'input': 'standalone-kbm-v1', 'peak': peak, 'process': binary.rsplit('/', 1)[1], 'homes': homes, 'terms': TERMS}


CONTENTS = {
    'oldunreal:ut99': _recipe('ut', 'Unreal Tournament (GOTY)', 'UT_GOTY_CD1.iso', _OU + 'UT_GOTY_CD1.ISO', 649633792,
                              'e184984ca88f001c5ddd52035d76cd64e266e26c74975161b5ed72366c74704f',
                              (('OldUnreal-UTPatch469e-Linux-amd64.tar.bz2', _GH + 'UnrealTournamentPatches/releases/download/v469e/OldUnreal-UTPatch469e-Linux-amd64.tar.bz2',
                                75316202, '08c806aa3721b1970045aa158ad90051329d982e8a9a3661153900e9ccbf6b0c'),
                               ('utbonuspack4-zip.7z', _OU + 'utbonuspack4-zip.7z', 11268844, '5b7a1080724a122a596c226c50d4dc7c2d7636ceaf067e9c12112014a170ffba')),
                              'game/System64/ut-bin-amd64', 'unreal://{a}', ('.utpg',), 2560 * 1024 ** 2),
    'oldunreal:ut2004': _recipe('ut2004', 'Unreal Tournament 2004', 'UT2004.iso', _OU + 'UT2004.ISO', 2995322880,
                                '43e9182ae20bcbc0f6f4588fee6c1b336c261f1465403118a1973b09b1a22541',
                                (('OldUnreal-UT2004Patch3374-Linux-fc0484d6.tar.bz2', _GH + 'UT2004Patches/releases/download/3374-rc3/OldUnreal-UT2004Patch3374-Linux-fc0484d6.tar.bz2',
                                  59191321, 'd79eb45fda3ace2b7a68e6a0b9730b7d6602004b111e0b16f3f7cc28f3111572'),
                                 ('unshield', 'https://raw.githubusercontent.com/OldUnreal/FullGameInstallers/master/Linux/deps/unshield-amd64', 2674608,
                                  '2c790958037538fd9dd31f41eebc2a0e0e6343ac8e4a1805b0176400b1d68332')),
                                'game/System/ut2004-bin-amd64', '{a}', ('.ut2004',), 12 * 1024 ** 3),
}


def player(name):
    """A name the games keep on one ini line: letters, digits and `_-[]`, twenty at most."""
    return re.sub(r'[^A-Za-z0-9_\-\[\]]', '', name if isinstance(name, str) else '')[:20]


# Under gamescope a fullscreen SDL window stops UT99 at once (« Inconsistent SDL window flags »):
# windowed at the screen's size, which gamescope shows on the whole screen.
SCREEN = {'StartupFullscreen': 'False', 'WindowedViewportX': '1920', 'WindowedViewportY': '1080', 'FullscreenViewportX': '1920', 'FullscreenViewportY': '1080'}


def defaults(text, name, drop=(), screen=SCREEN):
    """The game's default ini with the player's name in place of « Player », the screen's size, and without the lines
    naming a closed master (OpenSpy); CRLF or LF kept."""
    out = []
    for line in text.splitlines(keepends=True):
        bare = line.rstrip('\r\n'); key = bare.split('=', 1)[0]
        if any(word in bare.lower() for word in drop):
            continue
        value = name if key == 'Name' and bare == 'Name=Player' and name else screen.get(key) if '=' in bare else None
        out.append(key + '=' + value + line[len(bare):] if value else line)
    return ''.join(out)


def _merge(source, target):
    """Move `source`'s entries into `target`, folders merged, files replaced (same disk: no copy)."""
    target.mkdir(parents=True, exist_ok=True)
    for entry in sorted(source.iterdir()):
        there = target / entry.name
        if entry.is_dir() and not entry.is_symlink() and there.is_dir():
            _merge(entry, there)
        else:
            os.replace(entry, there)


def install(space, key, name, run=subprocess.run, seven='7z', tar='tar'):
    """Every step of the official installer, in the space, as the user; `game/.gamedeck-installed` once complete."""
    recipe, space = CONTENTS[key], Path(space)
    game, stage, done = space / 'game', space / 'stage', space / DONE
    step = lambda cmd, **kw: run([str(part) for part in cmd], check=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=3600, **kw)
    unpack = lambda archive, dest, skip=(): step([seven, 'x', archive, '-y', '-bso0', '-bsp0', '-aoa', '-o' + str(dest), *('-x!' + p for p in skip)])
    extra = {item[0]: space / item[0] for item in recipe['extras']}
    if not done.is_file():
        shutil.rmtree(game, ignore_errors=True); shutil.rmtree(stage, ignore_errors=True)
        if recipe['game'] == 'ut':
            unpack(space / recipe['file'], game, UT99_SKIP); unpack(extra['utbonuspack4-zip.7z'], game)
            step([tar, '-xf', extra[recipe['extras'][0][0]], '-C', game])
            for localized in (game / 'SystemLocalized').rglob('*'):   # the patch's own translations win over the image's
                if localized.is_file() and (game / 'System' / localized.name).is_file():
                    (game / 'System' / localized.name).unlink()
            system, failed = game / 'System64', []
            for packed in sorted((game / 'Maps').glob('*.unr.uz')):
                plain = packed.name[:-3]
                if not (game / 'Maps' / plain).is_file():
                    run([str(system / 'ucc-bin-amd64'), 'decompress', '../Maps/' + packed.name, '-nohomedir'], cwd=str(system),
                        stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
                    if not (system / plain).is_file():
                        failed.append(plain); continue
                    os.replace(system / plain, game / 'Maps' / plain)
                packed.unlink()
            if failed:
                raise RuntimeError('maps: ' + ', '.join(failed[:3]))
            if (game / 'Maps/DM-Cybrosis][.unr').is_file() and not (game / 'Maps/DOM-Cybrosis][.unr').exists():
                shutil.copyfile(game / 'Maps/DM-Cybrosis][.unr', game / 'Maps/DOM-Cybrosis][.unr')
            # `ucc decompress` above already made System64's UnrealTournament.ini and User.ini from the untouched
            # defaults (a fresh install started fullscreen and failed): they get the name and the screen too.
            inis = ('System/Default.ini', 'System/DefUser.ini', 'System64/Default.ini', 'System64/DefUser.ini', 'System64/UnrealTournament.ini', 'System64/User.ini')
            drop = ()   # UT99's browser factories: an indexed list, kept
        else:
            unpack(space / recipe['file'], stage, UT2004_SKIP)
            (stage / 'Cabs').mkdir()
            for part in sorted(stage.glob('Disk*/*')):
                if part.suffix.lower() in ('.cab', '.hdr'):
                    (stage / 'Cabs' / part.name).symlink_to(part)
            os.chmod(extra['unshield'], 0o755)
            step([extra['unshield'], '-d', stage / 'Data', 'x', stage / 'Cabs' / 'data1.cab'], env={**os.environ, 'LC_ALL': 'C'})
            data = stage / 'Data'
            for junk in [*(data / 'All_UT2004.EXE').glob('*.exe'), *[p for p in (data / 'English_Sounds_Speech_System_Help/System').glob('*')
                                                                     if p.suffix.lower() in ('.bat', '.dll', '.exe')]]:
                junk.unlink()
            for source, target in UT2004_FOLDERS:
                if (data / source).is_dir():
                    _merge(data / source, game / target if target else game)
            step([tar, '-xf', extra[recipe['extras'][0][0]], '-C', game, '--exclude=SystemARM64', '--exclude=SystemPPC64LE'])   # amd64 only
            for wrong in WRONG_CASE:
                (game / 'System' / wrong).unlink(missing_ok=True)
            ini = game / 'System/UT2004.ini'
            if ini.is_file():
                ini.write_bytes(ini.read_bytes().replace(b'MainMenuClass=GUI2K4.UT2K4MainMenu\r', b'MainMenuClass=GUI2K4.UT2K4MainMenuWS\r')
                                .replace(b'MainMenuClass=GUI2K4.UT2K4MainMenu\n', b'MainMenuClass=GUI2K4.UT2K4MainMenuWS\n'))
            inis, drop = ('System/Default.ini', 'System/DefUser.ini'), ('openspy',)
        for relative in inis:
            path = game / relative
            if path.is_file():
                text = path.read_bytes().decode('latin-1')
                path.write_bytes(defaults(text, player(name), drop).encode('latin-1'))
        shutil.rmtree(stage, ignore_errors=True)
        done.write_text(key + '\n')
    for path in (space / recipe['file'], *extra.values()):
        path.unlink(missing_ok=True)
    return True


def prepare(manager, space, name, recipe, run=None, home=None):
    """The install as the console's user (`python3 -I` this file), after noting which settings folders were there."""
    space = Path(space)
    note = space / 'homes.json'
    if not note.exists():
        base = Path(home or getattr(manager, 'home', Path.home()))
        from .user_io import safe_atomic_write
        safe_atomic_write(note, json.dumps({h: (base / h).exists() for h in recipe['homes']}).encode(), 0o644, ctx=manager.user)
    from .runners import find_executable
    seven = manager.ensure_seven_zip().get('path') if hasattr(manager, 'ensure_seven_zip') else ''
    python = find_executable('python3', getattr(manager, 'home', None)) or '/usr/bin/python3'
    cmd = [str(python), '-I', str(Path(__file__)), str(space), recipe['key'], name or '', str(seven or '7z')]
    done = (run or (manager.user.run if manager.user else subprocess.run))(cmd, capture_output=True, text=True, timeout=4 * 3600)
    if done.returncode or not (space / DONE).is_file():
        from .redaction import redact_text
        raise RuntimeError(redact_text((done.stderr or done.stdout or 'install')[-400:]))
    return True


def homes(space):
    """What `prepare` noted: each settings folder of the game, and whether it was there before GameDeck."""
    from .user_io import safe_read_bytes
    try:
        before = json.loads(safe_read_bytes(Path(space) / 'homes.json', max_bytes=4096))
    except (OSError, ValueError):
        return {}
    return before if isinstance(before, dict) else {}


def release(manager, before, home=None):
    """The settings folders GameDeck's install made (`~/.utpg`, `~/.ut2004`), never one that was there before."""
    base, removed = Path(home or getattr(manager, 'home', Path.home())), []
    for folder, existed in before.items():
        if folder in ('.utpg', '.ut2004') and existed is False and (base / folder).is_dir() and not (base / folder).is_symlink():
            shutil.rmtree(base / folder, ignore_errors=True); removed.append('~/' + folder)
    return removed


def arguments(space, recipe):
    """The game's own binary, started from its folder."""
    return [str(Path(space) / recipe['binary'])], str((Path(space) / recipe['binary']).parent)


def rows(raw, recipe):
    """333networks' list (`[servers, totals]`): each server's game port, never its query port."""
    import html
    from .community_join import address, clean
    servers = raw[0] if isinstance(raw, list) and raw and isinstance(raw[0], list) else []
    found = []
    for item in servers[:1000]:
        where = address(item.get('ip'), item.get('hostport')) if isinstance(item, dict) else ''
        if not where:
            continue
        count = lambda field: item[field] if type(item.get(field)) is int and 0 <= item[field] <= 128 else 0
        found.append({'address': where, 'name': clean(html.unescape(str(item.get('hostname') or '')), 80) or where, 'map': clean(item.get('mapname'), 40),
                      'map_name': clean(html.unescape(str(item.get('maptitle') or '')), 60), 'gametype': '', 'mode_name': clean(item.get('gametype'), 40),
                      'players': count('numplayers'), 'max': count('maxplayers'), 'bots': 0, 'hardcore': False, 'round': None,
                      'description': 'ACE' if 'ACE' in str(item.get('hostname') or '') else '', 'password': False, 'reason': '', 'mode': '', 'after': 0})
    return found


if __name__ == '__main__':
    try:
        install(sys.argv[1], sys.argv[2], sys.argv[3], seven=sys.argv[4])
    except (subprocess.CalledProcessError, OSError, RuntimeError, KeyError) as exc:
        detail = getattr(exc, 'stderr', b'') or b''
        print('OldUnreal install failed: %s %s' % (exc, detail[-300:].decode('utf-8', 'replace') if isinstance(detail, bytes) else detail), file=sys.stderr)
        sys.exit(1)
