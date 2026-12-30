export type SteamContextTab = 'activity' | 'custom' | 'community' | 'info';

const TAB_ALIASES: Record<SteamContextTab, string[]> = {
  activity: ['activite', 'activity'],
  custom: ['contenu perso', 'personal content', 'your stuff'],
  community: ['communaute', 'community'],
  info: ['informations sur le jeu', 'game information', 'game info', 'information'],
};
function norm(value: unknown) {
  return String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toLowerCase();
}
export function matchNativeTab(el: HTMLElement | null): SteamContextTab | null {
  if (!el || el.closest('[data-gamedeck-native-supplement="1"]')) return null;
  const label = norm(el.textContent);
  for (const [id, names] of Object.entries(TAB_ALIASES)) {
    if (names.some((name) => label === name || label.startsWith(name + ' '))) return id as SteamContextTab;
  }
  return null;
}
const ACTIVE_TOKEN = /(^|\s)(active|selected)(\s|$)/i;
export function tabMutationsAreRelevant(records: ArrayLike<any>): boolean {
  for (const r of Array.from(records || [])) {
    if (r?.type !== 'attributes' || r?.attributeName !== 'class') return true;
    const now = String(r?.target?.getAttribute?.('class') ?? r?.target?.className ?? '');
    if (ACTIVE_TOKEN.test(now) !== ACTIVE_TOKEN.test(String(r?.oldValue || ''))) return true;
  }
  return false;
}
