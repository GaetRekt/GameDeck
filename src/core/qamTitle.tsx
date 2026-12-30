/** The title of the Quick Access panel: the place, « Catalogue », as every plugin of the console says its own (« Paramètres de la
 * console »…), never the plugin's name. In Steam's own style: its class in the menu's own document, on both of its clients. */
import { staticClasses } from '@decky/ui';
import { steamClassOf } from './steamClassNames';
import { tr } from './i18n';

const styled = (el: HTMLElement | null) => { if (el) el.className = steamClassOf(null, '', 'quickaccessmenu_Title', el.ownerDocument) || staticClasses?.Title || ''; };
export const QamTitle = () => <div ref={styled}>{tr('Catalogue', 'Catalog')}</div>;
