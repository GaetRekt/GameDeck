import { useAppLiveRuntime } from './useAppLiveRuntime';
import { useManagedToolActions } from './useManagedToolActions';

/** Public App runtime facade; polling and managed-tool transactions stay isolated. */
export function useAppRuntime(ctx: any) {
  return { ...useAppLiveRuntime(ctx), ...useManagedToolActions(ctx) };
}
