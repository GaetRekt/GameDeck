import { useLiveDataRefresh } from './useLiveDataRefresh';
import { useViewPollers } from './useViewPollers';

/** App live runtime facade: snapshot merge and scheduling stay independently testable. */
export function useAppLiveRuntime(ctx: any) {
  const runtime = useLiveDataRefresh(ctx);
  useViewPollers(ctx, runtime);
  return runtime;
}
