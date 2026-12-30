from abc import ABC, abstractmethod
class Provider(ABC):
    id="base"; name="Base"; enabled=True
    @abstractmethod
    async def search(self, query): ...
    @abstractmethod
    async def resolve(self, game_id): ...
    async def variants(self, game_id):
        item=await self.resolve(game_id)
        return [item] if item else []
    def describe(self): return {"id":self.id,"name":self.name,"enabled":self.enabled}
