"""Lightweight manifests for successful game updates.

Unlike rollback snapshots these manifests never contain file contents.  They preserve
only the relative paths created/replaced by the latest overlays, so diagnostics can
explain exactly what an update touched even when ``update_backup`` is disabled.
"""
from __future__ import annotations

import gzip
import json
import os
import re
import time
import uuid
from pathlib import Path

from .safety import safe_id
from .i18n import tr


class UpdateSafetyManifestMixin:
    # A small summary index (manifests/index.json) answers the listings. Before,
    # every listing gunzipped + parsed every manifest of every game — each can hold tens
    # of thousands of paths — and the game page asks for it on every open.
    def _manifest_index(self):
        return self.manifests/'index.json'

    @staticmethod
    def _manifest_summary(name,doc):
        meta=dict(doc.get('metadata') or {})
        return {'id':name,'created_at':float(doc.get('created_at') or 0),
                'game_id':str(meta.get('game_id') or ''),'catalog_id':str(meta.get('catalog_id') or ''),
                'target':str(doc.get('target') or ''),'created_count':int(doc.get('created_count') or 0),
                'modified_count':int(doc.get('modified_count') or 0),'touched_count':int(doc.get('touched_count') or 0),'retired_count':int(doc.get('retired_count') or 0),
                'metadata':meta}

    def _manifest_rows_scan(self):
        rows=[]
        if not self.manifests.exists():return rows
        for p in self.manifests.glob('*.json.gz'):
            try:
                with gzip.open(p,'rt',encoding='utf-8') as fh:doc=json.load(fh)
                if not isinstance(doc,dict) or int(doc.get('schema') or 0)!=1:continue
                rows.append(self._manifest_summary(p.name,doc))
            except (OSError,ValueError,TypeError):continue
        return rows

    def _manifest_save_index(self,rows):
        self.manifests.mkdir(parents=True,exist_ok=True)
        tmp=self._manifest_index().with_suffix('.json.tmp')
        tmp.write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
        os.chmod(tmp,0o600);os.replace(tmp,self._manifest_index())

    def _manifest_rows(self):
        with self._manifest_lock:
            if not self.manifests.exists():return []
            rows=None
            try:
                doc=json.loads(self._manifest_index().read_text(encoding='utf-8'))
                if isinstance(doc,list):
                    rows=[]
                    for r in doc:
                        if not isinstance(r,dict):continue
                        name=str(r.get('id') or '')
                        if Path(name).name!=name or not re.fullmatch(r'[A-Za-z0-9._-]+\.json\.gz',name):continue
                        if (self.manifests/name).is_file():rows.append(r)
            except (OSError,ValueError):rows=None
            on_disk={p.name for p in self.manifests.glob('*.json.gz')}
            if rows is None or {r['id'] for r in rows}!=on_disk:  # missing/stale index: rebuild once
                rows=self._manifest_rows_scan()
                try:self._manifest_save_index(rows)
                except OSError:pass
            return sorted(rows,key=lambda x:x['created_at'],reverse=True)

    def record_update_manifest(self,key,journal):
        """Persist path-only evidence after an overlay committed successfully."""
        with self._manifest_lock:
            key=safe_id(key or (journal.get('metadata') or {}).get('game_id') or 'game')
            # Read the existing summary *before* adding the new .json.gz.  With a valid
            # index this avoids forcing a full gzip reparse solely because the on-disk
            # set gained one file a few lines later.
            existing=self._manifest_rows()
            meta={k:v for k,v in dict(journal.get('metadata') or {}).items() if k!='library_before'}
            doc={
                'schema':1,'created_at':time.time(),'target':str(journal.get('target') or ''),
                'metadata':meta,'created':list(journal.get('created') or []),'modified':list(journal.get('backed') or []),
                'touched':list(journal.get('touched') or []),
            }
            doc['retired_count']=min(len(doc['modified']),int(journal.get('retired_count') or 0))  # taken away, not replaced
            doc['created_count']=len(doc['created']);doc['modified_count']=len(doc['modified'])-doc['retired_count'];doc['touched_count']=len(doc['touched'])
            name=f"{key}-{time.time_ns()}-{uuid.uuid4().hex[:8]}.json.gz"
            path=self.manifests/name;tmp=self.manifests/(name+'.tmp')
            self.manifests.mkdir(parents=True,exist_ok=True)
            with gzip.open(tmp,'wt',encoding='utf-8',compresslevel=6) as fh:json.dump(doc,fh,ensure_ascii=False,separators=(',',':'))
            os.chmod(tmp,0o600);os.replace(tmp,path)
            # Keep a small forensic trail per game without accumulating indefinitely.
            all_rows=[r for r in existing if r.get('id')!=name]+[self._manifest_summary(name,doc)]
            all_rows.sort(key=lambda x:x['created_at'],reverse=True)
            mine=[r for r in all_rows if safe_id(r.get('game_id') or '')==key]
            for old in mine[3:]:
                try:(self.manifests/old['id']).unlink()
                except OSError:pass
            dropped={r['id'] for r in mine[3:]}
            try:self._manifest_save_index([r for r in all_rows if r['id'] not in dropped])
            except OSError:pass
            return name

    def list_manifests(self,key=''):
        rows=self._manifest_rows()
        if key:
            wanted=safe_id(key);rows=[r for r in rows if safe_id(r.get('game_id') or '')==wanted]
        return rows

    def manifest_info(self,manifest_id):
        name=Path(str(manifest_id or '')).name
        if not name or name!=str(manifest_id) or not re.fullmatch(r'[A-Za-z0-9._-]+\.json\.gz',name):raise RuntimeError(tr('Manifeste de mise à jour invalide', 'Invalid update manifest'))
        path=self.manifests/name
        with gzip.open(path,'rt',encoding='utf-8') as fh:doc=json.load(fh)
        if not isinstance(doc,dict) or int(doc.get('schema') or 0)!=1:raise RuntimeError(tr('Manifeste de mise à jour corrompu', 'Corrupt update manifest'))
        return {'id':name,**doc}

    def clear_manifests(self,key=''):
        with self._manifest_lock:
            all_rows=self._manifest_rows()
            if key:
                wanted=safe_id(key);rows=[r for r in all_rows if safe_id(r.get('game_id') or '')==wanted]
            else:rows=list(all_rows)
            removed=0
            for row in rows:
                try:(self.manifests/row['id']).unlink();removed+=1
                except OSError:pass
            dropped={r['id'] for r in rows}
            try:self._manifest_save_index([r for r in all_rows if r.get('id') not in dropped])
            except OSError:pass
            return {'ok':True,'removed':removed}
