import { useEffect, useState } from 'react';
import { tr } from '../core/i18n';

type PassiveRpc = (name: string, args?: any[], timeoutMs?: number) => Promise<any>;
type ActionRpc = (name: string, args?: any[], label?: string, timeoutMs?: number) => Promise<any>;

// A native menu opened from the panel unmounts the panel until it closes: the choice made
// in the menu reaches a component that is gone. What is chosen is kept here and read by the next mount.
const kept = { event: 'all', status: 'all' };
// The entry read (300) and « Appliquer / actualiser » (500) wrote the same rows; a
// slower first answer replaced the one asked for. Each read takes a number; only the latest one is shown.
let latestRead = 0;

export function useHistoryController(view: string, passiveRpc: PassiveRpc, actionRpc: ActionRpc, setMsg: (msg: string) => void) {
  const [historyRows, setHistoryRows] = useState<any[]>([]);
  const [historyEvent, setEvent] = useState(kept.event);
  const [historyStatus, setStatus] = useState(kept.status);
  const setHistoryEvent = (value: string) => { kept.event = value; setEvent(value); };
  const setHistoryStatus = (value: string) => { kept.status = value; setStatus(value); };
  const [historyPage, setHistoryPage] = useState(0);

  useEffect(() => {
    if (view !== 'history') return;
    let alive = true;
    const read = ++latestRead;
    void passiveRpc('get_history', [300, historyEvent === 'all' ? '' : historyEvent, historyStatus === 'all' ? '' : historyStatus, ''], 10000)
      .then((r: any) => { if (alive && read === latestRead) setHistoryRows(r?.items || []); })
      .catch((e: any) => { if (alive) setMsg(tr('Le Catalogue ne répond pas : ','The Catalog is not answering: ') + String(e)); });
    return () => { alive = false; };
  }, [view]);

  const loadHistory = async () => {
    setHistoryPage(0);
    const read = ++latestRead;
    const r = await actionRpc('get_history', [500, historyEvent === 'all' ? '' : historyEvent, historyStatus === 'all' ? '' : historyStatus, ''], tr('Historique','History'), 30000);
    if (!r?.rpc_error && read === latestRead) setHistoryRows(r?.items || []);
  };

  // « Effacer » showed zero rows, then a refresh asked before it brought one back. Rows set from the screen
  // (the clearing) count as the latest read: an answer still on its way is dropped.
  const replaceHistoryRows = (rows: any[]) => { latestRead += 1; setHistoryRows(rows); };

  return { historyRows, setHistoryRows: replaceHistoryRows, historyEvent, setHistoryEvent, historyStatus, setHistoryStatus, historyPage, setHistoryPage, loadHistory };
}
