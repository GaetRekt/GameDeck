import shutil, subprocess
class LutrisIntegration:
    def __init__(self,user_context=None):self.user=user_context
    def available(self):return shutil.which("lutris") is not None
    def launch(self,slug):
        exe=shutil.which("lutris")
        if not exe:return {"ok":False,"error":"lutris not found"}
        cmd=[exe,f"lutris:rungame/{slug}"]
        if self.user:self.user.popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        else:subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return {"ok":True}
