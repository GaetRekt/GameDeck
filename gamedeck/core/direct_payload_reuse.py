"""A direct download whose volumes are all on disk is installed from them, not fetched again.

Sons of the Forest: the three volumes (12 GB) were complete, the extraction failed on their
names, and asking the install again from the game's sheet made a new job that would have downloaded everything again
(it was paused at once). Torrents already took back a complete payload (`reusable_payload`); direct downloads now do
the same, for the same entry and the same method, and only when the job finished its transfer: it lists its volumes
(``part_files``, written once the last one is complete) and every one of them is still there. A job cancelled by the
player is never taken back, nor an update job.
"""
from .torrent_payload_state import reusable_payload


def same_download(item):
    catalog_id, source_id, variant = item.get('catalog_id'), item.get('id'), item.get('catalog_variant_id')

    def match(job):
        return (job.get('type') == 'direct' and bool(catalog_id) and job.get('catalog_id') == catalog_id and bool(job.get('part_files'))
                and job.get('status') != 'cancelled' and not job.get('update_mode')
                and bool((source_id and job.get('source_id') == source_id) or (variant and job.get('catalog_variant_id') == variant)))
    return match


def reused(pipe, item):
    if (item or {}).get('update_mode'):
        return None
    return reusable_payload(pipe, same_download(item or {}))
