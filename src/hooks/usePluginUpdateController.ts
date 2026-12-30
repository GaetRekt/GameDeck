import { useEffect, useRef, useState } from 'react';
import { rpcWithTimeout } from '../core/rpc';
import { shouldNotifyPersisted } from '../core/runtime';
import { tr } from '../core/i18n';

type Notify = (title: string, body: string, options?: any) => void;

/** Owns plugin-update form state and the once-per-panel passive update check. */
export function usePluginUpdateController(deliverToast: Notify) {
  const [pluginUpdate, setPluginUpdate] = useState<any>({});
  const [updateProgress, setUpdateProgress] = useState<any>(null);
  const [updRepo, setUpdRepo] = useState('');
  const [updBase, setUpdBase] = useState('');
  const [updKey, setUpdKey] = useState('');
  const updateNotified = useRef(false);

  useEffect(() => {
    let alive = true;
    void (async () => {
      try {
        const st = await rpcWithTimeout('get_plugin_update_status', [], 20000);
        if (!alive || !st?.ok) return;
        setPluginUpdate(st);
        if (!st.configured || st.config?.auto_check === false) return;
        const r = await rpcWithTimeout('check_plugin_update', [false], 45000);
        if (!alive || !r?.ok) return;
        setPluginUpdate({ ...st, ...r });
        const updateSig = `plugin-update|${String(r.latest?.version || '')}`;
        if (r.update_available && !updateNotified.current && shouldNotifyPersisted(updateSig)) {
          updateNotified.current = true;
          deliverToast(tr('Catalogue','Catalog'), tr(`Version ${r.latest?.version} disponible · Paramètres › Mises à jour du plugin`,`Version ${r.latest?.version} available · Settings › Plugin updates`));
        }
      } catch {}
    })();
    return () => { alive = false; };
  }, []);

  return {
    pluginUpdate, setPluginUpdate,
    updateProgress, setUpdateProgress,
    updRepo, setUpdRepo,
    updBase, setUpdBase,
    updKey, setUpdKey,
  };
}
