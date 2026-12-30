"""Pinned upstream user runtimes. No dependency on a host package manager."""
import platform
from pathlib import Path

PYTHON_VERSION='3.13.18'
PYTHON_BUILD='20261110'
PYTHON_SHA={
 'x86_64':'f2d2199eb25880e07863b391cf7124e7ffa1338b0d65600dfcec117c4223a7fb',
 'aarch64':'55c00325f7c1fddf325dfc621aabdfbbac4dc54adda224af88ec411dc12db239',
}
ZIPAPPS={
 'umu':{'version':'1.4.4','binary':'umu-run','repo':'Open-Wine-Components/umu-launcher','tag':'1.4.4',
   'name':'umu-launcher-1.4.4-zipapp.tar','sha256':'eb590691841f7fad3fc3ad8fd5db4ccb87849fe7948e62b28ece7a4ee48cc851','member':'umu/umu-run'},
 'gogdl':{'version':'1.4.0','binary':'gogdl','repo':'Heroic-Games-Launcher/heroic-gogdl','tag':'v1.4.0',
   'names':{'x86_64':'gogdl_linux_x86_64','aarch64':'gogdl_linux_arm64'},
   'hashes':{'x86_64':'2aa2b59c83d3bfbe7b60ead91c6297b263b5d1e6c233a04b7409bafe26738f02',
             'aarch64':'3df71cb07603b5d17fd914c96d17e4b381fad5a5705dc7dd3e3ff7a3856c6cc3'}},
}

def host_arch():
 if platform.system()!='Linux':return ''
 return {'amd64':'x86_64','x86_64':'x86_64','aarch64':'aarch64','arm64':'aarch64'}.get(platform.machine().lower(),'')

def managed_tool(home, name):
 kind={'python3':'python','umu-run':'umu','gogdl':'gogdl','bwrap':'bubblewrap','Xvfb':'xvfb'}.get(name)
 return Path(home)/'.local/share/gamedeck/tools'/f'{kind}-managed'/'bin'/name if kind else None
