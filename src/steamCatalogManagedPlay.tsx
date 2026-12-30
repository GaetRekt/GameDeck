import { useLegacyShortcutRepair } from './core/useLegacyShortcutRepair';
import type { CatalogGame } from './steamCatalogState';
import { useCatalogManagedRuntime } from './steamCatalogManagedRuntime';
import { CatalogManagedView } from './steamCatalogManagedView';

export function CatalogPlayResolved({ initial, appId = 0, nativePlayPreserved = false }: { initial: CatalogGame; appId?: number; nativePlayPreserved?: boolean }) {
  useLegacyShortcutRepair(initial,appId);
  return <CatalogManagedView runtime={useCatalogManagedRuntime(initial, appId)} appId={appId} nativePlayPreserved={nativePlayPreserved} />;
}
