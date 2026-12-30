"""Download only the user's language of a repack that ships one archive per language.

FitGirl « Selective Download » torrents carry `fg-selective-<language>[-…].bin` files beside the numbered main
archives; the installer installs the languages whose file is present. Skipping the other languages' files in the
torrent client is what saves the space and the time. Only this published naming is acted on: any other layout
is left whole. Bonus content (`fg-optional-…`) is not a language and is never touched here.

Rule, per family of files that differ only by their language: keep the preferred language when the family has
it, else English when it has it, else everything. Applied once per transfer, as soon as the file list is known.

Measured on a console (Quantum Replica, six language archives, French preferred) — three things the
rule alone did not cover:
- the swarm had every file but the French archive: the transfer stayed at 97.5 % for ever. After a wait, English is
  asked for as well; after another, what the swarm still cannot give is let go (`follow`);
- an archive that is not downloaded still exists on disk, as an empty file of full size: the installer took it for a
  language to install and stopped on « Archive header is corrupt » (unarc -14). Incomplete language archives are
  removed before the installer runs (`prepare_selective`);
- for the languages left out the installer writes substitute files, which cannot match its own checksum list: the
  final verification never ended. Files that carry the code of a language left out are excused (`language_marks`).
"""
import re
from pathlib import Path

# File-name token -> Steam API language name (the vocabulary of game_language).
TOKENS = {'english': 'english', 'french': 'french', 'german': 'german', 'spanish': 'spanish', 'italian': 'italian', 'russian': 'russian',
          'polish': 'polish', 'portuguese': 'portuguese', 'brazilian': 'brazilian', 'japanese': 'japanese', 'korean': 'koreana',
          'chinese': 'schinese', 'schinese': 'schinese', 'tchinese': 'tchinese', 'arabic': 'arabic', 'turkish': 'turkish', 'czech': 'czech',
          'hungarian': 'hungarian', 'dutch': 'dutch', 'mexican': 'latam', 'latam': 'latam', 'ukrainian': 'ukrainian', 'thai': 'thai',
          'swedish': 'swedish', 'danish': 'danish', 'norwegian': 'norwegian', 'finnish': 'finnish', 'romanian': 'romanian', 'greek': 'greek'}
SELECTIVE = re.compile(r'fg-selective-([a-z]+)((?:-[a-z0-9]+)*)\.bin', re.I)
MAX_FILES = 20000
WAIT = 600  # Seconds without any download before the choice of language gives way.
# Language -> the codes its files carry in their names (`IntroGame_fr.mp4`, `voices_es-419.pak`).
CODES = {'english': ('en', 'eng', 'english', 'en-us', 'en-gb'), 'french': ('fr', 'fra', 'fre', 'french', 'fr-fr'), 'german': ('de', 'deu', 'ger', 'german', 'de-de'),
         'spanish': ('es', 'esp', 'spa', 'spanish', 'es-es', 'es-419', 'es-mx', 'latam'), 'latam': ('es-419', 'es-mx', 'latam', 'mx'),
         'italian': ('it', 'ita', 'italian', 'it-it'), 'russian': ('ru', 'rus', 'russian', 'ru-ru'), 'polish': ('pl', 'pol', 'polish', 'pl-pl'),
         'portuguese': ('pt', 'por', 'portuguese', 'pt-pt'), 'brazilian': ('pt-br', 'ptbr', 'br', 'brazilian'), 'japanese': ('ja', 'jp', 'jpn', 'japanese', 'ja-jp'),
         'koreana': ('ko', 'kr', 'kor', 'korean', 'ko-kr'), 'schinese': ('zh', 'chs', 'zh-cn', 'zh-hans', 'schinese', 'cn'), 'tchinese': ('cht', 'zh-tw', 'zh-hant', 'tchinese', 'tw'),
         'arabic': ('ar', 'ara', 'arabic'), 'turkish': ('tr', 'tur', 'turkish'), 'czech': ('cs', 'cz', 'cze', 'czech'), 'hungarian': ('hu', 'hun', 'hungarian'),
         'dutch': ('nl', 'nld', 'dut', 'dutch'), 'ukrainian': ('uk', 'ukr', 'ua', 'ukrainian'), 'thai': ('th', 'tha', 'thai'), 'swedish': ('sv', 'swe', 'swedish'),
         'danish': ('da', 'dan', 'danish'), 'norwegian': ('no', 'nor', 'norwegian'), 'finnish': ('fi', 'fin', 'finnish'), 'romanian': ('ro', 'rom', 'romanian'), 'greek': ('el', 'gre', 'greek')}


def families(files):
    """{family suffix: {language: [(index, size)]}} for the language archives of a file list."""
    found = {}
    for index, row in enumerate(files[:MAX_FILES] if isinstance(files, list) else []):
        name = str(row.get('name') or '') if isinstance(row, dict) else ''
        match = SELECTIVE.fullmatch(name.replace('\\', '/').rsplit('/', 1)[-1])
        language = TOKENS.get(match.group(1).lower()) if match else None
        if language:
            position = row.get('index') if type(row.get('index')) is int else index
            size = row.get('size') if type(row.get('size')) is int and row['size'] >= 0 else 0
            found.setdefault(match.group(2).lower(), {}).setdefault(language, []).append((position, size))
    return {suffix: languages for suffix, languages in found.items() if len(languages) > 1}


def selection(files, language):
    """(file indexes to skip, bytes saved, languages kept) for this preferred language; ([], 0, []) when nothing applies."""
    skip, saved, kept = [], 0, set()
    for languages in families(files).values():
        keep = language if language in languages else 'english' if 'english' in languages else None
        if keep is None:
            continue
        kept.add(keep)
        for other, rows in languages.items():
            if other != keep:
                skip.extend(index for index, _ in rows)
                saved += sum(size for _, size in rows)
    return sorted(set(skip)), saved, sorted(kept)


def apply(client, job, torrent, language, log=None):
    """Job fields to record, once the torrent's file list exists. {} while it is not known yet or nothing is wanted."""
    if not language or job.get('language_files') is not None or job.get('update_mode') or job.get('repair_mode'):
        return {}
    digest = str(torrent.get('hash') or '')
    if not re.fullmatch(r'[0-9a-fA-F]{40}|[0-9a-fA-F]{64}', digest) or str(torrent.get('state') or '') in ('metaDL', 'forcedMetaDL', 'checkingResumeData'):
        return {}
    try:
        files = client.files(digest)
        if not files:
            return {}
        skip, saved, kept = selection(files, language)
        if skip:
            client.set_file_priority(digest, skip, 0)
    except Exception as exc:  # The transfer itself must never fail on this: everything is then downloaded.
        if log:
            log('warning', f'choix de langue du torrent {job.get("id")}: {type(exc).__name__}')
        return {'language_files': {'language': language, 'skipped': 0, 'saved_bytes': 0, 'kept': [], 'error': True}}
    if skip and log:
        log('info', f'torrent {job.get("id")}: {len(skip)} archive(s) de langue non téléchargée(s), {saved} octets évités, langue gardée : {", ".join(kept)}')
    every = sorted({name for languages in families(files).values() for name in languages})
    return {'language_files': {'language': language, 'skipped': len(skip), 'saved_bytes': saved, 'kept': kept, **({'languages': every} if skip else {})}}


def _rows(files):
    """[(index, language, family, file row)] of the language archives of a file list."""
    out = []
    for index, row in enumerate(files[:MAX_FILES] if isinstance(files, list) else []):
        match = SELECTIVE.fullmatch(str(row.get('name') or '').replace('\\', '/').rsplit('/', 1)[-1]) if isinstance(row, dict) else None
        language = TOKENS.get(match.group(1).lower()) if match else None
        if language:
            out.append((row.get('index') if type(row.get('index')) is int else index, language, match.group(2).lower(), row))
    return out


def _done(row):
    return float(row.get('progress') or 0) >= 0.9999


def follow(client, job, torrent, now, log=None):
    """While the transfer runs: give way when the swarm cannot provide the archive of the chosen language. Job fields."""
    info = job.get('language_files')
    if not isinstance(info, dict) or not info.get('skipped') or info.get('settled') or info.get('error'):
        return {}
    since = int(job.get('language_wait_since') or 0)
    idle = int(torrent.get('dlspeed') or 0) == 0 and str(torrent.get('state') or '') in ('stalledDL', 'downloading', 'forcedDL')
    if not idle:
        return {'language_wait_since': 0} if since else {}
    if not since:
        return {'language_wait_since': int(now)}
    if now - since < WAIT:
        return {}
    digest = str(torrent.get('hash') or '')
    try:
        files = client().files(digest) if re.fullmatch(r'[0-9a-fA-F]{40}|[0-9a-fA-F]{64}', digest) else None
        if not files:
            return {}
        rows = _rows(files)
        mine = {index for index, *_ in rows}
        if any(int(row.get('priority') or 0) > 0 and not _done(row) for index, row in enumerate(files) if (row.get('index') if type(row.get('index')) is int else index) not in mine):
            return {'language_wait_since': int(now)}  # The game itself is still missing: this is not about a language.
        missing = [(index, language, family) for index, language, family, row in rows if int(row.get('priority') or 0) > 0 and not _done(row)]
        if not missing:
            return {}
        if not info.get('fallback'):
            families = {family for _, _, family in missing}
            wider = [index for index, language, family, row in rows if family in families and int(row.get('priority') or 0) == 0
                     and (language == 'english' or not any(l == 'english' for _, l, f, _ in rows if f == family))]
            if wider:
                client().set_file_priority(digest, wider, 1)
                if log:
                    log('info', f'torrent {job.get("id")}: archive de langue « {info.get("language")} » introuvable chez les pairs — {len(wider)} autre(s) archive(s) de langue demandée(s)')
                return {'language_files': {**info, 'fallback': True, 'skipped': max(0, int(info.get('skipped') or 0) - len(wider))}, 'language_wait_since': int(now)}
        complete = {(language, family) for _, language, family, row in rows if _done(row)}
        if all(any(f == family for _, f in complete) for _, _, family in missing):
            client().set_file_priority(digest, [index for index, _, _ in missing], 0)
            kept = sorted({language for language, _ in complete})
            if log:
                log('info', f'torrent {job.get("id")}: archive(s) de langue toujours introuvable(s) — installation avec : {", ".join(kept)}')
            return {'language_files': {**info, 'fallback': True, 'settled': True, 'kept': kept}, 'language_wait_since': 0}
    except Exception as exc:  # Never the reason a transfer fails.
        if log:
            log('warning', f'repli de langue du torrent {job.get("id")}: {type(exc).__name__}')
    return {'language_wait_since': int(now)}


def prepare_selective(pipe, job, installer):
    """Before the installer of a repack runs: remove the language archives that are not complete, name the languages left out.

    Returns the file-name codes of those languages (for the final verification). Nothing is removed when it cannot be
    told which archives are complete."""
    info = job.get('language_files')
    try:
        folder = Path(installer).parent
        present = [path for path in sorted(folder.iterdir())[:MAX_FILES] if SELECTIVE.fullmatch(path.name) and path.is_file() and not path.is_symlink()]
        info = info if isinstance(info, dict) else {}
        if not present:
            return ()
        complete, skipped, known = None, set(), set(info.get('languages') or [])
        try:
            digest = str(job.get('hash') or '')
            files = pipe.qbit.client().files(digest) if re.fullmatch(r'[0-9a-fA-F]{40}|[0-9a-fA-F]{64}', digest) else None
            if files:
                complete = {str(row.get('name') or '').replace('\\', '/').rsplit('/', 1)[-1].casefold() for _, _, _, row in _rows(files) if _done(row)}
                skipped = {str(row.get('name') or '').replace('\\', '/').rsplit('/', 1)[-1].casefold() for _, _, _, row in _rows(files)
                           if row.get('priority') == 0 and not _done(row)}
                known |= {language for _, language, _, _ in _rows(files)}
        except Exception:
            complete = None
        # Black Ops II · FitGirl: the other languages were
        # skipped in qBittorrent itself, not by GameDeck; their archives were on disk at full size, nearly empty, and the
        # installer stopped at 77 % on « Unarc -14 ». An archive qBittorrent was told to skip and that is not complete is
        # removed too, whoever made that choice; otherwise only a choice GameDeck made itself is acted on.
        own = bool(info.get('skipped') or info.get('fallback'))
        if not own and not skipped:
            return ()
        kept = set(info.get('kept') or [])
        left_out, staying = set(known), set()  # Every language of the repack that will not be there, removed now or never downloaded.
        from .safety import is_within
        for path in present:
            language = TOKENS.get(SELECTIVE.fullmatch(path.name).group(1).lower())
            whole = (path.name.casefold() in complete if complete is not None else language in kept) if own else path.name.casefold() not in skipped
            if whole or not language or not is_within(path, pipe.root):
                staying.add(language)
                continue
            path.unlink()
            left_out.add(language)
        left_out -= staying
        if left_out and (sorted(left_out) != info.get('left_out') or sorted(staying - {None}) != info.get('kept')):
            pipe._patch(job['id'], language_files={**info, 'kept': sorted(staying - {None}), 'left_out': sorted(left_out)})
            pipe._log('info', f'installation {job.get("id")}: archives de langue incomplètes retirées avant l’installeur — {", ".join(sorted(left_out))}')
        return language_marks(left_out)
    except OSError as exc:
        pipe._log('warning', f'préparation des archives de langue {job.get("id")}: {type(exc).__name__}')
        return ()


def language_marks(languages):
    """Codes carried by the files of these languages, longest first."""
    return tuple(sorted({code for language in languages for code in CODES.get(language, ())}, key=lambda code: (-len(code), code)))


def carries(path, marks):
    """True when a file name carries one of the codes: `IntroGame_es-419.mp4`, `Localization/fr/Game.locres`, `audio_ru.pak`."""
    name = str(path or '').casefold().replace('\\', '/')
    stem = name.rsplit('.', 1)[0] if '.' in name.rsplit('/', 1)[-1] else name
    return any(re.search(r'(?:^|[_/ .-])' + re.escape(code) + r'(?:$|[_/ .])', stem) for code in marks)
