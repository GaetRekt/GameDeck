import { tr } from './i18n';
/** The three settings of a game's automatic update, as they are written wherever one is chosen. */
export const AUTO_UPDATE_CHOICES: ReadonlyArray<readonly [string, string]> = [['inherit', tr('Comme le réglage général','Like the general setting')], ['on', tr('Toujours, pour ce jeu','Always, for this game')], ['off', tr('Jamais, pour ce jeu','Never, for this game')]];
