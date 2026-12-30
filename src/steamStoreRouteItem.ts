import { cloneElement, isValidElement } from 'react';
import { prepareRequestedStoreEntry } from './core/storeNavigation';

const routes = new WeakMap<Function, any>();
/** Keep Steam's routing, controller activation and parental guard; wrap only its action. */
export function storeHomeRouteItem(Native: any) {
  if (typeof Native !== 'function') return Native;
  const cached = routes.get(Native);if (cached) return cached;
  const StoreRoute = (props: any) => {
    const rendered = Native(props);
    if (!isValidElement(rendered) || typeof (rendered.props as any)?.action !== 'function') return rendered;
    const action = (rendered.props as any).action;
    return cloneElement(rendered as any, {action: (...args: any[]) => {
      prepareRequestedStoreEntry('catalog-discovery');return action(...args);
    }});
  };
  routes.set(Native, StoreRoute);return StoreRoute;
}
