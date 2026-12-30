"""Project transfers into operation rows without confusing download and install progress."""
import math
from .i18n import tr


def progress_fields(row):
    installing = row.get('status') == 'installing'
    value = row.get('install_progress') if installing else row.get('progress')
    if installing and row.get('install_stage') == 'extract' and 'install_stage_progress' in row:
        value = row['install_stage_progress']
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        number = float('nan')
    flag = row.get('install_progress_indeterminate') if installing else row.get('progress_indeterminate')
    active = row.get('status') in {'installing', 'downloading', 'queued', 'verifying', 'paused'}
    unknown = not math.isfinite(number) or (flag is True and active)
    return {'progress': None if unknown else max(0, min(100, number)), 'indeterminate': unknown}


def pace_fields(row):
    """The line of the operations centre says the step and the time left, and its
    stop dialog says what the stop throws away. Nothing here is invented: a missing measure stays 0."""
    def number(value):
        try: value = float(value)
        except (TypeError, ValueError, OverflowError): return 0.0
        return value if math.isfinite(value) and value > 0 else 0.0
    installing = row.get('status') == 'installing'
    eta, size, progress = number(row.get('install_eta_seconds') if installing else row.get('eta')), number(row.get('size')), min(100.0, number(row.get('progress')))
    torrent = row.get('type') != 'direct' and (row.get('type') == 'torrent' or row.get('hash'))
    done = size * progress / 100 if torrent and size else min(size or float('inf'), number(row.get('downloaded')))
    return {'stage': str(row.get('install_stage') or '') if installing else '',
            'eta_seconds': int(eta) if eta < 8640000 else 0, 'bytes_done': int(done) if math.isfinite(done) else 0}


def transfer_operations(jobs, downloads):
    jobs, downloads = list(jobs), list(downloads)
    children = {str(row.get('id')): row for row in downloads}
    managed = {str(row['current_download_id']) for row in jobs
               if row.get('type') == 'direct' and row.get('current_download_id')}
    items = []
    for row in downloads:
        status = str(row.get('status') or '')
        if status in {'complete', 'cancelled', 'error'} or str(row.get('id')) in managed:
            continue
        items.append({'id': 'download:' + str(row.get('id')), 'kind': 'download',
                      'title': row.get('title') or tr('Téléchargement', 'Download'), 'status': status,
                      **progress_fields(row), **pace_fields(row), 'detail': row.get('target') or '', 'can_cancel': True})
    for row in jobs:
        status = str(row.get('status') or '')
        if status in {'installed', 'cancelled', 'error', 'failed'}:
            continue
        direct = row.get('type') == 'direct'
        telemetry = dict(row)
        if direct and status in {'queued', 'downloading'}:
            child = children.get(str(row.get('current_download_id'))) or {}
            if 'progress_indeterminate' in child:
                telemetry['progress_indeterminate'] = child['progress_indeterminate']
        kind = 'direct' if direct else 'torrent'
        items.append({'id': kind + ':' + str(row.get('id')), 'kind': kind,
                      'title': row.get('display_title') or row.get('title') or ('Direct' if direct else 'Torrent'), 'status': status,
                      **progress_fields(telemetry), **pace_fields(telemetry),
                      # The engine's own word for the state (« stoppedDL ») is no detail: the status already says it
                      'detail': row.get('error') or row.get('install_message') or ('' if row.get('state') else row.get('save_path')) or '',
                      'can_pause': status in {'queued', 'downloading'},   # A direct download is held and taken up again too
                      'can_resume': status == 'paused', 'can_cancel': True})
    return items
