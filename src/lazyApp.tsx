// GameDeck's screens — the Catalogue, the library, Settings and the dialogs only they open — are
// a chunk of their own (dist/app-*.js), loaded the first time one shows (the Quick Access panel or a full-screen route)
// instead of with Steam's start. scripts/rollup.config.js says how the chunk is loaded (one instance per load of the plugin).
import { Component, lazy, Suspense, useState, type ReactNode } from 'react';
import { DialogButton, Focusable, Spinner } from '@decky/ui';
import type { AppProps } from './app';
import { sanitizeFrontendError } from './core/frontendError';
import { tr } from './core/i18n';

/** Decky restarting, or an update between its new files and its reload: the chunk is not there for a moment. */
export const RETRY_WAITS_MS = [600, 2500];
export async function loadPatiently<T>(load: () => Promise<T>, waits: readonly number[] = RETRY_WAITS_MS): Promise<T> {
  for (let i = 0; ; i++) {
    try { return await load(); } catch (error) {
      if (i >= waits.length) throw error;
      await new Promise((r) => setTimeout(r, waits[i]));
    }
  }
}
// React keeps a lazy component that failed for good: the next opening — or « Réessayer » — takes a new one.
let failed = false;
class ChunkFailure extends Error {}
const fresh = () => lazy(() => loadPatiently(() => import('./app')).then((m) => ({ default: m.App })).catch((error) => { failed = true; throw new ChunkFailure(String(error?.message || error)); }));
let Screens = fresh();
function screens() { if (failed) { failed = false; Screens = fresh(); } return Screens; }

/** Only a chunk that did not load is said here, with a way to try again; an error of the screens goes to the boundary above. */
class ChunkBoundary extends Component<{ onRetry: () => void; children?: ReactNode }, { error: unknown }> {
  state = { error: null as unknown };
  static getDerivedStateFromError(error: unknown) { return { error: error || new Error('unknown') }; }
  componentDidCatch(error: unknown) { try { console.warn('[GameDeck] screens', sanitizeFrontendError(error)); } catch { /* no console */ } }
  render() {
    if (!this.state.error) return this.props.children ?? null;
    if (!(this.state.error instanceof ChunkFailure)) throw this.state.error;
    const Root: any = Focusable;   // autoFocus: the full-screen route has nothing else to take the focus
    return <Root autoFocus data-gd-lazy-failed style={{ display: 'grid', justifyItems: 'center', alignContent: 'center', gap: 14, minHeight: 160, padding: '56px 16px 16px' }}>
      <div role="status">{tr('Le Catalogue n’a pas pu s’ouvrir.', 'The Catalog could not open.')}</div>
      <DialogButton style={{ width: 'auto', minWidth: 160 }} onClick={this.props.onRetry}>{tr('Réessayer', 'Try again')}</DialogButton>
    </Root>;
  }
}
export function App(props: AppProps) {
  const [attempt, setAttempt] = useState(() => ({ n: 0, Shown: screens() }));
  return <ChunkBoundary key={attempt.n} onRetry={() => setAttempt((a) => ({ n: a.n + 1, Shown: screens() }))}>
    <Suspense fallback={<div data-gd-lazy-loading style={{ display: 'grid', placeItems: 'center', minHeight: 120 }}><Spinner style={{ width: 32, height: 32 }} /></div>}>
      <attempt.Shown {...props} /></Suspense></ChunkBoundary>;
}
