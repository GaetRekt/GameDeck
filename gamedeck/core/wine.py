import asyncio, os, shutil
from pathlib import Path
from .redaction import redact_text
class WineRunner:
    def __init__(self,home,user_context=None):
        self.home=Path(home);self.user=user_context;self.prefix_root=self.home/"Games/GameDeck/Prefixes"
        if self.user:self.user.ensure_dir(self.prefix_root)
        else:self.prefix_root.mkdir(parents=True,exist_ok=True)
    def available(self):return shutil.which("wine") is not None
    def prefix(self,game_id):return self.prefix_root/game_id
    async def initialize(self,game_id):
        wine=shutil.which("wine")
        if not wine:return {"ok":False,"error":"wine not found"}
        env=(self.user.env() if self.user else os.environ.copy());env["WINEPREFIX"]=str(self.prefix(game_id))
        cmd=[wine,"wineboot","-u"]
        if self.user:cmd=self.user.command(cmd,env=env)
        proc=await asyncio.create_subprocess_exec(*cmd,env=env,stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.PIPE)
        try:
            _,err=await proc.communicate()
        except asyncio.CancelledError:
            if proc.returncode is None:
                try:proc.terminate()
                except ProcessLookupError:pass
                try:await asyncio.wait_for(proc.wait(),3)
                except asyncio.TimeoutError:
                    try:proc.kill()
                    except ProcessLookupError:pass
                    await proc.wait()
            raise
        if self.user:await asyncio.to_thread(self.user.own,self.prefix(game_id),recursive=True)
        return {"ok":proc.returncode==0,"prefix":str(self.prefix(game_id)),"error":redact_text(err.decode(errors="replace"))[-1000:] if proc.returncode else None}
