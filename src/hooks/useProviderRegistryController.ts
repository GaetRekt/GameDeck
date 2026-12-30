import { useEffect, useState } from 'react';

type PassiveRpc = (name: string, args?: any[], timeoutMs?: number) => Promise<any>;

export function useProviderRegistryController(view: string, passiveRpc: PassiveRpc) {
  const [registryStatus, setRegistryStatus] = useState<any>({});
  const [registryItems, setRegistryItems] = useState<any[]>([]);
  const [registryUrl, setRegistryUrl] = useState('');
  const [registryKeyId, setRegistryKeyId] = useState('');
  const [registryPubKey, setRegistryPubKey] = useState('');

  useEffect(() => {
    if (view !== 'provider-registry') return;
    let alive = true;
    void passiveRpc('get_provider_registry_status', [], 10000)
      .then((r: any) => {
        if (!alive) return;
        setRegistryStatus(r || {});
        setRegistryUrl(r?.url || '');
        setRegistryKeyId(r?.key_id || '');
        setRegistryPubKey(r?.public_key || '');
      })
      .catch(() => {});
    return () => { alive = false; };
  }, [view]);

  return {
    registryStatus, setRegistryStatus,
    registryItems, setRegistryItems,
    registryUrl, setRegistryUrl,
    registryKeyId, setRegistryKeyId,
    registryPubKey, setRegistryPubKey,
  };
}
