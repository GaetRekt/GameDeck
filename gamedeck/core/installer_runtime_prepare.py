"""On-demand acquisition for a confirmed installer, never for browsing or a game."""
from .i18n import tr
def prepare(launcher,cancelled,progress=None):
 plan={}
 callback=getattr(launcher,'ensure_bubblewrap_cb',None)
 if not callable(callback):return plan
 if cancelled():raise RuntimeError(tr('Installation annulée', 'Installation cancelled'))
 def update(done,total):
  if cancelled():raise RuntimeError(tr('Installation annulée', 'Installation cancelled'))
  if progress:progress('bubblewrap',done,total)
 if progress:progress('bubblewrap',0,0)
 result=callback(cancelled=cancelled,progress=update)
 if cancelled():raise RuntimeError(tr('Installation annulée', 'Installation cancelled'))
 if not result.get('ok'):raise RuntimeError(result.get('error') or tr('Bubblewrap privé indisponible', 'Private Bubblewrap unavailable'))
 plan['bwrap']=result.get('path')
 display=getattr(launcher,'ensure_private_display_cb',None)
 if callable(display):
  if progress:progress('xvfb',0,0)
  def display_update(done,total):
   if cancelled():raise RuntimeError(tr('Installation annulée', 'Installation cancelled'))
   if progress:progress('xvfb',done,total)
  plan['display']=display(cancelled=cancelled,progress=display_update)
  if cancelled():raise RuntimeError(tr('Installation annulée', 'Installation cancelled'))
  if not plan['display'].get('ok'):raise RuntimeError(plan['display'].get('error') or tr('Affichage privé indisponible', 'Private display unavailable'))
 if progress:progress('',0,0)
 return plan

def transfer_progress(pipeline,jid,cancelled):
 message=(pipeline.get(jid,False) or {}).get('install_message') or tr('Installation Inno silencieuse · progression non fournie par l’installeur', 'Silent Inno installation · no progress given by the installer')
 def update(tool,done,total):
  if cancelled():raise RuntimeError(tr('Installation annulée', 'Installation cancelled'))
  pipeline._patch(jid,install_stage='prepare' if tool else 'installer',
    install_progress=round(done*100/total,2) if tool and total else None,
    install_stage_progress=None,install_progress_indeterminate=not bool(tool and total),
    install_progress_source='dependency-bytes' if tool else 'process-lifecycle',
    install_message=tr('Préparation automatique de '+('l’affichage privé Xvfb' if tool=='xvfb' else 'Bubblewrap')+' · vérification et acquisition si nécessaire',
      'Automatic preparation of '+('the private Xvfb display' if tool=='xvfb' else 'Bubblewrap')+' · checked and fetched if needed') if tool else message)
 return update
