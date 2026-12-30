import { tr } from './i18n';
// Shared only by GameDeck bundles in this JS realm. No global Decky/API patch.
type Pending = { resolve: ((value: any) => void) | null; reject: ((error: any) => void) | null };
type Lifetime = { pending: Set<Pending>; closed: boolean };
const KEY = Symbol.for('GameDeck.rpc.lifetime.v1');
const realm = globalThis as any;
const state = (): Lifetime => realm[KEY] ||= { pending: new Set<Pending>(), closed: false };
export const RPC_RELOADED = 'GAMEDECK_RPC_RELOADED';
const reloaded = () => Object.assign(new Error(tr('Le Catalogue a été rechargé. Vérifier Téléchargements avant de relancer une installation.','The Catalog was reloaded. Check Downloads before starting an install again.')), { code: RPC_RELOADED });
export const rpcLifetimeStatus = () => ({ pending: state().pending.size, closed: state().closed });
function close(owner: Lifetime) {
  owner.closed = true;
  for (const entry of owner.pending) {
    const reject = entry.reject;
    entry.resolve = entry.reject = null;
    reject?.(reloaded());
  }
  owner.pending.clear();
}
export function beginRpcLifetime() {
  close(state());
  const owner: Lifetime = { pending: new Set(), closed: false };
  realm[KEY] = owner;
  return { remove: () => close(owner) }; // a late old dismount cannot close a new owner
}
export type OwnedRpc = Promise<any> & { release?: () => void };
export function ownedRpc(invoke: () => any): OwnedRpc {
  const owner = state();
  if (owner.closed) return Promise.reject(reloaded());
  const entry: Pending = { resolve: null, reject: null };
  const call: OwnedRpc = new Promise((resolve, reject) => { entry.resolve = resolve; entry.reject = reject; });
  owner.pending.add(entry);
  const settle = (error: boolean, value: any) => {
    const callback = error ? entry.reject : entry.resolve;
    entry.resolve = entry.reject = null;
    owner.pending.delete(entry);
    callback?.(value);
  };
  // Late SDK replies retain no component callbacks after release/cancel. Both
  // fulfillment and rejection are consumed, even when Decky's reply never arrives.
  call.release = () => { owner.pending.delete(entry); entry.resolve = entry.reject = null; };
  try { Promise.resolve(invoke()).then(value => settle(false, value), error => settle(true, error)); }
  catch (error) { settle(true, error); }
  return call;
}
