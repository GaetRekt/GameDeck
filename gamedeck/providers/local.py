from .base import Provider
class LocalProvider(Provider):
    id="local"; name="Local executable"
    async def search(self, query): return []
    async def resolve(self, game_id): return None
