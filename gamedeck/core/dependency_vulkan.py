"""AMD Vulkan driver detection for Proton/DXVK (64-bit and 32-bit)."""
import json
from pathlib import Path

VULKAN_ICD_DIRS=('/usr/share/vulkan/icd.d','/etc/vulkan/icd.d','/usr/local/share/vulkan/icd.d')
VULKAN_LIB_DIRS=('/usr/lib','/usr/lib64','/usr/lib32','/usr/lib/x86_64-linux-gnu','/usr/lib/i386-linux-gnu')


def _unified_radv_classes(manifest, lib_dirs):
    """Mesa's architecture-neutral manifest requires actual ELF class evidence.

    Read only a bounded manifest and five ELF bytes; never load a driver in Decky.
    An absolute library path identifies that one file, not both architectures.
    """
    try:
        if manifest.stat().st_size > 65536:return set()
        library=json.loads(manifest.read_text(encoding='utf-8'))['ICD']['library_path']
        if not isinstance(library,str) or Path(library).name != 'libvulkan_radeon.so':return set()
        paths=[Path(library)] if Path(library).is_absolute() else (
            [manifest.parent/library] if '/' in library else [Path(d)/library for d in lib_dirs])
        classes=set()
        for path in paths:
            try:
                with path.open('rb') as fh:header=fh.read(5)
                if len(header) == 5 and header[:4] == b'\x7fELF' and header[4] in (1,2):classes.add(header[4])
            except OSError:continue
        return classes
    except (OSError,ValueError,KeyError,TypeError):return set()


def vulkan_amd_probe(dirs=VULKAN_ICD_DIRS, lib_dirs=VULKAN_LIB_DIRS):
    """RADV legacy/unified or AMDVLK manifests. Returns (ok64, ok32, names)."""
    found=[];classes=set()
    for d in dirs:
        try:
            for p in Path(d).glob('*.json'):
                found.append(p.name.lower())
                if p.name.lower() == 'radeon_icd.json':classes.update(_unified_radv_classes(p,lib_dirs))
        except OSError:continue
    ok64=2 in classes or any(n in found for n in ('radeon_icd.x86_64.json','amd_icd64.json'))
    ok32=1 in classes or any(n in found for n in ('radeon_icd.i686.json','amd_icd32.json'))
    return ok64,ok32,sorted({n for n in found if n.startswith(('radeon_icd','amd_icd'))})
