import { Component, type ReactNode } from 'react';
import { sanitizeFrontendError } from '../core/frontendError';
import { tr } from '../core/i18n';

/**
 * An exception inside a GameDeck component must never take the surrounding Steam
 * page (app details, Downloads, search/store, Quick Access) down with it. Renders its
 * children untouched (no DOM wrapper, so the gamepad navigation tree is unchanged) and, on
 * error, a non-focusable one-line notice (or nothing) instead of a blank Steam page.
 */
export class GameDeckErrorBoundary extends Component<{ name: string; children?: ReactNode; quiet?: boolean }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(error: unknown) {
    try { console.error(`[GameDeck] ${this.props.name} a rencontré une erreur et a été désactivé`, sanitizeFrontendError(error)); } catch {}
  }
  render() {
    if (!this.state.failed) return this.props.children ?? null;
    if (this.props.quiet) return null;
    return <div data-gamedeck-error-boundary="1" style={{ fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))', opacity: 0.6, padding: '4px 8px', pointerEvents: 'none' }}>
      {tr('Catalogue','Catalog')} · {this.props.name} {tr('indisponible (voir le diagnostic)','unavailable (see the diagnostic)')}
    </div>;
  }
}

export function guarded(name: string, node: ReactNode, quiet = false) {
  return <GameDeckErrorBoundary name={name} quiet={quiet}>{node}</GameDeckErrorBoundary>;
}

/** Same component, isolated: an error inside it stays inside it. */
export function withBoundary<P extends object>(name: string, Comp: (props: P) => any, quiet = false) {
  const Guarded = (props: P) => <GameDeckErrorBoundary name={name} quiet={quiet}><Comp {...props} /></GameDeckErrorBoundary>;
  (Guarded as any).displayName = `GameDeckGuarded(${name})`;
  return Guarded;
}
