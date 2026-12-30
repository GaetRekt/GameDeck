import type { CatalogGame } from './steamCatalogState';
import { useCatalogExtras } from './steamCatalogExtrasRuntime';
import { CatalogExtrasView } from './steamCatalogExtrasView';

export function CatalogExtrasPanel({ g, onRefresh, autoDiagnose = false }: { g: CatalogGame; onRefresh: (x: CatalogGame) => void; autoDiagnose?: boolean }) {
  return <CatalogExtrasView g={g} x={useCatalogExtras(g, onRefresh, autoDiagnose)}/>;
}

