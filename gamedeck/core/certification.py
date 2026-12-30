"""Persistent the certification runs.

A campaign deliberately separates automated evidence from human validation.  A synthetic
or backend smoke test can never certify controller behaviour on the physical target by
itself: P0/P1/P2 steps remain pending until the user validates them from Gaming Mode.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from .redaction import redact_text
from .certification_retention import prune_old_runs

_SCHEMA = 1
_USER_RESULTS = {'pending', 'pass', 'fail', 'skipped'}
_AUTO_RESULTS = {'pending', 'pass', 'fail', 'warn', 'na'}

SCENARIOS = (
    # First priority — release blockers / controller and install fundamentals.
    {'id':'system-baseline','priority':'P0','label':'Machine / Steam / Decky',
     'description':'Valider que la session Steam/Decky, les runtimes et le stockage de base sont réellement utilisables.',
     'expected':'Les contrôles automatiques bloquants passent et l’interface reste utilisable à la manette.'},
    {'id':'controller-game-sheet','priority':'P0','label':'Navigation fiche Steam / non-Steam','target_view':'library',
     'description':'Tester Jouer → actions du Catalogue → Options du Catalogue → contrôles Steam, puis le chemin inverse.',
     'expected':'Aucun saut de focus, aucun contrôle inaccessible et ordre visuel = ordre manette.'},
    {'id':'modal-focus-return','priority':'P0','label':'Retour focus après modale','target_view':'library',
     'description':'Ouvrir/fermer plusieurs modales GameDeck depuis une fiche jeu.',
     'expected':'Le focus revient au contrôle appelant et ne tombe jamais sur body / hors arbre Steam.'},
    {'id':'direct-archive','priority':'P0','label':'Installation directe ZIP / RAR / 7z','target_view':'search',
     'description':'Télécharger une source directe puis laisser GameDeck extraire, déplacer et détecter le launcher.',
     'expected':'Téléchargement → extraction → move → launcher → commit, avec chemins et progression visibles.'},
    {'id':'multipart-archive','priority':'P0','label':'Installation multipart','target_view':'search',
     'description':'Tester un vrai ensemble .partNN.rar, .7z.001 ou ZIP split.',
     'expected':'Tous les volumes sont reconnus, 7-Zip part du bon volume et la destination finale est correcte.'},
    {'id':'install-resume','priority':'P0','label':'Reprise après interruption / reload','target_view':'downloads',
     'description':'Interrompre/recharger Decky pendant un transfert ou avant la finalisation, puis reprendre.',
     'expected':'Le job reste visible et reprenable sans recommencer ni rester bloqué à “prêt à installer”.',
     'disruptive':True},
    {'id':'plugin-update-during-transfer','priority':'P0','label':'MAJ GameDeck pendant transfert','target_view':'plugin-update',
     'description':'Déclencher une mise à jour GameDeck alors qu’un téléchargement/une installation devient actif.',
     'expected':'La version est téléchargée/stagée si possible, mais aucun swap du plugin actif avant retour idle.',
     'disruptive':True},
    {'id':'large-catalog','priority':'P0','label':'Catalogue 100+ Mo','target_view':'catalog',
     'description':'Synchroniser/ouvrir un gros catalogue et naviguer pendant/juste après son chargement.',
     'expected':'Progression visible, UI réactive, pas de freeze et mémoire/index libérés après période idle.'},
    {'id':'catalog-cleanup','priority':'P0','label':'Nettoyage catalogue conservateur','target_view':'catalog',
     'description':'Vérifier les sources après disparition volontaire d’une entrée de test.',
     'expected':'Seules les entrées réellement absentes disparaissent ; jeu installé/adopté et raccourcis externes restent intacts.',
     'disruptive':True},

    # Second priority — transports, metadata, compatibility and transactional maintenance.
    {'id':'qbittorrent-flow','priority':'P1','label':'qBittorrent complet','target_view':'qbit',
     'description':'Ajouter/pause/reprendre/annuler un torrent GameDeck et vérifier la page Téléchargements.',
     'expected':'États cohérents avant/après reprise Decky et aucune disparition prématurée.'},
    {'id':'http-fallback','priority':'P1','label':'HTTP aria2 → urllib','target_view':'downloads',
     'description':'Tester une source directe et, si possible, provoquer un échec aria2 compatible avec le fallback.',
     'expected':'La cause aria2 est loggée et urllib prend le relais sans masquer la progression.'},
    {'id':'metadata-bind-artwork','priority':'P1','label':'Bind métadonnées / artwork','target_view':'library',
     'description':'Tester un jeu connu : titre brut/normalisé, IDs, candidats et artwork.',
     'expected':'Le bon jeu est associé ; candidats faibles refusés ; raisons de score visibles.'},
    {'id':'missing-artwork-repair','priority':'P1','label':'Réparation image manquante','target_view':'library',
     'description':'Choisir un jeu actuellement sans image et lancer le diagnostic/réparation.',
     'expected':'Aliases/IDs/providers sont tracés et l’artwork est appliqué quand une source fiable existe.'},
    {'id':'onlinefix-runtime','priority':'P1','label':'Online-Fix / coop-multi','target_view':'library',
     'description':'Tester un jeu dont le payload contient Online-Fix.',
     'expected':'Détection post-extraction correcte et arguments/runtime appliqués automatiquement sans toucher LinuxRuleZ.'},
    {'id':'game-update','priority':'P1','label':'Mise à jour d’un jeu in-place','target_view':'library',
     'description':'Passer d’une version locale N à N+1 dans le dossier existant.',
     'expected':'Bonne version, bonne méthode de source, overlay transactionnel et rollback disponible sur erreur.'},
    {'id':'shortcut-coexistence','priority':'P1','label':'UnifyDeck / raccourcis externes','target_view':'library',
     'description':'Tester avec un raccourci utilisateur ou UnifyDeck au nom proche/identique.',
     'expected':'GameDeck ne supprime ni ne réécrit un raccourci dont il ne peut pas prouver la propriété.'},
    {'id':'move-game','priority':'P1','label':'Déplacement transactionnel','target_view':'library',
     'description':'Déplacer un jeu GameDeck vers un autre disque/racine.',
     'expected':'Copie → vérification → rebase launcher → commit → Steam restage → suppression source seulement après succès.'},

    # Third priority — endurance and secondary functionality.
    {'id':'backup-restore','priority':'P2','label':'Backup / restauration','target_view':'settings',
     'description':'Créer un backup, modifier un état non critique, restaurer et vérifier le résultat.',
     'expected':'La restauration est cohérente et ne réintroduit pas d’état volatile/orphelin.',
     'disruptive':True},
    {'id':'suspend-resume','priority':'P2','label':'Veille / reprise',
     'description':'Mettre la machine en veille puis reprendre GameDeck.',
     'expected':'Téléchargements, qBittorrent, catalogue et navigation se réconcilient sans état fantôme.',
     'disruptive':True},
    {'id':'long-session','priority':'P2','label':'Session longue',
     'description':'Utiliser GameDeck plusieurs heures avec catalogue et transferts.',
     'expected':'Pas de fuite/freeze, polling raisonnable et diagnostic toujours exportable.'},
    {'id':'notifications','priority':'P2','label':'Notifications','target_view':'downloads',
     'description':'Observer transferts, erreurs, updates et fin d’installation.',
     'expected':'Pas de spam, doublon, toast obsolète ou message incompatible avec l’état réel.'},
)


def _now():
    return int(time.time())


def _safe_run_id(version: str):
    stamp = time.strftime('%Y%m%d-%H%M%S')
    safe = re.sub(r'[^A-Za-z0-9._-]+', '-', str(version or 'unknown')).strip('-')[:48]
    suffix=f'{time.time_ns()%1_000_000:06d}'
    return f'cert-{safe}-{stamp}-{suffix}'


def _clone_step(spec):
    return {
        **spec,
        'auto': {'status':'pending','detail':'Pas encore évalué','checked_at':0,'evidence':{}},
        'user': {'status':'pending','validated_at':0,'attempts':0},
        'authorized_at': 0,
        'last_failure_snapshot': '',
    }


class CertificationManager:
    def __init__(self, settings_dir, version, logs=None):
        self.root = Path(settings_dir) / 'certification'
        self.runs = self.root / 'runs'
        self.current_file = self.root / 'current.json'
        self.version = str(version or '')
        self.logs = logs
        self._lock = threading.RLock()
        self.root.mkdir(parents=True, exist_ok=True)
        self.runs.mkdir(parents=True, exist_ok=True)
        self._chmod(self.root, 0o700); self._chmod(self.runs, 0o700)

    @staticmethod
    def _chmod(path, mode):
        try: os.chmod(path, mode)
        except OSError: pass

    def _run_path(self, run_id):
        safe = re.sub(r'[^A-Za-z0-9._-]+', '-', str(run_id or ''))[:120]
        return self.runs / f'{safe}.json'

    def _event_path(self, run_id):
        return self._run_path(run_id).with_suffix('.jsonl')

    def _snapshot_path(self, run_id, step_id, stamp):
        safe_step = re.sub(r'[^A-Za-z0-9._-]+', '-', str(step_id or 'step'))[:64]
        d = self.runs / f'{re.sub(r"[^A-Za-z0-9._-]+", "-", str(run_id))[:120]}-snapshots'
        d.mkdir(parents=True, exist_ok=True); self._chmod(d, 0o700)
        return d / f'{stamp}-{safe_step}.json'

    def _read(self, path, default=None):
        try:
            value = json.loads(Path(path).read_text(encoding='utf-8'))
            return value
        except (OSError, ValueError, TypeError):
            return default

    def _atomic_write(self, path, value):
        path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + '.tmp')
        tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
        self._chmod(tmp, 0o600); os.replace(tmp, path); self._chmod(path, 0o600)

    def _append_event(self, run, kind, step_id='', detail='', **extra):
        event = {'ts':_now(),'run_id':run.get('run_id'),'kind':str(kind)[:80]}
        if step_id: event['step_id'] = str(step_id)[:80]
        if detail: event['detail'] = redact_text(str(detail))[:1200]
        for k,v in extra.items():
            if v is None: continue
            if isinstance(v, str): event[str(k)[:60]] = redact_text(v)[:1200]
            elif isinstance(v, (int,float,bool)): event[str(k)[:60]] = v
            elif isinstance(v, (list,dict)): event[str(k)[:60]] = v
        line = json.dumps(event, ensure_ascii=False, default=str) + '\n'
        path = self._event_path(run.get('run_id'))
        try:
            with open(path, 'a', encoding='utf-8', errors='backslashreplace') as fh: fh.write(line)
            self._chmod(path, 0o600)
        except OSError:
            pass
        logline = f"[CERT][{run.get('run_id')}]"
        if step_id: logline += f"[{step_id}]"
        logline += f" {kind}"
        if detail: logline += f" · {redact_text(str(detail))[:600]}"
        try:
            if self.logs is not None: self.logs.add('info' if kind not in {'USER FAIL','AUTO FAIL'} else 'warning', logline)
        except Exception:
            pass
        return event

    def _persist(self, run):
        run['updated_at'] = _now()
        self._atomic_write(self._run_path(run['run_id']), run)
        self._atomic_write(self.current_file, {'run_id':run['run_id'],'updated_at':run['updated_at']})

    def _resolve(self, run_id=''):
        rid = str(run_id or '')
        if not rid:
            rid = str((self._read(self.current_file,{}) or {}).get('run_id') or '')
        if not rid: return None
        run = self._read(self._run_path(rid), None)
        return run if isinstance(run, dict) else None

    def current_id(self):
        run = self._resolve()
        return str(run.get('run_id') or '') if run and str(run.get('release') or '')==self.version and run.get('status') in {'running','p0-ready'} else ''

    @staticmethod
    def _smoke_map(smoke):
        return {str(x.get('id')):x for x in (smoke or {}).get('checks') or [] if isinstance(x,dict)}

    @staticmethod
    def _auto(status, detail, evidence=None):
        status = status if status in _AUTO_RESULTS else 'pending'
        return {'status':status,'detail':redact_text(str(detail or ''))[:1200],'checked_at':_now(),'evidence':evidence or {}}

    def _apply_automatic_evidence(self, run, smoke=None, frontend=None, runtime=None):
        sm = self._smoke_map(smoke)
        fe = frontend if isinstance(frontend, dict) else {}
        sources = fe.get('sources') if isinstance(fe.get('sources'),dict) else {}
        runtime = runtime if isinstance(runtime, dict) else {}
        traces = runtime.get('recent_install_traces') if isinstance(runtime.get('recent_install_traces'),list) else []
        trace_stages = {str(ev.get('stage') or '') for row in traces for ev in (row.get('trace') or []) if isinstance(ev,dict)}
        transfers = runtime.get('transfers') if isinstance(runtime.get('transfers'),list) else []

        def step(sid):
            return next((x for x in run['steps'] if x.get('id')==sid), None)
        def set_auto(sid, status, detail, evidence=None):
            s=step(sid)
            if s is not None: s['auto']=self._auto(status,detail,evidence)

        blockers=[x for x in sm.values() if not x.get('ok') and x.get('severity')!='warn']
        warnings=[x for x in sm.values() if not x.get('ok') and x.get('severity')=='warn']
        if smoke:
            def check_evidence(rows):
                return [{'id':x.get('id'),'label':redact_text(str(x.get('label') or ''))[:180],
                         'detail':redact_text(str(x.get('detail') or ''))[:500],
                         'severity':x.get('severity')} for x in rows[:12]]
            detail=f"{len(sm)} contrôles · {len(blockers)} échec(s) · {len(warnings)} avertissement(s)"
            if blockers:
                first=blockers[0]; extra=' · '.join(x for x in (str(first.get('label') or ''),str(first.get('detail') or '')) if x)
                if extra: detail += ' · '+redact_text(extra)[:500]
            set_auto('system-baseline','fail' if blockers else ('warn' if warnings else 'pass'),detail,
                     {'failed':[x.get('id') for x in blockers[:12]],'warnings':[x.get('id') for x in warnings[:12]],
                      'failed_checks':check_evidence(blockers),'warning_checks':check_evidence(warnings)})

        nav=sources.get('steam_page_nav') or {}; comp=sources.get('steam_play_companion') or {}; portal=sources.get('steam_play_portal') or {}
        nav_error=' · '.join(str(x.get('lastError') or '') for x in (nav,comp,portal) if isinstance(x,dict) and x.get('lastError'))
        if nav or comp or portal:
            healthy=not nav_error and (bool(comp.get('hostFound')) or bool(portal.get('hostFound')) or bool(nav.get('active')))
            set_auto('controller-game-sheet','pass' if healthy else 'warn',
                     'Bridges fiche actifs' if healthy else ('Télémétrie fiche incomplète · '+nav_error).strip(' ·'),
                     {'page_nav':nav,'play_companion':comp,'play_portal':portal})

        trace=((fe.get('ui_trace') or {}) if isinstance(fe.get('ui_trace'),dict) else {})
        presses='\n'.join(map(str,trace.get('presses') or []))
        bad_focus=('→ Steam body' in presses or 'focus hors de l’arbre Steam' in presses or '→ body' in presses)
        if presses:
            set_auto('modal-focus-return','fail' if bad_focus else 'warn',
                     'Une perte de focus vers body a été observée' if bad_focus else 'Aucune perte vers body dans la fenêtre de trace ; validation humaine requise')

        if {'extract-plan','extract-done','move-plan','move-done','launcher-detected','library-commit','complete'}.issubset(trace_stages):
            set_auto('direct-archive','pass','Une chaîne extraction → déplacement → launcher → commit complète existe dans les traces récentes')
        if any(s.startswith('ysi-') for s in trace_stages) or any('multipart' in str(ev).lower() for row in traces for ev in row.get('trace') or []):
            set_auto('multipart-archive','warn','Traces d’extraction avancée détectées ; vérifier le jeu multipart choisi à la manette')
        if any(str(x.get('transport_fallback_reason') or '') for x in transfers):
            set_auto('http-fallback','pass','Un fallback HTTP est présent dans l’historique récent')

        qapi=sm.get('qbittorrent-api'); qbin=sm.get('qbittorrent-binary')
        if qapi or qbin:
            ok=bool((qapi or {}).get('ok') and (qbin or {}).get('ok'))
            set_auto('qbittorrent-flow','pass' if ok else 'warn','qBittorrent API + binaire OK' if ok else 'qBittorrent partiellement prêt')

        cat_bytes=int(runtime.get('catalog_bytes') or 0); cat_count=int(runtime.get('catalog_count') or 0)
        if cat_bytes:
            probe=float(runtime.get('catalog_probe_ms') or 0); rss=int(runtime.get('backend_rss_kib') or 0)
            set_auto('large-catalog','warn' if cat_bytes >= 100*1024*1024 else 'pending',
                     f'Catalogue actuel : {cat_count} jeu(x), {cat_bytes/1024/1024:.1f} MiB · probe {probe:.1f} ms · réactivité à valider humainement',
                     {'catalog_bytes':cat_bytes,'catalog_count':cat_count,'catalog_probe_ms':probe,'backend_rss_kib':rss,
                      'catalog_info':runtime.get('catalog_info') or {}})

        move=sm.get('move-journal')
        if move and move.get('ok'):
            set_auto('move-game','warn','Aucune transaction de déplacement inachevée ; un déplacement réel reste à valider')

        events=fe.get('events') if isinstance(fe.get('events'),list) else []
        gd_errors=[x for x in events[-80:] if isinstance(x,dict) and x.get('level')=='error']
        notif=sources.get('notifications') if isinstance(sources.get('notifications'),dict) else {}
        set_auto('notifications','warn' if gd_errors else 'pending',
                 f'{len(gd_errors)} erreur(s) frontend récente(s)' if gd_errors else ('Télémétrie notifications active · comportement des toasts à observer' if notif else 'Aucune erreur frontend récente ; comportement des toasts à observer'),
                 {'frontend_errors':gd_errors[-12:],'notifications':notif})

    def start(self, smoke=None, frontend=None, runtime=None):
        with self._lock:
            run_id=_safe_run_id(self.version)
            run={'schema':_SCHEMA,'run_id':run_id,'release':self.version,'created_at':_now(),'updated_at':_now(),
                 'status':'running','certified':False,'p0_ready':False,'frontend_version':str((frontend or {}).get('frontend_version') or ''),
                 'steps':[_clone_step(x) for x in SCENARIOS]}
            self._apply_automatic_evidence(run,smoke,frontend,runtime)
            self._persist(run); self._append_event(run,'START',detail=f'{len(run["steps"])} scénarios')
            prune_old_runs(self.runs, run_id)   # Bounded campaign history
            for s in run['steps']:
                a=s.get('auto') or {}
                if a.get('status') not in {'pending','na'}:
                    self._append_event(run,'AUTO '+str(a.get('status')).upper(),s['id'],a.get('detail') or '')
            return self._public(run)

    def refresh_auto(self, run_id='', smoke=None, frontend=None, runtime=None):
        with self._lock:
            run=self._resolve(run_id)
            if not run: return {'ok':False,'error':'Aucune campagne de certification'}
            self._apply_automatic_evidence(run,smoke,frontend,runtime); self._recompute(run); self._persist(run)
            self._append_event(run,'AUTO REFRESH',detail='preuves automatiques actualisées')
            return self._public(run)

    def authorize(self, step_id, run_id=''):
        with self._lock:
            run=self._resolve(run_id)
            if not run:return {'ok':False,'error':'Aucune campagne de certification'}
            s=next((x for x in run.get('steps',[]) if x.get('id')==step_id),None)
            if not s:return {'ok':False,'error':'Scénario inconnu'}
            if not s.get('disruptive'):return {'ok':True,**self._public(run)}
            s['authorized_at']=_now(); self._persist(run); self._append_event(run,'USER AUTHORIZE',step_id,'test perturbateur autorisé')
            return self._public(run)

    def validate(self, step_id, result, frontend=None, logs=None, run_id=''):
        result=str(result or '').lower()
        if result not in _USER_RESULTS - {'pending'}:return {'ok':False,'error':'Verdict invalide'}
        with self._lock:
            run=self._resolve(run_id)
            if not run:return {'ok':False,'error':'Aucune campagne de certification'}
            s=next((x for x in run.get('steps',[]) if x.get('id')==step_id),None)
            if not s:return {'ok':False,'error':'Scénario inconnu'}
            if s.get('disruptive') and result in {'pass','fail'} and not int(s.get('authorized_at') or 0):
                return {'ok':False,'error':'Autoriser d’abord ce test perturbateur'}
            user=s.setdefault('user',{})
            user['status']=result; user['validated_at']=_now(); user['attempts']=int(user.get('attempts') or 0)+1
            snapshot=''
            if result=='fail': snapshot=self.capture_snapshot(run,step_id,frontend=frontend,logs=logs)
            s['last_failure_snapshot']=snapshot
            self._recompute(run); self._persist(run)
            self._append_event(run,'USER '+result.upper(),step_id,'validation depuis Gaming Mode',snapshot=snapshot)
            return self._public(run)

    def reset_step(self, step_id, run_id=''):
        with self._lock:
            run=self._resolve(run_id)
            if not run:return {'ok':False,'error':'Aucune campagne de certification'}
            s=next((x for x in run.get('steps',[]) if x.get('id')==step_id),None)
            if not s:return {'ok':False,'error':'Scénario inconnu'}
            s['user']={'status':'pending','validated_at':0,'attempts':int((s.get('user') or {}).get('attempts') or 0)}
            self._recompute(run); self._persist(run); self._append_event(run,'RETEST',step_id,'remis en attente')
            return self._public(run)

    def capture_snapshot(self, run, step_id, frontend=None, logs=None):
        stamp=_now(); path=self._snapshot_path(run.get('run_id'),step_id,stamp)
        cutoff=datetime.now()-timedelta(seconds=45)
        selected=[]
        for row in logs or []:
            try: dt=datetime.fromisoformat(str(row.get('time') or ''))
            except Exception: dt=None
            if dt is None or dt>=cutoff:selected.append(row)
        payload={'run_id':run.get('run_id'),'step_id':step_id,'captured_at':stamp,
                 'frontend':frontend if isinstance(frontend,dict) else {},'logs':selected[-120:]}
        self._atomic_write(path,payload)
        self._append_event(run,'SNAPSHOT',step_id,'capture échec automatique',path=str(path))
        return str(path)

    def _recompute(self, run):
        p0=[s for s in run.get('steps',[]) if s.get('priority')=='P0']
        p0_user=all((s.get('user') or {}).get('status')=='pass' for s in p0)
        p0_auto=all((s.get('auto') or {}).get('status')!='fail' for s in p0)
        run['p0_ready']=bool(p0_user and p0_auto)
        steps=run.get('steps',[])
        all_terminal=all((s.get('user') or {}).get('status') in {'pass','fail','skipped'} for s in steps)
        all_user_pass=bool(steps) and all((s.get('user') or {}).get('status')=='pass' for s in steps)
        no_auto_fail=all((s.get('auto') or {}).get('status')!='fail' for s in steps)
        # Full certification is deliberately stricter than the P0 release gate: every
        # scenario must be explicitly validated PASS by the person testing a console,
        # and no automatic check may be failing. A skipped/pending step never certifies.
        run['certified']=bool(all_user_pass and no_auto_fail)
        run['status']='complete' if all_terminal else ('p0-ready' if run['p0_ready'] else 'running')

    def get(self, run_id=''):
        with self._lock:
            run=self._resolve(run_id)
            return self._public(run) if run else {'ok':True,'exists':False,'run':None}

    def events(self, run_id='', limit=160):
        run=self._resolve(run_id)
        if not run:return []
        try: lines=self._event_path(run['run_id']).read_text(encoding='utf-8',errors='replace').splitlines()[-max(1,min(int(limit),500)):]
        except OSError:return []
        out=[]
        for line in lines:
            try:
                x=json.loads(line)
                if isinstance(x,dict):out.append(x)
            except ValueError:pass
        return out

    def snapshots(self, run_id='', limit=24):
        """Return bounded, current-run failure snapshots for support exports.

        Snapshot paths stored in a run are diagnostic hints only; never trust or follow
        them. Reconstruct the run-owned directory from the sanitized run id and enumerate
        regular JSON files from there, so a corrupted state cannot export arbitrary files.
        """
        run=self._resolve(run_id)
        if not run:return []
        rid=re.sub(r'[^A-Za-z0-9._-]+','-',str(run.get('run_id') or ''))[:120]
        root=self.runs/f'{rid}-snapshots'
        try: paths=[p for p in root.glob('*.json') if p.is_file() and not p.is_symlink()]
        except OSError:return []
        paths=sorted(paths,key=lambda p:p.name)[-max(1,min(int(limit),48)):]
        out=[]
        for path in paths:
            try:
                if path.stat().st_size>1024*1024:continue
                doc=self._read(path,None)
            except OSError:continue
            if isinstance(doc,dict):out.append({'name':path.name,'data':doc})
        return out

    def render_markdown(self, run_id=''):
        run=self._resolve(run_id)
        if not run:return '# Certification GameDeck\n\nAucune campagne.\n'
        s=self._summary(run)
        lines=[f'# Certification GameDeck — {run.get("release")}', '',
               f'- Run: `{run.get("run_id")}`', f'- État: **{run.get("status")}**',
               f'- P0 prêts: **{"oui" if run.get("p0_ready") else "non"}**',
               f'- Validation utilisateur: {s["user_pass"]}/{s["total"]} PASS · {s["user_fail"]} FAIL · {s["user_pending"]} en attente',
               f'- Auto: {s["auto_pass"]} PASS · {s["auto_fail"]} FAIL · {s["auto_warn"]} WARN', '',
               '| Pri | Scénario | Auto | Utilisateur |', '|---|---|---|---|']
        for step in run.get('steps',[]):
            lines.append(f"| {step.get('priority')} | {step.get('label')} | {(step.get('auto') or {}).get('status')} | {(step.get('user') or {}).get('status')} |")
        lines += ['', '## Événements', '']
        for ev in self.events(run.get('run_id'),80):
            lines.append(f"- `{time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(int(ev.get('ts') or 0)))}` **{ev.get('kind')}** {ev.get('step_id') or ''} {ev.get('detail') or ''}".rstrip())
        return '\n'.join(lines)+'\n'

    @staticmethod
    def _summary(run):
        steps=run.get('steps') or []
        user=[(s.get('user') or {}).get('status','pending') for s in steps]
        auto=[(s.get('auto') or {}).get('status','pending') for s in steps]
        return {'total':len(steps),'user_pass':user.count('pass'),'user_fail':user.count('fail'),'user_skipped':user.count('skipped'),'user_pending':user.count('pending'),
                'auto_pass':auto.count('pass'),'auto_fail':auto.count('fail'),'auto_warn':auto.count('warn'),'auto_pending':auto.count('pending')+auto.count('na')}

    def _public(self, run):
        if not run:return {'ok':True,'exists':False,'run':None}
        out=json.loads(json.dumps(run,ensure_ascii=False,default=str))
        out['summary']=self._summary(out); out['ok']=True; out['exists']=True
        out['current_release']=self.version; out['outdated_release']=str(out.get('release') or '')!=self.version
        if out['outdated_release'] and out.get('status') in {'running','p0-ready'}:out['historical_status']=out['status'];out['status']='outdated'
        pending=next((s.get('id') for s in out.get('steps',[]) if (s.get('user') or {}).get('status')=='pending'), '')
        out['next_step_id']=pending
        return out
