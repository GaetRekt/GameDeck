"""Diagnostic report (RAPPORT_DIAGNOSTIC.md), the first file of the diagnostic ZIP.

The ZIP/JSON diagnostic alone leaves the reader to guess where to look.
This report starts with automatic findings, each pointing at the source files that own
the behaviour, followed by compact tables (tools, transfers, Steam launchers, frontend
bridges) and the most recent backend/frontend log lines. Pure functions over a plain
``data`` dict so they are testable without a running plugin; the caller redacts.
"""
from __future__ import annotations

import time

from .diagnostic_report_ui import render_ui_trace, ui_findings

STUB_MARKER = 'pas installé'
FILES = {
    'tls': 'gamedeck/core/tls_trust.py, gamedeck/core/secure_fetch.py, gamedeck/core/download_transport.py',
    'ysi': 'gamedeck/core/torrent_ysi.py, gamedeck/core/torrent_ysi_paths.py, gamedeck/core/ysi_native.py, gamedeck/core/ysi.py',
    'launcher': 'gamedeck/core/steam.py (catalog_stage), gamedeck/core/catalog_metadata.py (_install_state_changed), src/steamCatalogShortcutSync.ts',
    'crash': 'gamedeck/core/steam.py (_runtime_shell/launch_diagnostics), gamedeck/domains/crash_assist.py, src/steamCrashAssist.tsx',
    'transfers': 'gamedeck/core/torrent_*.py, gamedeck/core/download_transport.py, src/steamCatalogManagedRuntime.ts',
    'archives': 'gamedeck/core/torrent_archive.py, gamedeck/core/torrent_archive_policy.py',
    'native_button': 'src/steamCatalogNativeDom.ts, src/steamCatalogNativeAction.ts, src/steamCatalogManagedView.tsx',
    'navigation': 'src/core/uiTrace.ts, src/core/steamFocus.ts, src/core/steamGeometryNav.ts, src/steamDownloadsPanel.tsx, src/steamCatalogPageNav.ts, src/steamCatalogPatch.tsx',
    'frontend': 'src/core/frontendTelemetry.ts, src/steamNativeV2Bridge.tsx, src/steamDownloads*.ts, src/steamTileBadges.tsx',
    'version': 'plugin.json, main.py, gamedeck/app.py, src/index.tsx (bundle frontend ≠ backend)',
    'qbit': 'gamedeck/core/qbit_*.py, gamedeck/downloaders/qbittorrent.py',
    'logs': 'voir la section « Journal backend »',
    'backend_runtime': 'gamedeck/core/runtime_health.py, gamedeck/domains/control.py, gamedeck/plugin_bootstrap.py',
    'providers': 'gamedeck/providers/manifest.py, gamedeck/domains/catalog_search.py',
    'certification': 'gamedeck/core/certification.py, gamedeck/domains/certification.py',
    'metadata': 'gamedeck/core/external_metadata*.py, gamedeck/services/metadata_match*.py, gamedeck/core/metadata_identity.py',
}
SEVERITY_ORDER = {'erreur': 0, 'attention': 1, 'info': 2}
TOOLS = ('tar', 'zstd', 'pv', 'aria2c', '7z', '7za', '7zz', 'unzip', 'curl', 'bwrap', 'flatpak', 'umu-run', 'wine', 'gamescope', 'qbittorrent-nox')


def _cell(value, limit=120) -> str:
    text = ' '.join(str(value if value is not None else '').split())
    text = text.replace('|', '¦')
    return text if len(text) <= limit else text[:limit - 1] + '…'


def _finding(out, severity, area, message):
    out.append({'severity': severity, 'area': area, 'message': message, 'files': FILES.get(area, '')})


def _transport_diag(job: dict, limit: int = 220) -> str:
    if not isinstance(job, dict):
        return ''
    bits=[]
    engine=job.get('transport_engine') or ('urllib' if job.get('transport_fallback')=='urllib' else '')
    if engine:bits.append(f'moteur {engine}')
    url=job.get('resolved_url') or job.get('attempt_url')
    if url:bits.append(str(url))
    if job.get('http_status') not in (None,''):bits.append(f'HTTP {job.get("http_status")}')
    if job.get('aria_exit_code') not in (None,''):
        bits.append(f'aria2 {job.get("aria_exit_code")} ({job.get("aria_exit_reason") or "raison inconnue"})')
    if job.get('failure_kind'):bits.append(str(job.get('failure_kind')))
    if job.get('failure_detail'):bits.append(str(job.get('failure_detail')))
    return _cell(' · '.join(bits),limit)


def analyse(data: dict) -> list[dict]:
    """Automatic findings, most severe first."""
    out: list[dict] = []
    now = float(data.get('now') or time.time())
    tools = data.get('tools') or {}
    if not data.get('ca_bundle'):
        _finding(out, 'erreur', 'tls', 'Aucun magasin de certificats système trouvé : les téléchargements HTTPS directs échoueront (CERTIFICATE_VERIFY_FAILED).')
    tls_lines = [r for r in data.get('logs') or [] if 'certificat https' in str(r.get('message', '')).lower() or 'certificate_verify' in str(r.get('message', '')).lower()]
    if tls_lines:
        _finding(out, 'attention', 'tls', f'{len(tls_lines)} erreur(s) de certificat HTTPS dans le journal ; dernière : {_cell(tls_lines[-1].get("message"), 200)}')
    for name in ('tar', 'zstd'):
        if not tools.get(name):
            _finding(out, 'attention', 'ysi', f'`{name}` introuvable : extraction des installateurs YSI (.sh LinuxRuleZ) impossible.')
    if not tools.get('pv'):
        _finding(out, 'info', 'ysi', '`pv` absent : le mode -e des installateurs YSI échouera, GameDeck utilisera son extraction directe (normal sur CachyOS).')
    if not any(tools.get(x) for x in ('7z', '7za', '7zz')):
        _finding(out, 'attention', 'archives', '7-Zip introuvable : archives multi-volumes/7z non extractibles.')
    if not tools.get('aria2c'):
        _finding(out, 'info', 'transfers', '`aria2c` absent : téléchargements directs en simple connexion (urllib).')

    settings=data.get('settings') or {}
    if settings.get('steam_catalog_mode') and not settings.get('catalog_auto_sync'):
        _finding(out,'info','metadata','Maintenance Steam automatique active : seuls les raccourcis GameDeck déjà présents sont entretenus ; l’ajout de tout le catalogue reste une action manuelle explicite.')
    health = data.get('runtime_health') or {}
    if health.get('unclean_restart'):
        started = int(health.get('previous_started_at') or 0)
        when = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(started)) if started else 'heure inconnue'
        _finding(out, 'attention', 'backend_runtime',
                 f'Redémarrage backend non propre détecté sur le même boot OS (génération précédente démarrée {when}, pid {health.get("previous_pid") or "?"}).')

    timeout_lines = [r for r in data.get('logs') or [] if 'provider ' in str(r.get('message', '')).lower() and 'recherche expirée' in str(r.get('message', '')).lower()]
    recent_timeouts = []
    for row in timeout_lines:
        try:
            stamp = time.mktime(time.strptime(str(row.get('time') or '')[:19], '%Y-%m-%dT%H:%M:%S'))
        except Exception:
            continue
        if max(0.0, now - stamp) <= 15 * 60:
            recent_timeouts.append(row)
    if len(recent_timeouts) >= 2:
        _finding(out, 'attention', 'providers', f'{len(recent_timeouts)} recherches provider expirées en 15 min ; un provider distant est lent/indisponible.')

    launcher_titles={str(r.get('catalog_id') or ''):str(r.get('title') or '').strip() for r in data.get('launchers') or [] if isinstance(r,dict) and r.get('catalog_id')}
    from .catalog_title_index import compared_form  # Two titles with no Latin letter both compared as nothing
    for job in data.get('transfers') or []:
        status = str(job.get('status') or '')
        if job.get('update_mode') and job.get('catalog_id') and status not in {'cancelled','installed','complete','failed','error','torrent-error'}:
            payload=str(job.get('title') or '').strip(); target=launcher_titles.get(str(job.get('catalog_id') or ''),'')
            if payload and target and compared_form(payload)!=compared_form(target):
                _finding(out, 'erreur', 'transfers', f'Mise à jour croisée bloquable : la cible « {_cell(target,60)} » transporte « {_cell(payload,60)} ». Annule ce transfert avant toute application.')
        status = str(job.get('status') or '')
        title = _cell(job.get('title') or job.get('id'), 60)
        stamp = float(job.get('updated_at') or job.get('created_at') or now)
        recent_error = max(0.0, now - stamp) <= 2 * 3600
        if recent_error and (status in {'error', 'torrent-error', 'failed'} or (job.get('error') and status not in {'installed', 'cancelled'})):
            area = 'tls' if 'certificat' in str(job.get('error', '')).lower() else ('ysi' if job.get('install_kind') == 'ysi' else 'transfers')
            diag=_transport_diag(job,180)
            suffix=f' · diagnostic : {diag}' if diag else ''
            _finding(out, 'erreur', area, f'« {title} » : {status or "erreur"} — {_cell(job.get("error") or job.get("install_message"), 220)}{suffix}')
        elif status == 'needs-selection':
            _finding(out, 'attention', 'transfers', f'« {title} » : extraction faite mais exécutable non choisi (sélection manuelle requise).')
        elif status == 'installing':
            started = float(job.get('install_started_at') or 0)
            if started and now - started > 3600:
                _finding(out, 'attention', 'ysi' if job.get('install_kind') == 'ysi' else 'transfers',
                          f'« {title} » : installation en cours depuis {int((now - started) / 60)} min ({_cell(job.get("install_message"), 80)}).')
        elif status == 'ready':
            _finding(out, 'info', 'transfers', f'« {title} » : téléchargé, attend « Continuer l’installation ».')

    for row in data.get('launchers') or []:
        title = _cell(row.get('title') or row.get('catalog_id'), 60)
        if not row.get('exists'):
            continue
        if row.get('installed') and row.get('stub'):
            _finding(out, 'erreur', 'launcher', f'« {title} » est installé mais son lanceur Steam est encore « pas installé » : Jouer ne lancera rien.')
        elif row.get('installed') and row.get('executable') and not row.get('executable_exists'):
            _finding(out, 'erreur', 'launcher', f'« {title} » : l’exécutable du lanceur Steam est introuvable ({_cell(row.get("executable"), 120)}).')
        elif not row.get('installed') and not row.get('stub'):
            _finding(out, 'attention', 'launcher', f'« {title} » n’est plus installé mais son lanceur Steam lance encore un exécutable.')

    fe = data.get('frontend') or {}
    if not fe:
        _finding(out, 'info', 'frontend', 'Aucune télémétrie d’interface fournie (rapport généré hors de l’interface GameDeck).')
    else:
        backend_v, frontend_v = str(data.get('version') or ''), str(fe.get('frontend_version') or '')
        if frontend_v and backend_v and frontend_v != backend_v:
            _finding(out, 'erreur', 'version', f'Interface {frontend_v} ≠ backend {backend_v} : bundle frontend non reconstruit ou cache Decky.')
        bridge = (fe.get('sources') or {}).get('native_install_bridge') or {}
        if int(bridge.get('passes_per_minute') or 0) > 600:
            _finding(out, 'erreur', 'native_button', f'Pont du bouton Installer : {bridge.get("passes_per_minute")} passes/min (attendu ≤ ~120) — boucle DOM probable, gel de la navigation manette.')
        for name, src in (fe.get('sources') or {}).items():
            if isinstance(src, dict) and src.get('lastError'):
                _finding(out, 'attention', 'frontend', f'Module {name} : {_cell(src.get("lastError"), 200)}')
        for severity, message in ui_findings(fe):
            _finding(out, severity, 'navigation', message)
        errors = [e for e in fe.get('events') or [] if e.get('level') == 'error']
        if errors:
            _finding(out, 'attention', 'frontend', f'{len(errors)} erreur(s) d’interface ; dernière : {_cell(errors[-1].get("msg"), 200)}')

    cert = data.get('certification') or {}
    if cert.get('exists'):
        if cert.get('outdated_release'):
            _finding(out, 'info', 'certification', f'Campagne de certification d’une ancienne version ({_cell(cert.get("release"),40)}) : résultats conservés pour historique, nouvelle campagne requise pour {_cell(cert.get("current_release") or data.get("version"),40)}.')
        else:
            steps = cert.get('steps') or []
            p0_fail = [x for x in steps if x.get('priority') == 'P0' and ((x.get('user') or {}).get('status') == 'fail' or (x.get('auto') or {}).get('status') == 'fail')]
            p0_pending = [x for x in steps if x.get('priority') == 'P0' and (x.get('user') or {}).get('status') == 'pending']
            if p0_fail:
                _finding(out, 'erreur', 'certification', f'Certification : {len(p0_fail)} scénario(s) P0 en échec : ' + ', '.join(_cell(x.get('label'),50) for x in p0_fail[:6]))
            elif p0_pending:
                _finding(out, 'info', 'certification', f'Certification en cours : {len(p0_pending)} scénario(s) P0 attendent encore la validation utilisateur.')

    def _recent_log(row, seconds=2*3600):
        try:stamp=time.mktime(time.strptime(str(row.get('time') or '')[:19],'%Y-%m-%dT%H:%M:%S'))
        except Exception:return False
        return max(0.0,now-stamp)<=seconds
    recent_crashes=[]
    for ev in data.get('launch_events') or []:
        if str(ev.get('event') or '')!='end':continue
        try:stamp=float(ev.get('ts') or 0);code=int(ev.get('exit_code') or 0)
        except (TypeError,ValueError):continue
        if code and max(0.0,now-stamp)<=2*3600:recent_crashes.append(ev)
    if recent_crashes:
        ev=recent_crashes[-1];_finding(out,'attention','crash',f'{len(recent_crashes)} arrêt(s) GameDeck avec code non nul en 2 h ; dernier : jeu={_cell(ev.get("game_id"),50)} runner={_cell(ev.get("runner"),20)} exit={ev.get("exit_code")} durée={_cell(ev.get("duration"),10)} s.')

    backend_errors = [r for r in data.get('logs') or [] if str(r.get('level')) == 'error' and _recent_log(r)]
    if backend_errors:
        _finding(out, 'attention', 'logs', f'{len(backend_errors)} erreur(s) backend récente(s) ; dernière : {_cell(backend_errors[-1].get("message"), 200)}')
    igdb_auth=[r for r in data.get('logs') or [] if _recent_log(r) and 'twitch oauth' in str(r.get('message') or '').casefold()]
    if igdb_auth:
        _finding(out, 'attention', 'metadata', f'IGDB/Twitch refuse les identifiants ({len(igdb_auth)} tentative(s) récentes) : corrige Client ID/Secret ; PCGamingWiki reste utilisé en repli.')
    out.sort(key=lambda f: SEVERITY_ORDER.get(f['severity'], 9))
    return out


def render(data: dict, findings: list[dict] | None = None) -> str:
    findings = analyse(data) if findings is None else findings
    fe = data.get('frontend') or {}
    os_info = data.get('os') or {}
    L: list[str] = []
    add = L.append
    add('# Rapport de diagnostic GameDeck')
    add('')
    add('> **Contexte** : GameDeck est un plugin Decky Loader pour Steam Big Picture / Gaming Mode '
        '(backend Python lancé en root par Decky, processus utilisateur redescendus via `runuser` ; frontend React injecté dans '
        'l’interface Steam, 100 % manette). Ce rapport est expurgé (secrets, utilisateurs, URL signées). Le ZIP source de la '
        'même version accompagne utilement ce rapport. Commencer par « Problèmes détectés » : chaque ligne indique les '
        'fichiers concernés.')
    add('')
    add('## Résumé')
    add(f'- Backend : **{_cell(data.get("version"))}** · interface : **{_cell(fe.get("frontend_version") or "inconnue")}**')
    add(f'- Système : {_cell(os_info.get("name") or os_info.get("id") or "inconnu")} (famille {_cell(os_info.get("family") or "?")}, '
        f'base immuable : {"oui" if os_info.get("immutable_base") else "non"})')
    add(f'- Généré : {time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(float(data.get("now") or time.time())))}'
        f' · interface ouverte depuis {fe.get("uptime_s", "?")} s · route : `{_cell(fe.get("route") or "?", 80)}`')

    health=data.get('runtime_health') or {}
    if health:
        add(f'- Runtime backend : `{_cell(health.get("state") or "?")}` · arrêt précédent : `{_cell(health.get("previous_shutdown") or "?")}`'
            f' · pid {health.get("pid") or "?"}')
    add('')
    add(f'## Problèmes détectés ({len(findings)})')
    if findings:
        add('| Gravité | Domaine | Constat | Fichiers à regarder |')
        add('|---|---|---|---|')
        for f in findings:
            add(f'| {f["severity"]} | {f["area"]} | {_cell(f["message"], 300)} | {_cell(f["files"], 200)} |')
    else:
        add('Aucun problème détecté automatiquement.')
    cert = data.get('certification') or {}
    if cert.get('exists'):
        add('')
        add('## Certification')
        add(f'- Run : `{_cell(cert.get("run_id") or "?")}` · état : **{_cell(cert.get("status") or "?")}** · P0 prêts : **{"oui" if cert.get("p0_ready") else "non"}**')
        cs = cert.get('summary') or {}
        add(f'- Validation utilisateur : {cs.get("user_pass",0)}/{cs.get("total",0)} PASS · {cs.get("user_fail",0)} FAIL · {cs.get("user_pending",0)} en attente')
        add(f'- Automatique : {cs.get("auto_pass",0)} PASS · {cs.get("auto_fail",0)} FAIL · {cs.get("auto_warn",0)} WARN')
        add('| Pri | Scénario | Auto | Utilisateur |')
        add('|---|---|---|---|')
        for step in (cert.get('steps') or [])[:40]:
            add(f'| {_cell(step.get("priority"),4)} | {_cell(step.get("label"),70)} | {_cell((step.get("auto") or {}).get("status"),10)} | {_cell((step.get("user") or {}).get("status"),10)} |')
    add('')
    add('## Environnement')
    add(f'- Magasin de certificats : `{_cell(data.get("ca_bundle") or "AUCUN")}`')
    tools = data.get('tools') or {}
    add('- Outils : ' + ', '.join(f'{k} {"✓" if tools.get(k) else "✗"}' for k in TOOLS))
    deps = [d for d in data.get('dependencies') or [] if isinstance(d, dict)]
    if deps:
        add('- Dépendances GameDeck : ' + ', '.join(f'{_cell(d.get("label") or d.get("id"), 30)} {"✓" if d.get("available") else "✗"}' for d in deps[:20]))
    add('')
    media=data.get('gsh_media') or {}
    if media:
        add('## État du cache média GameSourceHub')
        add(f'- Cache : {int(media.get("entries") or 0)} entrée(s) · erreurs : {int(media.get("error") or 0)} · services indisponibles : {int(media.get("services_down") or 0)}')
        if media.get('last_failure_reason'):
            add(f'- Dernière erreur : `{_cell(media.get("last_failure_reason"),40)}` · HTTP {int(media.get("last_failure_code") or 0) or "non déterminé"} · {_cell(media.get("last_failure_hint"),180)}')
        add('')
    inv=data.get('catalog_inventory') or {}
    if inv:
        add('## Inventaire catalogue GameDeck')
        add(f'- Total : **{int(inv.get("count") or 0)}** · installés : **{int(inv.get("installed") or 0)}** · AppID Store : **{int(inv.get("store_appid") or 0)}** · marqueur enrichissement : **{int(inv.get("enriched") or 0)}** (ne signifie pas fiche complète)')
        add(f'- Métadonnées réelles : **{int(inv.get("with_genres") or 0)}** avec genres · **{int(inv.get("with_description") or 0)}** avec description · **{int(inv.get("with_platforms") or 0)}** avec plateformes · **{int(inv.get("with_store_facts") or 0)}** avec genres + description + jaquette')
        add(f'- Sans artwork : **{int(inv.get("no_artwork") or 0)}** · artworks partiels : **{int(inv.get("partial_artwork") or 0)}** · artworks cover/header/hero complets : **{int(inv.get("complete_artwork") or 0)}** · identité incertaine : **{int(inv.get("identity_unreliable") or 0)}** · stale : **{int(inv.get("stale") or 0)}**')
        providers=inv.get('providers') or {};kinds=inv.get('kinds') or {}
        if providers:add('- Providers : '+', '.join(f'{_cell(k,30)} {v}' for k,v in list(providers.items())[:12]))
        if kinds:add('- Types : '+', '.join(f'{_cell(k,20)} {v}' for k,v in list(kinds.items())[:12]))
        jobs=data.get('catalog_jobs') or {};meta=jobs.get('metadata') or {}
        if meta:
            add(f'- Scan Steam : `{_cell(meta.get("phase") or "idle",20)}` · progression {int(meta.get("overall_done") or meta.get("done") or 0)}/{int(meta.get("overall_total") or meta.get("total") or 0)} · repris={"oui" if meta.get("resumed") else "non"} · déjà examinés={int(meta.get("skipped_recent") or 0)}')
        feidx=((fe.get('sources') or {}).get('steam_runtime_index') or {}) if isinstance(fe,dict) else {}
        if feidx:add(f'- Index Steam visible côté client : **{int(feidx.get("count") or 0)}** AppID/noms en mémoire (échantillon borné dans `diagnostic.json`).')
        add('- Le ZIP contient `catalog-inventory.jsonl` : une ligne JSON expurgée par jeu, utile pour auditer les mauvais binds, trous d’artwork, doublons et providers.')
        add('')
    transfers = data.get('transfers') or []
    add(f'## Téléchargements / installations ({len(transfers)})')
    if transfers:
        add('| Jeu | Type | Statut | Prog. | Étape | Source prog. | Installation | Message / erreur | Diagnostic transport |')
        add('|---|---|---|---|---|---|---|---|---|')
        for j in transfers[-30:]:
            prog = j.get('install_progress') if j.get('status') == 'installing' else j.get('progress')
            add(f'| {_cell(j.get("title") or j.get("id"), 40)} | {_cell(j.get("type") or "torrent", 10)} | {_cell(j.get("status"), 18)} | '
                f'{_cell(round(float(prog or 0), 1), 6)} % | {_cell(j.get("install_stage") or "", 12)} | {_cell(j.get("install_progress_source") or "", 18)} | {_cell(j.get("install_kind") or "", 10)} | {_cell(j.get("error") or j.get("install_message") or "", 160)} | {_transport_diag(j,220)} |')
    ysi_jobs=[j for j in transfers if isinstance(j,dict) and j.get('install_kind')=='ysi']
    if ysi_jobs:
        add('### Placement LinuxRuleZ / YSI')
        add('| Jeu | Bibliothèque | Staging GameDeck | Dossier créé par YSI | Destination |')
        add('|---|---|---|---|---|')
        for j in ysi_jobs[-20:]:
            add(f'| {_cell(j.get("title") or j.get("id"),40)} | {_cell(j.get("install_library_root"),80)} | {_cell(j.get("install_work_root"),100)} | {_cell(j.get("installer_created_dir"),100)} | {_cell(j.get("install_destination"),100)} |')
        add('')
    launchers = [r for r in data.get('launchers') or [] if r.get('exists') or r.get('installed')]
    add(f'## Jeux du catalogue et lanceurs Steam ({len(launchers)})')
    if launchers:
        add('| Jeu | Installé | Lanceur Steam | Exécutable |')
        add('|---|---|---|---|')
        for r in launchers[:60]:
            state = 'absent' if not r.get('exists') else ('« pas installé »' if r.get('stub') else 'lance le jeu')
            exe = ('✓ ' if r.get('executable_exists') else '✗ ') + _cell(r.get('executable'), 90) if r.get('executable') else ''
            add(f'| {_cell(r.get("title"), 40)} | {"oui" if r.get("installed") else "non"} | {state} | {exe} |')
    add('')
    launch_events=[e for e in data.get('launch_events') or [] if isinstance(e,dict)]
    add(f'## Lancements / crash assist ({len(launch_events)})')
    if launch_events:
        add('| Heure epoch | Événement | Jeu | Runner | Exit | Durée |')
        add('|---|---|---|---|---|---|')
        for e in launch_events[-40:]:
            add(f'| {_cell(e.get("ts"),14)} | {_cell(e.get("event"),8)} | {_cell(e.get("game_id"),48)} | {_cell(e.get("runner"),20)} | {_cell(e.get("exit_code"),8)} | {_cell(e.get("duration"),8)} |')
    add('')
    for line in render_ui_trace(fe):
        add(line)
    add('## Interface (frontend)')
    for name, src in (fe.get('sources') or {}).items():
        add(f'- **{name}** : `{_cell(src, 400)}`')
    events = fe.get('events') or []
    if events:
        add('')
        add('```text')
        for e in events[-40:]:
            add(f'{e.get("t", "")} {e.get("level", "")} {_cell(e.get("msg"), 300)}')
        add('```')
    add('')
    logs = data.get('logs') or []
    add(f'## Journal backend ({min(len(logs), 150)} dernières lignes sur {len(logs)})')
    add('```text')
    for r in logs[-150:]:
        add(f'{r.get("time", "")} {r.get("level", "")} {_cell(r.get("message"), 300)}')
    add('```')
    add('')
    add('## Pour aller plus loin')
    add('- `diagnostic.json` (même ZIP) contient l’état complet : statut, réglages publics, dépendances, opérations, transferts, télémétrie d’interface.')
    add('- Reproduire : décrire l’action manette exacte (écran, bouton, A/B/↓), l’heure, puis régénérer ce rapport juste après.')
    return '\n'.join(L) + '\n'


__all__ = ['analyse', 'render', 'FILES', 'TOOLS']
