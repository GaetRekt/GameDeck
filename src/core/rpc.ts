import { tr } from './i18n';
import { socketCallable as callable } from './socketText';
import { ownedRpc, type OwnedRpc } from './rpcLifetime';
export { beginRpcLifetime, rpcLifetimeStatus, RPC_RELOADED } from './rpcLifetime';

export const rpc = (name: string) => {
  const invoke = callable<any, any>(name);
  return (...args: any[]) => ownedRpc(() => invoke(...args));
};

export async function rpcWithTimeout(name: string, args: any[] = [], timeoutMs = 15000) {
  let timer: any = null;
  let call: OwnedRpc | undefined;
  try {
    call = rpc(name)(...args);
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(
        () => reject(new Error(tr(`Le Catalogue n’a pas répondu : délai dépassé après ${Math.max(1, Math.round(timeoutMs / 1000))} s`, `The Catalog did not answer: timed out after ${Math.max(1, Math.round(timeoutMs / 1000))} s`))),
        timeoutMs,
      );
    });
    return (await Promise.race([call, timeout])) as any;
  } finally {
    if (timer) clearTimeout(timer);
    call?.release?.();
  }
}
