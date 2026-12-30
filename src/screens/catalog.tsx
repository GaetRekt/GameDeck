import type { ScreenCtx } from '../app';
import {SettingsControl} from '../core/settingsControl';
import { CatalogPreviewSection } from '../catalogScreenPreview';
import { CatalogStatusSection } from '../catalogScreenStatus';
import { CatalogSteamSection } from '../catalogScreenSteam';
import { FoldedSection } from '../core/foldedSection';
import { tr } from '../core/i18n';
import { CxMessage } from '../ui/gd';

export function renderCatalog(ctx: ScreenCtx): any {
  const { ControllerScreen, fullscreen, goBack, header, msg } = ctx;
  const { PanelSection, PanelSectionRow, setView } = ctx;
  return (
    <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
      {header(tr('Catalogue dans Steam','Catalog in Steam'))}
      <PanelSection title={tr('Explorer sans créer de raccourcis Steam','Browse without creating Steam shortcuts')}><PanelSectionRow><SettingsControl data-gd-subview-entry layout="below" description={tr('Le catalogue par pages ; images uniquement pour les tuiles affichées','The catalog page by page; images only for the tiles on screen')} onClick={() => setView('catalog-alternative')}>{tr('Tous les jeux','All games')}</SettingsControl></PanelSectionRow></PanelSection>
      <FoldedSection id="catalog-status" title={tr('État et synchronisation','Status and sync')} forced={!!(ctx.catalogSyncActive || ctx.catalogEnrichActive || ctx.catalogMetadataActive)} summary={tr(`${Number(ctx.catalogInfo?.count || 0)} jeux · ${Number(ctx.catalogInfo?.installed || 0)} installés · synchronisation, clés IGDB et Steam, images`,`${Number(ctx.catalogInfo?.count || 0)} games · ${Number(ctx.catalogInfo?.installed || 0)} installed · sync, IGDB and Steam keys, images`)} PanelSection={PanelSection} PanelSectionRow={PanelSectionRow}><CatalogStatusSection {...ctx} /></FoldedSection>
      <FoldedSection id="catalog-steam" title={tr('Intégration Steam','Steam integration')} summary={tr('Raccourcis du catalogue dans Steam, fiches, Téléchargements, badges, SteamGridDB, collections','Catalog shortcuts in Steam, game pages, Downloads, badges, SteamGridDB, collections')} PanelSection={PanelSection} PanelSectionRow={PanelSectionRow}><CatalogSteamSection {...ctx} /></FoldedSection>
      <FoldedSection id="catalog-preview" title={tr('Aperçu','Preview')} summary={tr('Les vingt premiers jeux du catalogue','The first twenty games of the catalog')} PanelSection={PanelSection} PanelSectionRow={PanelSectionRow}><CatalogPreviewSection {...ctx} /></FoldedSection>
      {msg && <CxMessage text={msg}/>}
    </ControllerScreen>
  );
}
