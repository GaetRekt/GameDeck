"""Hydra/GameSourceHub release row parser."""
import re
from .release_metadata_shared import _GENERIC_FILE_TITLES, _norm_spaces
from .release_metadata_transport import first_uri, magnet_fields, _stem_download_name, transport_fingerprint, extract_artwork
from .release_metadata_identity import looks_like_non_title, looks_like_placeholder_title, identity_title
from .release_metadata_title import clean_release_title, match_title_variant, extract_version, infer_runner, _fallback_file_title

def parse_release(item):
    raw = str(item.get("title") or item.get("name") or item.get("game") or "Untitled").strip()
    uri = first_uri(item)
    mag = magnet_fields(uri)
    file_title = _stem_download_name(mag["dn"])

    cleaned = clean_release_title(raw)
    fingerprint = transport_fingerprint(uri)
    # Do not normally use magnet dn= as the public title: it is often intentionally
    # short. The exception is strong non-title/forum text or an exact placeholder,
    # where dn= is the only trustworthy game name available in this feed.
    noisy = looks_like_non_title(raw) or looks_like_non_title(cleaned)
    placeholder = looks_like_placeholder_title(cleaned or raw)
    usable_file = bool(file_title and file_title.casefold() not in _GENERIC_FILE_TITLES and len(file_title) >= 2)
    fallback_file = _fallback_file_title(file_title) if usable_file else ""
    identity_unreliable = False
    if (noisy or placeholder) and usable_file:
        display = fallback_file or file_title
    elif placeholder:
        # Never merge unrelated broken rows into one giant "Jeu Inconnu" entry.
        # A short transport token is stable enough to keep them separate, but the
        # marker below prevents automatic Steam matching of these unidentifiable rows.
        token = (fingerprint.rsplit(":", 1)[-1][:8] if fingerprint else "sans-id")
        display = f"Jeu inconnu · {token}"
        identity_unreliable = True
    elif cleaned and len(cleaned) <= 150:
        display = cleaned
    elif usable_file:
        display = file_title
    else:
        display = cleaned or raw or "Untitled"
        identity_unreliable = looks_like_placeholder_title(display)
    # The filename itself often carries a version suffix. Use its cleaned base only
    # for identity inference; keep the original filename in search candidates.
    file_identity = clean_release_title(file_title) or file_title
    identity = identity_title(display, file_identity)

    candidates = []
    candidate_values = (display, identity, file_title, file_identity, match_title_variant(display), match_title_variant(identity), match_title_variant(file_title)) if identity_unreliable else (display, identity, cleaned, file_title, file_identity, match_title_variant(display), match_title_variant(identity), match_title_variant(cleaned), match_title_variant(file_title))
    for x in candidate_values:
        x = _norm_spaces(x)
        if x and x.casefold() not in {y.casefold() for y in candidates}:
            candidates.append(x)

    version = str(item.get("version") or "").strip() or extract_version(raw)
    size = 0
    raw_size = item.get("fileSize") or item.get("size")
    if isinstance(raw_size, int):
        size = raw_size
    elif isinstance(raw_size, str) and raw_size.strip().isdigit():
        size = int(raw_size.strip())
    if not size:
        size = mag["size_bytes"]

    tags = re.findall(r"\[([^\]]+)\]", raw)
    return {
        "title": display,
        "identity_title": identity or display,
        "release_title": raw,
        "search_titles": candidates,
        "version": version,
        "uri": uri,
        "transport_fingerprint": fingerprint,
        "identity_unreliable": identity_unreliable,
        "filename_hint": mag["dn"],
        "size_bytes": size,
        "upload_date": item.get("uploadDate") or item.get("date") or "",
        "tags": tags,
        "runner_hint": infer_runner(raw, item.get("runner") or "auto"),
        "artwork": extract_artwork(item),
    }
