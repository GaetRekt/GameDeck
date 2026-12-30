import { useEffect, useRef } from 'react';
import { rpc } from '../core/rpc';
import { shouldNotifyPersisted } from '../core/runtime';
import { TOAST_DEDUPE_MS, notificationEvent, notificationKey, type NotificationEvent } from '../core/notificationPolicy';
import { replaceGameUpdates } from '../core/gameUpdateStore';
import { notify } from '../controllerUx';
import { actionableFrontendError, sanitizeFrontendError } from '../core/frontendError';
import { recordRefusedCall } from '../core/recentErrors';
import { isBackgroundNotification } from '../core/backgroundNotifier';
import { tr } from '../core/i18n';
import { novaHost } from '../core/novaNotify';

type UseAppRpcArgs = {
  settings: any;
  controllerState: any;
  setMsgRaw: (value: string) => void;
};

export function useAppRpc({ settings, controllerState, setMsgRaw }: UseAppRpcArgs) {
  const msgAt = useRef(0);
  const pendingToasts = useRef<{title:string;body:string;critical?:boolean;key:string;artwork?:Record<string,unknown>}[]>([]);
  const recentToasts = useRef<Map<string,number>>(new Map());
  const gameUpdatesBootChecked = useRef(false);
  const settingsRef = useRef<any>({});
  const controllerStateRef = useRef<any>({});

  useEffect(() => { settingsRef.current = settings || {}; }, [settings]);
  useEffect(() => { controllerStateRef.current = controllerState || {}; }, [controllerState]);

  const deliverEvent = (event:NotificationEvent) => {
    // Background events are owned by core/backgroundNotifier (works with the panel closed).
    if (isBackgroundNotification(event.code)) return false;
    const currentSettings = settingsRef.current || {};
    const currentController = controllerStateRef.current || {};
    if (currentSettings.toast_notifications === false) return false;
    if (event.persistKey && !shouldNotifyPersisted(event.persistKey, event.persistTtl)) return false;
    const key = notificationKey(event);
    const now = Date.now();
    const previous = recentToasts.current.get(key) || 0;
    if (key && now - previous < TOAST_DEDUPE_MS) return false;
    if (key) recentToasts.current.set(key, now);
    for (const [oldKey, seenAt] of recentToasts.current) {
      if (now - seenAt > 60000) recentToasts.current.delete(oldKey);
    }
    const critical=!!event.critical;
    if (currentSettings.dnd_while_playing && currentController.game_active && !critical && !novaHost()) {   // ConsoleDeck's queue holds
      if (!pendingToasts.current.some((x)=>x.key===key)) pendingToasts.current.push({title:event.title,body:event.body,critical,key,artwork:event.artwork});
      if (pendingToasts.current.length > 50) pendingToasts.current.splice(0, pendingToasts.current.length - 50);
      return true;
    }
    notify(event.title, event.body, {critical,artwork:event.artwork,level:event.level});
    return true;
  };

  const deliverToast = (title:string, body:string, critical=false) =>
    deliverEvent(notificationEvent('legacy',{title,body,critical,severity:critical?'error':'info'}));

  // Inline action feedback stays inline. Toasts are reserved for background events
  // (transfer completion/failure, watched availability, updates), otherwise every
  // button press produces a second, distracting notification in Game Mode.
  const setMsg = (message: string) => {
    msgAt.current = Date.now();
    setMsgRaw(message);
  };

  const actionRpc = async (name: string, args: any[] = [], label = '', timeoutMs = 60000): Promise<any> => {
    let timer: any = null;
    let call: ReturnType<ReturnType<typeof rpc>> | undefined;
    try {
      call = rpc(name)(...args);
      const timeout = new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error(tr(`délai dépassé après ${Math.max(1, Math.round(timeoutMs / 1000))} s`, `timed out after ${Math.max(1, Math.round(timeoutMs / 1000))} s`))), timeoutMs);
      });
      const result=await Promise.race([call, timeout]) as any;
      if(result && typeof result==='object' && result.ok===false && result.error){
        const error=actionableFrontendError(result.error);recordRefusedCall(name,label,error);   // kept for the Journal
        return {...result,error};
      }
      return result;
    } catch (e: any) {
      const detail = actionableFrontendError(e?.message || e || tr('Le Catalogue n’a pas répondu','The Catalog did not answer'));
      if (e?.code !== 'GAMEDECK_RPC_RELOADED') recordRefusedCall(name, label, detail);
      setMsg(`${e?.code === 'GAMEDECK_RPC_RELOADED' ? 'ⓘ' : '✕'} ${label ? label + ' · ' : ''}${detail}`);
      return { ok: false, error: detail, rpc_error: true, cancelled: e?.code === 'GAMEDECK_RPC_RELOADED', timeout: /délai dépassé|timed out|time limit reached/.test(detail) };
    } finally {
      if (timer) clearTimeout(timer);
      call?.release?.();
    }
  };

  const passiveRpc = (name:string,args:any[]=[],timeoutMs=10000):Promise<any> => {
    let timer:any=null;
    const call=rpc(name)(...args);
    const timeout=new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error(tr('Le Catalogue n’a pas répondu à temps','The Catalog did not answer in time'))),timeoutMs);});
    return Promise.race([call,timeout])
      .catch((e:any)=>{ throw new Error(sanitizeFrontendError(e?.message || e || tr('Le Catalogue ne répond pas','The Catalog does not answer'))); })
      .finally(()=>{if(timer)clearTimeout(timer);call?.release?.();}) as Promise<any>;
  };

  const checkGameUpdates = async () => {
    try {
      const result = await passiveRpc('get_catalog_updates', [], 12000);
      const rows = Array.isArray(result) ? result : (Array.isArray(result?.items) ? result.items : []);
      replaceGameUpdates(rows);
      const fresh:any[] = [];
      for (const row of rows) {
        const event=notificationEvent('game-update',row);
        if (event.persistKey && shouldNotifyPersisted(event.persistKey,event.persistTtl)) fresh.push({row,event});
      }
      if (!fresh.length) return;
      if (fresh.length === 1) {
        const event=fresh[0].event;
        deliverEvent({...event,persistKey:undefined});
      } else {
        deliverEvent(notificationEvent('game-updates',{count:fresh.length,signature:fresh.map((x:any)=>x.event.dedupeKey).join('|')}));
      }
    } catch {}
  };

  useEffect(() => {
    if (!settings || !Object.keys(settings).length || gameUpdatesBootChecked.current) return;
    gameUpdatesBootChecked.current = true;
    void checkGameUpdates();
  }, [settings]);

  useEffect(() => {
    if(settings?.toast_notifications === false) { pendingToasts.current = []; return; }
    if((controllerState?.game_active && settings?.dnd_while_playing) || !pendingToasts.current.length)return;
    const xs=pendingToasts.current.splice(0);
    if(xs.length===1)notify(xs[0].title,xs[0].body,{critical:!!xs[0].critical,artwork:xs[0].artwork});
    else if(xs.length>1)notify(tr('Catalogue · activité','Catalog · activity'),tr(`${xs.length} ${xs.length>1?'notifications':'notification'} pendant la partie · détail dans le Centre d’opérations`,`${xs.length} ${xs.length>1?'notifications':'notification'} during your game · open the Operations center for details`));
  },[controllerState?.game_active,settings?.dnd_while_playing,settings?.toast_notifications]);

  return { settingsRef, controllerStateRef, msgAt, deliverToast, deliverEvent, setMsg, actionRpc, passiveRpc, checkGameUpdates };
}
