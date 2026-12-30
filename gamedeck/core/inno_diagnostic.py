"""Bounded installer-log classification; a missing redist is not proof of corruption."""
import re
from .installer_log import log_text
from .inno_wizard import wizard_diagnostic
from .i18n import tr


def log_diagnostic(path):
    text = log_text(path)
    wizard = wizard_diagnostic(text)   # Stopped on a page of its wizard
    if wizard:return wizard
    redists=[]
    for match in re.finditer(r'(?i)\b((?:dotnetfx|vc_?redist|vcredist|dxsetup|xnafx)[a-z0-9_.-]*\.(?:exe|msi))\b',text):
        nearby=text[max(0,match.start()-120):match.end()+600].lower()
        if re.search(r'\b(?:code|error|erreur)\s*[=:]?\s*2\b',nearby) or any(x in nearby for x in ('file not found','cannot find the file','does not exist','fichier spécifié est introuvable')):redists.append(match.group(1))
    if not redists:return {}
    return {'code':'missing_redistributable','components':sorted(set(redists))[:8],
            'package_corrupt':None,'message':tr('Redistribuable introuvable : ', 'Redistributable not found: ')+', '.join(sorted(set(redists))[:4])+tr('. Vérifier les composants et le journal ; paquet corrompu non démontré.', '. Check the components and the log; a corrupt package is not proven.')}


def runtime_diagnostic(result):
    # This log is appended across attempts. An old Wine failure must never be
    # attributed to a retry; only the offset captured on the live output FD counts.
    offset = result.get('log_start')
    if type(offset) is not int or offset < 0 or result.get('exit_code') in (None, 0):
        return {}
    identity = result.get('log_identity')
    if not isinstance(identity, (tuple, list)) or len(identity) != 2 or any(type(x) is not int for x in identity):
        return {}
    text = log_text(result.get('log'), offset, identity)
    if not re.search(r'(?im)^wine:\s+could not load kernel32\.dll,\s+status c0000135\s*$', text):
        return {}
    return {'code': 'wine_loader_failed', 'module': 'kernel32.dll', 'status': 'c0000135',
            'package_corrupt': None,
            'message': tr('Wine ne peut pas charger kernel32.dll (c0000135). Vérifier le runtime et son préfixe ; fichiers conservés. La cause et la corruption du paquet ne sont pas démontrées.', 'Wine cannot load kernel32.dll (c0000135). Check the runtime and its prefix; files kept. Neither the cause nor a corrupt package is proven.')}


def dialog_diagnostic(result):
    """The installer was stopped on its own error window (core/private_error_dialog)."""
    offset, identity = result.get('log_start'), result.get('log_identity')
    if result.get('exit_code') in (None, 0) or type(offset) is not int or not isinstance(identity, (tuple, list)):
        return {}
    found = re.search(r'fenêtre d’erreur « ([^»]{1,40}) » de l’installeur', log_text(result.get('log'), offset, identity))
    if not found:
        return {}
    return {'code': 'installer_error_window', 'window': found.group(1), 'package_corrupt': None,
            'message': tr(f'L’installeur s’est arrêté sur son message d’erreur « {found.group(1)} » (archive corrompue ou incomplète). '
                                  'Vérifier les fichiers téléchargés, ou choisir une autre version ; fichiers conservés.',
                                  f'The installer stopped on its error message « {found.group(1)} » (corrupt or incomplete archive). '
                                  'Check the downloaded files, or choose another version; files kept.')}


def failure_message(pipe, jid, logfile, result):
    diagnostic=log_diagnostic(logfile) or dialog_diagnostic(result) or runtime_diagnostic(result)
    from .installer_room import with_low_room;diagnostic=with_low_room(diagnostic, pipe, jid, result)   # ISDone.dll on a full disk
    if diagnostic:pipe._patch(jid,installer_diagnostic=diagnostic,**({'inno_wizard_needed':True} if diagnostic.get('code')=='inno_wizard_stopped' else {}))  # The next try opens the wizard
    return diagnostic.get('message') or result.get('error') or tr('Échec de l’installation Inno', 'Inno installation failed')
