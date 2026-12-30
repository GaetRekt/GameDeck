/** Managed downloader installer actions kept separate from App polling. */
import { tr, said } from '../core/i18n';
export function useManagedToolActions(ctx: any) {
  const {
    qm, qbitBusy, setQbitBusy, setAriaNotice, setMsg, setMsgRaw, setAm, setDiag,
    setQm, setSettings, setQUrl, setQUser, actionRpc,
  } = ctx;

  const qmPhase: Record<string, string> = {
    starting: tr('Préparation…','Preparing…'), download: tr('Préparation du téléchargeur','Getting the downloader'), configure: tr('Configuration…','Setting up…'),
    start: tr('Démarrage du service…','Starting the service…'), done: said.ok(tr('Prêt','Ready')), error: tr('Échec','Failed'),
  };

  const installAria2 = async () => {
    setAriaNotice(tr('Préparation de l’installation aria2c…','Preparing the aria2c install…')); setMsg('');
    const r = await actionRpc('aria2_manager_install', [], tr('Installation d’aria2c','Installing aria2c'));
    if (!r?.ok) { const e = said.error(r?.error || tr('Échec','Failed')); setAriaNotice(e); setMsg(e); return; }
    if (r?.already) {
      const ok = said.ok(tr(`aria2c ${r.version || ''} déjà disponible`,`aria2c ${r.version || ''} already available`)); setAriaNotice(ok); setMsg(ok);
      setAm(await actionRpc('aria2_manager_status', [], tr('État d’aria2c','aria2c status')));
      setDiag(await actionRpc('first_run', [], tr('Vérification du système','System check')));
      return;
    }
    for (let i = 0; i < 240; i++) {
      await new Promise((res) => setTimeout(res, 500));
      const st = await actionRpc('aria2_manager_status', [], tr('État d’aria2c','aria2c status')); setAm(st); const j = st?.job || {};
      if (j.phase === 'download') setAriaNotice(tr(`Téléchargement aria2c… ${j.progress || 0}%`,`Downloading aria2c… ${j.progress || 0}%`));
      else if (j.phase === 'verify') setAriaNotice(tr('Vérification du fichier et installation…','Checking the file and installing…'));
      else if (j.phase === 'done') {
        const ok = said.ok(tr(`aria2c ${st.version || st.static_version || ''} prêt`,`aria2c ${st.version || st.static_version || ''} ready`))+(j.backend ? ` via ${j.backend}` : '');
        setAriaNotice(ok); setMsg(ok); setDiag(await actionRpc('first_run', [], tr('Vérification du système','System check'))); return;
      } else if (j.phase === 'error') {
        const e = said.error(j.error || tr('Échec','Failed')); setAriaNotice(e); setMsg(e); return;
      }
    }
    setAriaNotice(said.error(tr('Délai dépassé pendant l’installation aria2c','Timed out while installing aria2c')));
  };

  const uninstallAria2 = async () => {
    const r = await actionRpc('aria2_manager_uninstall', [], tr('Désinstallation d’aria2c','Removing aria2c'));
    setAm(await actionRpc('aria2_manager_status', [], tr('État d’aria2c','aria2c status')));
    setDiag(await actionRpc('first_run', [], tr('Vérification du système','System check')));
    setMsg(r?.ok ? said.ok(tr('aria2c géré supprimé · moteur HTTP intégré actif','Managed aria2c removed · built-in HTTP engine active')) : said.error(r?.error || tr('Échec','Failed')));
  };

  const installManaged = async (source: string) => {
    if (qbitBusy) return;
    setQbitBusy(true); setMsg(tr('Installation du téléchargeur : préparation…','Installing the downloader: getting ready…'));
    const r = await actionRpc('qbit_manager_install', [source], tr('Installation du téléchargeur','Installing the downloader'));
    if (!r?.ok) { setQbitBusy(false); return setMsg(said.error(r?.error || tr('Échec','Failed'))); }
    setQm({ ...(qm || {}), job: { phase: 'starting', progress: 0 } });
    try {
      for (let i = 0; i < 600; i++) {
        await new Promise((res) => setTimeout(res, 1000));
        const st = await actionRpc('qbit_manager_status', [], tr('État du téléchargeur','Downloader status'));
        if (st?.rpc_error) return;
        setQm(st); const phase=String(st?.job?.phase||'');
        if (phase === 'download') setMsgRaw(tr(`Récupération du téléchargeur… ${Number(st?.job?.progress||0)}%`,`Getting the downloader… ${Number(st?.job?.progress||0)}%`));
        else if (phase === 'configure') setMsgRaw(tr('Réglages privés du téléchargeur…','Private downloader settings…'));
        else if (phase === 'start') setMsgRaw(tr('Démarrage et essai du téléchargeur…','Starting and testing the downloader…'));
        if (phase === 'done') {
          const cfg = await actionRpc('get_settings', [], tr('Lecture des réglages du téléchargeur','Reading the downloader’s settings'));
          if (!cfg?.rpc_error) {
            setSettings(cfg || {}); setQUrl(cfg?.qbittorrent?.url || ''); setQUser(cfg?.qbittorrent?.username || '');
          }
          setMsg(said.ok(tr(`Téléchargeur installé et relié`,`Downloader installed and connected`))+(st?.verified_by ? ` · ${st.verified_by}` : ''));
          return;
        }
        if (phase === 'error') {
          setMsg(said.error(st.job.error || tr('Échec','Failed')) + (st?.job?.rolled_back ? tr(' · ancienne configuration restaurée',' · previous setup restored') : '') + (st?.job?.rollback_error ? ` · rollback: ${st.job.rollback_error}` : ''));
          return;
        }
      }
      setMsg(said.error(tr('Délai dépassé pendant l’installation du téléchargeur','Timed out while installing the downloader')));
    } finally { setQbitBusy(false); }
  };

  return { qmPhase, installAria2, uninstallAria2, installManaged };
}
