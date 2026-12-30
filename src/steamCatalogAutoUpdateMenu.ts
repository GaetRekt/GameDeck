import { showManageMenu } from './steamLike';
import { rpc } from './steamCatalogState';
import { sanitizeFrontendError } from './core/frontendError';
import { AUTO_UPDATE_CHOICES } from './core/autoUpdateChoices';
import { tr, said } from './core/i18n';

/** « Mise à jour automatique de ce jeu… » promised a choice and gave none: each press moved the setting one step
 * (general setting → always → never) and wrote a message that the game's page does not show. Seen during the visual
 * pass. It opens the three choices, the current one ticked; nothing changes unless another one
 * is picked. */

export function autoUpdateMenuItem(g: any, setMsg: (message: string) => void, anchor: () => EventTarget | undefined) {
  return { label: tr('Mise à jour automatique de ce jeu…','Automatic update of this game…'), onSelected: async () => {
    try {
      const extras = await rpc('get_catalog_extras')(g.id), current = String(extras?.config?.auto_update || 'inherit');
      const shown = showManageMenu(anchor(), tr('Mise à jour automatique','Automatic update'), AUTO_UPDATE_CHOICES.map(([mode, label]) => ({ label, current: mode === current, onSelected: async () => {
        if (mode === current) return;
        try {
          const result = await rpc('update_catalog_extras')(g.id, { auto_update: mode });
          setMsg(result?.ok === false ? said.error(result?.error || tr('Réglage impossible','Could not change the setting')) : said.ok(tr('Mise à jour automatique : ','Automatic update: ')) + label.toLowerCase());
        } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e))); }
      } })));
      if (!shown) setMsg(said.error(tr('Menu indisponible','Menu unavailable')));
    } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e))); }
  } };
}
