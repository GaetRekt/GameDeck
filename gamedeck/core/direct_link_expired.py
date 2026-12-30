"""A hoster’s link that expired during a pause is asked again, not abandoned.

Mycopunk (Online-Fix, a console): a direct download paused before GameDeck reloaded went on after it,
then stopped at 30 % on « HTTP 403 ». The link kept on disk had expired meanwhile, and the signed-link renewal of an earlier version
needs what only the first request held. The job ended as any refused download; asking the install again from the
game's sheet then made a new job at 0 %, the 30 % left aside.

Now a refusal (401, 403 or 410) once bytes have come is read as an expired link: the job keeps its files and is marked
as one whose link must be asked again (as a link lost to a reload). GameDeck asks the same entry and the same
method once by itself (``direct_resume_after_reload.ask_again``) and the same job goes on from its files; asking it
again from the sheet does the same. Only when that fails does the next way to download come.
"""
from .i18n import tr
EXPIRED = ('Lien de l’hébergeur expiré pendant le téléchargement (HTTP {status}) — GameDeck le redemande ; sinon relancer '
           'depuis la fiche du jeu : le téléchargement reprendra où il en était.')
EXPIRED_EN = ('Host link expired during the download (HTTP {status}) — GameDeck asks for it again; otherwise start again '
              'from the game page: the download will resume where it was.')
REFUSED = (401, 403, 410)


def expired_after_bytes(job, diagnostic):
    job, diagnostic = job or {}, diagnostic or {}
    try:
        status = int(diagnostic.get('http_status') or job.get('http_status') or 0)
        came = float(job.get('progress') or 0) > 0 or bool(job.get('direct_completed'))
    except (TypeError, ValueError):
        return False
    return (status in REFUSED and came and job.get('type') == 'direct' and not job.get('update_mode')
            and bool(job.get('catalog_id')) and bool(job.get('source_id')))


def marked(patch):
    return {**patch, 'error': tr(EXPIRED, EXPIRED_EN).format(status=patch.get('http_status') or 403), 'direct_resume_requires_source': True, 'link_expired': True}
