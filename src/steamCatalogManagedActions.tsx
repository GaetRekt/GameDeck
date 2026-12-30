import { buildCatalogInstallActions } from './steamCatalogInstallActions';
import { buildCatalogMaintenanceActions } from './steamCatalogMaintenanceActions';
import { buildCatalogManageMenu } from './steamCatalogManageMenu';

export function buildCatalogManagedActions(args: any) {
  const { g, sourceIndex } = args;
  const sources = g.sources || [];
  const source = sources[Math.min(sourceIndex, Math.max(0, sources.length - 1))];
  const install = buildCatalogInstallActions(args, sources, source);
  const maintenance = buildCatalogMaintenanceActions(args);
  const menu = buildCatalogManageMenu(args, sources, maintenance, install);
  return { sources, source, ...install, ...maintenance, ...menu };
}
