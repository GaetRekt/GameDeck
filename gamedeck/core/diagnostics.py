from .platform_info import detect_platform
import shutil, platform
class Diagnostics:
    TOOLS=["steam","gamescope","wine","lutris","aria2c","qbittorrent","flatpak"]
    def run(self):
        return {"platform":platform.platform(),"os":detect_platform(),"tools":{x:shutil.which(x) for x in self.TOOLS}}
