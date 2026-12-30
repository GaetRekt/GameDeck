"""Shared Steam Store metadata primitives.

Kept separate so the public :mod:`store_metadata` module can remain a small stable
facade while index/search/matching responsibilities evolve independently.
"""
from .i18n import tr

class StoreRateLimited(RuntimeError):
    def __init__(self,retry_after=30):
        self.retry_after=max(1,int(retry_after or 30))
        super().__init__(tr(f'Le Magasin Steam limite les requêtes · réessayer dans ~{self.retry_after}s', f'Steam Store limits requests · try again in ~{self.retry_after}s'))
