"""The releases of a compact index become rows as they are read.

A GameSourceHub compact index is one JSON document: `items` (the releases), then `games`. It was parsed whole —
51 194 releases of a console's main source: 740 MB of raw objects at once — and its releases were then
turned into rows one by one, each raw release freed as it went. The rows keep the strings of the raw releases, so
the memory the raw containers gave back stayed scattered among them and was never returned: 884 MB of backend for
382 MB of rows.

`RowsAsRead` is given to the streaming parser (`json_stream`, `element_hook`): each release is turned into its row
the moment it is decoded, and the raw release is gone before the next one is read. Nothing a row is made of depends
on what follows `items` in the document — `build_gsh_row` reads constants of `index_meta` and the provider's own
contract — so the rows are, value for value, the ones the whole document gave
(checked by a test, and on a real feed: the same print for 51 194 rows).

The entries of `games` are taken the same way: of each, what the rows will be given (`GameBrief`) is kept, and the
entry is gone before the next is read. The rows are decorated afterwards, as before — a document that describes a
game twice gives the second description, as it did.

Only for a document that says it is a compact index *before* its `items`; anything else is returned as it was read,
and normalised afterwards as before.
"""
from ..core.json_stream import DROP, StreamedDocument
from .gamesourcehub_index import GSH_INDEX_SCHEMA, GameBrief, index_meta
from .gamesourcehub_row import build_gsh_row


class RowsAsRead:
    """`element_hook` for one fetch of one provider. `rows`: how many releases became rows; `used`: whether any
    element of `items` was seen as a release of a compact index; `games`: what is kept of each entry of `games`
    (the last one of an identifier, as `index_game_map`), `games_read` how many entries there were."""

    def __init__(self, provider):
        self.provider, self.shadow, self.rows, self.used, self.games, self.games_read = provider, None, 0, False, None, 0

    def __call__(self, key, value, _text, doc):
        if key not in ('items', 'games') or not isinstance(doc, dict) or doc.get('schema') != GSH_INDEX_SCHEMA:return value
        if key == 'games':
            if self.games is None:self.games = {}
            if isinstance(value, dict):
                self.games_read += 1
                gid = str(value.get('canonical_game_id') or '').strip()
                if gid:self.games[gid] = GameBrief(value)
            return DROP
        self.used = True
        if not (isinstance(value, dict) and value.get('title')):return DROP      # as the filter before normalisation
        if self.shadow is None:self.shadow = self.provider._gsh_shadow(index_meta(doc))
        row = build_gsh_row(self.shadow, value, self.rows, True)
        self.rows += 1
        return row


def takes_a_hook(fetch):
    """Whether this `_fetch_url` is one that passes an `element_hook` on — not a double a test or a custom provider
    put in its place."""
    code = getattr(getattr(fetch, '__func__', fetch), '__code__', None)
    return code is not None and 'element_hook' in code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]


def fetch_index(provider, url, progress, timeout):
    """The compact index at `url`, its releases already rows when it is one (`doc.rows_as_read`)."""
    if not takes_a_hook(provider._fetch_url):return provider._fetch_url(url, progress, timeout=timeout)
    hook = RowsAsRead(provider)
    doc = provider._fetch_url(url, progress, timeout=timeout, element_hook=hook)
    if isinstance(doc, StreamedDocument):
        if hook.used and isinstance(doc.get('items'), list):doc.rows_as_read = hook.rows
        if hook.games is not None:doc.games_as_read, doc.games_read = hook.games, hook.games_read
    return doc
