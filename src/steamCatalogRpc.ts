import { sanitizeFrontendError } from './core/frontendError';
import { rpc } from './core/rpc';
import { tr } from './core/i18n';
export { rpc } from './core/rpc';

// Never let a rejected RPC leave a button "busy" forever or show a false success.
export const safeRpc = async (n: string, ...args: any[]): Promise<any> => safeRpcWithin(30000, n, ...args);

// Live release lookup may legitimately wait longer than the generic bridge timeout.
export const safeRpcWithin = async (ms: number, n: string, ...args: any[]): Promise<any> => {
  let timer: any = null;
  let call: ReturnType<ReturnType<typeof rpc>> | undefined;
  try {
    call = rpc(n)(...args);
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error(tr('Le Catalogue n’a pas répondu : délai dépassé', 'The Catalog did not answer: timed out'))), ms);
    });
    return await Promise.race([call, timeout]);
  } catch (e: any) {
    return { ok: false, error: sanitizeFrontendError(e?.message || e || tr('Le Catalogue n’a pas répondu','The Catalog did not answer')), rpc_error: true };
  } finally {
    if (timer) clearTimeout(timer);
    call?.release?.();
  }
};
