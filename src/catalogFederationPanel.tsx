import { useState } from 'react';
import { ButtonItem, PanelSection, PanelSectionRow } from '@decky/ui';
import { tr, said } from './core/i18n';

/** Explicit opt-in: a remote catalogSet never enrolls arbitrary endpoints silently. */
export function FederatedCatalogSources({ sourceId, actionRpc, confirmAction, refresh, setMsg }: any) {
  const [discovered, setDiscovered] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const preview = async () => {
    if (busy) return;
    setBusy(true);
    try { setDiscovered(await actionRpc('get_federated_catalogs', [sourceId], tr('Catalogues liés','Linked catalogs'), 12000)); }
    finally { setBusy(false); }
  };
  const imported = async () => {
    if (busy || !discovered?.pending) return;
    if (!await confirmAction(tr('Ajouter des catalogues secondaires','Add secondary catalogs'), tr(`Ajouter ${discovered.pending} ${discovered.pending>1?'nouvelles sources HTTPS annoncées':'nouvelle source HTTPS annoncée'} par cette source ? Vérifier les adresses avant de continuer.`,`Add ${discovered.pending} new HTTPS ${discovered.pending>1?'sources':'source'} listed by this source? Check the addresses before you continue.`), tr('Ajouter','Add'))) return;
    setBusy(true);
    try {
      const result = await actionRpc('import_federated_catalogs', [sourceId], tr('Import des catalogues','Importing the catalogs'), 15000);
      setMsg(result?.ok ? said.ok(tr(`${result.added} ${result.added>1?'sources ajoutées':'source ajoutée'}. Synchroniser le catalogue pour les charger.`,`${result.added} ${result.added>1?'sources':'source'} added. Sync the catalog to load them.`)) : `✕ ${result?.error || tr('Import refusé','Import rejected')}`);
      if (result?.ok) await refresh();
      setDiscovered(null);
    } finally { setBusy(false); }
  };
  return <PanelSection title={tr('Catalogues liés à vos sources','Catalogs linked to your sources')}>
    <PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.75}}>{tr('Chaque catalogue secondaire est une source à part : sa priorité se règle dans Sources, et son dernier contenu reste en cas d’erreur.','Each secondary catalog is a source of its own: its priority is set in Sources, and its last content stays on error.')}</div></PanelSectionRow>
    <PanelSectionRow><ButtonItem aria-disabled={busy||undefined} layout="below" description={tr('Affiche seulement les liens publiés lors de la dernière synchronisation (aucun nouveau téléchargement ici)','Shows only the links published at the last sync (nothing new is downloaded here)')} onClick={() => void preview()}>{busy ? tr('Analyse…','Checking…') : tr('Voir les catalogues secondaires annoncés','See the listed secondary catalogs')}</ButtonItem></PanelSectionRow>
    {discovered && <PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',overflowWrap:'break-word',width:'100%'}}>{discovered?.error || tr(`${discovered.count || 0} ${(discovered.count || 0)>1?'sources annoncées':'source annoncée'}, ${discovered.pending || 0} à ajouter`,`${discovered.count || 0} listed ${(discovered.count || 0)>1?'sources':'source'}, ${discovered.pending || 0} to add`)}</div></PanelSectionRow>}
    {discovered?.items?.map((x:any) => <PanelSectionRow key={x.id}><div style={{fontSize:'var(--gd-fs-meta,13px)',overflowWrap:'break-word'}}><b>{x.name}</b> · {x.type} · {x.configured?tr('déjà configuré','already configured'):tr('nouveau','new')}<div style={{opacity:.6}}>{x.url}</div></div></PanelSectionRow>)}
    {!!discovered?.pending && <PanelSectionRow><ButtonItem onClick={() => void imported()} aria-disabled={busy||undefined}>{tr('Ajouter les sources proposées…','Add the suggested sources…')}</ButtonItem></PanelSectionRow>}
  </PanelSection>;
}
