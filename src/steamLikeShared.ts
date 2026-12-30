import { sanitizeFrontendError } from './core/frontendError';
import { socketCallable as callable } from './core/socketText';
import { tr } from './core/i18n';

export const call = async (name: string, ...args: any[]): Promise<any> => {
  // Save archives may legitimately take a long time on an SBC; ordinary modal RPCs
  // should still fail visibly instead of leaving a controller-only screen spinning forever.
  // get_variants_detailed answers within the backend's own 45 s budget; a 30 s
  // frontend cut reported a timeout while the backend was about to answer.
  const timeoutMs = name === 'backup_catalog_saves' || name === 'restore_catalog_saves' ? 30 * 60_000 : name === 'get_variants_detailed' ? 50_000 : 30_000;
  let timer: any;
  try {
    const request = callable<any, any>(name)(...args);
    const timeout = new Promise((resolve) => { timer = setTimeout(() => resolve({ ok: false, error: tr(`Le Catalogue n’a pas répondu à temps (${Math.round(timeoutMs / 1000)} s)`,`The Catalog did not answer in time (${Math.round(timeoutMs / 1000)} s)`), rpc_error: true }), timeoutMs); });
    return await Promise.race([request, timeout]);
  } catch (e: any) {
    return { ok: false, error: sanitizeFrontendError(e?.message || e || tr('Le Catalogue n’a pas répondu', 'The Catalog did not answer')), rpc_error: true };
  } finally { if (timer) clearTimeout(timer); }
};

// Keep release ordering aligned with gamedeck/core/versioning.py.

let dialogError = '';
export function clearDialogError(){ dialogError = ''; }
export function setDialogError(value:any){ dialogError = sanitizeFrontendError(value?.message || value || tr('Fenêtre indisponible', 'Window unavailable')); }
export function takeDialogError(){ const e=dialogError; dialogError=''; return e; }
