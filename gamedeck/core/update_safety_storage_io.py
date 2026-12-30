import json
import os
import shutil
import uuid
from pathlib import Path
from .gil_friendly import cooperative_json_loads
from .atomic_io import atomic_read_text, atomic_write_text
from .update_safety_shared import _remove_path


class UpdateSafetyStorageIOMixin:
    @staticmethod
    def _atomic_json(path: Path, data):
        atomic_write_text(Path(path),json.dumps(data,ensure_ascii=False,indent=2),0o600)

    @staticmethod
    def _load_json(path: Path):return cooperative_json_loads(atomic_read_text(Path(path),encoding='utf-8',max_bytes=32*1024*1024))

    @staticmethod
    def _remove(path: Path):_remove_path(path)

    @staticmethod
    def _copy_atomic(src: Path, dst: Path):
        src,dst=Path(src),Path(dst);dst.parent.mkdir(parents=True,exist_ok=True)
        tmp=dst.with_name(f'.{dst.name}.gd-new-{uuid.uuid4().hex}')
        try:
            if src.is_symlink():os.symlink(os.readlink(src),tmp)
            else:shutil.copy2(src,tmp,follow_symlinks=False)
            os.replace(tmp,dst)
        except BaseException:
            try:_remove_path(tmp)
            except Exception:pass
            raise
